#!/usr/bin/env python3
"""vm-guard-test.py - offline tests of vm.sh (proxmox transport), taken over from another copy of the script.
Offline: when the guest agent goes quiet after the start, vm.sh asks again; both requests must carry the same token.
A stand-in for ssh on the PATH plays the Proxmox host. The PowerShell side is tested on the VM."""
import base64, os, pathlib, re, subprocess, tempfile, unittest

VM = pathlib.Path(__file__).resolve().parent / "vm.sh"
SSH = r'''#!/bin/bash
cat > /dev/null
n=$(ls "$LOGD" | wc -l | tr -d ' '); printf '%s' "${@: -1}" > "$LOGD/$n"
if [ "$n" = 0 ] && [ "$QUIET" = 1 ]; then echo "QEMU guest agent is not running" >&2; exit 255; fi
# all: the first request starts the command in the guest, then the agent stays quiet for this and every later request
if [ "$QUIET" = all ]; then [ "$n" = 0 ] && touch "$LOGD/../started"; echo "QEMU guest agent is not running" >&2; exit 255; fi
[ "$STALE" = off ] && { echo "VM 1 is not running" >&2; exit 2; }
[ "$STALE" = gone ] && { echo "Configuration file 'nodes/n/qemu-server/1.conf' does not exist" >&2; exit 2; }
[ "$STALE" = nossh ] && { echo "ssh: connect to host 192.0.2.1 port 22: Connection refused" >&2; exit 255; }
[ "$STALE" = pid ] && { echo "Agent error: PID 4242 does not exist" >&2; exit 255; }
[ "$STALE" = lost ] && { echo "Connection to 192.0.2.1 closed by remote host." >&2; exit 255; }
[ "$STALE" = mute ] && exit 255
[ "$STALE" = garbled ] && { printf '{"exitcode":0,"ex'; exit; }
[ "$STALE" = 1 ] && { printf '{"exitcode":0,"exited":1,"out-data":"old output"}'; exit; }
[ "$STALE" = late ] && { printf '{"exited":0,"pid":7}'; exit; }
[ "$STALE" = parse ] && { printf '{"exitcode":1,"exited":1,"err-data":"At line:1 char:9\\r\\nMissing closing }"}'; exit; }
m=$(printf '%s' "${@: -1}" | python3 -c 'import sys,re,base64; print(re.search(r"#ans-[0-9-]+", base64.b64decode(re.search(r"-EncodedCommand (\S+)", sys.stdin.read()).group(1)).decode("utf-16le")).group(0))')
printf '{"exitcode":0,"exited":1,"out-data":"%s%s\\r\\n%s"}' "$BOM" "$m" "$ANSWER"
'''


def call(*args, quiet="1", answer="ok", stale="0", bom="", transport="proxmox", ssh=None):
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d); (d / "bin").mkdir(); (d / "log").mkdir(); (d / "config").write_text("")
        for name, text in (("ssh", ssh or SSH), ("sleep", "#!/bin/bash\n")):
            (d / "bin" / name).write_text(text); (d / "bin" / name).chmod(0o755)
        env = dict(os.environ, PATH=f"{d}/bin:{os.environ['PATH']}", LOGD=str(d / "log"), QUIET=quiet, ANSWER=answer, STALE=stale, BOM=bom, PXE_HOME=str(d),
                   PXE_TRANSPORT=transport, PLCVM_NODE="n", PLCVM_NODE_IP="192.0.2.1", PLCVM_ID="1", PLCVM_USER="u")
        env.pop("PXE_CONFIG", None); env.pop("PXE_WORK", None)
        r = subprocess.run([str(VM), *args], input="x", capture_output=True, text=True, env=env)
        sent = [f.read_text() for f in sorted((d / "log").iterdir(), key=lambda f: int(f.name))]
        return r, [base64.b64decode(re.search(r"-EncodedCommand (\S+)", s).group(1)).decode("utf-16le") for s in sent]


