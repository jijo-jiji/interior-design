# Packs Static Trace for the server: the committed code, the AI model files and
# the sales app's browser build (neither kept in git). Client data, accounts and
# the office's quotes are never included.
#   powershell -File deploy\make_bundle.ps1
# Makes static-trace-bundle.tgz in the repo folder; copy it to the server with scp.
# Build the sales app first (tool\build_web.ps1), or the server has none at /sales/.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$tar = Join-Path $env:SystemRoot 'System32\tar.exe'  # Windows' own tar, not Git's
$stage = Join-Path $env:TEMP "viz-bundle-$PID"
New-Item -ItemType Directory -Force $stage | Out-Null
try {
  # assets/catalog: the starting price list (backend/catalog.py reads it; without it quotes have no prices)
  git archive --format=tar -o "$stage\code.tar" HEAD backend deploy assets/catalog
  & $tar -xf "$stage\code.tar" -C $stage
  Remove-Item "$stage\code.tar"
  $models = Join-Path $root 'backend\models'
  foreach ($m in 'wall_segment.onnx', 'sam2') {
    if (Test-Path "$models\$m") { Copy-Item -Recurse -Force "$models\$m" "$stage\backend\models\" }
    else { Write-Warning "Missing backend\models\$m - the automatic cabinet outline will be off on the server." }
  }
  $sales = Join-Path $root 'backend\static\sales\index.html'
  if (Test-Path $sales) { Copy-Item -Recurse -Force (Join-Path $root 'backend\static\sales') "$stage\backend\static\" }
  else { Write-Warning 'No sales app build (backend\static\sales): run tool\build_web.ps1 first, or /sales/ is empty on the server.' }
  # No client data, and none of the office's quotes: online, each company starts with its own.
  Remove-Item -Recurse -Force "$stage\backend\data", "$stage\backend\projects_db.json" -ErrorAction SilentlyContinue
  & $tar -czf static-trace-bundle.tgz -C $stage backend deploy assets
  $mb = [math]::Round((Get-Item static-trace-bundle.tgz).Length / 1MB)
  Write-Host "Made static-trace-bundle.tgz ($mb MB)"
} finally {
  Remove-Item -Recurse -Force $stage
}
