#!/bin/sh
# Join the Swarm Rider Leaderboard: https://swarm-rider.github.io
#
#   curl -fsSL https://raw.githubusercontent.com/swarm-rider/swarm-rider.github.io/main/tools/join.sh | sh
#   ... | sh -s -- --once       send your numbers once, with no daily job
#   ... | sh -s -- --leave      stop the daily update (your entries stay on the board)
#
# What it does:
#   1. forks swarm-rider/swarm-rider.github.io to your GitHub account and clones it to ~/.swarm-rider/repo
#   2. counts your coding-agent tokens (Claude Code, Claude Cowork, Codex, Cursor, Gemini CLI, Antigravity,
#      OpenCode, Amp, Factory Droid, Cline, Roo Code, Kilo Code, Copilot CLI, Qwen Code) on your machine and sends
#      your entry as a pull request: entries/<you>/<YYYY-MM>.json, numbers only
#   3. schedules tools/daily.sh three times a day (5:xx, 11:xx, 17:xx; launchd with caffeinate on macOS,
#      cron on Linux, Task Scheduler on Windows) so sleeping laptops still update while awake.
#      The daily job runs the copy downloaded now. It never updates its own code. When ours
#      changes it tells you, and tools/update.sh shows you the change and asks first.
# Needs: git, Python 3.9+, and the GitHub CLI (gh) logged in. On Windows, run it in Git Bash.
{
set -eu
UPSTREAM=swarm-rider/swarm-rider.github.io
HOME_DIR="${SWARM_RIDER_HOME:-$HOME/.swarm-rider}"
LABEL=io.github.swarm-rider.daily
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
TASK="Swarm Rider daily update"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) OS=windows;; Darwin) OS=mac;; *) OS=unix;; esac

say() { printf '\033[1m%s\033[0m\n' "$*"; }
die() { printf 'swarm-rider: %s\n' "$*" >&2; exit 1; }
# A real Python 3.9+. On Windows "python3" is often a Microsoft Store placeholder, so test each one.
pick_python() {
  for p in python3 python "py -3"; do
    if $p -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then echo "$p"; return 0; fi
  done
  return 1
}

unschedule() {
  if [ "$OS" = mac ]; then
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    rm -f "$PLIST"
  elif [ "$OS" = windows ]; then
    for suffix in "" " 5" " 11" " 17"; do
      MSYS_NO_PATHCONV=1 schtasks.exe /Delete /F /TN "$TASK$suffix" >/dev/null 2>&1 || true
    done
  else
    (crontab -l 2>/dev/null | grep -v 'swarm-rider/repo/tools/daily.sh' || true) | crontab - || true
  fi
}

if [ "${1:-}" = "--leave" ]; then
  unschedule
  say "Daily update stopped. Your entries stay on the board. Delete $HOME_DIR to remove the local copy."
  exit 0
fi

for c in git gh; do command -v "$c" >/dev/null || die "needs $c"; done
PY=$(pick_python) || die "needs Python 3.9 or newer (https://www.python.org/downloads/)"
gh auth status >/dev/null 2>&1 || die "log in to GitHub first: gh auth login"
HANDLE=$(gh api user --jq .login)
say "Joining as @$HANDLE"

# 1. Fork and clone.
gh repo fork "$UPSTREAM" --clone=false --fork-name swarm-rider-leaderboard >/dev/null 2>&1 || true
FORK=""
for i in 1 2 3 4 5 6 7 8 9 10; do
  FORK=$(gh repo list "$HANDLE" --fork --limit 1000 --json nameWithOwner,parent \
    --jq ".[] | select(.parent.owner.login + \"/\" + .parent.name == \"$UPSTREAM\") | .nameWithOwner" | head -1)
  [ -n "$FORK" ] && break
  sleep 3
done
[ -n "$FORK" ] || die "could not find your fork of $UPSTREAM"
mkdir -p "$HOME_DIR"
if [ ! -d "$HOME_DIR/repo/.git" ]; then
  for i in 1 2 3 4 5; do
    git clone -q "https://github.com/$FORK.git" "$HOME_DIR/repo" && break
    sleep 3
  done
