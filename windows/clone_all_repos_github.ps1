# ----------------------------------------------------------- #
# Clone (or update) every GitHub repo you own, public and private,
# into %USERPROFILE%\projects, then register them in Orca.
# Needs: git, gh (logged in: gh auth login).
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File .\windows\clone_all_repos_github.ps1
# ----------------------------------------------------------- #

param(
    [string]$GitHubOwner = "brunocampos01",
    [string]$DestDir = "$env:USERPROFILE\projects"
)

# ==========================
# Prerequisites
# ==========================
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    Write-Error "GitHub CLI 'gh' not found. Install it (winget install GitHub.cli), then run: gh auth login"
    exit 1
}
gh auth status *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Error "gh is not logged in. Run: gh auth login"
    exit 1
}

New-Item -ItemType Directory -Force -Path $DestDir | Out-Null
Set-Location $DestDir

# ==========================
# Clone or update
# ==========================
# gh handles paging and private repos; only repos owned by $GitHubOwner
$repos = gh repo list $GitHubOwner --limit 1000 --json name,sshUrl | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or -not $repos) {
    Write-Error "gh repo list failed"
    exit 1
}
Write-Host "Found $($repos.Count) repos owned by $GitHubOwner"
Write-Host ""

$failed = @()
foreach ($repo in $repos) {
    $repoPath = Join-Path $DestDir $repo.name

    if (Test-Path (Join-Path $repoPath ".git")) {
        git -C $repoPath rev-parse --verify -q HEAD *> $null
        if ($LASTEXITCODE -ne 0) {
            Write-Host "Skipping: $($repo.name) (empty repo, no commits yet)"
        }
        else {
            Write-Host "Updating: $($repo.name)"
            git -C $repoPath pull --ff-only
            if ($LASTEXITCODE -ne 0) { $failed += $repo.name }
        }
    }
    elseif (Test-Path $repoPath) {
        Write-Host "Skipping: $($repo.name) (folder exists but is not a git repo)"
        $failed += $repo.name
    }
    else {
        Write-Host "Cloning: $($repo.name)"
        # core.longpaths: allow paths over 260 characters on Windows
        git clone -c core.longpaths=true $repo.sshUrl $repoPath
        if ($LASTEXITCODE -ne 0) { $failed += $repo.name }
    }

    Write-Host "-----------------------------"
}

# ==========================
# Register in Orca
# ==========================
Write-Host ""
Write-Host "===== Registering projects in Orca ====="

$orca = Get-Command orca -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -First 1
if (-not $orca) {
    $fallback = Join-Path $env:LOCALAPPDATA "Programs\orca\resources\bin\orca.cmd"
    if (Test-Path $fallback) { $orca = $fallback }
}

if (-not $orca) {
    Write-Host "Orca CLI not found. Skipping."
}
else {
    function Format-RepoPath($p) { $p.Replace('\', '/').TrimEnd('/').ToLower() }

    $registered = @{}
    $listJson = & $orca repo list --json 2>$null | Out-String
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Orca is not running (start it with 'orca open'). Skipping."
    }
    else {
        foreach ($r in ($listJson | ConvertFrom-Json).result.repos) {
            $registered[(Format-RepoPath $r.path)] = $true
        }

        # -PathType Container skips git worktrees, where .git is a file
        Get-ChildItem -Path $DestDir -Directory |
            Where-Object { Test-Path (Join-Path $_.FullName ".git") -PathType Container } |
            ForEach-Object {
                if ($registered.ContainsKey((Format-RepoPath $_.FullName))) {
                    Write-Host "Already in Orca: $($_.Name)"
                }
                else {
                    Write-Host "Adding to Orca: $($_.Name)"
                    & $orca repo add --path $_.FullName --kind git | Out-Null
                    if ($LASTEXITCODE -ne 0) { Write-Host "  Failed to add $($_.Name)" }
                }
            }
    }
}

Write-Host ""
if ($failed.Count -gt 0) {
    Write-Host "Done, with problems in: $($failed -join ', ')"
    Write-Host "Check them by hand (local changes, diverged branches, or file names Windows cannot create)."
    exit 1
}
Write-Host "Done."
