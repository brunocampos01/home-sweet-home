#!/usr/bin/env bash
set -uo pipefail
# ----------------------------------- #
# Clone (or update) every GitHub repo you own, public and private,
# into ~/projects, then register them in Orca if it is installed.
# Works on Linux and macOS (bash 3.2+). Needs: git, gh (logged in).
# ----------------------------------- #

GITHUB_OWNER="${GITHUB_OWNER:-brunocampos01}"
DEST_DIR="${DEST_DIR:-$HOME/projects}"

if ! command -v gh &>/dev/null; then
    echo "ERROR: GitHub CLI 'gh' not found. Install it, then run: gh auth login" >&2
    exit 1
fi
if ! gh auth status &>/dev/null; then
    echo "ERROR: gh is not logged in. Run: gh auth login" >&2
    exit 1
fi

mkdir -p "$DEST_DIR"
cd "$DEST_DIR" || exit 1

# name<TAB>sshUrl for every repo owned by GITHUB_OWNER (gh handles paging and private repos)
repo_list="$(gh repo list "$GITHUB_OWNER" --limit 1000 --json name,sshUrl \
    --jq '.[] | "\(.name)\t\(.sshUrl)"')" || { echo "ERROR: gh repo list failed" >&2; exit 1; }

echo "Found $(printf '%s\n' "$repo_list" | grep -c .) repos owned by $GITHUB_OWNER"
echo

failed=""
while IFS=$'\t' read -r name url; do
    [[ -z "$name" ]] && continue
    if [[ -d "$name/.git" ]] && ! git -C "$name" rev-parse --verify -q HEAD &>/dev/null; then
        echo "Skipping: $name (empty repo, no commits yet)"
    elif [[ -d "$name/.git" ]]; then
        echo "Updating: $name"
        git -C "$name" pull --ff-only || failed="$failed $name"
    elif [[ -e "$name" ]]; then
        echo "Skipping: $name (folder exists but is not a git repo)"
        failed="$failed $name"
    else
        echo "Cloning: $name"
        git clone "$url" "$name" || failed="$failed $name"
    fi
    echo "-----------------------------"
done <<< "$repo_list"

# ----------------------------------- #
# Register in Orca (skipped when the orca CLI is not on PATH)
# ----------------------------------- #
if command -v orca &>/dev/null; then
    echo
    echo "===== Registering projects in Orca ====="
    if registered="$(orca repo list --json 2>/dev/null)"; then
        for dir in "$DEST_DIR"/*/; do
            dir="${dir%/}"
            [[ -d "$dir/.git" ]] || continue   # skips plain folders and git worktrees (.git is a file)
            if printf '%s' "$registered" | grep -Fq "\"path\": \"$dir\""; then
                echo "Already in Orca: $(basename "$dir")"
            else
                echo "Adding to Orca: $(basename "$dir")"
                orca repo add --path "$dir" --kind git >/dev/null || echo "  Failed to add $(basename "$dir")"
            fi
        done
    else
        echo "Orca is not running (start it with 'orca open'). Skipping."
    fi
fi

echo
if [[ -n "$failed" ]]; then
    echo "Done, with problems in:$failed"
    echo "Check them by hand (local changes, diverged branches or clone errors)."
    exit 1
fi
echo "Done."
