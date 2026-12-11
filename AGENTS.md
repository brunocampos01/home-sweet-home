# AGENTS.md

Personal dotfiles and machine bootstrap for Linux (Ubuntu/Debian), macOS and Windows. There is no build, test suite or CI: the scripts run once on a fresh machine, then again whenever the repo changes. Install and usage commands live in [README.md](README.md).

## Layout the tree doesn't tell you

- `linux/config/` is shared: `mac/initial_install.sh` also deploys `.shell_aliases`, `.vimrc`, `.gitconfig` and `jupyter_notebook_config.py` from it, so a change there lands on both OSes. The Mac deploys `mac/config/.zshrc`; `linux/config/.zshrc` is not deployed by any script.
- `linux/config/.shell_aliases` is the single source of truth for aliases; `.bashrc` and `.zshrc` source it. Guard OS-specific aliases with `[[ "$OSTYPE" == linux* ]]` and tool aliases with `command -v <tool> &>/dev/null &&`.
- **Twin scripts** change together, in the same commit:
  - `linux/clone_all_repos_github.sh` ↔ `windows/clone_all_repos_github.ps1` (`mac/clone_all_repos_github.sh` only calls the Linux one).
  - `mac/setup_obsidian.sh` ↔ `windows/setup_obsidian.ps1`.
- `learning/` is written by automation: Claude appends English corrections to `learning/english-errors.tsv` from every project, and `learning/weekly-push.sh` (Mac cron, Mondays 09:00) commits and pushes it on `main`. Only append to the TSV, keeping its `#separator/#html/#columns` header.
- `old_scripts/` is reference only. Keep it; remove a script there only after confirming nothing references it.

## Script conventions

- **Idempotent**: every step checks before it installs, clones, links or edits, so a second run finishes clean.
- **Unattended**: pass `-y` / `--noninteractive` / `--unattended` wherever a tool would prompt, and print the remaining manual steps in a final "Done" section.
- Python CLI tools go through `pipx`: the system and Homebrew Pythons are externally managed (PEP 668).
- Config deploys back up a differing target as `<file>.bak.<timestamp>` before overwriting (`deploy_file` on Linux, `copy_file` on macOS).
- Bash scripts run under `set -euo pipefail`: wrap commands that may legitimately return non-zero (`grep`, `lsmod`, optional tools) in an `if` or `|| true`.
- Scripts that run on the Mac stay bash 3.2 compatible: plain arrays and `while read` loops (bash 3.2 has no `mapfile`, `declare -A` or `${var,,}`).
- Windows scripts target Windows PowerShell 5.1: ASCII only (5.1 reads BOM-less UTF-8 as ANSI), and chain commands with `;` plus `$LASTEXITCODE` checks (5.1 has no `&&`).

## Line endings

- `core.autocrlf=true` and no `.gitattributes`: the index holds LF, and `.ps1` files are CRLF in the working tree.
- Git Bash `sed -i` rewrites a CRLF file as LF. Edit `.ps1` files with the Edit tool or `sed -b`, then confirm with `file <path>`; a diff that touches every line means the endings changed.

## Verify before finishing

A change is done when every changed script passes:

- `.sh`: `bash -n <script>` and `shellcheck -S warning <script>` with no output.
- `.ps1`: `[System.Management.Automation.Language.Parser]::ParseFile((Resolve-Path <script>), [ref]$null, [ref]$errors)` with zero errors.
- Run what is safe on this Windows machine (the clone scripts only fast-forward). In the summary, name the scripts that were only checked, not run.

## Machine-specific values

- `.conkyrc` network interfaces (`wlp6s0`, `enp5s0f2`): find the real names with `ip link show`.
- `learning/weekly-push.sh` hardcodes the Mac repo path (`/Users/nsx001414/projects/home-sweet-home`).
- `linux/config/.databrickscfg` and `linux/config/.bash_eternal_history` are gitignored; copy the `.example` templates.
