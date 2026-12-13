# home-sweet-home
![License](https://img.shields.io/badge/Code%20License-MIT-blue.svg)

Personal dotfiles and automated development environment setup for Linux, macOS, and Windows.

---

## Structure

```
home-sweet-home/
├── linux/                        # Linux/Debian setup
│   ├── README.md
│   └── config/                   # Dotfiles deployed to $HOME
│       ├── .bashrc
│       ├── .shell_aliases        # Shared aliases (bash + zsh)
│       ├── .vimrc
│       ├── .gitconfig
│       ├── .conkyrc
│       ├── .pylintrc
│       ├── jupyter_notebook_config.py
│       ├── .databrickscfg.example
│       ├── .bash_eternal_history.example
│       └── terminal/
│           ├── terminator/       # Terminator layout
│           └── zork/             # Oh My Bash theme
├── mac/                          # macOS setup
│   ├── README.md
│   ├── initial_install.sh        # macOS bootstrap (Homebrew)
│   └── config/                   # Dotfiles deployed to $HOME
│       ├── .zshrc
│       ├── terminal/
│       │   ├── yabai/            # Yabai window manager
│       │   └── my_theme.zsh-theme
│       ├── skhd/                 # Hotkey daemon
│       ├── lsd/                  # ls replacement
│       ├── htop/
├── old_scripts/                  # Deprecated scripts (kept for reference)
├── linux/
│   ├── README.md
│   ├── initial_install.sh        # Linux/Debian bootstrap
│   ├── install_games_debian.sh   # Gaming setup for Debian
│   ├── clone_all_repos_github.sh # Clone/update all GitHub repos (also used by mac/)
│   └── config/                   # Dotfiles deployed to $HOME
│       ├── .bashrc
│       ├── .shell_aliases        # Shared aliases (bash + zsh)
│       ├── .zshrc
│       ├── .vimrc
│       ├── .gitconfig
│       ├── .conkyrc
│       ├── .pylintrc
│       ├── jupyter_notebook_config.py
│       ├── .databrickscfg.example
│       ├── .bash_eternal_history.example
│       └── terminal/
│           └── zork/             # Oh My Bash theme
└── windows/
    └── initial_install.ps1       # Windows bootstrap (Chocolatey + winget)
```

---

## Quick Start

### Gmail filters

The personal Gmail rules live in [gmail/rules.json](gmail/rules.json). The
Python 3.10+ manager backs up the current Gmail settings, counts historical
matches, and installs permanent filters through the Gmail API. Existing
messages are processed only when applying the plan. Gmail handles future
messages on its servers.

Use readable lowercase Gmail label names with spaces and accents, such as
`jobs/avenue code` and `financial/leilões`.
Use `/` to separate a parent label from its sublabel.

For a Google OAuth Desktop client with the Gmail API enabled, keep the client
JSON outside this repository and run:

```text
python -B gmail/manage.py --account YOUR_EMAIL --client PATH_TO_CLIENT_JSON run
```

The `plan` command exits after the dry run. Use `apply PATH_TO_PLAN` to apply
that plan in a new OAuth session. The `--playground` option accepts an access
token from Google's OAuth 2.0 Playground through a temporary loopback form.
Authorize `gmail.settings.basic` and `gmail.modify`. These modes keep OAuth
tokens in memory.

On Windows, opt into renewable access by running `connect` once with a Desktop
client from the project where the Gmail API is enabled. Use the same Google
account for both commands.

```text
python -B gmail/manage.py --account YOUR_EMAIL --client PATH_TO_CLIENT_JSON connect
python -B gmail/manage.py --account YOUR_EMAIL --saved check
```

After checking the account and Gmail settings, `connect` stores the client
credentials and refresh token in Windows Credential Manager under
`home-sweet-home/gmail/YOUR_EMAIL`. Access tokens stay in memory. Use
`--saved` with `plan`, `run` or `apply` to renew access automatically. Repeat
`connect` if access expires or is revoked. Remove the generic credential in
Windows to forget it locally and revoke the app in your Google Account to
withdraw access. Installed Gmail filters continue running independently.

Backups, plans, and reports are written under
`%LOCALAPPDATA%/home-sweet-home/gmail` on Windows and
`$XDG_STATE_HOME/home-sweet-home/gmail` on Linux and macOS, with `~/.local/state`
as the fallback.

The rules use Gmail search expressions. Historical interview replies can be
found through their conversation. Future replies need to match a filter on
their own. Generic certification results, personal recruiting messages with no
matching signals, and property correspondence with no matching identifiers
can need individual review. Papyrus has sender-specific filters with UFSC
exclusions. Plastics uses the existing label for the historical cleanup.

### Linux / Debian

```bash
# 1. Get the repo
mkdir -p ~/projects && cd ~/projects
wget https://github.com/brunocampos01/home-sweet-home/archive/refs/heads/main.zip
unzip main.zip && cd home-sweet-home-main/

# 2. Run the installer
sudo chmod +x linux/initial_install.sh
./linux/initial_install.sh
```

### Windows

```powershell
# 1. Get the repo
mkdir projects; cd projects
Invoke-WebRequest -Uri https://github.com/brunocampos01/home-sweet-home/archive/refs/heads/main.zip -OutFile main.zip
Expand-Archive -Path main.zip -DestinationPath .; cd home-sweet-home-main

# 2. Run the installer
powershell -ExecutionPolicy Bypass -File .\windows\initial_install.ps1
```

### macOS

```bash
# 1. Get the repo
mkdir -p ~/projects && cd ~/projects
wget https://github.com/brunocampos01/home-sweet-home/archive/refs/heads/main.zip
unzip main.zip && cd home-sweet-home-main/

# 2. Run the installer
chmod +x mac/initial_install.sh
./mac/initial_install.sh
```

---

## Obsidian (macOS / Windows)

Clones the private vault repo [`brunocampos01/obsidian`](https://github.com/brunocampos01/obsidian), installs Obsidian, installs every community plugin and theme the vault uses, registers the vault and opens it. Plugin settings, theme, CSS snippets and core plugins come from the vault's `.obsidian/` folder, so the new machine looks exactly like the current one.

```bash
# macOS
chmod +x mac/setup_obsidian.sh
./mac/setup_obsidian.sh
```

```powershell
# Windows
powershell -ExecutionPolicy Bypass -File .\windows\setup_obsidian.ps1
```

- Needs access to the private repo: an authenticated `gh`, an SSH key, or a GitHub sign-in when git asks.
- Defaults: repo cloned to `~/projects/obsidian`, vault in its `obsidian/` subfolder. Override with `VAULT_REPO`, `CLONE_DIR`, `VAULT_SUBDIR` (macOS env vars) or `-VaultRepo`, `-CloneDir`, `-VaultSubdir` (Windows).
- Safe to re-run: existing clone is pulled, an installed Obsidian is kept, plugins already in the repo are not re-downloaded, `data.json` settings are never overwritten.
- On first open Obsidian asks whether you trust the vault author: click **Trust author and enable plugins**.

---

## Post-Install

```bash
# Set hostname
hostnamectl set-hostname <computer_name>

# Clone (or update) every GitHub repo you own into ~/projects
# and register them in Orca. Needs the GitHub CLI: run `gh auth login` first.
./linux/clone_all_repos_github.sh   # Linux
./mac/clone_all_repos_github.sh     # macOS
```

```powershell
# Windows
powershell -ExecutionPolicy Bypass -File .\windows\clone_all_repos_github.ps1
```

---

## Platform Details

| Platform | Script | Details |
|----------|--------|---------|
| Linux/Debian | [linux/initial_install.sh](linux/initial_install.sh) | apt, snap, flatpak, Docker, VSCode, data stack |
| Windows | [windows/initial_install.ps1](windows/initial_install.ps1) | Chocolatey packages + winget (Claude Code, GitHub CLI, Teams, Oh My Posh); run as Administrator |
| macOS | [mac/initial_install.sh](mac/initial_install.sh) | Homebrew: shell, IDEs, Docker, yabai, skhd, data stack |
| Obsidian (macOS) | [mac/setup_obsidian.sh](mac/setup_obsidian.sh) | Vault clone, Obsidian, community plugins + theme, vault registration |
| Obsidian (Windows) | [windows/setup_obsidian.ps1](windows/setup_obsidian.ps1) | Same as macOS, via winget (fallback: official installer) |
| Gaming (Debian) | [linux/install_games_debian.sh](linux/install_games_debian.sh) | Steam, Lutris, Wine, Bottles |

---

<p align="left">
    <br/>
    <a href="mailto:brunocampos01@gmail.com" target="_blank"><img src="https://github.com/brunocampos01/brunocampos01/blob/main/images/email.png" width="30"></a>
    <a href="https://stackoverflow.com/users/8329698/bruno-campos" target="_blank"><img src="https://github.com/brunocampos01/brunocampos01/blob/main/images/stackoverflow.png" width="30"></a>
    <a href="https://www.linkedin.com/in/brunocampos01" target="_blank"><img src="https://github.com/brunocampos01/brunocampos01/blob/main/images/linkedin.png" width="30"></a>
    <a href="https://github.com/brunocampos01" target="_blank"><img src="https://github.com/brunocampos01/brunocampos01/blob/main/images/github.png" width="30"></a>
    <a href="https://medium.com/@brunocampos01" target="_blank"><img src="https://github.com/brunocampos01/brunocampos01/blob/main/images/medium.png" width="30"></a>
    <a rel="license" href="http://creativecommons.org/licenses/by-sa/4.0/"><img alt="Creative Commons License" style="border-width:0" src="https://i.creativecommons.org/l/by-sa/4.0/88x31.png" align="right"/></a>
    <br/>
</p>