class T(unittest.TestCase):
    def test_same_token_in_a_repeat(self):
        for args in (("ps", "1"), ("ui", "1", "5"), ("pipe", "5", "MY-SCRIPT")):
            r, sent = call(*args)
            self.assertEqual((r.returncode, len(sent)), (0, 2), (args, r.stderr))
            self.assertEqual(sent[0], sent[1])
            self.assertRegex(sent[0].splitlines()[0], r"^\[Console\]::Out\.WriteLine\('#ans-\d+-\d+-\d+'\); \$t='C:\\agentwork\\plcnext\\run\\tok-\d+-\d+-\d+'; New-Item")
            self.assertIn("exit 126", sent[0].splitlines()[1])
            self.assertLess(len(base64.b64encode(sent[0].encode("utf-16le"))), 30000)      # Windows command line limit
        self.assertTrue(sent[0].endswith("\nMY-SCRIPT"))

    def test_quiet_after_the_start_through_every_try(self):
        # the command started with the first request; no try gets an answer. The script cannot tell this from a
        # request that never arrived, so it must not say either: exit 121, look before sending it again.
        for args in (("ps", "1"), ("ui", "1", "5"), ("pipe", "5", "MY-SCRIPT")):
            r, sent = call(*args, quiet="all")
            self.assertEqual((r.returncode, r.stdout, len(sent)), (121, "", 6), (args, r.stderr))
            self.assertEqual(len(set(sent)), 1)                  # every try within the call carries the same token
            self.assertIn("MAY HAVE STARTED", r.stderr)
            self.assertIn("look at the state it was meant to change before you send it again", r.stderr)
            self.assertNotIn("QEMU guest agent is not running", r.stderr)     # the raw lines of the tries are dropped

    def test_guest_exec_failure_says_whether_it_may_have_started(self):
        for stale in ("gone", "nossh"):                    # refused by the node: nothing reached the guest
            r, sent = call("ps", "1", quiet="0", stale=stale)
            self.assertEqual((r.returncode, len(sent)), (1, 1), r.stderr)
            self.assertIn("guest exec failed, nothing was started", r.stderr); self.assertNotIn("MAY HAVE STARTED", r.stderr)
        for stale in ("lost", "mute", "garbled", "off", "pid"):   # the VM or its agent gone while qm waited, lost connection, no answer, an answer cut off: it may have run
            for args in (("ps", "1"), ("ui", "1", "5"), ("pipe", "5", "MY-SCRIPT")):
                r, sent = call(*args, quiet="0", stale=stale)
                self.assertEqual((r.returncode, r.stdout, len(sent)), (121, "", 1), (stale, args, r.stderr))
                self.assertIn("MAY HAVE STARTED", r.stderr)
                self.assertIn("look at the state", r.stderr); self.assertNotIn("guest agent not running", r.stderr)
        self.assertIn("closed by remote host", call("ps", "1", quiet="0", stale="lost")[0].stderr)

    def test_refusal_after_a_quiet_try(self):
        # the first try may have started the command: whatever the second one says, "nothing was started" would be a guess
        for stale in ("off", "gone", "pid"):
            r, sent = call("ps", "1", quiet="1", stale=stale)
            self.assertEqual((r.returncode, len(sent)), (121, 2), (stale, r.stderr)); self.assertIn("MAY HAVE STARTED", r.stderr)

    def test_answer_of_another_command_is_refused(self):
        self.assertEqual(call("ps", "1", quiet="0")[0].stdout, "ok")
        r = call("ps", "1", quiet="0", stale="1")[0]
        self.assertEqual((r.returncode, r.stdout), (125, "")); self.assertIn("WRONG ANSWER", r.stderr)
        r = call("ps", "1", quiet="0", stale="late")[0]
        self.assertEqual(r.returncode, 124); self.assertIn("TIMEOUT", r.stderr)

    def test_byte_order_mark_before_the_marker(self):
        r = call("ps", "1", quiet="0", bom="\\ufeff")[0]
        self.assertEqual((r.returncode, r.stdout), (0, "ok"), r.stderr)

    def test_parse_error_says_it_may_never_have_run(self):
        r = call("pipe", "5", "if(", quiet="0", stale="parse")[0]
        self.assertEqual(r.returncode, 125)
        self.assertIn("did not parse and never ran", r.stderr); self.assertIn("Missing closing }", r.stderr)

    def test_new_token_for_a_new_call(self):
        tok = lambda: re.search(r"tok-[0-9-]+", call("ps", "1", quiet="0")[1][0]).group(0)
        self.assertNotEqual(tok(), tok())

    def test_put_offsets_and_hash(self):
        import hashlib
        with tempfile.NamedTemporaryFile() as f:
            f.write(b"a" * 1500000); f.flush(); h = hashlib.sha256(b"a" * 1500000).hexdigest()
            r, sent = call("put", f.name, r"C:\x\f.bin", quiet="0", answer=h)
            self.assertEqual((r.returncode, len(sent)), (0, 4), r.stderr)
            self.assertEqual([re.search(r"'(\w+)'\); \$null=\$f.Seek\((\d+)", s).groups() for s in sent[:3]],
                             [("OpenOrCreate", "0"), ("OpenOrCreate", "700000"), ("OpenOrCreate", "1400000")])
            self.assertIn(r"$f=[IO.File]::Open('C:\x\f.bin','OpenOrCreate'); $f.SetLength(1500000); $f.Close(); (Get-FileHash", sent[3])
            r = call("put", f.name, r"C:\x\f.bin", quiet="0", answer="0" * 64)[0]     # same size, other content
            self.assertEqual(r.returncode, 1); self.assertIn("differs", r.stderr)

    def test_put_stops_at_a_failed_piece(self):
        with tempfile.NamedTemporaryFile() as f:
            f.write(b"a" * 1500000); f.flush()
            r, sent = call("put", f.name, r"C:\x\f.bin", quiet="0", stale="parse")
            self.assertEqual((r.returncode, len(sent)), (1, 1), r.stderr); self.assertIn("not complete", r.stderr)

    def test_get_size(self):
        with tempfile.TemporaryDirectory() as d:
            r, sent = call("get", r"C:\x\f.bin", d + "/f", quiet="0", answer="0")
            self.assertEqual((r.returncode, len(sent)), (0, 1), r.stderr)

    def test_ui_output_per_call_and_busy_first(self):
        r, sent = call("ui", "1", "5", quiet="0")
        w = sent[0]
        self.assertIn("$out = \"$w\\ui-$id.out\"", w); self.assertNotIn("ui.out", w)
        self.assertLess(w.index("BUSY"), w.index("WriteAllText"))     # a running task keeps its files
        self.assertLess(w.index("BUSY"), w.index("Start-ScheduledTask"))

    def test_stopui_ends_the_script_process(self):
        r, sent = call("stopui", quiet="0")
        self.assertEqual((r.returncode, len(sent)), (0, 1), r.stderr)
        self.assertIn("? CommandLine -like '*\\agentwork\\plcnext\\run\\ui*.ps1*'); $p | % { Stop-Process -Id $_.ProcessId -Force", sent[0])
        self.assertNotIn("Stop-ScheduledTask", sent[0])
        r = call("ui", "1", "5", quiet="0")[1][0]
        self.assertIn("end it in the middle of its work with: vm.sh stopui", r)

    def test_put_empty(self):
        with tempfile.NamedTemporaryFile() as f:
            r, sent = call("put", f.name, r"C:\x\e.txt", quiet="0", answer="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
            self.assertEqual((r.returncode, len(sent)), (0, 1), r.stderr); self.assertIn("SetLength(0)", sent[0])

    def test_get_missing_file(self):
        with tempfile.TemporaryDirectory() as d:
            r, sent = call("get", r"C:\x\none", d + "/f", quiet="0", answer="")
            self.assertEqual((r.returncode, len(sent)), (1, 1), r.stderr); self.assertIn("cannot read", r.stderr)
            self.assertIn("-ErrorAction Stop).Length", sent[0])      # without it the length of nothing is 0: an empty file, no error
            r, sent = call("get", r"C:\x\none", d + "/f", quiet="0", stale="lost")
            self.assertEqual((r.returncode, len(sent)), (121, 1), r.stderr)

    def test_a_script_file_per_call(self):
        a, b = (call("ps", "1", quiet="0")[1][0] for _ in range(2))
        self.assertIn('$f="$t.ps1"; try { [IO.File]::WriteAllText($f,', a); self.assertNotIn("sys.ps1", a)
        self.assertNotEqual(a.split("$t=")[1].split(";")[0], b.split("$t=")[1].split(";")[0])
        u = call("ui", "1", "5", quiet="0")[1][0]
        self.assertIn('$ps = "$w\\ui-$id.ps1"', u); self.assertNotIn("\\ui.ps1", u)
        for s in (a, u): self.assertIn("could not be written, nothing was run", s)
        self.assertLess(u.index("ui.lock"), u.index("BUSY"))

    def test_get_stops_at_a_failed_piece(self):
        # size 500000 = three pieces; the second request (piece 1) loses its connection: no third request, an error code
        stub = SSH.replace('[ "$STALE" = off ]', '[ "$n" = 1 ] && { echo "Connection to 192.0.2.1 closed by remote host." >&2; exit 255; }\n[ "$STALE" = off ]')
        with tempfile.TemporaryDirectory() as d:
            r, sent = call("get", r"C:\x\f.bin", d + "/f", quiet="0", answer="500000", ssh=stub)
            self.assertNotEqual(r.returncode, 0, r.stderr)
            self.assertEqual(len(sent), 2, r.stderr)
            self.assertIn("is not complete", r.stderr)

    def test_powershell_error_text_is_shown(self):
        # PowerShell sends its own errors as CLIXML when nobody watches: the text must reach stderr
        clixml = '#< CLIXML\\r\\n<Objs Version=\\"1.1.0.1\\"><S S=\\"Error\\">Cannot find path C:\\\\x_x000D__x000A_</S></Objs>'
        stub = SSH.replace('printf \'{"exitcode":0,"exited":1,"out-data":"%s%s\\\\r\\\\n%s"}\' "$BOM" "$m" "$ANSWER"',
                           'printf \'{"exitcode":1,"exited":1,"out-data":"%s\\\\r\\\\n","err-data":"%s"}\' "$m" \'' + clixml + '\'')
        self.assertNotEqual(stub, SSH)
        r = call("ps", "1", quiet="0", ssh=stub)[0]
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("Cannot find path", r.stderr)

    def raw(self, *args, **conf):
        """the command lines as the root shell on the Proxmox host would get them"""
        stub = '#!/bin/bash\ncat > /dev/null\nn=$(ls "$LOGD" | wc -l | tr -d " "); printf "%s" "${@: -1}" > "$LOGD/$n"\n'
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d); (d / "log").mkdir(); (d / "config").write_text("")
            (d / "bin").mkdir(); (d / "bin/ssh").write_text(stub); (d / "bin/ssh").chmod(0o755)
            env = dict(os.environ, PATH=f"{d}/bin:{os.environ['PATH']}", LOGD=str(d / "log"), TMPDIR=str(d), PXE_HOME=str(d), PXE_TRANSPORT="proxmox",
                       **{"PLCVM_NODE": "n", "PLCVM_NODE_IP": "192.0.2.1", "PLCVM_ID": "1", "PLCVM_USER": "u", **conf})
            env.pop("PXE_CONFIG", None)
            r = subprocess.run([str(VM), *args], input="x", capture_output=True, text=True, env=env)
            return r, [f.read_text() for f in sorted((d / "log").iterdir(), key=lambda f: int(f.name))]

    def test_time_limit_is_a_number(self):
        for bad in ("1; id", "$(id)", "`id`", "a[$(id)]", "1\nid", "5 -- id", "-1", "0", "1.5"):
            for args in (("ps", "x", bad), ("ui", "x", bad), ("pipe", bad, "x")):
                r, sent = self.raw(*args)
                self.assertEqual((r.returncode, sent), (2, []), (args, r.stderr)); self.assertIn("must be a number of seconds", r.stderr)

    def test_no_text_of_the_caller_in_the_hosts_shell(self):
        evil = "'; id; $(id) `id` & | > \" \n"
        agent = r"qm guest exec 1 --pass-stdin 1 --timeout \d+ -- powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand [A-Za-z0-9+/=]+"
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "a; id"; f.write_text("x")
            for args in (("ps", evil), ("ps", "-"), ("ps", evil, "7"), ("ui", evil), ("pipe", "7", evil), ("put", str(f), "C:\\" + evil), ("get", "C:\\" + evil, str(f)),
                         ("gui", evil), ("stopui", evil)):
                r, sent = self.raw(*args)
                self.assertTrue(sent, (args, r.stderr))
                for s in sent: self.assertRegex(s, r"\A" + agent + r"\Z", args)
            r, sent = self.raw("shot", str(f) + evil.replace("/", ""))
            self.assertEqual(sent, ["pvesh create /nodes/n/qemu/1/monitor --command 'screendump /tmp/vm1.ppm' >/dev/null && cat /tmp/vm1.ppm"])

    def test_config_values_are_checked(self):
        for k in ("PLCVM_ID", "PLCVM_NODE", "PLCVM_NODE_IP"):
            for bad in ("1; id", "1 id", "$(id)", "../1", "1\nid", "-1"):
                for args in (("ps", "x"), ("shot",), ("key", "ret")):
                    r, sent = self.raw(*args, **{k: bad})
                    self.assertEqual((r.returncode, sent), (2, []), (k, bad, args, r.stderr)); self.assertIn("nothing was sent", r.stderr)

    def test_key_takes_key_names_only(self):
        # the name ends up in a root shell on the Proxmox host
        stub = '#!/bin/bash\nn=$(ls "$LOGD" | wc -l | tr -d " "); printf "%s" "${@: -1}" > "$LOGD/$n"\n'
        def key(*names):
            with tempfile.TemporaryDirectory() as d:
                d = pathlib.Path(d); (d / "bin").mkdir(); (d / "log").mkdir(); (d / "config").write_text("")
                (d / "bin/ssh").write_text(stub); (d / "bin/ssh").chmod(0o755)
                env = dict(os.environ, PATH=f"{d}/bin:{os.environ['PATH']}", LOGD=str(d / "log"), PXE_HOME=str(d), PXE_TRANSPORT="proxmox",
                           PLCVM_NODE="n", PLCVM_NODE_IP="192.0.2.1", PLCVM_ID="1", PLCVM_USER="u")
                env.pop("PXE_CONFIG", None)
                r = subprocess.run([str(VM), "key", *names], capture_output=True, text=True, env=env)
                return r, [f.read_text() for f in sorted((d / "log").iterdir())]
        r, sent = key("ret", "ctrl-alt-delete", "kp_enter", "f5")
        self.assertEqual((r.returncode, sent), (0, ["qm sendkey 1 " + k for k in ("ret", "ctrl-alt-delete", "kp_enter", "f5")]))
        for bad in ("ret; id", "ret\nid", "ret\n", "$(id)", "`id`", "a&id", "a|id", "a b", "", "--skiplock", "../x", "a>b", "a'b"):
            r, sent = key("esc", bad)                      # a bad name anywhere: not even the good one before it is sent
            self.assertEqual((r.returncode, sent), (2, []), (bad, r.stderr)); self.assertIn("bad key name", r.stderr)


