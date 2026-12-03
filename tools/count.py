#!/usr/bin/env python3
"""Count your Claude Code tokens per month from the local session logs.

Reads ~/.claude/projects/**/*.jsonl (subagent logs included). Each API
message is logged once per content block, so we count each
(message id, request id) pair once. Nothing leaves your machine.

    python3 tools/count.py            # table of every month
    python3 tools/count.py --json     # same, as JSON
"""
import argparse
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

FIELDS = ("input_tokens", "output_tokens",
          "cache_creation_input_tokens", "cache_read_input_tokens")


def log_root():
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    return Path(base) / "projects"


def count(root):
    months = defaultdict(lambda: {f: 0 for f in FIELDS} | {"messages": 0, "models": set()})
    seen = set()
    for path in root.rglob("*.jsonl"):
        try:
            fh = path.open(encoding="utf-8", errors="replace")
        except OSError:
            continue
        with fh:
            for line in fh:
                if '"usage"' not in line:
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                msg = d.get("message") or {}
                usage = msg.get("usage")
                ts = d.get("timestamp") or ""
                if not isinstance(usage, dict) or len(ts) < 7:
                    continue
                key = (msg.get("id"), d.get("requestId"))
                if key != (None, None):
                    if key in seen:
                        continue
                    seen.add(key)
                m = months[ts[:7]]
                for f in FIELDS:
                    v = usage.get(f) or 0
                    if isinstance(v, int):
                        m[f] += v
                m["messages"] += 1
                model = msg.get("model")
                if model and not model.startswith("<"):
                    m["models"].add(model)
    out = {}
    for month in sorted(months):
        m = months[month]
        m["total_tokens"] = sum(m[f] for f in FIELDS)
        m["models"] = sorted(m["models"])
        out[month] = m
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--root", type=Path, default=log_root())
    a = ap.parse_args()
    data = count(a.root)
    if a.json:
        json.dump(data, sys.stdout, indent=2)
        print()
        return
    if not data:
        sys.exit(f"No usage found under {a.root}")
    print(f"{'month':8} {'total':>16} {'output':>14} {'messages':>9}")
    for month, m in data.items():
        print(f"{month:8} {m['total_tokens']:>16,} {m['output_tokens']:>14,} {m['messages']:>9,}")


if __name__ == "__main__":
    main()
