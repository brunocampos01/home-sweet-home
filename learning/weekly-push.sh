#!/bin/bash
# Weekly push of the learning/ folder. Run by cron every Monday 09:00.
set -u

export PATH="/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"

REPO="/Users/nsx001414/projects/home-sweet-home"
LOG="$HOME/Library/Logs/weekly-learning-push.log"

mkdir -p "$(dirname "$LOG")"
exec >> "$LOG" 2>&1

echo "=== $(date '+%Y-%m-%d %H:%M:%S') ==="

cd "$REPO" || { echo "ERROR: repo not found"; exit 1; }

# Only commit on main: on a feature branch the learning commit would land in the wrong place
branch="$(git rev-parse --abbrev-ref HEAD)"
if [[ "$branch" != "main" ]]; then
  echo "Skipping: repo is on branch '$branch', not 'main'."
  exit 0
fi

git add learning
if git diff --cached --quiet; then
  echo "No changes in learning/. Nothing to commit."
else
  git commit -m "chore(learning): weekly english-errors update" || { echo "ERROR: commit failed"; exit 1; }
fi

git pull --rebase --autostash origin main || { echo "ERROR: rebase failed"; exit 1; }
git push origin main || { echo "ERROR: push failed"; exit 1; }
echo "OK"
