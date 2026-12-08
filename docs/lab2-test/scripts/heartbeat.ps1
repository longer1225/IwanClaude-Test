<#
.SYNOPSIS
    一键检查 lab2 有没有新消息（GitHub + Linear）。

.DESCRIPTION
    不需要输入任何密码：GitHub 令牌取自 git 凭据管理器（git push 用的那份），
    Linear 令牌取自 ~/.linear_key。输出三段：GitHub 新动静、Linear 他人评论、待办状态。
    只读，不改任何东西。

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File docs\lab2-test\scripts\heartbeat.ps1
#>
[CmdletBinding()]
param(
    [string]$Owner = 'longer1225',
    [string]$Repo  = 'IwanClaude-Test'
)

$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
$env:PYTHONIOENCODING = 'utf-8'

Write-Host ("===== lab2 心跳检查  {0} =====" -f (Get-Date -Format 'yyyy-MM-dd HH:mm')) -ForegroundColor Cyan

# ---------- GitHub ----------
$ghToken = $null
try {
    $fill = "protocol=https`nhost=github.com`n`n" | git credential fill 2>$null
    $line = $fill | Select-String '^password=' | Select-Object -First 1
    if ($line) { $ghToken = ($line.Line -replace '^password=', '') }
} catch { }
if (-not $ghToken) {
    Write-Host 'GitHub：未取到令牌，跳过' -ForegroundColor Yellow
} else {
    $h = @{ Authorization = "Bearer $ghToken"; 'User-Agent' = 'lab2-heartbeat'; Accept = 'application/vnd.github+json' }
    $api = "https://api.github.com/repos/$Owner/$Repo"
    try {
        $pulls  = Invoke-RestMethod -Uri "$api/pulls?state=open&per_page=10"  -Headers $h -TimeoutSec 25
        $issues = Invoke-RestMethod -Uri "$api/issues?state=open&per_page=10" -Headers $h -TimeoutSec 25
        $cmts   = Invoke-RestMethod -Uri "$api/commits?per_page=3"            -Headers $h -TimeoutSec 25
        Write-Host ''
        Write-Host '--- GitHub ---' -ForegroundColor Green
        Write-Host ("  开放 PR: {0} ｜ 开放 issue: {1}" -f @($pulls).Count, @($issues).Count)
        foreach ($c in $cmts) {
            Write-Host ("  最近提交: {0} {1} ({2})" -f $c.sha.Substring(0,7), ($c.commit.message -split "`n")[0], $c.commit.author.date)
        }
        $notif = Invoke-RestMethod -Uri 'https://api.github.com/notifications?all=false&per_page=50' -Headers $h -TimeoutSec 25
        $mine = @($notif | Where-Object { $_.repository.full_name -like "*$Repo" })
        Write-Host ("  本仓库未读通知: {0}" -f $mine.Count)
        foreach ($n in $mine) { Write-Host ("    - [{0}] {1}" -f $n.reason, $n.subject.title) }
    } catch {
        Write-Host ("GitHub 查询失败: {0}" -f $_.Exception.Message) -ForegroundColor Yellow
    }
}

# ---------- Linear ----------
$keyDir = Join-Path $env:USERPROFILE '.linear_key'
$keyFile = $null
if (Test-Path $keyDir -PathType Leaf) { $keyFile = $keyDir }
elseif (Test-Path $keyDir) {
    $keyFile = Get-ChildItem $keyDir -File | Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName
}
if (-not $keyFile) { Write-Host 'Linear：未找到 key，跳过' -ForegroundColor Yellow; return }

$lk = (Get-Content $keyFile -Raw -Encoding UTF8).Trim()
$query = @{ query = 'query { issues(first: 40) { nodes { identifier state { name } updatedAt assignee { name } comments(first: 10) { nodes { body createdAt user { name } } } } } }' } | ConvertTo-Json -Depth 8
try {
    $resp = Invoke-RestMethod -Uri 'https://api.linear.app/graphql' -Method Post -Headers @{ Authorization = $lk; 'Content-Type' = 'application/json' } -Body $query -TimeoutSec 30
} catch {
    Write-Host ("Linear 查询失败: {0}" -f $_.Exception.Message) -ForegroundColor Yellow
    return
}
$nodes = $resp.data.issues.nodes
Write-Host ''
Write-Host '--- Linear ---' -ForegroundColor Green
$mine2 = @($nodes | Where-Object { $_.assignee.name -eq 'Dust和光' })
Write-Host ("  指派给 Dust和光: {0} 条" -f $mine2.Count)
$others = @()
foreach ($i in $nodes) {
    foreach ($c in $i.comments.nodes) {
        if ($c.user.name -ne 'Iwanna') {
            $others += [pscustomobject]@{ id = $i.identifier; who = $c.user.name; at = $c.createdAt; body = $c.body }
        }
    }
}
Write-Host ("  他人评论: {0} 条" -f $others.Count)
foreach ($o in $others) {
    Write-Host ("    - {0} · {1} @ {2}" -f $o.id, $o.who, $o.at) -ForegroundColor Cyan
    Write-Host ("      {0}" -f ($o.body -replace "`r?`n", ' ').Substring(0, [Math]::Min(160, ($o.body -replace "`r?`n", ' ').Length)))
}
$recent = @($nodes | Sort-Object updatedAt -Descending | Select-Object -First 5)
Write-Host '  最近更新 5 条:' 
foreach ($i in $recent) {
    $who = if ($i.assignee) { $i.assignee.name } else { '未指派' }
    Write-Host ("    {0,-7} [{1,-9}] upd={2} 指派={3}" -f $i.identifier, $i.state.name, $i.updatedAt, $who)
}
Write-Host ''
Write-Host '提示：他人评论为 0 且状态未变 = 队友没有新动作。' -ForegroundColor DarkGray
