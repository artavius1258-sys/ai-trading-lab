# Reads the MNQ last price from an open Excel sheet and writes 1-minute bars
# to bars.jsonl for the signal feed. Read-only: it never sends an order.
# Run with Windows PowerShell (powershell.exe), with the workbook already open.
#   -Cell  the cell that shows the live MNQ last price, for example B2
param(
    [Parameter(Mandatory = $true)][string]$Cell,
    [string]$Sheet = 'Sheet1'
)
$ErrorActionPreference = 'Stop'
$excel = [Runtime.InteropServices.Marshal]::GetActiveObject('Excel.Application')
$range = $excel.ActiveWorkbook.Worksheets.Item($Sheet).Range($Cell)
$out = Join-Path $PSScriptRoot 'bars.jsonl'

$minute = $null; $bar = $null; $changes = 0; $last = $null
$partial = $true   # the first minute is incomplete, so it is not written

Write-Host "Reading $Sheet!$Cell. Press Ctrl+C to stop."
while ($true) {
    $now = [DateTime]::UtcNow
    $current = $now.AddTicks(-($now.Ticks % [TimeSpan]::TicksPerMinute))

    if ($null -ne $minute -and $current -ne $minute) {
        # A price that never moved may mean a frozen feed, so skip that minute.
        if ($bar -and -not $partial -and $changes -gt 0) {
            $line = $bar | ConvertTo-Json -Compress
            [IO.File]::AppendAllText($out, $line + "`n")
            Write-Host $line
        } elseif (-not $partial) {
            Write-Warning 'No price movement or no data; minute skipped.'
        }
        $partial = $false; $bar = $null; $changes = 0
    }
    $minute = $current

    try { $price = $range.Value2 } catch { $price = $null }   # Excel busy
    if ($price -is [double] -and $price -gt 0) {
        if ($null -ne $last -and $price -ne $last) { $changes++ }
        $last = $price
        if (-not $bar) {
            $bar = [ordered]@{
                time = $minute.ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", [Globalization.CultureInfo]::InvariantCulture)
                open = $price; high = $price; low = $price; close = $price
            }
        } else {
            if ($price -gt $bar.high) { $bar.high = $price }
            if ($price -lt $bar.low) { $bar.low = $price }
            $bar.close = $price
        }
    }
    Start-Sleep -Milliseconds 250
}
