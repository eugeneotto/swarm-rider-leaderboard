# Swarm Rider Leaderboard

AI coding tokens burned in December 2026: Claude Code, Claude Cowork, Codex, Cursor, Gemini CLI, Antigravity, OpenCode and 7 more.

### December 2026

_Updated 2026-12-10._

| # | Rider | Tokens | Level | Tools |
|--:|---|--:|---|---|
| 1 | [titojankowski](https://github.com/titojankowski) | 12.2B | Squad Rider | claude-code agy |
| 2 | [jcnossen](https://github.com/jcnossen) | 8.8B | Squad Rider | claude-code agy codex |
| 3 | [RP-Jam](https://github.com/RP-Jam) | 689.1M | Tadpole Rider | claude-code codex |
| 4 | [eugeneotto](https://github.com/eugeneotto) | 1.3M | Tadpole Rider | codex |

Paste this in a terminal to join. Your number updates by itself.

```sh
curl -fsSL https://raw.githubusercontent.com/swarm-rider/swarm-rider.github.io/main/tools/join.sh | sh
```

[data](leaderboard.json)

## How it works

### What this is

A board of how many tokens people burn with AI coding agents in one month. One agent in one chat does not get far up it. You climb by running many agents at once: rival builds, reviewers, verifiers, all working in parallel. A **Swarm Rider** passes 100B tokens in a month. The name is from [Matt Huang](https://www.paradigm.xyz/writing/swarm-riders-and-swarm-native-companies): people who can "consistently command large swarms of agents to productive ends". The board counts tokens; it cannot tell whether they were productive.

- **Swarm Rider** (100B+ tokens): a swarm: 60+ agents busy all month
- **Squad Rider** (10B+ tokens): a squad: 5 or more busy agents
- **Tadpole Rider** (under 10B): one agent, or a few

Your level goes by your **pace**: tokens so far, divided by the days so far, times the days in the month. So someone who joins on the 9th is judged fairly from day one. When the month ends, the real total counts.

This board is for **December 2026** only. After the month ends, we look at where everyone landed.

### Isn't burning tokens wasteful?

Yes, if you use them for their own sake. A big number is not the goal. The board is a way to learn how to work with AI: to push past one agent in one chat, and find out what works and what does not.

A high count can mean useful work, but it can also mean a badly set-up task, or an agent that ran for 45 minutes on something you did not mean it to. Some work, like 3D modeling, simply uses more. The board cannot tell these apart, so read it as a start, not a score.

The better part is the conversation: if you are on the board, share what made your tokens useful, and what wasted them. [Open an issue](https://github.com/swarm-rider/swarm-rider.github.io/issues) to start one.

### What the join command does

1. Forks this repo to your GitHub account and puts a copy in `~/.swarm-rider/repo`.
2. Reads the token counts from your coding agents' logs, on your machine. Those log files also hold your prompts. The script keeps only token counts, model names and times.
3. Writes one small file, `entries/<you>/<month>.json`, and sends it as a pull request.
4. Schedules the update at three hours each day (5:xx, 11:xx and 17:xx, same random minute: launchd on a Mac with `caffeinate -i`, cron on Linux, Task Scheduler on Windows), so a sleeping laptop still updates while it is awake. Extra runs with no change do nothing.
5. Within 30 minutes, the board checks your pull request, merges it by itself, and rebuilds this page.

You need `git`, Python 3.9+ and the [GitHub CLI](https://cli.github.com), logged in with `gh auth login`. On Windows, paste the command into Git Bash (it comes with [Git for Windows](https://git-scm.com/download/win)).

### Is the daily job safe?

- It runs the copy of the code you downloaded when you joined. It never updates itself, so a later change to this repo does not run on your machine.
- When that code changes, you get one notification. Run `sh ~/.swarm-rider/repo/tools/update.sh` to see exactly what changed, then say yes or no. If you say no, your version keeps working.
- Your schedule is frozen too: if you joined earlier, run the join command again to get the new 5:xx, 11:xx and 17:xx schedule.
- It uses your GitHub login (`gh`) for two things: to push your entry to your own fork, and to open the pull request.
- Your GitHub handle and monthly totals are public. If you use AI tools for work, check that this is OK first.
- No daily job? This sends your numbers once and schedules nothing:

```
curl -fsSL https://raw.githubusercontent.com/swarm-rider/swarm-rider.github.io/main/tools/join.sh | sh -s -- --once
```

### What leaves your machine

Only this file, in a public pull request:

```
{
  "handle": "octocat",
  "month": "2026-12",
  "total_tokens": 974920000,
  "input_tokens": 120000,
  "output_tokens": 5800000,
  "cache_creation_input_tokens": 49000000,
  "cache_read_input_tokens": 920000000,
  "messages": 9000,
  "models": ["claude-opus-5-5"],
  "sources": {"claude-code": 974920000},
  "updated": "2026-12-02"
}
```

### What counts

| Tool | Logs it reads |
|---|---|
| Claude Code (`claude-code`) | `~/.claude/projects/**/*.jsonl`, subagents included |
| Claude Cowork (`claude-cowork`) | Claude app `local-agent-mode-sessions/**/*.jsonl` |
| Codex CLI (`codex`) | `~/.codex/sessions/**/*.jsonl` |
| Cursor (`cursor`) | Cursor `User/globalStorage/state.vscdb` (read-only; input + output) |
| Gemini CLI (`gemini-cli`) | `~/.gemini/tmp/*/chats/*.json` |
| Antigravity (`agy`) | `~/.gemini/antigravity-cli/brain/` and `~/.gemini/antigravity/brain/` |
| OpenCode (`opencode`) | `~/.local/share/opencode/opencode.db` |
| Amp (`amp`) | `~/.local/share/amp/threads/*.json` (untested on real logs) |
| Factory Droid (`droid`) | `~/.factory/sessions/**/*.settings.json` (untested on real logs) |
| Cline (`cline`) | VS Code `globalStorage/saoudrizwan.claude-dev/tasks/` (untested on real logs) |
| Roo Code (`roo-code`) | VS Code `globalStorage/rooveterinaryinc.roo-cline/tasks/` (untested on real logs) |
| Kilo Code (`kilo-code`) | VS Code `globalStorage/kilocode.kilo-code/tasks/` (untested on real logs) |
| GitHub Copilot CLI (`copilot-cli`) | `~/.copilot/session-store.db` and `session-state/*/events.jsonl` (untested on real logs) |
| Qwen Code (`qwen-code`) | `~/.qwen/projects/*/chats/*.jsonl` (untested on real logs) |

Tokens = fresh input + output (reasoning included) + cache writes + cache reads, added up over every tool. For heavy agent use, cache reads are most of it. Repeated log lines count once. Readers marked untested on real logs were built from documented log formats with fixture tests and need no account login.

**Not counted:** the ChatGPT app and claude.ai web or desktop chat. Neither saves token counts on your computer.

Claude Code deletes its logs after about 30 days, so a month's number never goes down: the daily update keeps the bigger count.

### Why you can trust the board (mostly)

- A scheduled job checks pull requests with the code already on `main`. It never runs code from a pull request. It may change only `entries/<its author>/`, and the numbers must add up.
- The numbers themselves are self-reported. Nobody can prove them. Honor system: do not inflate them.

### Stop

This stops the daily update. Your entries stay on the board.

```
curl -fsSL https://raw.githubusercontent.com/swarm-rider/swarm-rider.github.io/main/tools/join.sh | sh -s -- --leave
```

### The code

- [tools/join.sh](https://github.com/swarm-rider/swarm-rider.github.io/blob/main/tools/join.sh): the join command
- [tools/daily.sh](https://github.com/swarm-rider/swarm-rider.github.io/blob/main/tools/daily.sh): the daily update
- [tools/count.py](https://github.com/swarm-rider/swarm-rider.github.io/blob/main/tools/count.py): reads the logs and adds up tokens
- [tools/merge_prs.py](https://github.com/swarm-rider/swarm-rider.github.io/blob/main/tools/merge_prs.py): checks and merges entry pull requests every 30 minutes
- [tools/build.py](https://github.com/swarm-rider/swarm-rider.github.io/blob/main/tools/build.py): builds this page
- [The whole repo](https://github.com/swarm-rider/swarm-rider.github.io). Want another tool counted? Add a reader to `tools/count.py` with a test.
