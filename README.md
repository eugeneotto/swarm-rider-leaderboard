# Swarm Rider Leaderboard

Who burns the most Claude tokens in a month?

A **Swarm Rider** runs so many Claude agents in parallel (rival builds, reviewers, verifiers) that one month passes **10 billion tokens**. This board counts who is getting there.

Page: https://swarm-rider.github.io/leaderboard · [Markdown](docs/index.md) · [JSON](docs/leaderboard.json)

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

## Submit

You need Python 3 and Claude Code logs on your machine. Nothing is uploaded except the one file you commit.

```sh
gh repo fork swarm-rider/leaderboard --clone && cd leaderboard
python3 tools/count.py                          # see your months
python3 tools/submit.py --handle YOUR_GITHUB    # writes entries/YOUR_GITHUB/<last month>.json
git checkout -b my-month && git add entries && git commit -m "Add my month"
gh pr create --fill
```

Options:

- `--month 2026-11` to pick a month. Claude Code keeps logs for about 30 days by default, so submit soon after a month ends.
- `--cost-usd 1234` to show the API-equivalent cost that [`ccusage monthly`](https://github.com/ryoppippi/ccusage) reports.
- `--note "8 parallel builders + referee"` for one short line about your setup.

A check runs on every pull request. It accepts only files in `entries/<your handle>/` and checks that the numbers add up. After merge, the board rebuilds itself.

## Rules

- One file per rider per month. Edit your file to correct it.
- Honor system. The numbers come from your own logs and cannot be proven. Do not inflate them.
- Count only your own use (all your subscriptions and API keys together is fine).

## How counting works

`tools/count.py` reads `~/.claude/projects/**/*.jsonl` (or `$CLAUDE_CONFIG_DIR/projects`), subagent logs included. Each API message is logged once per content block, so it counts each message/request id once. It reads only the `usage`, `model` and `timestamp` fields.
