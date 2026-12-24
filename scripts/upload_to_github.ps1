<#
.SYNOPSIS
    One-click script to initialize Git and push this open-source project to GitHub.
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\upload_to_github.ps1 -RepoUrl "https://github.com/YOUR_NAME/econ-mgmt-paper-digest.git"
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$RepoUrl,
    [string]$Branch = "main",
    [string]$CommitMessage = "feat: initial release of Econ, Finance & Management Top Journal Digest"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host "[ERROR] 未检测到 git，请先安装：winget install Git.Git" -ForegroundColor Red
    exit 1
}

# Safety check: refuse to proceed if .env exists in this open-source folder
if (Test-Path ".env") {
    Write-Host "[ERROR] 检测到当前目录存在 .env 文件！为防止泄露密码，请先删除或移走 .env 再上传。" -ForegroundColor Red
    exit 1
}

if (-not (Test-Path ".git")) {
    git init
}

git branch -M $Branch
git add .

# Double-check staged files never contain .env
$staged = git diff --cached --name-only
if ($staged -match "(^|/)\.env$") {
    Write-Host "[ERROR] .env 被意外暂存，已中止上传！" -ForegroundColor Red
    git reset
    exit 1
}

git commit -m $CommitMessage

if ((git remote) -contains "origin") {
    git remote set-url origin $RepoUrl
} else {
    git remote add origin $RepoUrl
}

git push -u origin $Branch
Write-Host "`n[OK] 上传完成！请打开你的 GitHub 仓库 → Settings → Secrets and variables → Actions 配置：" -ForegroundColor Green
Write-Host "  - RECIPIENT_EMAIL : 收件邮箱"
Write-Host "  - SMTP_USER       : 发件邮箱（如 Gmail）"
Write-Host "  - SMTP_PASSWORD   : 16 位应用专用密码 / SMTP 授权码"
