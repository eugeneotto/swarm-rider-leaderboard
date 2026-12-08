#!/bin/sh
# See what changed in the leaderboard code that runs on your computer, then decide.
#
#   sh ~/.swarm-rider/repo/tools/update.sh
#
# Nothing changes unless you type y. If you say no, your current version keeps working.
{
set -eu
HOME_DIR="${SWARM_RIDER_HOME:-$HOME/.swarm-rider}"
cd "$HOME_DIR/repo"
# Every file that runs on your computer. Only these are shown and replaced (same list in daily.sh).
RUNS="tools/daily.sh tools/update.sh tools/submit.py tools/count.py tools/levels.py"

git fetch -q upstream main
NEW=$(git rev-parse FETCH_HEAD)
# --text and cat -v: show every byte, so hidden terminal codes cannot hide a line from you.
git diff --no-color --no-ext-diff --no-textconv --text -R "$NEW" -- $RUNS | cat -v >"$HOME_DIR/update.diff"
if [ ! -s "$HOME_DIR/update.diff" ]; then
  echo "You have the newest version."
  exit 0
fi
cat "$HOME_DIR/update.diff"
echo
echo "Above: what would change on your computer (- is your version, + is the new one)."
echo "Also saved in $HOME_DIR/update.diff, if you want someone else or your own AI to review it."
printf 'Install this version? [y/N] '
read -r answer || answer=n
case "$answer" in
  y|Y|yes) ;;
  *) echo "Not installed. Your current version keeps working."; exit 0 ;;
esac
TMP=$(mktemp -d)
for f in $RUNS; do git show "$NEW:$f" >"$TMP/$(basename "$f")"; done   # all of them, or stop here
for f in $RUNS; do cp "$TMP/$(basename "$f")" "$f"; done
rm -rf "$TMP"
echo "Installed. The next daily update uses it."
exit 0
}
