#!/bin/sh
# Daily update for one rider. join.sh schedules this once a day.
# It counts your tokens for this month and last month, commits your entry
# on the branch "rider" of your fork, and opens a pull request if none is open.
# The leaderboard merges it by itself when the check passes.
#
# The whole body is inside { } so that sh reads it all before it runs:
# the "git checkout" below can change this file while it runs.
{
set -eu
HOME_DIR="${SWARM_RIDER_HOME:-$HOME/.swarm-rider}"
cd "$HOME_DIR/repo"
# join.sh saves which Python works here (on Windows "python3" can be a Store placeholder).
PY=python3
[ -f "$HOME_DIR/env" ] && . "$HOME_DIR/env"
UPSTREAM=swarm-rider/swarm-rider.github.io

g() { git -c credential.helper= -c 'credential.helper=!gh auth git-credential' "$@"; }

echo "== $(date '+%Y-%m-%d %H:%M:%S')"
HANDLE=$(gh api user --jq .login)

g fetch -q upstream main
git checkout -q -B rider upstream/main

THIS=$(date +%Y-%m)
LAST=$($PY -I -c 'import datetime as d; t=d.date.today().replace(day=1); print((t-d.timedelta(days=1)).strftime("%Y-%m"))')
for m in "$LAST" "$THIS"; do
  $PY -I tools/submit.py --handle "$HANDLE" --month "$m" --quiet 2>/dev/null || true
done

git add entries
if git diff --cached --quiet; then
  echo "no change"
  exit 0
fi
git -c user.name="$HANDLE" -c user.email="$HANDLE@users.noreply.github.com" \
  commit -qm "@$HANDLE: daily update $(date +%Y-%m-%d)"
g push -qf origin rider

open_prs=$(gh pr list -R "$UPSTREAM" --author "@me" --state open --json number --jq length)
if [ "$open_prs" = "0" ]; then
  gh pr create -R "$UPSTREAM" --head "$HANDLE:rider" --base main \
    --title "@$HANDLE: daily update" \
    --body "Automatic daily update from tools/daily.sh. Only entries/$HANDLE/ changes."
else
  echo "updated the open pull request"
fi
exit 0
}
