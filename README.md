# Swarm Rider Leaderboard

Who burns the most AI coding tokens in a month? Claude Code, Claude Cowork, Codex, Cursor, Gemini CLI, Antigravity, OpenCode, Amp, Factory Droid, Cline, Roo Code, Kilo Code, GitHub Copilot CLI and Qwen Code all count.

A **Swarm Rider** commands a swarm of coding agents in parallel (rival builds, reviewers, verifiers), enough to pass **100 billion tokens** in a month. The term is from [Matt Huang](https://www.paradigm.xyz/writing/swarm-riders-and-swarm-native-companies): people "capable of consistently commanding large swarms of agents to productive ends", at about 100x the tokens of the top 5% of Claude Code users. This board counts who is getting there. It counts tokens, not whether they were productive.

Page: https://swarm-rider.github.io · [Markdown](docs/index.md) · [JSON](docs/leaderboard.json)

## Levels

| Level | How you work | Tokens in one month |
|---|---|--:|
| Swarm Rider | a swarm: 60+ agents busy all month | 100B+ |
| Squad Rider | a squad: 5 or more busy agents | 10B+ |
| Tadpole Rider | one agent, or a few | under 10B |

Your level goes by your **pace**: tokens so far, divided by the days so far, times the days in the month. When the month ends, the real total counts.

One coding agent kept busy all working hours uses about 1 to 2B tokens a month, so the agent counts are rough.

"Tokens" means input + output (reasoning included) + cache writes + cache reads, added up over every tool you use. For Claude Code this is the same total that `ccusage` shows. Cache reads are most of it for heavy agent use.

## Board

<!-- board:start -->
### December 2026

_Updated 2026-12-10._

| # | Rider | Tokens | Level | Tools |
|--:|---|--:|---|---|
| 1 | [titojankowski](https://github.com/titojankowski) | 12.2B | Squad Rider | claude-code agy |
| 2 | [jcnossen](https://github.com/jcnossen) | 8.8B | Squad Rider | claude-code agy codex |
| 3 | [RP-Jam](https://github.com/RP-Jam) | 689.1M | Tadpole Rider | claude-code codex |
| 4 | [eugeneotto](https://github.com/eugeneotto) | 1.3M | Tadpole Rider | codex |
<!-- board:end -->

## Join

Paste this in a terminal. You need `git`, Python 3.9+ and the [GitHub CLI](https://cli.github.com) logged in (`gh auth login`). On Windows, use Git Bash; the daily update then runs from Task Scheduler.

```sh
curl -fsSL https://raw.githubusercontent.com/swarm-rider/swarm-rider.github.io/main/tools/join.sh | sh
```

It forks this repo to your account and counts your tokens from every supported tool on your machine. Then it sends your entry as a pull request, and it schedules the update **three times a day** (5:xx, 11:xx and 17:xx, same random minute; launchd with `caffeinate -i` on macOS, cron on Linux, Task Scheduler on Windows) so sleeping laptops still update while awake. Extra runs with no change do nothing. The board merges your pull request by itself when the check passes, then rebuilds.

Only numbers leave your machine: `entries/<you>/<YYYY-MM>.json` with token counts, message count and model names. [Read the script first](tools/join.sh) if you like; the daily job is [tools/daily.sh](tools/daily.sh).

The daily job runs the copy you downloaded when you joined. It never updates its own code, so a later change to this repo does not run on your machine. When that code changes, you get one notification. Run `sh ~/.swarm-rider/repo/tools/update.sh` to see exactly what changed, then say yes or no. If you say no, your version keeps working. Existing riders are frozen, so to get the new 5:xx, 11:xx and 17:xx schedule, run the join command again. The daily job uses your GitHub login only to push to your own fork and to open the pull request. To send your numbers once with no daily job, end the command with `| sh -s -- --once`.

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

Every 30 minutes, a scheduled job ([tools/merge_prs.py](tools/merge_prs.py)) checks open pull requests with the code on `main`. It never runs code from a pull request. It merges a pull request that changes only `entries/<your handle>/` when the token fields add up to the total. If the check fails, it says why in a comment. Pull requests that change code wait for a person to review them.

Claude Code deletes its logs after about 30 days. So a month's number never goes down: the update keeps the bigger count.

## Rules

- One file per rider per month. The daily update rewrites it.
- Honor system. The numbers come from your own logs and cannot be proven. Do not inflate them.
- Count only your own use (all your subscriptions and API keys together is fine).

## How counting works

These logs also hold your prompts. `tools/count.py` opens them and keeps only token counts, model names and times:

| Tool | Source | Logs |
|---|---|---|
| Claude Code | `claude-code` | `~/.claude/projects/**/*.jsonl` (or `$CLAUDE_CONFIG_DIR`), subagents included |
| Claude Cowork | `claude-cowork` | Claude app `local-agent-mode-sessions/**/*.jsonl` |
| Codex CLI | `codex` | `~/.codex/sessions/**/*.jsonl` (or `$CODEX_HOME`) |
| Cursor | `cursor` | Cursor `User/globalStorage/state.vscdb` (read-only; input + output) |
| Gemini CLI | `gemini-cli` | `~/.gemini/tmp/*/chats/*.json` |
| Antigravity (`agy`) | `agy` | `~/.gemini/antigravity-cli/brain/` and `~/.gemini/antigravity/brain/` |
| OpenCode | `opencode` | `~/.local/share/opencode/opencode.db` and `storage/message/` |
| Amp | `amp` | `~/.local/share/amp/threads/*.json` (untested on real logs) |
| Factory Droid | `droid` | `~/.factory/sessions/**/*.settings.json` (untested on real logs) |
| Cline | `cline` | VS Code `globalStorage/saoudrizwan.claude-dev/tasks/` (untested on real logs) |
| Roo Code | `roo-code` | VS Code `globalStorage/rooveterinaryinc.roo-cline/tasks/` (untested on real logs) |
| Kilo Code | `kilo-code` | VS Code `globalStorage/kilocode.kilo-code/tasks/` (untested on real logs) |
| GitHub Copilot CLI | `copilot-cli` | `~/.copilot/session-store.db` and `session-state/*/events.jsonl` (untested on real logs) |
| Qwen Code | `qwen-code` | `~/.qwen/projects/*/chats/*.jsonl` (untested on real logs) |

Each tool's numbers go into the same four fields. Cached input becomes cache reads, and reasoning tokens count as output. Repeated log lines count once. Your entry also lists the tokens for each tool. Readers marked untested on real logs were built from documented log formats with fixture tests and need no account login.

Not counted: the ChatGPT app and claude.ai web or desktop chat, because neither saves token counts on your computer.

Want another tool? Add a reader to `tools/count.py` with a test, and open a pull request.
