#!/bin/sh
# Daily update for one rider. join.sh schedules this once a day.
# It counts your tokens for this month and last month, commits your entry
# on the branch "rider" of your fork, and opens a pull request if none is open.
# The leaderboard merges it by itself when the check passes.
#
# It never updates its own code. New code from the leaderboard is fetched only as git data, so the
# pull request can build on it; it is never checked out here and never run. To get a newer version,
# run tools/update.sh: it shows you the change and asks first. This job tells you once per new version.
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
# A computer that just woke up may have no network yet: try once a minute for up to an hour.
tries=0
until HANDLE=$(gh api user --jq .login); do
  tries=$((tries + 1))
  [ "$tries" -lt 60 ] || exit 1
  sleep 60
done

g fetch -q upstream main
BASE=$(git rev-parse FETCH_HEAD)

# Did the code that runs on this computer change upstream? Tell the rider once per version. Install nothing.
# The message is fixed text from this file, never text from the new version.
RUNS="tools/daily.sh tools/update.sh tools/submit.py tools/count.py tools/levels.py"
tell() {
  echo "New leaderboard code is available. Your version keeps working. To see the change and decide: sh $HOME_DIR/repo/tools/update.sh"
  msg="New code is available. Yours keeps working. To review it, run: sh ~/.swarm-rider/repo/tools/update.sh"
  case "$(uname -s)" in
    Darwin) osascript -e "display notification \"$msg\" with title \"Swarm Rider Leaderboard\"" ;;
    MINGW*|MSYS*|CYGWIN*) powershell.exe -NoProfile -Command "(New-Object -ComObject WScript.Shell).Popup('$msg', 60, 'Swarm Rider Leaderboard', 64)" ;;
    *) notify-send "Swarm Rider Leaderboard" "$msg" ;;
  esac >/dev/null 2>&1 || true
}
theirs="" changed=no
for f in $RUNS; do
  new=$(git rev-parse -q --verify "$BASE:$f" || echo gone)
  theirs="$theirs $new"
  [ "$new" = "$(git hash-object "$f" 2>/dev/null || echo none)" ] || changed=yes
done
if [ "$changed" = yes ] && [ "$theirs" != "$(cat "$HOME_DIR/told" 2>/dev/null || true)" ]; then
  tell
  printf '%s\n' "$theirs" >"$HOME_DIR/told"
fi

THIS=$(date +%Y-%m)
LAST=$($PY -I -c 'import datetime as d; t=d.date.today().replace(day=1); print((t-d.timedelta(days=1)).strftime("%Y-%m"))')

# Build the commit in a separate index: the leaderboard's files plus your entries. No checkout.
GIT_INDEX_FILE="$(git rev-parse --absolute-git-dir)/rider-index"
export GIT_INDEX_FILE
git read-tree "$BASE"
mkdir -p "entries/$HANDLE"
for m in "$LAST" "$THIS"; do
  f="entries/$HANDLE/$m.json"
  # The number on the board now (data only), so that submit.py never lowers it.
  if git cat-file -e "$BASE:$f" 2>/dev/null; then git show "$BASE:$f" >"$f"; fi
  $PY -I tools/submit.py --handle "$HANDLE" --month "$m" --quiet 2>/dev/null || true
  if [ -f "$f" ]; then
    git update-index --add --cacheinfo "100644,$(git hash-object -w --no-filters "$f"),$f"
  fi
done
TREE=$(git write-tree)
if [ "$TREE" = "$(git rev-parse "$BASE^{tree}")" ]; then
  echo "no change"
  exit 0
fi
COMMIT=$(git -c user.name="$HANDLE" -c user.email="$HANDLE@users.noreply.github.com" \
  commit-tree "$TREE" -p "$BASE" -m "@$HANDLE: daily update $(date +%Y-%m-%d)")
g push -qf origin "$COMMIT:refs/heads/rider"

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
