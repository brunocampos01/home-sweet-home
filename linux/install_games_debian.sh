#!/usr/bin/env bash
set -euo pipefail
# ----------------------------------- #
# Gaming setup (Ubuntu/Debian): Steam, Lutris, Bottles, Wine
# Safe to run again.
# ----------------------------------- #

print_section() {
    echo
    echo "========================================"
    echo "$1"
    echo "========================================"
    echo
}

export DEBIAN_FRONTEND=noninteractive

print_section "Flatpak"
sudo apt-get update
sudo apt-get install -y flatpak gnome-software-plugin-flatpak
flatpak remote-add --if-not-exists flathub https://flathub.org/repo/flathub.flatpakrepo

print_section "GPU info (Nvidia drivers)"
lspci | grep -i -E "vga|3d" || true
if lsmod | grep -q nouveau; then
    echo "The open-source nouveau driver is loaded."
fi
if command -v ubuntu-drivers &>/dev/null; then
    ubuntu-drivers devices || true
    echo "To install the recommended driver: sudo ubuntu-drivers install"
fi

print_section "Platforms (Flatpak): Steam, Lutris, Bottles"
flatpak install -y --noninteractive flathub \
    com.valvesoftware.Steam \
    net.lutris.Lutris \
    com.usebottles.bottles

print_section "Wine (32 + 64 bit)"
sudo dpkg --add-architecture i386
sudo apt-get update
sudo apt-get install -y wine64 wine32 \
    libasound2-plugins:i386 libsdl2-2.0-0:i386 libdbus-1-3:i386 libsqlite3-0:i386

print_section "Done"
echo "Reboot so Flatpak apps show up in the app menu."
echo "Bottles downloads its own Wine runners on first start."
