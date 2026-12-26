#!/usr/bin/env bash
# vm-host-test.sh - offline test of what vm.sh (proxmox transport) lets reach the Proxmox host's root shell. A stub ssh
# on PATH records the command line that would have been sent; no network is used. Every caller or config value that
# goes into a host command must be refused when it is not a plain name or number, before anything is sent.
set -u
S=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
printf '#!/bin/sh\nfor a; do last=$a; done\nprintf "%%s\\n" "$last" >> "%s/sent"\n' "$T" > "$T/ssh"; chmod +x "$T/ssh"
export PATH="$T:$PATH" PXE_HOME="$T" PXE_TRANSPORT=proxmox PLCVM_NODE=node1 PLCVM_NODE_IP=host.invalid PLCVM_ID=100 PLCVM_USER=user
fail=0
refused() { # refused <label> <env...> -- <vm.sh args...>: exit 2, nothing sent
  local label=$1 rc; shift; local env=(); while [ "$1" != -- ]; do env+=("$1"); shift; done; shift
  : > "$T/sent"; env ${env[@]+"${env[@]}"} bash "$S/vm.sh" "$@" </dev/null >/dev/null 2>"$T/err"; rc=$?
  if [ $rc = 2 ] && [ ! -s "$T/sent" ]; then echo "ok   refused, nothing sent: $label"
  else echo "FAIL $label: exit $rc, sent: $(cat "$T/sent")"; fail=1; fi
}
sent() { # sent <label> <regex> -- <vm.sh args...>: the command line sent matches
  local label=$1 re=$2; shift 3; : > "$T/sent"; bash "$S/vm.sh" "$@" </dev/null >/dev/null 2>&1
  if grep -qE "$re" "$T/sent"; then echo "ok   sent: $label"; else echo "FAIL $label: sent: $(cat "$T/sent")"; fail=1; fi
}
refused "key 'ret; touch /tmp/x'"                -- key 'ret; touch /tmp/x'
refused "key ret 'esc\$(id)' (not even ret)"      -- key ret 'esc$(id)'
refused "key '-skip' (an option to qm)"           -- key '-skip'
refused "ps seconds '1; id'"                      -- ps 'x' '1; id'
refused "ps seconds 'a[\$(id)]' (bash arithmetic)" -- ps 'x' 'a[$(id)]'
refused "ui seconds '5; id'"                      -- ui 'x' '5; id'
refused "ui seconds 'a[\$(id)]' (bash arithmetic)" -- ui 'x' 'a[$(id)]'
refused "pipe seconds '1; id'"                    -- pipe '1; id' 'x'
refused "pipe seconds missing"                    -- pipe
refused "PLCVM_ID '100; id'"     PLCVM_ID='100; id'      -- key ret
refused "PLCVM_NODE 'n; id'"     PLCVM_NODE='n; id'      -- shot "$T/x.png"
refused "PLCVM_NODE_IP '-oProxyCommand=id'" PLCVM_NODE_IP='-oProxyCommand=id' -- key ret
refused "ui with PLCVM_USER holding a line break" PLCVM_USER=$'u\nx' -- ui 'Get-Date' 20
sent "key ret ctrl-alt-delete" '^qm sendkey 100 ret$' -- key ret ctrl-alt-delete
grep -q '^qm sendkey 100 ctrl-alt-delete$' "$T/sent" || { echo "FAIL ctrl-alt-delete not sent"; fail=1; }
sent "ps with 5 s"   '^qm guest exec 100 --pass-stdin 1 --timeout 5 -- powershell [^;|&$`]*$'   -- ps 'Get-Date' 5
sent "ui with 20 s"  '^qm guest exec 100 --pass-stdin 1 --timeout 50 -- powershell [^;|&$`]*$'  -- ui 'Get-Date' 20
sent "pipe with 7 s" '^qm guest exec 100 --pass-stdin 1 --timeout 7 -- powershell [^;|&$`]*$'  -- pipe 7 'Get-Date'
sent "put to C:\\it's\\f.txt (the path travels base64-encoded)" '^qm guest exec 100 --pass-stdin 1 --timeout 120 -- powershell [^;|&$`]*$' -- put "$0" "C:\\it's\\f.txt"
# Windows user names of every form: not refused, and 'key' does not look at the name at all. The name goes only into
# the base64-encoded PowerShell of 'ui', inside '...' with ' doubled
for u in 'CORP\operator' 'operator@corp.example' 'Plant Operator' 'Käyttäjä' "u'; id"; do
  PLCVM_USER=$u sent "key ret with PLCVM_USER '$u'" '^qm sendkey 100 ret$' -- key ret
  PLCVM_USER=$u sent "ui with PLCVM_USER '$u'" '^qm guest exec 100 --pass-stdin 1 --timeout 50 -- powershell [^;|&$`]*$' -- ui 'Get-Date' 20
  x="'"; want="-UserId '${u//$x/$x$x}'"
  got=$(sed -n 's/.*-EncodedCommand //p' "$T/sent" | base64 -d 2>/dev/null | iconv -f UTF-16LE -t UTF-8)
  case "$got" in *"$want"*) echo "ok   ui puts $want into the PowerShell" ;; *) echo "FAIL ui: $want not in the PowerShell"; fail=1 ;; esac
done
exit $fail
