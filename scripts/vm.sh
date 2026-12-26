#!/usr/bin/env bash
# vm.sh - reach the machine that runs PLCnext Engineer. Two transports (scripts/config.sh):
#   local    the scripts run on that Windows machine itself, in Git Bash: PowerShell is started directly
#   proxmox  the machine is a Windows VM on a Proxmox host, reached through the qemu guest agent (no password, no RDP)
#
#   vm.sh ps  '<powershell>' | -      run PowerShell, no desktop needed (proxmox: as SYSTEM). '-' = script on stdin
#   vm.sh ui  '<powershell>' | - [s]  run in the logged-on user's desktop session, wait up to s seconds (120)
#   vm.sh pipe <s> '<powershell>'     run PowerShell with this command's stdin as its stdin (passwords travel this way)
#   vm.sh put <local> <win path>      copy a file to the Engineer machine
#   vm.sh get <win path> <local>      copy a file from it
#   vm.sh shot [png]                  screenshot of the whole screen; prints the path, Read it
#   vm.sh gui 'click x y' 'keys {F5}' ...   mouse/keyboard on the desktop (see win/gui.ps1), then a screenshot path
#   vm.sh uia 'invoke <id>' 'find <regex>' ...  Engineer controls by UI Automation id (see win/uia.ps1)
#   vm.sh key <qemu key> ...          proxmox only: console keys, e.g. ret, esc, ctrl-alt-delete (names only: a-z 0-9 _ -, not starting with -)
#   vm.sh stopui                      proxmox only: end a ui script that hangs (after BUSY), in the middle of its work
#
# 'ui' needs a user logged on at the screen. One ui command at a time.
set -euo pipefail
S=$(cd "$(dirname "$0")" && pwd); . "$S/config.sh"
WORK=$PXE_WORK

if [ "$PXE_TRANSPORT" = local ]; then            # ---- on the Engineer machine itself ---------------------------------
  w() { cygpath -w "$1" 2>/dev/null || printf '%s\n' "$1"; }
  u() { cygpath -u "$1" 2>/dev/null || printf '%s\n' "$1"; }
  script() { local s=${1:-}; [ "$s" = - ] && s=$(cat); printf '%s' "$s"; }
  runps() { local t; t=$(mktemp); mv "$t" "$t.ps1"; printf '\xef\xbb\xbftry { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}\n%s\n' "$1" > "$t.ps1"   # with BOM: read as UTF-8
            powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(w "$t.ps1")" </dev/null | tr -d '\r'; local rc=${PIPESTATUS[0]}; rm -f "$t.ps1"; return $rc; }
  case "${1:-}" in
    ps|ui) runps "$(script "${2:-}")" ;;
    pipe)  powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand "$(printf '%s' "$3" | iconv -f utf-8 -t utf-16le | base64 | tr -d '\n')" | tr -d '\r' ;;
    put)   mkdir -p "$(dirname "$(u "$3")")"; cp "$2" "$(u "$3")" ;;
    get)   cp "$(u "$2")" "$3" ;;
    shot)  out=${2:-${TMPDIR:-/tmp}/pxe-$(date +%H%M%S).png}
           powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(w "$S/win/shot.ps1")" "$(w "$out")" </dev/null >/dev/null; echo "$out" ;;
    gui)   shift; powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(w "$S/win/gui.ps1")" "$@" </dev/null | tr -d '\r'; sleep 1
           "$0" shot "${PLCVM_SHOT:-${TMPDIR:-/tmp}/pxe-gui.png}" ;;
    uia)   shift; powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(w "$S/win/uia.ps1")" "$@" </dev/null | tr -d '\r' ;;
    key|stopui) echo "vm.sh $1: only with the proxmox transport" >&2; exit 2 ;;
    *) sed -n 2,17p "$0"; exit 2 ;;
  esac
  exit
fi

