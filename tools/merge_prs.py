#!/usr/bin/env python3
"""Merge open entry pull requests that pass the check. Runs from main on a schedule.

Nothing from a pull request is run: its files are read as data (git show) and
checked with main's tools/build.py. Pull requests that change anything outside
entries/<author>/ are left for a person to review.

    python3 tools/merge_prs.py --dry-run     # say what would happen
    python3 tools/merge_prs.py               # merge (needs a token that can merge)
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402

REPO_SLUG = "swarm-rider/swarm-rider.github.io"
MARK = "<!-- rider-check -->"


def gh(*args, check=True):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"gh {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def pages(path):
    """All items of a paged GitHub API list."""
    out = []
    for page in json.loads(gh("api", "--paginate", "--slurp", path)):
        out += page if isinstance(page, list) else [page]
    return out


def check(pr, workdir):
    """Return (is_entry_pr, errors)."""
    author = pr["user"]["login"]
    files = pages(f"repos/{REPO_SLUG}/pulls/{pr['number']}/files?per_page=100")
    names = [f["filename"] for f in files]
    if not names or any(not (n.startswith("entries/") and n.endswith(".json")) for n in names):
        return False, []
    if any(f["status"] == "removed" for f in files):
        return True, ["a submission may not delete files"]
    sha = pr["head"]["sha"]
    subprocess.run(["git", "fetch", "-q", "--no-tags", f"https://github.com/{REPO_SLUG}",
                    f"pull/{pr['number']}/head"], check=True, cwd=build.REPO)
    root = Path(workdir) / str(pr["number"])
    for n in names:
        dst = root / n
        dst.parent.mkdir(parents=True, exist_ok=True)
        blob = subprocess.run(["git", "show", f"{sha}:{n}"], capture_output=True, cwd=build.REPO)
        if blob.returncode:
            return True, [f"{n}: could not read it from the pull request"]
        dst.write_bytes(blob.stdout)
    return True, build.check_pr(author, names, root)


def comment_once(pr, errs, dry):
    body = MARK + "\nThe entry check did not pass:\n\n" + "\n".join(f"- {e}" for e in errs) + \
        "\n\nFix the file and push again. The check runs every 30 minutes."
    old = [c for c in pages(f"repos/{REPO_SLUG}/issues/{pr['number']}/comments?per_page=100")
           if MARK in (c.get("body") or "")]
    if old and old[-1]["body"] == body:
        return
    if dry:
        print("  would comment:", "; ".join(errs))
    else:
        gh("pr", "comment", str(pr["number"]), "-R", REPO_SLUG, "--body", body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    merged = 0
    with tempfile.TemporaryDirectory() as workdir:
        for pr in pages(f"repos/{REPO_SLUG}/pulls?state=open&per_page=100"):
            n, who = pr["number"], pr["user"]["login"]
            try:
                is_entry, errs = check(pr, workdir)
            except Exception as e:  # one bad PR must not stop the others
                print(f"#{n} @{who}: check crashed: {e}")
                continue
            if not is_entry:
                print(f"#{n} @{who}: changes more than entries/, left for review")
                continue
            if errs:
                print(f"#{n} @{who}: failed: " + "; ".join(errs))
                comment_once(pr, errs, a.dry_run)
                continue
            print(f"#{n} @{who}: passes" + (" (dry run, not merged)" if a.dry_run else ", merging"))
            if not a.dry_run:
                r = subprocess.run(["gh", "pr", "merge", str(n), "-R", REPO_SLUG, "--squash",
                                    "--match-head-commit", pr["head"]["sha"]], capture_output=True, text=True)
                if r.returncode:
                    print(f"  merge failed: {r.stderr.strip()}")
                else:
                    merged += 1
    if merged and not a.dry_run:
        gh("workflow", "run", "build.yml", "-R", REPO_SLUG, "--ref", "main")
        print(f"merged {merged}; started the board build")


if __name__ == "__main__":
    main()
