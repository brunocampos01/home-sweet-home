#Requires -RunAsAdministrator
# ----------------------------------------------------------- #
# Windows bootstrap: Chocolatey + winget apps, PowerShell prompt
# Safe to run again: installed packages are skipped.
#
# Usage (from an Administrator PowerShell):
#   powershell -ExecutionPolicy Bypass -File .\windows\initial_install.ps1
# ----------------------------------------------------------- #

Set-ExecutionPolicy Bypass -Scope Process -Force
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072

$log = "$env:USERPROFILE\initial_install_log.txt"
Start-Transcript -Path $log -Force

function Update-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}

# ==========================
# Chocolatey
# ==========================
if (-not (Get-Command choco -ErrorAction SilentlyContinue)) {
    Write-Host "Installing Chocolatey..."
    Invoke-Expression ((New-Object System.Net.WebClient).DownloadString('https://community.chocolatey.org/install.ps1'))
    Update-Path
}

$packages = @(
    "python",
    "temurin8",
    "maven",
    "7zip.install",
    "foxitreader",
    "curl",
    "vscode",
    "vscode-python",
    "googlechrome",
    "chocolatey-windowsupdate.extension",
    "wsl-ubuntu-2204",
    "git.install",
    "git-lfs",
    "vlc",
    "dotnetfx",
    "ccleaner",
    "microsoft-windows-terminal",
    "jq"
)

# choco skips packages that are already installed (no --force)
choco install $packages --yes --no-progress
Update-Path

# ==========================
# winget
# ==========================
$winget_packages = @(
    "Anthropic.ClaudeCode",
    "GitHub.cli",
    "Microsoft.Teams",
    "JanDeDobbeleer.OhMyPosh"
)

foreach ($pkg in $winget_packages) {
    Write-Host "Installing $pkg via winget..."
    winget install --id $pkg -e --silent --accept-package-agreements --accept-source-agreements
}
Update-Path

# ==========================
# PowerShell prompt: posh-git + Oh My Posh + PSReadLine
# ==========================
Install-PackageProvider -Name NuGet -MinimumVersion 2.8.5.201 -Scope CurrentUser -Force | Out-Null
Set-PSRepository -Name PSGallery -InstallationPolicy Trusted
Install-Module posh-git -Scope CurrentUser -Force
Install-Module PSReadLine -Scope CurrentUser -Force -SkipPublisherCheck

# Oh My Posh v3+ is a winget app, not the old 'oh-my-posh' module (Set-Theme no longer exists)
if (Get-Module -ListAvailable oh-my-posh) {
    Uninstall-Module oh-my-posh -AllVersions -Force
}

$profileLines = @(
    'Import-Module posh-git',
    'oh-my-posh init pwsh --config "$env:POSH_THEMES_PATH\paradox.omp.json" | Invoke-Expression'
)
if (-not (Test-Path $PROFILE.CurrentUserAllHosts)) {
    New-Item -ItemType File -Force -Path $PROFILE.CurrentUserAllHosts | Out-Null
}
$current = Get-Content $PROFILE.CurrentUserAllHosts -ErrorAction SilentlyContinue
foreach ($line in $profileLines) {
    if ($current -notcontains $line) { Add-Content -Path $PROFILE.CurrentUserAllHosts -Value $line }
}

Stop-Transcript
Write-Host ""
Write-Host "Done. Log saved at $log"
Write-Host "Next: open a new terminal, then run: gh auth login"
