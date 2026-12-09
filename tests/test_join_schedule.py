"""join.sh schedules updates at several hours each day (macOS, Linux, Windows). Local git + fake tools; no network."""
import datetime as dt
import json
import os
import plistlib
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
MONTH = dt.date.today().strftime("%Y-%m")


def git(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *a], cwd=cwd,
                          check=True, capture_output=True, text=True).stdout.strip()


def make_sandbox(root: Path, os_name: str):
    """Build local bare upstream/fork repos, a fake HOME with one Claude log, and fake OS tools."""
    git_root = root / "gh"
    up_work = root / "up_work"
    up_bare = git_root / "swarm-rider" / "swarm-rider.github.io.git"
    fork_bare = git_root / "octocat" / "swarm-rider-leaderboard.git"
    home = root / "home"
    bin_dir = root / "bin"
    bin_dir.mkdir(parents=True)
    up_bare.parent.mkdir(parents=True)
    fork_bare.parent.mkdir(parents=True)

    shutil.copytree(SRC, up_work, ignore=shutil.ignore_patterns(".git", "__pycache__", "entries"))
    git(up_work, "init", "-q", "-b", "main")
    git(up_work, "add", "-A")
    git(up_work, "commit", "-qm", "init")
    git(root, "clone", "-q", "--bare", str(up_work), str(up_bare))
    git(root, "clone", "-q", "--bare", str(up_work), str(fork_bare))

    log = home / ".claude" / "projects" / "p" / "a.jsonl"
    log.parent.mkdir(parents=True)
    log.write_text(json.dumps({"timestamp": MONTH + "-01T00:00:00Z", "requestId": "r1", "message": {
        "id": "m1", "model": "claude-x", "usage": {"input_tokens": 7}}}))

    def stub(name, body):
        p = bin_dir / name
        p.write_text("#!/bin/sh\n" + body)
        p.chmod(0o755)
        return p

    stub("uname", f'echo "{os_name}"\n')
    stub("gh", """
case "$1 $2" in
  "auth status") exit 0 ;;
  "api user") echo octocat ;;
  "repo fork") exit 0 ;;
  "repo list") echo octocat/swarm-rider-leaderboard ;;
  "pr list") echo 0 ;;
  "pr create") echo "https://github.com/swarm-rider/swarm-rider.github.io/pull/99" ;;
esac
""")
    stub("launchctl", f'printf "%s\\n" "$*" >>"{root}/launchctl.log"\n')
    stub("crontab", f"""
file="{root}/crontab.txt"
case "$1" in
  -l) [ -f "$file" ] && cat "$file" || exit 1 ;;
  -) cat >"$file" ;;
esac
""")
    stub("cygpath", "printf '%s\\n' 'C:\\Program Files\\Git\\usr\\bin\\bash.exe'\n")
    stub("schtasks.exe", f'printf "%s\\n" "$*" >>"{root}/schtasks.log"\n')
    for n in ("osascript", "notify-send", "powershell.exe"):
        stub(n, f'printf "%s\\n" "$*" >>"{root}/notify.log"\n')

    env = {
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "HOME": str(home),
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": f"url.file://{git_root}/.insteadOf",
        "GIT_CONFIG_VALUE_0": "https://github.com/",
    }
    return home, env, up_bare, fork_bare


