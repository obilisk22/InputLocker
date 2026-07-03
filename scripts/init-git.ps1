# Initialize Git and create the first commit (run after installing Git for Windows).
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot\..

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Error @"
Git is not installed or not on PATH.

Install Git for Windows, then open a new terminal and run this script again:
  winget install Git.Git
  # or download from https://git-scm.com/download/win
"@
}

if (-not (Test-Path .git)) {
    git init
    git branch -M main
}

git add .
git status

$hasCommit = git rev-parse HEAD 2>$null
if ($LASTEXITCODE -ne 0) {
    git commit -m @"
Initial commit: InputLock tray app.

Windows tray utility that blocks keyboard and trackpad while keeping a selected USB mouse active.
"@
    Write-Host ""
    Write-Host "Created initial commit on branch main."
} else {
    Write-Host ""
    Write-Host "Repository already has commits. Review 'git status' above and commit manually if needed."
}

Write-Host ""
Write-Host "Next: create a GitHub repo and push:"
Write-Host "  gh repo create InputLock --private --source=. --remote=origin --push"
Write-Host "Or add your remote manually:"
Write-Host "  git remote add origin https://github.com/YOUR_USER/InputLock.git"
Write-Host "  git push -u origin main"