# ---- a Windows VM on a Proxmox host, through the guest agent ---------------------------------------------------------
: "${PLCVM_NODE_IP:?set PLCVM_NODE_IP (and PLCVM_NODE, PLCVM_ID, PLCVM_USER) in $PXE_HOME/config, see scripts/config.sh}"
NODE=${PLCVM_NODE:?PLCVM_NODE: name of the Proxmox node}; VMID=${PLCVM_ID:?PLCVM_ID: number of the VM}; WUSER=${PLCVM_USER:?PLCVM_USER: Windows user at the screen}; IP=$PLCVM_NODE_IP
SSH=(ssh -o BatchMode=yes -o ControlMaster=auto -o "ControlPath=/tmp/plcvm-%r@%h" -o ControlPersist=120 "root@$IP")   # one connection, reused
# Everything below that comes from the caller or the config and reaches the host goes into a root shell there (or
# into ssh's argument list): each is checked first, nothing is sent otherwise.
bad() { echo "vm.sh: $1; nothing was sent" >&2; exit 2; }
[[ $VMID =~ ^[1-9][0-9]*$ ]] || bad "PLCVM_ID must be a number: $VMID"
[[ $NODE =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || bad "PLCVM_NODE must be a node name (A-Z a-z 0-9 . _ -): $NODE"
[[ $IP =~ ^[A-Za-z0-9][A-Za-z0-9.:-]*$ ]] || bad "PLCVM_NODE_IP must be an address or host name: $IP"
# PLCVM_USER is not checked here: it never reaches the host shell, only the base64-encoded PowerShell of 'ui', where
# it is quoted (DOMAIN\user, user@domain, a blank or letters beyond ASCII are right Windows user names)
case "${1:-}" in ps|ui) secs=${3:-120} ;; pipe) secs=${2:-} ;; *) secs=1 ;; esac
[[ $secs =~ ^[1-9][0-9]{0,5}$ ]] || bad "${1:-}: the time limit must be a number of seconds (1 or more): $secs"
q() { local p=$1 x="'"; printf '%s' "${p//$x/$x$x}"; }   # a Windows path inside a PowerShell '...' string: ' doubled

# guest exec with stdin, prints stdout, stderr to stderr, returns the guest exit code
gx() { # gx <timeout> <command...>   (stdin is passed to the command)
  local t=$1 in out err try quiet=0; shift; in=$(cat); err=$(mktemp)
  # "guest agent is not running" usually means the command was not given, but under load the agent can also go quiet
  # after it has started it. Asking again within this call is safe only because of the token (guard).
  for try in 1 2 3 4 5 6; do
    out=$(printf '%s' "$in" | "${SSH[@]}" "qm guest exec $VMID --pass-stdin 1 --timeout $t -- $*" 2>"$err") && break
    grep -q "guest agent is not running" "$err" || break
    quiet=1                                       # from here on an earlier try may have started the command
    [ $try = 6 ] || sleep 10
  done
  if [ -z "$out" ] && [ -s "$err" ] && ! grep -q "guest agent is not running" "$err"; then
    # refused by the node before it asked the guest. Not in this list: "VM n is not running" and "PID n does not exist",
    # which qm also says when the machine or its agent went away while it waited for the end of the command
    if [ $quiet = 0 ] && grep -qE "Configuration file .* does not exist|No QEMU guest agent configured|^ssh: (connect to host|Could not resolve)" "$err"; then
      echo "vm.sh: guest exec failed, nothing was started: $(head -1 "$err")" >&2; rm -f "$err"; return 1; fi
    # any other failure (the connection to the node lost, qm ended badly) can come after the request reached the guest
    echo "vm.sh: MAY HAVE STARTED: guest exec failed ($(head -1 "$err")). The request may have reached the Engineer machine:" \
         "look at the state the command was meant to change before you send it again" >&2; rm -f "$err"; return 121; fi
  grep -v "guest agent is not running" "$err" >&2 || true; rm -f "$err"
  printf '%s' "$out" | python3 -c '
import sys, json, re, base64, html
try: d = json.load(sys.stdin)
except ValueError:   # the first request may still have started the command, and a new call has a new token
    if sys.argv[2] != "1": sys.stderr.write("vm.sh: MAY HAVE STARTED: the answer of the Engineer machine could not be read. The command"
                                            " may have run: look at the state it was meant to change before you send it again\n"); sys.exit(121)
    sys.stderr.write("vm.sh: MAY HAVE STARTED: the Engineer machine does not answer (guest agent not running for a minute: the VM is off,"
                     " starting, hung or under load). The first request may have started the command before the agent went quiet:"
                     " look at the state it was meant to change before you send it again\n"); sys.exit(121)
if "exitcode" not in d and not d.get("exited"):
    sys.stderr.write("vm.sh: TIMEOUT, the command still runs in the guest (pid %s), its output is lost\n" % d.get("pid")); sys.exit(124)
out = d.get("out-data", "").replace("\r\n", "\n")
raw = d.get("err-data", "")
err = "\n".join(l for l in raw.splitlines() if not l.startswith(("#< CLIXML", "<Objs")))
# PowerShell writes its own errors as CLIXML when nobody watches: keep their text, readable
err += "".join(html.unescape(t).replace("_x000D__x000A_", "\n") for t in re.findall(r"<S S=.Error.>(.*?)</S>", raw, re.S))
# The result of a command that timed out stays in the guest agent; a later command that gets the same process id was
# answered with it once. Every script therefore prints its own marker first (pse), and another answer is refused.
m = re.search(r"-EncodedCommand (\S+)", sys.argv[1])
want = m and re.search(r"#ans-\d+-\d+-\d+", base64.b64decode(m.group(1)).decode("utf-16le"))
if want:
    first, _, rest = out.partition("\n")
    if first.strip().lstrip("\ufeff") != want.group(0):     # a byte-order mark may come before the first line
        sys.stderr.write("vm.sh: WRONG ANSWER: the guest agent gave no marker of this command; it may have run (its output is lost),"
                         " or it did not parse and never ran (the PowerShell error, if any, follows)\n" + err + "\n"); sys.exit(125)
    out = rest
sys.stdout.write(out)
if err.strip(): sys.stderr.write(err + "\n")
if d.get("out-truncated") or d.get("err-truncated"): sys.stderr.write("vm.sh: OUTPUT TRUNCATED by the guest agent\n")
sys.exit(d.get("exitcode", 1))' "$*" "$quiet"
}

