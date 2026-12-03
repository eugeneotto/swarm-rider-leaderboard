#!/usr/bin/env python3
"""Write your leaderboard entry for one month: entries/<handle>/<YYYY-MM>.json

    python3 tools/submit.py --handle octocat                # last full month
    python3 tools/submit.py --handle octocat --month 2026-11

Token counts come from tools/count.py (your local coding-agent logs).
Optional: add the API-equivalent cost that ccusage reports with --cost-usd.
Then commit the file and open a pull request.
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from count import count  # noqa: E402
from levels import BOARD_MONTH, human, level  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
HANDLE_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")


def last_full_month(today=None):
    today = today or dt.date.today()
    first = today.replace(day=1)
    return (first - dt.timedelta(days=1)).strftime("%Y-%m")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--handle", required=True, help="your GitHub handle")
    ap.add_argument("--month", default=max(last_full_month(), BOARD_MONTH),
                    help="YYYY-MM (default: last full month, or the board month)")
    ap.add_argument("--cost-usd", type=float, help="API-equivalent cost from ccusage (optional)")
    ap.add_argument("--note", default="", help="one short line about your setup (optional)")
    ap.add_argument("--home", type=Path, default=Path.home(), help=argparse.SUPPRESS)
    ap.add_argument("--force", action="store_true", help="write even if the count went down")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    if not HANDLE_RE.match(a.handle):
        sys.exit("--handle must be a GitHub handle")
    if not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", a.month):
        sys.exit("--month must be YYYY-MM")
    if a.month < BOARD_MONTH:
        sys.exit(f"the board starts at {BOARD_MONTH}")
    if a.month >= dt.date.today().strftime("%Y-%m") and not a.quiet:
        print(f"warning: {a.month} is not over yet; the number will grow", file=sys.stderr)

    m = count(a.home).get(a.month)
    if not m:
        sys.exit(f"No usage for {a.month}. Claude Code keeps logs for about 30 days.")

    out = REPO / "entries" / a.handle / f"{a.month}.json"
    old = {}
    if out.exists():
        try:
            old = json.loads(out.read_text())
        except ValueError:
            old = {}
    # Claude Code deletes logs after about 30 days, so a month's count can go DOWN
    # once its first days expire. Never replace a bigger number with a smaller one.
    if not a.force and old.get("total_tokens", 0) > m["total_tokens"]:
        if not a.quiet:
            print(f"{out.relative_to(REPO)}: kept {human(old['total_tokens'])} "
                  f"(logs now show only {human(m['total_tokens'])}; old days expired)")
        return

    entry = {
        "handle": a.handle,
        "month": a.month,
        "total_tokens": m["total_tokens"],
        "input_tokens": m["input_tokens"],
        "output_tokens": m["output_tokens"],
        "cache_creation_input_tokens": m["cache_creation_input_tokens"],
        "cache_read_input_tokens": m["cache_read_input_tokens"],
        "messages": m["messages"],
        "models": m["models"],
        "sources": m["sources"],
        "source": "tools/count.py",
        "updated": dt.date.today().isoformat(),
    }
    if a.cost_usd is not None:
        entry["cost_usd"] = round(a.cost_usd, 2)
    elif "cost_usd" in old:
        entry["cost_usd"] = old["cost_usd"]
    if a.note:
        entry["note"] = a.note[:140]
    elif old.get("note"):
        entry["note"] = old["note"]

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(entry, indent=2) + "\n")
    if a.quiet:
        return
    print(f"{out.relative_to(REPO)}: {human(m['total_tokens'])} tokens -> {level(m['total_tokens'])}")
    print("Next: git add entries && git commit && open a pull request.")


if __name__ == "__main__":
    main()
