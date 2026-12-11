#!/usr/bin/env bash
# Clone (or update) every GitHub repo you own into ~/projects.
# Same logic as Linux: see linux/clone_all_repos_github.sh
exec bash "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../linux/clone_all_repos_github.sh" "$@"
