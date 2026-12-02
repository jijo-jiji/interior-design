# Packs the visualizer for the server: the committed code plus the AI model
# files (not kept in git). Client data and accounts are never included.
#   powershell -File deploy\make_bundle.ps1
# Makes visualizer-bundle.tgz in the repo folder; copy it to the server with scp.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$tar = Join-Path $env:SystemRoot 'System32\tar.exe'  # Windows' own tar, not Git's
$stage = Join-Path $env:TEMP "viz-bundle-$PID"
New-Item -ItemType Directory -Force $stage | Out-Null
try {
  git archive --format=tar -o "$stage\code.tar" HEAD backend deploy
  & $tar -xf "$stage\code.tar" -C $stage
  Remove-Item "$stage\code.tar"
  $models = Join-Path $root 'backend\models'
  foreach ($m in 'wall_segment.onnx', 'sam2') {
    if (Test-Path "$models\$m") { Copy-Item -Recurse -Force "$models\$m" "$stage\backend\models\" }
    else { Write-Warning "Missing backend\models\$m - the automatic cabinet outline will be off on the server." }
  }
  # The online server is the visualizer only: no client data, and none of the office's quotes.
  Remove-Item -Recurse -Force "$stage\backend\data", "$stage\backend\projects_db.json" -ErrorAction SilentlyContinue
  & $tar -czf visualizer-bundle.tgz -C $stage backend deploy
  $mb = [math]::Round((Get-Item visualizer-bundle.tgz).Length / 1MB)
  Write-Host "Made visualizer-bundle.tgz ($mb MB)"
} finally {
  Remove-Item -Recurse -Force $stage
}
