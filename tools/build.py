#!/usr/bin/env python3
"""Check every entry and rebuild the board.

    python3 tools/build.py            # check + write README board and docs/
    python3 tools/build.py --check    # check only; exit 1 on a bad entry or a stale board
    python3 tools/build.py --author octocat --changed entries/octocat/2026-11.json
                                      # PR check: you may only touch your own folder
"""
import argparse
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from levels import LEVELS, human, level  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
ENTRIES = REPO / "entries"
DOCS = REPO / "docs"
README = REPO / "README.md"
START, END = "<!-- board:start -->", "<!-- board:end -->"
TOKEN_FIELDS = ("input_tokens", "output_tokens",
                "cache_creation_input_tokens", "cache_read_input_tokens")
MAX_TOKENS = 10**13  # 10 trillion in a month: past this we assume a typo
HANDLE_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
REPO_URL = "https://github.com/swarm-rider/leaderboard"
JOIN = "curl -fsSL https://raw.githubusercontent.com/swarm-rider/leaderboard/main/tools/join.sh | sh"


def check_entry(path, today=None):
    """Return (entry, errors)."""
    today = today or dt.date.today()
    errs = []
    try:
        e = json.loads(path.read_text())
    except ValueError as x:
        return None, [f"{path}: not JSON ({x})"]
    if not isinstance(e, dict):
        return None, [f"{path}: must be a JSON object"]
    handle, month = path.parent.name, path.stem
    if e.get("handle") != handle:
        errs.append(f"{path}: handle must be {handle!r} (the folder name)")
    if not HANDLE_RE.match(handle):
        errs.append(f"{path}: folder name is not a GitHub handle")
    if e.get("month") != month:
        errs.append(f"{path}: month must be {month!r} (the file name)")
    if not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", month):
        errs.append(f"{path}: file name must be YYYY-MM.json")
    elif month > today.strftime("%Y-%m"):
        errs.append(f"{path}: month is in the future")
    for f in TOKEN_FIELDS + ("total_tokens", "messages"):
        v = e.get(f)
        if not isinstance(v, int) or isinstance(v, bool) or v < 0:
            errs.append(f"{path}: {f} must be a whole number >= 0")
    if not errs:
        if e["total_tokens"] != sum(e[f] for f in TOKEN_FIELDS):
            errs.append(f"{path}: total_tokens must equal the sum of the four token fields")
        if e["total_tokens"] > MAX_TOKENS:
            errs.append(f"{path}: total_tokens above {MAX_TOKENS:,}; check for a typo")
    if "cost_usd" in e and (not isinstance(e["cost_usd"], (int, float)) or e["cost_usd"] < 0):
        errs.append(f"{path}: cost_usd must be a number >= 0")
    if "updated" in e and not (isinstance(e["updated"], str) and re.match(r"^\d{4}-\d{2}-\d{2}$", e["updated"])):
        errs.append(f"{path}: updated must be YYYY-MM-DD")
    if "note" in e and (not isinstance(e["note"], str) or len(e["note"]) > 140):
        errs.append(f"{path}: note must be text, 140 characters at most")
    if "models" in e and not (isinstance(e["models"], list) and all(isinstance(m, str) for m in e["models"])):
        errs.append(f"{path}: models must be a list of strings")
    return e, errs


def check_pr(author, changed, root, today=None):
    """A submission PR may only add or change entries/<author>/<YYYY-MM>.json."""
    if not changed:
        return ["the pull request changes no files"]
    errs = []
    for f in changed:
        p = Path(f)
        if len(p.parts) != 3 or p.parts[0] != "entries" or p.suffix != ".json":
            errs.append(f"{f}: a submission may only change entries/{author}/<YYYY-MM>.json")
        elif p.parts[1].lower() != author.lower():
            errs.append(f"{f}: @{author} may only change entries/{author}/")
        else:
            errs += check_entry(root / p, today)[1]
    return errs


def load(today=None):
    entries, errs = [], []
    for path in sorted(ENTRIES.glob("*/*.json")):
        e, bad = check_entry(path, today)
        errs += bad
        if e and not bad:
            entries.append(e)
    stray = [p for p in ENTRIES.rglob("*") if p.is_file() and p.suffix == ".json" and p.parent.parent != ENTRIES]
    errs += [f"{p}: entries go in entries/<handle>/<YYYY-MM>.json" for p in stray]
    return entries, errs


def boards(entries):
    """Latest month's board and the all-time board (each rider's best month)."""
    latest = max((e["month"] for e in entries), default=None)
    month_board = sorted((e for e in entries if e["month"] == latest),
                         key=lambda e: -e["total_tokens"])
    best = {}
    for e in entries:
        b = best.get(e["handle"])
        if b is None or e["total_tokens"] > b["total_tokens"]:
            best[e["handle"]] = e
    all_time = sorted(best.values(), key=lambda e: -e["total_tokens"])
    return latest, month_board, all_time


