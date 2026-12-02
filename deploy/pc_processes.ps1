# Finds and stops the app and the tunnel that start_from_pc.ps1 runs. Used by
# start_from_pc.ps1 and stop_from_pc.ps1; does nothing by itself.
#
# They are found by what they run (this app, or a tunnel to it, on this port),
# not by saved process numbers: after a second start or a PC restart those
# numbers are gone or belong to other programs.

# Wrap calls in @(): one result alone has no .Count in Windows PowerShell.
function Get-Ours([string]$Kind, [int]$Port) {
  $what = if ($Kind -eq 'tunnel') { "\btunnel\b.*--url\s+`"?http://127\.0\.0\.1:$Port(?!\d)" }
          else { "\buvicorn\b.*\b(visualize_app|main):app\b.*--port\s+$Port(?!\d)" }
  Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -match $what }
}

# Returns how many were stopped.
function Stop-Ours([string]$Kind, [int]$Port) {
  $found = @(Get-Ours $Kind $Port)
  foreach ($p in $found) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
  foreach ($i in 1..20) { if (@(Get-Ours $Kind $Port).Count -eq 0) { break }; Start-Sleep -Milliseconds 250 }
  $found.Count
}

# A process we started, only if it is still the same one (numbers get reused).
function Get-Same($Saved) {
  if (-not $Saved -or -not $Saved.id) { return $null }
  $p = Get-Process -Id $Saved.id -ErrorAction SilentlyContinue
  if ($p -and $p.StartTime.ToString('o') -eq $Saved.started) { $p }
}

function Test-Up($Url) { try { Invoke-WebRequest $Url -UseBasicParsing -TimeoutSec 2 | Out-Null; $true } catch { $false } }