# the ssh transport: ssh runs the command itself; its exit code 255 is a failure of the connection
SSH2 = r"""#!/bin/bash
cat > /dev/null
n=$(ls "$LOGD" | wc -l | tr -d ' '); printf '%s' "${@: -1}" > "$LOGD/$n"
m=$(printf '%s' "${@: -1}" | python3 -c 'import sys,re,base64; print(re.search(r"#ans-[0-9-]+", base64.b64decode(re.search(r"-EncodedCommand (\S+)", sys.stdin.read()).group(1)).decode("utf-16le")).group(0))')
case "$STALE" in
  refused) echo "ssh: connect to host 192.0.2.1 port 22: Connection refused" >&2; exit 255 ;;
  silent) printf '%s\r\npart' "$m"; exit 255 ;;
  timedout) echo "client_loop: send disconnect: Connection timed out" >&2; exit 255 ;;
  key) printf 'Load key "k": Permission denied\nclient_loop: send disconnect: Broken pipe\n' >&2; exit 255 ;;
  half2) printf '%s\r\npart' "$m"; echo "Read from remote host 192.0.2.1: Operation timed out" >&2; exit 255 ;;
  noauth) printf 'Load key "k": bad permissions\nu@192.0.2.1: Permission denied (publickey).\n' >&2; exit 255 ;;
  profile) printf 'hello from a profile\r\n%s\r\nok' "$m" ;;
  lost) echo "client_loop: send disconnect: Broken pipe" >&2; exit 255 ;;
  half) printf '%s\r\npart' "$m"; echo "Connection to 192.0.2.1 closed by remote host." >&2; exit 255 ;;
  parse) printf '#< CLIXML\n<Objs Version="1.1.0.1"><S S="Error">Missing closing &apos;}&apos;_x000D__x000A_</S><S S="Error">at line 1</S></Objs>' >&2; exit 1 ;;
  own255) printf '%s\r\nmine\r\n' "$m"; exit 255 ;;
  rc3) printf '%s\r\nout\r\n' "$m"; echo warn >&2; exit 3 ;;
  *) printf '%s\r\n%s' "$m" "$ANSWER" ;;
esac
"""



if __name__ == "__main__":
    unittest.main()
