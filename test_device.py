"""Offline tests. Run only staged copies with synthetic process and screen data."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest
from xml.etree import ElementTree

SOURCE = Path(__file__).resolve().parent / "device" / "kindle-dashboard"
PREVIEW = SOURCE.parents[1] / "preview.png"


@unittest.skipUnless(os.name == "posix", "Device tests require a POSIX shell")
class DeviceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.run_dir = self.root / "ram"
        self.bin = self.run_dir / "code.test"
        shutil.copytree(SOURCE / "bin", self.bin)
        self.run_dir.chmod(0o700)
        self.proc = self.root / "proc"
        boot = self.proc / "sys/kernel/random"
        boot.mkdir(parents=True)
        (boot / "boot_id").write_text("test-boot\n")
        (self.proc / "uptime").write_text("123 456\n")
        runtime = self.bin / "runtime.sh"
        text = runtime.read_text().replace("EXPECTED_UID=0", f"EXPECTED_UID={os.getuid()}")
        text = text.replace("RUNDIR=/tmp/kdash-public", f"RUNDIR={shlex.quote(str(self.run_dir))}")
        text = text.replace("PROC=/proc", f"PROC={shlex.quote(str(self.proc))}")
        text = text.replace("/tmp/kdash.pid", '"$RUNDIR/legacy.pid"')
        text = text.replace("/tmp/kdash-v6/lock", '"$RUNDIR/legacy-lock"')
        text = text.replace("/var/local/kindledash", '"$RUNDIR/old-install"')
        runtime.write_text(text)

    def shell(self, code, *args, expected=0):
        result = subprocess.run(["/bin/sh", "-c", '. ./runtime.sh || exit 1; ' + code,
                                 "test", *args], cwd=self.bin, capture_output=True,
                                timeout=8, text=True)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result.stdout.strip()

    def test_menu(self):
        menu = ElementTree.parse(SOURCE / "config.xml").findtext("menus/menu")
        actions = json.loads((SOURCE / menu).read_text())["items"][0]["items"]
        self.assertEqual([item["action"] for item in actions],
                         ["/bin/sh bin/control.sh " + a for a in ("start", "status", "stop")])
        for script in self.bin.glob("*.sh"):
            subprocess.run(["/bin/sh", "-n", script], check=True)

    def test_plain_text_server(self):
        config = self.root / "server.txt"
        config.write_bytes(b"127.0.0.1:8080\r\n")
        self.assertEqual(self.shell('read_server "$1" && echo "$SERVER"', config), "127.0.0.1:8080")
        for bad in [(SOURCE / "server.example.txt").read_text(), "127.0.0.1:80;exit", "127.0.0.1:80\nx",
                    "127.0.0.1:0", "127.0.0.1:65536", "256.0.0.1:80", "", "127.00.0.1:80"]:
            config.write_text(bad)
            self.shell('read_server "$1"', config, expected=1)

    def test_private_directory_and_legacy(self):
        (self.run_dir / "old-install").mkdir()
        self.shell("legacy_clear", expected=1)
        self.run_dir.chmod(0o755)
        self.shell("true", expected=2)

    def test_identity_and_orphan(self):
        task = self.proc / "54321"
        task.mkdir()
        stat = task / "stat"
        stat.write_text("54321 (test a) b) S " + "0 " * 18 + "999 0\n")
        self.assertEqual(self.shell("identity 54321"), "test-boot:999")
        lock = self.run_dir / "lock"
        lock.mkdir()
        (lock / "owner").write_text("54321 test-boot:998\n")
        self.shell("load_owner", expected=1)
        self.shell("kill() { exit 99; }; . ./stop.sh", expected=2)
        self.assertTrue(lock.exists())
        stat.write_text(stat.read_text().replace(" S ", " Z "))
        self.shell("identity 54321", expected=1)

    def test_png(self):
        self.shell('valid_png "$1"', PREVIEW)
        data = PREVIEW.read_bytes()
        bad = self.root / "bad.png"
        for sample in [b"", data[:-1], data[:16] + bytes(8) + data[24:], b"x" * 3145729]:
            bad.write_bytes(sample)
            self.shell('valid_png "$1"', bad, expected=1)

    def simulate(self, initial_failure=False):
        # Virtual Kindle commands never invoke the network, signal a process or touch power settings.
        runtime = self.bin / "runtime.sh"
        runtime.write_text(runtime.read_text() + r"""
identity() { echo test-boot:111; }
kill() { exit 98; }
sleep() { :; }
STEP=0
run() {
    case "$1" in
        fetch)
            STEP=$((STEP+1))
            [ "${11}" = "http://127.0.0.1:8080/dashboard.png" ] || exit 97
            case "$STEP" in
                1) [ "$FAIL" = 0 ] || return 1; cp "$IMAGE" "$NEW";;
                2) cp "$IMAGE" "$NEW";;
                3) echo invalid > "$NEW";;
                4) return 1;;
                5|6) cp "$IMAGE" "$NEW"; : > "$RUNDIR/redraw";;
                *) STOPPING=1; return 1;;
            esac;;
        display)
            echo "display $STEP" >> "$RUNDIR/events"
            [ "$STEP" -ne 5 ];;
        power-read-ss) echo 0 > "$CAPTURE";;
        power-screensaver|power-restore-ss) echo "$1 $6" >> "$RUNDIR/events";;
        *) exit 96;;
    esac
}
""")
        result = subprocess.run(["/bin/sh", self.bin / "refresh.sh", "127.0.0.1:8080"],
                                cwd=self.bin, text=True, timeout=8, capture_output=True,
                                env=dict(os.environ, IMAGE=str(PREVIEW), FAIL=str(int(initial_failure))))
        self.assertEqual(result.returncode, int(initial_failure), result.stdout + result.stderr)
        self.assertFalse((self.run_dir / "lock").exists())
        self.assertFalse((self.run_dir / "frame.png").exists())

    def test_retries_and_restore(self):
        self.simulate()
        self.assertEqual((self.run_dir / "events").read_text().splitlines(),
                         ["display 1", "power-screensaver 1", "display 5", "display 6", "power-restore-ss 0"])
        log = (self.run_dir / "dashboard.log").read_text()
        self.assertIn("UNCHANGED", log)
        self.assertIn("OK frame=2", log)

    def test_unreachable_at_start(self):
        self.simulate(True)
        self.assertFalse((self.run_dir / "events").exists())


if __name__ == "__main__":
    unittest.main()