def md_table(rows, with_month):
    if not rows:
        return "_No entries yet. Be the first._\n"
    head = "| # | Rider | Level | Tokens | Output | Cost (API $) |" + (" Month |" if with_month else "")
    sep = "|--:|---|---|--:|--:|--:|" + ("---|" if with_month else "")
    lines = [head, sep]
    for i, e in enumerate(rows, 1):
        cost = f"${e['cost_usd']:,.0f}" if "cost_usd" in e else "–"
        row = (f"| {i} | [@{e['handle']}](https://github.com/{e['handle']}) | {level(e['total_tokens'])} "
               f"| {human(e['total_tokens'])} | {human(e['output_tokens'])} | {cost} |")
        if with_month:
            row += f" {e['month']} |"
        lines.append(row)
    return "\n".join(lines) + "\n"


def ladder_md():
    rows = ["| Level | Tokens in one month |", "|---|--:|"]
    for floor, name in LEVELS:
        rows.append(f"| {name} | {human(floor) if floor else '0'}+ |")
    return "\n".join(rows) + "\n"


def last_update(entries):
    return max((e.get("updated", "") for e in entries), default="") or None


def board_md(entries):
    latest, month_board, all_time = boards(entries)
    title = f"### {latest}\n\n" if latest else "### This month\n\n"
    if last_update(entries):
        title += f"_Riders update daily. Last update: {last_update(entries)}._\n\n"
    return (title + md_table(month_board, False) +
            "\n### All time (each rider's best month)\n\n" + md_table(all_time, True))


def page_md(entries):
    return (
        "# Swarm Rider Leaderboard\n\n"
        "Who burns the most Claude tokens in a month? Self-reported from local Claude Code logs.\n\n"
        "A **Swarm Rider** runs so many agents in parallel that one month passes 10 billion tokens.\n\n"
        + ladder_md() +
        "\n## Join\n\nPaste in a terminal (needs git, python3 and the GitHub CLI logged in). "
        "It counts your Claude Code tokens on your machine and updates your entry once a day.\n\n"
        f"```sh\n{JOIN}\n```\n\n" + board_md(entries) +
        f"\nRepository and details: {REPO_URL}#join  \nRaw data: leaderboard.json\n")


def page_html(entries):
    latest, month_board, all_time = boards(entries)

    def table(rows, with_month):
        if not rows:
            return "<p class=empty>No entries yet. Be the first.</p>"
        h = ["<table><thead><tr><th>#</th><th>Rider</th><th>Level</th><th class=n>Tokens</th>"
             "<th class=n>Output</th><th class=n>Cost (API $)</th>" + ("<th>Month</th>" if with_month else "") +
             "</tr></thead><tbody>"]
        for i, e in enumerate(rows, 1):
            lv = level(e["total_tokens"])
            cost = f"${e['cost_usd']:,.0f}" if "cost_usd" in e else "–"
            hd = html.escape(e["handle"])
            note = f"<div class=note>{html.escape(e['note'])}</div>" if e.get("note") else ""
            h.append(
                f"<tr><td>{i}</td><td><a href='https://github.com/{hd}'>@{hd}</a>{note}</td>"
                f"<td><span class='lv lv-{lv.split()[0].lower()}'>{lv}</span></td>"
                f"<td class=n>{human(e['total_tokens'])}</td><td class=n>{human(e['output_tokens'])}</td>"
                f"<td class=n>{cost}</td>" + (f"<td>{e['month']}</td>" if with_month else "") + "</tr>")
        h.append("</tbody></table>")
        return "".join(h)

    lu = last_update(entries)
    upd = f"<p class=sub>Riders update daily. Last update: {lu}.</p>" if lu else ""
    ladder = "".join(f"<li><b>{n}</b> {human(f) if f else '0'}+ tokens / month</li>" for f, n in LEVELS)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Swarm Rider Leaderboard</title>
