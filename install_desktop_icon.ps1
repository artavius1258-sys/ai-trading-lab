# Puts an "MNQ Paper Bot" icon on your Windows desktop that opens the
# paper-trading dashboard. Changes nothing else and sends no orders.
$ErrorActionPreference = 'Stop'
$page = Join-Path $PSScriptRoot 'dashboard\index.html'
if (-not (Test-Path -LiteralPath $page)) { throw "Dashboard not found: $page" }

$link = Join-Path ([Environment]::GetFolderPath('Desktop')) 'MNQ Paper Bot.lnk'
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$shortcut.TargetPath = $page
$shortcut.WorkingDirectory = Split-Path -Parent $page
$shortcut.Description = 'MNQ paper trading dashboard (simulation only)'
$shortcut.Save()
Write-Host "Added to your desktop: $link"
