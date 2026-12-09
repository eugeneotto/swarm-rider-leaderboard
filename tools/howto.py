"""The "how it works" text. One copy, drawn as HTML on the page and as markdown in index.md.

Blocks are (kind, content). Inline text may use `code` and [text](url).
"""
import html
import re

from levels import BOARD_LABEL, BOARD_MONTH, LEVELS, MEANING, human

REPO = "https://github.com/swarm-rider/swarm-rider.github.io"
CODE = REPO + "/blob/main/"
JOIN = "curl -fsSL https://raw.githubusercontent.com/swarm-rider/swarm-rider.github.io/main/tools/join.sh | sh"
ONCE = JOIN.removesuffix("| sh") + "| sh -s -- --once"
LEAVE = JOIN.removesuffix("| sh") + "| sh -s -- --leave"

EXAMPLE = f"""{{
  "handle": "octocat",
  "month": "{BOARD_MONTH}",
  "total_tokens": 974920000,
  "input_tokens": 120000,
  "output_tokens": 5800000,
  "cache_creation_input_tokens": 49000000,
  "cache_read_input_tokens": 920000000,
  "messages": 9000,
  "models": ["claude-opus-5-5"],
  "sources": {{"claude-code": 974920000}},
  "updated": "2026-12-02"
}}"""

HOW = [
    ("h", "What this is"),
    ("p", "A board of how many tokens people burn with AI coding agents in one month. "
          "One agent in one chat does not get far up it. You climb by running many agents at once: "
          "rival builds, reviewers, verifiers, all working in parallel. "
          f"A **Swarm Rider** passes {human(LEVELS[0][0])} tokens in a month. The name is from "
          "[Matt Huang](https://www.paradigm.xyz/writing/swarm-riders-and-swarm-native-companies): people who can "
          "\"consistently command large swarms of agents to productive ends\". The board counts tokens; "
          "it cannot tell whether they were productive."),
    ("ul", [f"**{n}** ({human(f)}+ tokens): {MEANING[n]}" if f else f"**{n}** (under {human(LEVELS[-2][0])}): {MEANING[n]}"
            for f, n in LEVELS]),
    ("p", "Your level goes by your **pace**: tokens so far, divided by the days so far, times the days in the month. "
          "So someone who joins on the 9th is judged fairly from day one. When the month ends, the real total counts."),
    ("p", f"This board is for **{BOARD_LABEL}** only. After the month ends, we look at where everyone landed."),

    ("h", "Isn't burning tokens wasteful?"),
    ("p", "Yes, if you use them for their own sake. A big number is not the goal. The board is a way to learn "
          "how to work with AI: to push past one agent in one chat, and find out what works and what does not."),
    ("p", "A high count can mean useful work, but it can also mean a badly set-up task, or an agent that ran "
          "for 45 minutes on something you did not mean it to. Some work, like 3D modeling, simply uses more. "
          "The board cannot tell these apart, so read it as a start, not a score."),
    ("p", "The better part is the conversation: if you are on the board, share what made your tokens useful, "
          "and what wasted them. [Open an issue](https://github.com/swarm-rider/swarm-rider.github.io/issues) "
          "to start one."),

    ("h", "What the join command does"),
    ("ol", [
        "Forks this repo to your GitHub account and puts a copy in `~/.swarm-rider/repo`.",
        "Reads the token counts from your coding agents' logs, on your machine. "
        "Those log files also hold your prompts. The script keeps only token counts, model names and times.",
        "Writes one small file, `entries/<you>/<month>.json`, and sends it as a pull request.",
        "Schedules the update at three hours each day (5:xx, 11:xx and 17:xx, same random minute: launchd on a Mac "
        "with `caffeinate -i`, cron on Linux, Task Scheduler on Windows), so a sleeping laptop still updates while "
        "it is awake. Extra runs with no change do nothing.",
        "Within 30 minutes, the board checks your pull request, merges it by itself, and rebuilds this page.",
    ]),
    ("p", "You need `git`, Python 3.9+ and the [GitHub CLI](https://cli.github.com), logged in with `gh auth login`. "
          "On Windows, paste the command into Git Bash (it comes with [Git for Windows](https://git-scm.com/download/win))."),

    ("h", "Is the daily job safe?"),
    ("ul", [
        "It runs the copy of the code you downloaded when you joined. It never updates itself, so a later change "
        "to this repo does not run on your machine.",
        "When that code changes, you get one notification. Run `sh ~/.swarm-rider/repo/tools/update.sh` to see exactly "
        "what changed, then say yes or no. If you say no, your version keeps working.",
        "Your schedule is frozen too: if you joined earlier, run the join command again to get the new 5:xx, 11:xx "
        "and 17:xx schedule.",
        "It uses your GitHub login (`gh`) for two things: to push your entry to your own fork, and to open the pull request.",
        "Your GitHub handle and monthly totals are public. If you use AI tools for work, check that this is OK first.",
        "No daily job? This sends your numbers once and schedules nothing:",
    ]),
    ("pre", ONCE),

    ("h", "What leaves your machine"),
    ("p", "Only this file, in a public pull request:"),
    ("pre", EXAMPLE),

    ("h", "What counts"),
    ("table", [
        ("Tool", "Logs it reads"),
        ("Claude Code (`claude-code`)", "`~/.claude/projects/**/*.jsonl`, subagents included"),
        ("Claude Cowork (`claude-cowork`)", "Claude app `local-agent-mode-sessions/**/*.jsonl`"),
        ("Codex CLI (`codex`)", "`~/.codex/sessions/**/*.jsonl`"),
        ("Cursor (`cursor`)", "Cursor `User/globalStorage/state.vscdb` (read-only; input + output)"),
        ("Gemini CLI (`gemini-cli`)", "`~/.gemini/tmp/*/chats/*.json`"),
        ("Antigravity (`agy`)", "`~/.gemini/antigravity-cli/brain/` and `~/.gemini/antigravity/brain/`"),
        ("OpenCode (`opencode`)", "`~/.local/share/opencode/opencode.db`"),
        ("Amp (`amp`)", "`~/.local/share/amp/threads/*.json` (untested on real logs)"),
        ("Factory Droid (`droid`)", "`~/.factory/sessions/**/*.settings.json` (untested on real logs)"),
        ("Cline (`cline`)", "VS Code `globalStorage/saoudrizwan.claude-dev/tasks/` (untested on real logs)"),
        ("Roo Code (`roo-code`)", "VS Code `globalStorage/rooveterinaryinc.roo-cline/tasks/` (untested on real logs)"),
        ("Kilo Code (`kilo-code`)", "VS Code `globalStorage/kilocode.kilo-code/tasks/` (untested on real logs)"),
        ("GitHub Copilot CLI (`copilot-cli`)", "`~/.copilot/session-store.db` and `session-state/*/events.jsonl` (untested on real logs)"),
        ("Qwen Code (`qwen-code`)", "`~/.qwen/projects/*/chats/*.jsonl` (untested on real logs)"),
    ]),
    ("p", "Tokens = fresh input + output (reasoning included) + cache writes + cache reads, "
          "added up over every tool. For heavy agent use, cache reads are most of it. "
          "Repeated log lines count once. Readers marked untested on real logs were built from "
          "documented log formats with fixture tests and need no account login."),
    ("p", "**Not counted:** the ChatGPT app and claude.ai web or desktop chat. Neither saves token counts on your computer."),
    ("p", "Claude Code deletes its logs after about 30 days, so a month's number never goes down: "
          "the daily update keeps the bigger count."),

    ("h", "Why you can trust the board (mostly)"),
    ("ul", [
        "A scheduled job checks pull requests with the code already on `main`. It never runs code from a pull request. "
        "It may change only `entries/<its author>/`, and the numbers must add up.",
        "The numbers themselves are self-reported. Nobody can prove them. Honor system: do not inflate them.",
    ]),

    ("h", "Stop"),
    ("p", "This stops the daily update. Your entries stay on the board."),
    ("pre", LEAVE),

    ("h", "The code"),
    ("ul", [
        f"[tools/join.sh]({CODE}tools/join.sh): the join command",
        f"[tools/daily.sh]({CODE}tools/daily.sh): the daily update",
        f"[tools/count.py]({CODE}tools/count.py): reads the logs and adds up tokens",
        f"[tools/merge_prs.py]({CODE}tools/merge_prs.py): checks and merges entry pull requests every 30 minutes",
        f"[tools/build.py]({CODE}tools/build.py): builds this page",
        f"[The whole repo]({REPO}). Want another tool counted? Add a reader to `tools/count.py` with a test.",
    ]),
]