<link rel="alternate" type="text/markdown" href="index.md">
<style>
:root{{--bg:#0d0f14;--fg:#e8eaf0;--mut:#8b92a5;--line:#232733;--acc:#ff8a3d}}
@media (prefers-color-scheme:light){{:root{{--bg:#fafaf7;--fg:#16181d;--mut:#5c6270;--line:#e3e3dc;--acc:#d9601a}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,-apple-system,sans-serif}}
main{{max-width:860px;margin:0 auto;padding:48px 20px}}
h1{{font-size:2.2rem;margin:0 0 4px}} h2{{margin-top:40px;font-size:1.2rem}}
.sub{{color:var(--mut);margin:0 0 20px}}
ul.ladder{{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:8px}}
ul.ladder li{{border:1px solid var(--line);border-radius:8px;padding:6px 10px;color:var(--mut)}}
ul.ladder b{{color:var(--fg)}}
table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}
th,td{{text-align:left;padding:8px 6px;border-bottom:1px solid var(--line);vertical-align:top}}
th{{color:var(--mut);font-weight:500;font-size:.85rem}} .n{{text-align:right}}
a{{color:var(--acc);text-decoration:none}} .note{{color:var(--mut);font-size:.8rem}}
.lv{{font-size:.8rem;padding:2px 8px;border-radius:99px;border:1px solid var(--line);white-space:nowrap}}
.lv-swarm{{background:var(--acc);color:#fff;border-color:var(--acc)}} .lv-squad{{border-color:var(--acc);color:var(--acc)}}
.empty{{color:var(--mut)}}
.join{{border:1px solid var(--acc);border-radius:12px;padding:14px 16px;margin:28px 0 8px}}
.jt{{font-weight:600;margin-bottom:8px}} .jn{{color:var(--mut);font-size:.85rem;margin-top:8px}}
.jc{{display:flex;gap:8px;align-items:center}}
.jc code{{flex:1;white-space:normal;word-break:break-all;background:var(--line);padding:8px 10px;border-radius:8px;font-size:.85rem}}
.jc button{{background:var(--acc);color:#fff;border:0;border-radius:8px;padding:8px 14px;font:inherit;cursor:pointer}} footer{{margin-top:48px;color:var(--mut);font-size:.85rem}}
</style></head><body><main>
<h1>Swarm Rider Leaderboard</h1>
<p class=sub>Who burns the most Claude tokens in a month? Self-reported from local Claude Code logs.
A <b>Swarm Rider</b> runs so many agents in parallel that one month passes 10 billion tokens.</p>
<ul class=ladder>{ladder}</ul>
<div class=join><div class=jt>Join: paste in a terminal. It counts your tokens on your machine and updates once a day.</div>
<div class=jc><code id=cmd>{html.escape(JOIN)}</code><button onclick="navigator.clipboard.writeText(document.getElementById('cmd').textContent);this.textContent='Copied'">Copy</button></div>
<div class=jn>Needs git, python3 and the <a href="https://cli.github.com">GitHub CLI</a> logged in. <a href="{REPO_URL}/blob/main/tools/join.sh">Read the script</a>.</div></div>
<h2>{html.escape(latest or "This month")}</h2>{upd}{table(month_board, False)}
<h2>All time <span class=sub>(each rider's best month)</span></h2>{table(all_time, True)}
<footer><a href="{REPO_URL}#join">How it works</a> · <a href="index.md">Markdown</a> ·
<a href="leaderboard.json">JSON</a> · Honor system: numbers are self-reported.</footer>
</main></body></html>
"""


def outputs(entries):
    latest, month_board, all_time = boards(entries)
    data = {"latest_month": latest, "levels": [{"name": n, "min_tokens": f} for f, n in LEVELS],
            "entries": sorted(entries, key=lambda e: (e["month"], -e["total_tokens"]), reverse=True)}
    llms = ("# Swarm Rider Leaderboard\n\n"
            "> Monthly Claude token use, self-reported from local Claude Code logs.\n\n"
            "- [Leaderboard (markdown)](index.md)\n- [Raw data (JSON)](leaderboard.json)\n"
            f"- [Repository and how to join]({REPO_URL}#join)\n"
            f"\nJoin (run in a terminal): `{JOIN}`\n")
    readme = README.read_text()
    a, b = readme.index(START) + len(START), readme.index(END)
    new_readme = readme[:a] + "\n" + board_md(entries) + readme[b:]
    return {
        README: new_readme,
        DOCS / "index.html": page_html(entries),
        DOCS / "index.md": page_md(entries),
        DOCS / "llms.txt": llms,
        DOCS / "leaderboard.json": json.dumps(data, indent=2) + "\n",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--author", help="PR check: the PR author's GitHub handle")
    ap.add_argument("--changed", nargs="*", default=[],
                    help="PR check: changed paths (entries/<handle>/<YYYY-MM>.json), read under --pr-root")
    ap.add_argument("--pr-root", type=Path, help="PR check: folder holding copies of the changed files")
    a = ap.parse_args()

    if a.author:
        errs = check_pr(a.author, a.changed, a.pr_root or REPO)
        if errs:
            print("\n".join(errs), file=sys.stderr)
            sys.exit(1)
        print(f"ok: {len(a.changed)} file(s) from @{a.author}")
        return

    entries, errs = load()
    if errs:
        print("\n".join(errs), file=sys.stderr)
        sys.exit(1)

    outs = outputs(entries)
    if a.check:
        stale = [str(p.relative_to(REPO)) for p, t in outs.items() if not p.exists() or p.read_text() != t]
        if stale:
            print("Board is stale; run python3 tools/build.py: " + ", ".join(stale), file=sys.stderr)
            sys.exit(1)
        print(f"ok: {len(entries)} entries")
        return
    DOCS.mkdir(exist_ok=True)
    for p, t in outs.items():
        p.write_text(t)
    print(f"built: {len(entries)} entries")


if __name__ == "__main__":
    main()
