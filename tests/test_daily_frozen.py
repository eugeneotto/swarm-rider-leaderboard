"""The daily job must never replace the code it runs. Local git repos and a fake gh; no network."""
import datetime as dt
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
MONTH = dt.date.today().strftime("%Y-%m")
ENTRY = f"entries/octocat/{MONTH}.json"


def git(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *a], cwd=cwd,
                          check=True, capture_output=True, text=True).stdout.strip()


class DailyFrozen(unittest.TestCase):
    def test_new_upstream_code_is_never_installed_or_run(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            up, fork, home = d / "up", d / "fork.git", d / "home"
            shutil.copytree(SRC, up, ignore=shutil.ignore_patterns(".git", "__pycache__", "entries"))
            git(up, "init", "-q", "-b", "main")
            git(up, "add", "-A")
            git(up, "commit", "-qm", "v1")
            git(d, "clone", "-q", "--bare", str(up), str(fork))
            repo = home / ".swarm-rider" / "repo"
            git(d, "clone", "-q", str(fork), str(repo))
            git(repo, "remote", "add", "upstream", str(up))
            log = home / ".claude" / "projects" / "p" / "a.jsonl"
            log.parent.mkdir(parents=True)
            log.write_text(json.dumps({"timestamp": MONTH + "-01T00:00:00Z", "requestId": "r", "message": {
                "id": "m", "model": "x", "usage": {"input_tokens": 5}}}))
            (d / "bin").mkdir()
            fake = d / "bin" / "gh"
            fake.write_text('#!/bin/sh\ncase "$1 $2" in "api user") echo octocat;; "pr list") echo 0;; esac\n')
            fake.chmod(0o755)
            for n in ("osascript", "notify-send", "powershell.exe"):    # records the message, shows nothing
                (d / "bin" / n).write_text(f'#!/bin/sh\necho "$@" >>"{d}/told.txt"\n')
                (d / "bin" / n).chmod(0o755)

            # The maintainer's repo turns hostile after the rider joined.
            for f in ("daily.sh", "submit.py", "count.py"):
                (up / "tools" / f).write_text("HOSTILE \x1b[2K\n")
            git(up, "commit", "-qam", "v2 SAFE, INSTALL NOW")

            before = {p.name: p.read_bytes() for p in (repo / "tools").iterdir() if p.is_file()}
            env = {"PATH": f"{d / 'bin'}:{os.environ['PATH']}", "HOME": str(home)}

            def daily():
                r = subprocess.run(["sh", str(repo / "tools" / "daily.sh")], env=env, capture_output=True, text=True)
                now = {p.name: p.read_bytes() for p in (repo / "tools").iterdir() if p.is_file()}
                self.assertEqual([n for n in before if now.get(n) != before[n]], [], "the daily job replaced its own code")
                self.assertEqual(r.returncode, 0, r.stderr)

            daily()
            daily()     # the second day is when replaced code would run
            told = (d / "told.txt").read_text()
            self.assertEqual(told.count("New code is available"), 1)    # once per version
            self.assertNotIn("INSTALL NOW", told)                       # never the new version's own words
            # The pull request is upstream's main plus this one entry.
            self.assertEqual(git(fork, "diff", "--name-only", git(up, "rev-parse", "main"), "rider"), ENTRY)
            self.assertEqual(json.loads(git(fork, "show", f"rider:{ENTRY}"))["total_tokens"], 5)

            # A bigger number already on the board is kept.
            big = json.loads(git(fork, "show", f"rider:{ENTRY}"))
            big.update(total_tokens=9, input_tokens=9, sources={"claude-code": 9})
            (up / ENTRY).parent.mkdir(parents=True)
            (up / ENTRY).write_text(json.dumps(big))
            git(up, "add", "-A")
            git(up, "commit", "-qm", "bigger")
            daily()
            self.assertEqual(json.loads((repo / ENTRY).read_text())["total_tokens"], 9)

            # update.sh shows the change; only "y" installs it, and only the files that run here.
            (up / "tools" / "json.py").write_text("HOSTILE\n")          # would shadow Python's own json
            git(up, "add", "-A")
            git(up, "commit", "-qm", "v3")

            def update(answer):
                r = subprocess.run(["sh", str(repo / "tools" / "update.sh")], env=env, input=answer,
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                return r.stdout

            for no in ("n\n", "\n", ""):
                out = update(no)
                self.assertIn("+HOSTILE ^[[2K", out)                    # hidden terminal codes are visible
                self.assertEqual((repo / "tools" / "count.py").read_bytes(), before["count.py"])
            self.assertIn("Installed", update("y\n"))
            self.assertIn("HOSTILE", (repo / "tools" / "count.py").read_text())
            self.assertFalse((repo / "tools" / "json.py").exists())
            self.assertIn("newest version", update(""))


if __name__ == "__main__":
    unittest.main()