def _inline_html(text):
    out = html.escape(text, quote=False)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
                 lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', out)
    return out


def how_html():
    parts = []
    for kind, c in HOW:
        if kind == "h":
            parts.append(f"<h3>{html.escape(c)}</h3>")
        elif kind == "p":
            parts.append(f"<p>{_inline_html(c)}</p>")
        elif kind in ("ol", "ul"):
            parts.append(f"<{kind}>" + "".join(f"<li>{_inline_html(i)}</li>" for i in c) + f"</{kind}>")
        elif kind == "pre":
            parts.append(f"<pre>{html.escape(c)}</pre>")
        elif kind == "table":
            head, *rows = c
            parts.append("<table class=how-t><tr>" + "".join(f"<th>{html.escape(h)}</th>" for h in head) + "</tr>"
                         + "".join("<tr>" + "".join(f"<td>{_inline_html(x)}</td>" for x in r) + "</tr>" for r in rows)
                         + "</table>")
    return "\n".join(parts)


def how_md():
    parts = []
    for kind, c in HOW:
        if kind == "h":
            parts.append(f"### {c}")
        elif kind == "p":
            parts.append(c)
        elif kind == "ul":
            parts.append("\n".join(f"- {i}" for i in c))
        elif kind == "ol":
            parts.append("\n".join(f"{n}. {i}" for n, i in enumerate(c, 1)))
        elif kind == "pre":
            parts.append(f"```\n{c}\n```")
        elif kind == "table":
            head, *rows = c
            lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
            lines += ["| " + " | ".join(r) + " |" for r in rows]
            parts.append("\n".join(lines))
    return "\n\n".join(parts) + "\n"
