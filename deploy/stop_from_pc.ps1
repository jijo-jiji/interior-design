# Takes the visualizer offline: the tunnel, the app, and ComfyUI if
# deploy\start_from_pc.ps1 started it. Says "Offline" only when nothing is left.
#   powershell -ExecutionPolicy Bypass -File deploy\stop_from_pc.ps1
param(
  [int]$Port = 0,  # 0: the port it was started on
  [string]$Data = "$env:USERPROFILE\StaticTraceData"
)
. (Join-Path $PSScriptRoot 'pc_processes.ps1')
$state = Join-Path $Data 'running.json'
$old = $null
if (Test-Path $state) { try { $old = Get-Content $state -Raw | ConvertFrom-Json } catch { } }
$ports = if ($Port) { @($Port) } elseif ($old.port) { @($old.port, 8013) | Select-Object -Unique } else { @(8013) }

$stopped = 0
foreach ($p in $ports) {
  foreach ($kind in 'tunnel', 'app') {  # the way in first
    $n = Stop-Ours $kind $p
    if ($n) { Write-Host "Stopped the $kind (port $p)."; $stopped += $n }
  }
}
$comfy = Get-Same $old.comfyui
if ($comfy) { Stop-Process -Id $comfy.Id -Force -ErrorAction SilentlyContinue; Write-Host 'Stopped ComfyUI.'; $stopped++ }

$left = @($ports | Where-Object { @(Get-Ours 'tunnel' $_).Count + @(Get-Ours 'app' $_).Count })
if ($left.Count) {
  Write-Warning "Still running on port $($left -join ', '): close it in Task Manager (cloudflared, python). It may still be online."
  exit 1
}
Remove-Item $state, (Join-Path $Data 'public_url.txt') -ErrorAction SilentlyContinue
if ($stopped) { Write-Host 'Offline. The public address no longer works.' } else { Write-Host 'Nothing was running.' }
