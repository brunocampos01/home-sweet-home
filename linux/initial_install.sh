#!/usr/bin/env bash
set -euo pipefail
# ----------------------------------- #
# Linux (Ubuntu/Debian) Development Environment Setup
# Safe to run again: every step skips what is already done.
# ----------------------------------- #

print_section() {
    echo
    echo "========================================"
    echo "$1"
    echo "========================================"
    echo
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CONFIG_DIR="$REPO_ROOT/linux/config"
ARCH="$(dpkg --print-architecture)"   # amd64, arm64, ...
. /etc/os-release                      # ID=ubuntu|debian, VERSION_CODENAME, ...

WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT
cd "$WORK_DIR"

export DEBIAN_FRONTEND=noninteractive

# Install apt packages in one call, skipping any the current release doesn't ship.
apt_install() {
    local available=() pkg
    for pkg in "$@"; do
        if apt-cache show "$pkg" &>/dev/null; then
            available+=("$pkg")
        else
            echo "Skipping (not available on $ID $VERSION_CODENAME): $pkg"
        fi
    done
    if (( ${#available[@]} )); then
        sudo apt-get install -y "${available[@]}"
    fi
}

# Copy a config file, keeping a timestamped backup when the target differs.
deploy_file() {
    local src="$1" dst="$2"
    mkdir -p "$(dirname "$dst")"
    if [[ -f "$dst" ]] && ! cmp -s "$src" "$dst"; then
        cp "$dst" "$dst.bak.$(date +%Y%m%d%H%M%S)"
    fi
    cp --force --verbose "$src" "$dst"
}

deb_app=(
    vim
    tree
    git
    gitk
    git-lfs
    gh
    htop
    ncdu
    lame
    lynis
    jq
    gparted
    apt-transport-https
    ca-certificates
    curl
    wget
    p7zip-full
    rar
    unrar
    flameshot
    lm-sensors # CPU temperature
    psensor # graphic interface
    gnome-tweaks
    ubuntu-restricted-extras
    build-essential
    software-properties-common
    ufw
    speedtest-cli
    bleachbit
    libayatana-appindicator3-1 # tray icons (replaces libappindicator3-1)
    folder-color
    trash-cli
    ffmpeg # anki
    mpv # anki
    libxcb-xinerama0 # anki
    libxcb-cursor0 # anki
    libnss3 # anki
    evince
    remmina
    vlc
    kolourpaint
    nmap
    qalculate-gtk
    snapd
    flatpak
    gnome-software-plugin-flatpak
    # Python
    python3
    python3-dev
    python3-doc
    python3-venv
    python3-pip
    pipx
)

snap_apps=(
    snap-store
)

to_remove=(
    geary
    libreoffice
    libreoffice-base-core
    libreoffice-common
    libreoffice-core
    libreoffice-help-common
    libreoffice-style-colibre
    libreoffice-style-tango
    gnome-screenshot
)

vscode_extensions=(
    ms-python.python
    PKief.material-icon-theme
    garytyler.darcula-pycharm
    AykutSarac.jsoncrack-vscode
)

# -------------------------------------------- #

print_section "Update and upgrade"
if [[ "$ID" == "ubuntu" ]]; then
    sudo add-apt-repository -y universe
    sudo add-apt-repository -y multiverse
fi
# ubuntu-restricted-extras asks to accept the Microsoft fonts EULA
echo "ttf-mscorefonts-installer msttcorefonts/accepted-mscorefonts-eula select true" | sudo debconf-set-selections
sudo apt-get update && sudo apt-get upgrade -y

print_section "Installing Debian apps"
apt_install "${deb_app[@]}"

print_section "Installing Python tools (pipx)"
# The system Python is "externally managed" (PEP 668): install CLI tools with pipx.
pipx ensurepath
pipx install pip-tools || pipx upgrade pip-tools

print_section "Installing Ctop"
if ! command -v ctop &>/dev/null; then
    sudo wget -q "https://github.com/bcicen/ctop/releases/download/v0.7.7/ctop-0.7.7-linux-$ARCH" -O /usr/local/bin/ctop
    sudo chmod +x /usr/local/bin/ctop
fi

print_section "Installing Ccat (colored cat)"
if command -v ccat &>/dev/null; then
    echo "Already installed: ccat"
elif [[ "$ARCH" == "amd64" ]]; then
    wget -q https://github.com/owenthereal/ccat/releases/download/v1.1.0/linux-amd64-1.1.0.tar.gz
    tar xfz linux-amd64-1.1.0.tar.gz
    sudo install -m 755 linux-amd64-1.1.0/ccat /usr/local/bin/ccat
else
    echo "ccat has no $ARCH build, skipping."
fi

print_section "Installing Chrome"
if command -v google-chrome &>/dev/null; then
    echo "Already installed: google-chrome"
elif [[ "$ARCH" == "amd64" ]]; then
    wget -q https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
    sudo apt-get install -y ./google-chrome-stable_current_amd64.deb
else
    echo "Chrome has no $ARCH build, skipping."
fi

print_section "Installing Hyper"
if ! command -v hyper &>/dev/null; then
    wget -q -O hyper.deb https://releases.hyper.is/download/deb
    sudo apt-get install -y ./hyper.deb
fi

if [[ "$ID" == "ubuntu" ]]; then
    print_section "Audio Recorder (Ubuntu PPA)"
    sudo add-apt-repository -y ppa:audio-recorder/ppa
    sudo apt-get update
    apt_install audio-recorder
fi

print_section "Snap and Flatpak"
# Linux Mint blocks snapd with this file
if [[ -f /etc/apt/preferences.d/nosnap.pref ]]; then
    sudo mv /etc/apt/preferences.d/nosnap.pref "$HOME/nosnap.pref.backup"
    apt_install snapd
fi
for app in "${snap_apps[@]}"; do
    sudo snap install "$app"
done
flatpak remote-add --if-not-exists flathub https://flathub.org/repo/flathub.flatpakrepo

print_section "Installing DBeaver Community"
if [[ ! -f /usr/share/keyrings/dbeaver.gpg ]]; then
    curl -fsSL https://dbeaver.io/debs/dbeaver.gpg.key | sudo gpg --dearmor -o /usr/share/keyrings/dbeaver.gpg
fi
echo "deb [signed-by=/usr/share/keyrings/dbeaver.gpg] https://dbeaver.io/debs/dbeaver-ce /" | sudo tee /etc/apt/sources.list.d/dbeaver.list
sudo apt-get update && sudo apt-get install -y dbeaver-ce

print_section "Installing Postman"
flatpak install -y --noninteractive flathub com.getpostman.Postman

print_section "Installing VSCode"
sudo install -d -m 755 /etc/apt/keyrings
curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor > packages.microsoft.gpg
sudo install -o root -g root -m 644 packages.microsoft.gpg /etc/apt/keyrings/packages.microsoft.gpg
echo "deb [arch=$ARCH signed-by=/etc/apt/keyrings/packages.microsoft.gpg] https://packages.microsoft.com/repos/code stable main" | sudo tee /etc/apt/sources.list.d/vscode.list
sudo apt-get update && sudo apt-get install -y code

print_section "Installing VSCode extensions"
for ext in "${vscode_extensions[@]}"; do
    code --install-extension "$ext" || echo "Warning: failed to install VSCode extension $ext"
done

print_section "Installing Docker"
if ! command -v docker &>/dev/null; then
    # get-docker.sh also installs the Docker Compose v2 plugin
    curl -fsSL https://get.docker.com -o get-docker.sh
    sudo sh get-docker.sh
fi
sudo usermod -aG docker "$USER"   # run docker without sudo (after next login)
docker compose version || true

print_section "Installing Oh My BASH!"
if [[ ! -d "$HOME/.oh-my-bash" ]]; then
    bash -c "$(curl -fsSL https://raw.githubusercontent.com/ohmybash/oh-my-bash/master/tools/install.sh)" --unattended
fi

print_section "Deploying configuration files"
# After Oh My Bash: its installer replaces ~/.bashrc
deploy_file "$CONFIG_DIR/terminal/zork/zork.theme.sh"   "$HOME/.oh-my-bash/themes/zork/zork.theme.sh"
deploy_file "$CONFIG_DIR/jupyter_notebook_config.py"    "$HOME/.jupyter/jupyter_notebook_config.py"
deploy_file "$CONFIG_DIR/.bashrc"                       "$HOME/.bashrc"
deploy_file "$CONFIG_DIR/.shell_aliases"                "$HOME/.shell_aliases"
deploy_file "$CONFIG_DIR/.vimrc"                        "$HOME/.vimrc"
deploy_file "$CONFIG_DIR/.gitconfig"                    "$HOME/.gitconfig"
# Initialize history file from template only if it doesn't exist yet
if [[ ! -f "$HOME/.bash_eternal_history" ]]; then
    cp "$CONFIG_DIR/.bash_eternal_history.example" "$HOME/.bash_eternal_history"
fi

print_section "Installing Vim Extensions"
# After deploying ~/.vimrc, so PluginInstall sees the plugin list
if [[ ! -d "$HOME/.vim/bundle/Vundle.vim" ]]; then
    git clone https://github.com/VundleVim/Vundle.vim.git "$HOME/.vim/bundle/Vundle.vim"
fi
vim +PluginInstall +qall || echo "Warning: Vim PluginInstall failed"

print_section "Generate ssh keys"
mkdir -p "$HOME/.ssh"
if [[ ! -f "$HOME/.ssh/id_ed25519" && ! -f "$HOME/.ssh/id_rsa" ]]; then
    ssh-keygen -t ed25519 -N "" -C "$USER@$(hostname)" -f "$HOME/.ssh/id_ed25519"
fi
PUB_KEY="$(cat "$HOME/.ssh/id_ed25519.pub" 2>/dev/null || cat "$HOME/.ssh/id_rsa.pub")"

print_section "Preparing UFW"
sudo ufw --force enable
sudo ufw status verbose

print_section "Set lm-sensors"
sudo sensors-detect --auto
sudo service kmod start || true

print_section "Remove apps"
for app in "${to_remove[@]}"; do
    if dpkg -s "$app" &>/dev/null; then
        sudo apt-get remove -y "$app"
    fi
done
sudo apt-get autoremove -y && sudo apt-get autoclean -y

print_section "Audit System"
sudo lynis audit system --quick || echo "Warning: Lynis returned non-zero; check /var/log/lynis.log"

print_section "Done - manual steps"
echo "1. Log out and back in so the docker group and pipx PATH take effect."
echo "2. Flameshot as default screenshot (Prt Sc): https://flameshot.org/docs/guide/key-bindings/"
echo "3. Add the SSH key to GitHub: https://github.com/settings/ssh/new"
echo "   Title: $(hostname)"
echo "   Key:   $PUB_KEY"
echo "4. Restart your terminal or run: source ~/.bashrc"