# The guest agent can go quiet under load after it has started a command, and gx then asks again. The token, one per call,
# makes the second request a refusal instead of a second run (a setup once started three times without it).
guard() { cat <<PS
\$t='C:\\agentwork\\plcnext\\run\\tok-$(date +%s)-$$-$RANDOM'; New-Item -ItemType Directory -Force (Split-Path \$t) | Out-Null
try { [IO.File]::Open(\$t,'CreateNew').Close() } catch { if(Test-Path \$t){ 'ALREADY STARTED: the guest agent lost contact after the start; this command was not run twice, its output is lost'; exit 126 }; 'the token file could not be written, nothing was run: ' + \$_.Exception.Message; exit 125 }
Get-ChildItem (Split-Path \$t) -Filter 'tok-*' | ? { \$_.LastWriteTime -lt (Get-Date).AddDays(-1) } | Remove-Item -Force -ErrorAction SilentlyContinue
PS
}
enc() { printf '%s' "$1" | iconv -f utf-8 -t utf-16le | base64 | tr -d '\n'; }
pse() { echo "powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand $(enc "$(mark)$1")"; }
mark() { echo "[Console]::Out.WriteLine('#ans-$(date +%s)-$$-$RANDOM'); "; }

put() { # put <local> <win path>: base64 over stdin in 700 kB pieces
  local src=$1 dst; dst=$(q "$2"); local part off=0 want have
  local tmp; tmp=$(mktemp -d); split -b 700000 "$src" "$tmp/p."   # the guest agent takes 1 MiB of input per call: 700 kB is 933 kB as base64
  for part in "$tmp"/p.*; do   # each piece goes to its own offset and none cuts the file: a repeated or late piece does no harm
    [ -e "$part" ] || continue                       # an empty file has no pieces
    base64 < "$part" | tr -d '\n' | gx 120 "$(pse "\$d=[Convert]::FromBase64String([Console]::In.ReadToEnd()); New-Item -ItemType Directory -Force (Split-Path '$dst') | Out-Null; \$f=[IO.File]::Open('$dst','OpenOrCreate'); \$null=\$f.Seek($off,'Begin'); \$f.Write(\$d,0,\$d.Length); \$f.Close()")" || { rm -rf "$tmp"; echo "vm.sh put: $dst is not complete" >&2; return 1; }
    off=$((off + $(wc -c < "$part")))
  done
  rm -rf "$tmp"
  # what an older, longer file left behind is cut off; then the content is compared: the size alone would hide a missing piece
  want=$(shasum -a 256 "$src" | cut -c1-64)
  have=$(: | gx 120 "$(pse "New-Item -ItemType Directory -Force (Split-Path '$dst') | Out-Null; \$f=[IO.File]::Open('$dst','OpenOrCreate'); \$f.SetLength($off); \$f.Close(); (Get-FileHash -LiteralPath '$dst' -Algorithm SHA256).Hash.ToLower()")" | tr -d '\r\n ')
  [ "$want" = "$have" ] || { echo "vm.sh put: $dst differs from $src after the copy" >&2; return 1; }
}
get() { # get <win path> <local>: base64 in 240 kB pieces
  local src dst=$2 off=0 n=240000 len rc=0; src=$(q "$1")   # small pieces: the guest agent drops larger outputs
  # a missing file: $null.Length is 0 in PowerShell, which made an empty local file and exit code 0
  len=$(: | gx 60 "$(pse "(Get-Item -LiteralPath '$src' -ErrorAction Stop).Length")" | tr -d '\r\n ') || rc=$?
  case "$rc,$len" in 0,|0,*[!0-9]*|[!0]*) echo "vm.sh get: cannot read $1 there" >&2; return $(( rc ? rc : 1 ));; esac
  : > "$dst"
  while [ "$off" -lt "$len" ]; do   # stops at the first piece that fails
    : | gx 120 "$(pse "\$f=[IO.File]::OpenRead('$src'); \$null=\$f.Seek($off,'Begin'); \$b=New-Object byte[] $n; \$r=\$f.Read(\$b,0,$n); \$f.Close(); [Convert]::ToBase64String(\$b,0,\$r)")" | base64 -d >> "$dst" || { rc=$?; echo "vm.sh get: $dst is not complete" >&2; return $rc; }
    off=$((off + n))
  done
  [ "$(wc -c < "$dst" | tr -d ' ')" = "$len" ] || { echo "vm.sh get: $dst has $(wc -c < "$dst" | tr -d ' ') bytes, expected ${len:-unknown}" >&2; return 1; }
}
once() { # once <local> <win path>: put, unless this exact file went up in the last hour
  local h m; h=$(shasum "$1" | cut -c1-16); m="/tmp/plcvm-$VMID-$(basename "$1")-$h"
  [ -n "$(find "$m" -mmin -60 2>/dev/null)" ] && return 0
  put "$1" "$2" && touch "$m"
}
script() { local s=${1:-}; [ "$s" = - ] && s=$(cat); printf '%s' "$s"; }

