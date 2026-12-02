# The login tool (visualize_admin.py) for the app run from this PC, pointed at its data folder.
#   powershell -ExecutionPolicy Bypass -File deploy\admin_from_pc.ps1 add-company mine "Your company" --quota 200
#   powershell -ExecutionPolicy Bypass -File deploy\admin_from_pc.ps1 add-user mine you@example.com --name "Your name" --admin
#   powershell -ExecutionPolicy Bypass -File deploy\admin_from_pc.ps1 list
# add-user and password ask you to type the password (it is never shown or saved in plain text).
$Data = "$env:USERPROFILE\StaticTraceData"
New-Item -ItemType Directory -Force (Join-Path $Data 'visualizer') | Out-Null
$env:VISUALIZE_DATA_DIR = $Data
$env:VISUALIZE_PROJECTS_DIR = Join-Path $Data 'visualizer'
$repo = Split-Path -Parent $PSScriptRoot
$own = Join-Path $repo 'backend\.venv\Scripts\python.exe'
$python = if (Test-Path $own) { $own } else { 'python' }
& $python (Join-Path $repo 'backend\visualize_admin.py') @args