class JoinSchedule(unittest.TestCase):
    def test_macos_plist_has_multi_hour_schedule_and_caffeinate(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            home, env, up_bare, fork_bare = make_sandbox(root, "Darwin")
            r = subprocess.run(["sh", str(SRC / "tools" / "join.sh")], env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            plist_path = home / "Library" / "LaunchAgents" / "io.github.swarm-rider.daily.plist"
            self.assertTrue(plist_path.exists(), "launchd plist not written")
            plist = plistlib.loads(plist_path.read_bytes())

            intervals = plist["StartCalendarInterval"]
            self.assertIsInstance(intervals, list, "StartCalendarInterval should be an array of hours")
            self.assertEqual([i["Hour"] for i in intervals], [5, 11, 17])
            minutes = {i["Minute"] for i in intervals}
            self.assertEqual(len(minutes), 1, "all scheduled hours should share one random minute")
            minute = next(iter(minutes))
            self.assertIn(minute, range(60))

            args = plist["ProgramArguments"]
            self.assertEqual(args[:3], ["/usr/bin/caffeinate", "-i", "/bin/sh"])
            self.assertTrue(args[3].endswith("/repo/tools/daily.sh"))

            lc = (root / "launchctl.log").read_text()
            self.assertIn("bootstrap", lc)

            # Simulate the board merging the rider's PR; an extra run with no new tokens exits with "no change".
            git(up_bare, "fetch", str(fork_bare), "+rider:main")
            r2 = subprocess.run(["sh", str(home / ".swarm-rider" / "repo" / "tools" / "daily.sh")],
                                env=env, capture_output=True, text=True)
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertIn("no change", r2.stdout)

            # --leave removes the plist.
            r3 = subprocess.run(["sh", str(SRC / "tools" / "join.sh"), "--leave"], env=env, capture_output=True, text=True)
            self.assertEqual(r3.returncode, 0, r3.stderr)
            self.assertFalse(plist_path.exists())

    def test_linux_cron_uses_hour_list_and_replaces_on_rejoin(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _, env, _, _ = make_sandbox(root, "Linux")
            # Seed an older single-hour cron entry to confirm re-joining replaces it cleanly.
            (root / "crontab.txt").write_text("12 5 * * * /bin/sh '/old/.swarm-rider/repo/tools/daily.sh'\n")
            r = subprocess.run(["sh", str(SRC / "tools" / "join.sh")], env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            lines = [ln for ln in (root / "crontab.txt").read_text().splitlines() if ln.strip()]
            self.assertEqual(len(lines), 1, lines)
            m = re.match(r"^(\d+) 5,11,17 \* \* \* ", lines[0])
            self.assertIsNotNone(m, f"expected 5,11,17 cron hour list, got: {lines[0]}")
            self.assertIn(int(m.group(1)), range(60))

            r2 = subprocess.run(["sh", str(SRC / "tools" / "join.sh"), "--leave"], env=env, capture_output=True, text=True)
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertEqual([ln for ln in (root / "crontab.txt").read_text().splitlines() if ln.strip()], [])

    def test_windows_creates_three_daily_tasks_and_cleans_legacy_task(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _, env, _, _ = make_sandbox(root, "MINGW64_NT-10.0")
            r = subprocess.run(["sh", str(SRC / "tools" / "join.sh")], env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            calls = (root / "schtasks.log").read_text().splitlines()
            creates = [c for c in calls if "/Create" in c]
            self.assertEqual(len(creates), 3, calls)
            times = []
            for h, line in zip(("05", "11", "17"), creates):
                m = re.search(r"/ST (\d\d):(\d\d)\b", line)
                self.assertIsNotNone(m, line)
                self.assertEqual(m.group(1), h)
                times.append(m.group(2))
                self.assertIn(f"/TN Swarm Rider daily update {int(h)}", line)
            self.assertEqual(len(set(times)), 1, f"all triggers should share one minute: {times}")
            # Legacy single-task name is removed on re-join.
            self.assertTrue(any("/Delete /F /TN Swarm Rider daily update" == c for c in calls), calls)

            (root / "schtasks.log").unlink()
            r2 = subprocess.run(["sh", str(SRC / "tools" / "join.sh"), "--leave"], env=env, capture_output=True, text=True)
            self.assertEqual(r2.returncode, 0, r2.stderr)
            deletes = (root / "schtasks.log").read_text().splitlines()
            for suffix in ("", " 5", " 11", " 17"):
                self.assertIn(f"/Delete /F /TN Swarm Rider daily update{suffix}", deletes)

    def test_page_tells_existing_riders_to_rejoin_for_new_schedule(self):
        html = (SRC / "docs" / "index.html").read_text()
        md = (SRC / "docs" / "index.md").read_text()
        for text in (html, md):
            self.assertIn("5:xx, 11:xx and 17:xx", text)
            self.assertIn("run the join command again", text.lower())


if __name__ == "__main__":
    unittest.main()