case "${1:-}" in
  ps)  s=$(script "${2:-}")
       printf '%s' "$s" | base64 | tr -d '\n' | gx "${3:-120}" "$(pse "$(guard)"$'\n''# a script file of its own per call (named after the token): with a shared one two calls at a time ran one script
# twice and the other never; a file that cannot be written runs nothing (it ran the script of the call before)
$f="$t.ps1"; try { [IO.File]::WriteAllText($f, [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String([Console]::In.ReadToEnd())), (New-Object Text.UTF8Encoding $true)) } catch { "the script file could not be written, nothing was run: " + $_.Exception.Message; exit 125 }
try { & $f; $rc=$LASTEXITCODE } finally { Remove-Item -LiteralPath $f -Force -ErrorAction SilentlyContinue }; exit $rc')" ;;
  ui)  [[ $WUSER != *[[:cntrl:]]* ]] || bad "PLCVM_USER must not hold a control character (a line break)"
       s=$(script "${2:-}")                        # the script travels on stdin of the same guest call that runs it
       wrap=$(sed -e "s/@SECS@/${3:-120}/" <<'PS'
$w='C:\agentwork\plcnext\run'; New-Item -ItemType Directory -Force $w | Out-Null
# fresh files per call, named after the token: a timed-out run still writes to its own file, never into the answer of
# the next call, and a program started by the script (Engineer) may keep the handle of its output file open
$id = (Split-Path $t -Leaf).Substring(4); $ps = "$w\ui-$id.ps1"; $out = "$w\ui-$id.out"; $done = "$w\ui-$id.done"
Get-ChildItem $w -Filter 'ui-*' | ? { $_.LastWriteTime -lt (Get-Date).AddHours(-6) } | Remove-Item -Force -ErrorAction SilentlyContinue
# one ui script at a time, and none of its files is touched while one runs. The lock file covers the time between this
# check and the start; Windows frees it when this process ends
$lock = $null; try { $lock = [IO.File]::Open("$w\ui.lock",'OpenOrCreate','ReadWrite','None') } catch [IO.IOException] { } catch { 'the lock file could not be opened, nothing was run: ' + $_.Exception.Message; exit 125 }
if(-not $lock -or (Get-ScheduledTask -TaskName 'plcnext-agent-ui' -ErrorAction SilentlyContinue).State -eq 'Running'){ 'BUSY: the previous ui command is still running in the desktop session; this one started nothing. Look with: vm.sh shot. If the old one hangs, end it in the middle of its work with: vm.sh stopui'; exit 125 }
try {
[IO.File]::WriteAllText($ps, [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String([Console]::In.ReadToEnd())), (New-Object Text.UTF8Encoding $true))
# hidden through wscript: a visible console would take the focus and sit on top of what the script clicks
Set-Content "$w\ui.vbs" ('CreateObject("WScript.Shell").Run "cmd /c " & WScript.Arguments(0), 0, True') -Encoding ASCII -ErrorAction Stop
Set-Content "$w\ui.cmd" ('powershell -NoProfile -ExecutionPolicy Bypass -File "' + $ps + '" > "' + $out + '" 2>&1 & echo done > "' + $done + '"') -Encoding ASCII -ErrorAction Stop
} catch { 'the script files could not be written, nothing was run: ' + $_.Exception.Message; exit 125 }
if(-not (Get-ScheduledTask -TaskName 'plcnext-agent-ui' -ErrorAction SilentlyContinue)){
  $a = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument ('//B //Nologo "' + $w + '\ui.vbs" "' + $w + '\ui.cmd"')
  $p = New-ScheduledTaskPrincipal -UserId '@USER@' -LogonType Interactive -RunLevel Highest
  Register-ScheduledTask -TaskName 'plcnext-agent-ui' -Action $a -Principal $p -Force | Out-Null
}
Start-ScheduledTask -TaskName 'plcnext-agent-ui'
$end=(Get-Date).AddSeconds(@SECS@)
while(-not (Test-Path $done) -and (Get-Date) -lt $end){ Start-Sleep -Milliseconds 150 }
if(Test-Path $out){ Get-Content $out }
if(-not (Test-Path $done)){ "TIMEOUT (still running in the desktop session; its output so far is above, the rest goes to $out)"; exit 124 }
PS
)
       u=$(q "$WUSER"); wrap=${wrap//@USER@/"$u"}   # inside a PowerShell '...' string: ' doubled; quoted: & and \ literal
       printf '%s' "$s" | base64 | tr -d '\n' | gx $(( ${3:-120} + 30 )) "$(pse "$(guard)"$'\n'"$wrap")" ;;
  pipe) gx "$2" "$(pse "$(guard)"$'\n'"$3")" ;;                   # caller's stdin -> the PowerShell process
  put) put "$2" "$3" ;;
  get) get "$2" "$3" ;;
  shot) out=${2:-${TMPDIR:-/tmp}/vm$VMID-$(date +%H%M%S).png}
       "${SSH[@]}" "pvesh create /nodes/$NODE/qemu/$VMID/monitor --command 'screendump /tmp/vm$VMID.ppm' >/dev/null && cat /tmp/vm$VMID.ppm" \
         | python3 -c 'import sys,PIL.Image as I; I.open(sys.stdin.buffer).save(sys.argv[1])' "$out"; echo "$out" ;;
  gui) shift; S=$(cd "$(dirname "$0")" && pwd); once "$S/win/gui.ps1" "$WORK\\run\\gui.ps1"
       args=""; for a in "$@"; do args="$args '${a//\'/\'\'}'"; done
       "$0" ui "& '$WORK\\run\\gui.ps1' $args" 90; sleep 1
       "$0" shot "${PLCVM_SHOT:-${TMPDIR:-/tmp}/vm$VMID-gui.png}" ;;
  uia) shift; S=$(cd "$(dirname "$0")" && pwd); once "$S/win/uia.ps1" "$WORK\\run\\uia.ps1"
       args=""; for a in "$@"; do args="$args '${a//\'/\'\'}'"; done
       "$0" ui "& '$WORK\\run\\uia.ps1' $args" 90 ;;
  key) shift   # key names only: the line goes to the host's root shell, so nothing else may get in
       for k in "$@"; do [[ $k =~ ^[a-z0-9][a-z0-9_-]*$ ]] || { echo "vm.sh key: bad key name: $k" >&2; exit 2; }; done
       for k in "$@"; do "${SSH[@]}" "qm sendkey $VMID $k"; done ;;
  stopui) # ends the script itself: stopping only the scheduled task frees ui but leaves the script running (and clicking).
          # Programs the script started stay. The task then ends by itself.
       : | gx 40 "$(pse "\$p = @(Get-CimInstance Win32_Process -Filter \"Name='powershell.exe'\" | ? CommandLine -like '*\\agentwork\\plcnext\\run\\ui*.ps1*'); \$p | % { Stop-Process -Id \$_.ProcessId -Force -ErrorAction SilentlyContinue }; \"ended: \$(\$p.Count)\"")" ;;
  *) sed -n 2,17p "$0"; exit 2 ;;
esac
