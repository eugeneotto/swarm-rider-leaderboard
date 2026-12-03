# Swarm Rider Leaderboard

Who burns the most Claude tokens in a month?

A **Swarm Rider** runs so many Claude agents in parallel (rival builds, reviewers, verifiers) that one month passes **10 billion tokens**. This board counts who is getting there.

Page: https://swarm-rider.github.io · [Markdown](docs/index.md) · [JSON](docs/leaderboard.json)

## Levels

| Level | Tokens in one month |
|---|--:|
| Swarm Rider | 10B+ |
| Squad Rider | 1B+ |
| Rider | 100M+ |
| Walker | 0+ |

"Tokens" means input + output + cache writes + cache reads, the same total that `ccusage` shows. Cache reads are most of it for heavy agent use.

## Board

<!-- board:start -->
### 2026-11

| # | Rider | Level | Tokens | Output | Cost (API $) |
|--:|---|---|--:|--:|--:|
| 1 | [@titojankowski](https://github.com/titojankowski) | Squad Rider | 8.1B | 42M | – |

### All time (each rider's best month)

| # | Rider | Level | Tokens | Output | Cost (API $) | Month |
|--:|---|---|--:|--:|--:|---|
| 1 | [@titojankowski](https://github.com/titojankowski) | Squad Rider | 8.1B | 42M | – | 2026-11 |
<!-- board:end -->

## Join

Paste this in a terminal. You need `git`, `python3` and the [GitHub CLI](https://cli.github.com) logged in (`gh auth login`).

```sh
curl -fsSL https://raw.githubusercontent.com/swarm-rider/swarm-rider.github.io/main/tools/join.sh | sh
```

It forks this repo to your account and counts your Claude Code tokens on your machine. Then it sends your entry as a pull request, and it schedules the same update **once a day** (launchd on macOS, cron on Linux). The board merges your pull request by itself when the check passes, then rebuilds.

Only numbers leave your machine: `entries/<you>/<YYYY-MM>.json` with token counts, message count and model names. [Read the script first](tools/join.sh) if you like; the daily job is [tools/daily.sh](tools/daily.sh).

To stop the daily update (your entries stay):

```sh
curl -fsSL https://raw.githubusercontent.com/swarm-rider/swarm-rider.github.io/main/tools/join.sh | sh -s -- --leave
```

### By hand

```sh
gh repo fork swarm-rider/swarm-rider.github.io --clone --fork-name swarm-rider-leaderboard && cd swarm-rider-leaderboard
python3 tools/count.py                          # see your months
python3 tools/submit.py --handle YOUR_GITHUB --month 2026-11
git checkout -b my-month && git add entries && git commit -m "Add my month"
gh pr create --fill
```

Options for `submit.py`: `--cost-usd 1234` shows the API-equivalent cost that [`ccusage monthly`](https://github.com/ryoppippi/ccusage) reports. `--note "8 parallel builders + referee"` adds one short line about your setup. Both stay on later daily updates.

### The check

Every pull request is checked by the code on `main`, never by code from the pull request. It accepts only files in `entries/<your handle>/`, and the token fields must add up to the total. Then it merges by itself.

Claude Code deletes logs after about 30 days. So a month's number never goes down: the update keeps the bigger count.

## Rules

- One file per rider per month. The daily update rewrites it.
- Honor system. The numbers come from your own logs and cannot be proven. Do not inflate them.
- Count only your own use (all your subscriptions and API keys together is fine).

## How counting works

`tools/count.py` reads `~/.claude/projects/**/*.jsonl` (or `$CLAUDE_CONFIG_DIR/projects`), subagent logs included. Each API message is logged once per content block, so it counts each message/request id once. It reads only the `usage`, `model` and `timestamp` fields.
