# Stops what deploy\start_from_pc.ps1 started (the tunnel, the app, and ComfyUI if it started it).
#   powershell -ExecutionPolicy Bypass -File deploy\stop_from_pc.ps1
param([string]$Data = "$env:USERPROFILE\StaticTraceData")
$pids = Join-Path $Data 'running.json'
if (-not (Test-Path $pids)) { Write-Host 'Nothing to stop.'; exit 0 }
$running = Get-Content $pids -Raw | ConvertFrom-Json
foreach ($name in 'tunnel', 'app', 'comfyui') {
  $id = $running.$name
  if (-not $id) { continue }
  try { Stop-Process -Id $id -Force -ErrorAction Stop; Write-Host "Stopped $name." }
  catch { Write-Host "$name was not running." }
}
Remove-Item $pids
Write-Host 'Offline. The public address no longer works.'