fi
cd "$HOME_DIR/repo"
git remote set-url origin "https://github.com/$FORK.git"
git remote get-url upstream >/dev/null 2>&1 || git remote add upstream "https://github.com/$UPSTREAM.git"
# The only place where code is installed or updated: you ran this command yourself.
git fetch -q upstream main
git checkout -qf -B rider FETCH_HEAD

# 2. First update now.
say "Counting your tokens (takes a few seconds)..."
# daily.sh reads this, so the scheduled job uses the same Python.
printf 'PY="%s"\n' "$PY" >"$HOME_DIR/env"
$PY -I tools/count.py || die "found no logs from any supported AI coding tool"
sh tools/daily.sh >>"$HOME_DIR/daily.log" 2>&1 || die "first update failed; see $HOME_DIR/daily.log"
tail -3 "$HOME_DIR/daily.log"

if [ "${1:-}" = "--once" ]; then
  unschedule
  say "Sent once. Nothing is scheduled on this computer."
  exit 0
fi

# 3. Schedule it at several hours each day, so a sleeping laptop still updates while awake.
# Extra runs with no change exit cleanly with "no change", and update notices fire once per version.
MIN=$(awk 'BEGIN{srand(); print int(rand()*60)}')
MM=$(printf %02d "$MIN")
if [ "$OS" = mac ]; then
  mkdir -p "$(dirname "$PLIST")"
  cat >"$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/usr/bin/caffeinate</string><string>-i</string><string>/bin/sh</string><string>$HOME_DIR/repo/tools/daily.sh</string></array>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>$PATH</string><key>SWARM_RIDER_HOME</key><string>$HOME_DIR</string></dict>
  <key>StartCalendarInterval</key><array>
    <dict><key>Hour</key><integer>5</integer><key>Minute</key><integer>$MIN</integer></dict>
    <dict><key>Hour</key><integer>11</integer><key>Minute</key><integer>$MIN</integer></dict>
    <dict><key>Hour</key><integer>17</integer><key>Minute</key><integer>$MIN</integer></dict>
  </array>
  <key>StandardOutPath</key><string>$HOME_DIR/daily.log</string>
  <key>StandardErrorPath</key><string>$HOME_DIR/daily.log</string>
</dict></plist>
EOF
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
  launchctl bootstrap "gui/$(id -u)" "$PLIST"
  WHEN="every day at 5:$MM, 11:$MM and 17:$MM (or when your Mac wakes)"
elif [ "$OS" = windows ]; then
  # One daily task per hour (Windows skips a repeating /RI trigger if its first start time is missed).
  MSYS_NO_PATHCONV=1 schtasks.exe /Delete /F /TN "$TASK" >/dev/null 2>&1 || true
  BASH_WIN=$(cygpath -w "$(command -v bash)")
  RUN="sh '$HOME_DIR/repo/tools/daily.sh' >>'$HOME_DIR/daily.log' 2>&1"
  for h in 05 11 17; do
    MSYS_NO_PATHCONV=1 schtasks.exe /Create /F /SC DAILY /ST "$h:$MM" /TN "$TASK ${h#0}" \
      /TR "\"$BASH_WIN\" -lc \"$RUN\"" >/dev/null || die "could not create the scheduled task"
  done
  WHEN="every day at 5:$MM, 11:$MM and 17:$MM when this PC is on"
else
  LINE="$MIN 5,11,17 * * * PATH='$PATH' SWARM_RIDER_HOME='$HOME_DIR' /bin/sh '$HOME_DIR/repo/tools/daily.sh' >>'$HOME_DIR/daily.log' 2>&1"
  (crontab -l 2>/dev/null | grep -v 'swarm-rider/repo/tools/daily.sh' || true; echo "$LINE") | crontab -
  WHEN="every day at 5:$MM, 11:$MM and 17:$MM"
fi

say "You are in. Your numbers update $WHEN."
echo "Board: https://swarm-rider.github.io   Log: $HOME_DIR/daily.log"
echo "To stop: curl -fsSL https://raw.githubusercontent.com/$UPSTREAM/main/tools/join.sh | sh -s -- --leave"
exit 0
}
