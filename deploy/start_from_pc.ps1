# Puts Static Trace online from this PC, for free:
#   1. ComfyUI on the graphics card (free pictures), if it isn't running yet
#   2. the whole system (main.py: sales app, AI pictures, Studio, client links) with
#      the login on everything (STATIC_TRACE_LOGIN=everything: each company sees
#      only its own clients, quotes and price list), on this PC only (127.0.0.1)
#   3. a Cloudflare quick tunnel: a public https address for it
#
#   powershell -ExecutionPolicy Bypass -File deploy\start_from_pc.ps1
#
# The address (https://....trycloudflare.com) changes every time the tunnel
# restarts, so client links sent before a restart stop working. Starting again
# while it is online changes nothing and shows the address.
# Stop everything with deploy\stop_from_pc.ps1.
# Paid engines (OpenAI, Gemini) are switched off unless you add -AllowPaidEngines.
# Their keys come from openai.key and gemini.key in the data folder, each saved by
# you and locked to your Windows account:
#   Read-Host 'Key' -AsSecureString | ConvertFrom-SecureString | Set-Content "$env:USERPROFILE\StaticTraceData\openai.key"
param(
  [int]$Port = 8013,
  [string]$Data = "$env:USERPROFILE\StaticTraceData",
  [string]$Cloudflared = "$env:USERPROFILE\cloudflared\cloudflared.exe",
  [string]$ComfyUI = "$env:USERPROFILE\ComfyUI\ComfyUI_windows_portable",
  [string]$Python = '',  # the app's own (backend\.venv) if it has one, else python
  [switch]$AllowPaidEngines,
  # Only on this PC, to try it out: no tunnel, so nobody else can open it.
  [switch]$LocalOnly,
  # Restart only the app (after an update), keeping the tunnel and its address.
  [switch]$AppOnly,
  # Run it in this window (or the Code tab's launcher) until it is stopped, on this PC
  # only: -LocalOnly that keeps going, instead of starting it hidden and returning.
  [switch]$Foreground
)
$ErrorActionPreference = 'Stop'
if ($Foreground) {
  if ($AppOnly) { throw '-Foreground and -AppOnly do not go together.' }
  $LocalOnly = $true
}
. (Join-Path $PSScriptRoot 'pc_processes.ps1')
$repo = Split-Path -Parent $PSScriptRoot
if (-not $Python) {
  $own = Join-Path $repo 'backend\.venv\Scripts\python.exe'
  $Python = if (Test-Path $own) { $own } else { 'python' }
}
$logs = Join-Path $Data 'logs'
New-Item -ItemType Directory -Force $logs, (Join-Path $Data 'visualizer'), (Join-Path $Data 'office'), (Join-Path $Data 'catalog') | Out-Null
$state = Join-Path $Data 'running.json'
$urlFile = Join-Path $Data 'public_url.txt'
$health = "http://127.0.0.1:$Port/health"
$running = @{ port = $Port }
if (Test-Path $state) {
  try { $old = Get-Content $state -Raw | ConvertFrom-Json; if ($old.comfyui.id) { $running.comfyui = $old.comfyui } } catch { }
}

if (-not $LocalOnly -and -not (Test-Path $Cloudflared)) { throw "cloudflared not found at $Cloudflared" }
$accounts = Join-Path $Data 'accounts.json'
$made = if (Test-Path $accounts) { Get-Content $accounts -Raw -Encoding UTF8 | ConvertFrom-Json }
if (-not $made -or -not @($made.users.PSObject.Properties).Count) {
  # The first time: your company and your login, as the owner of this server.
  Write-Host 'No logins yet, so yours first. You will be the owner of this server.'
  $admin = Join-Path $repo 'backend\visualize_admin.py'
  $env:VISUALIZE_DATA_DIR = $Data
  try {
    do { $company = (Read-Host 'Company name').Trim() } until ($company)
    do { $email = (Read-Host 'Your email, to log in with').Trim() } until ($email -match '^\S+@\S+$')
    do { $you = (Read-Host 'Your name').Trim() } until ($you)
  } catch { throw 'No logins yet, and nobody here to ask. Run this in a window you can type in.' }
  if (-not $made -or -not $made.companies.mine) {
    & $Python $admin add-company mine $company --quota 100
    if ($LASTEXITCODE) { throw 'No company was made. See the message above, then run this again.' }
  }
  & $Python $admin add-user mine $email --name $you --admin
  if (-not $LASTEXITCODE) { & $Python $admin make-owner $email }
  if ($LASTEXITCODE) { throw 'No login was made. See the message above, then run this again.' }
}

# What is already running?
$tunnelUp = @(Get-Ours 'tunnel' $Port).Count -gt 0
if ($AppOnly) {
  if (-not $tunnelUp) { throw 'It is not online: start without -AppOnly.' }
  Stop-Ours 'app' $Port | Out-Null
} elseif ($LocalOnly -and $tunnelUp) {
  throw 'It is online now. Stop it first (deploy\stop_from_pc.ps1) to run it on this PC only.'
} elseif ($tunnelUp -and (Test-Up $health)) {
  Write-Host "Already online at: $(Get-Content $urlFile -ErrorAction SilentlyContinue)/"
  Write-Host 'After an update, restart just the app with -AppOnly. To go offline: deploy\stop_from_pc.ps1'
  exit 0
} else {
  # Left over from an earlier start that broke off, or from a tunnel without its app.
  if ((Stop-Ours 'tunnel' $Port) + (Stop-Ours 'app' $Port) -gt 0) { Write-Host 'Cleared what was left of an earlier start.' }
}
if (Test-Up $health) { throw "Another program answers on port $Port. Close it, or use -Port with another number." }

# 1. ComfyUI (free pictures on the graphics card)
if ($AppOnly) {
  # keep ComfyUI as it is
} elseif (Test-Up 'http://127.0.0.1:8188/system_stats') {
  Write-Host 'ComfyUI is already running.'
} elseif (Test-Path (Join-Path $ComfyUI 'python_embeded\python.exe')) {
  Write-Host 'Starting ComfyUI (takes about a minute)...'
  $c = Start-Process -FilePath (Join-Path $ComfyUI 'python_embeded\python.exe') -WorkingDirectory $ComfyUI -WindowStyle Hidden -PassThru `
    -ArgumentList '-s', 'ComfyUI\main.py', '--windows-standalone-build', '--disable-auto-launch' `
    -RedirectStandardOutput (Join-Path $logs 'comfyui.log') -RedirectStandardError (Join-Path $logs 'comfyui.err.log')
  $running.comfyui = @{ id = $c.Id; started = $c.StartTime.ToString('o') }
} else {
  Write-Warning "ComfyUI not found at ${ComfyUI}. Pictures on the free engine won't work."
}
$running | ConvertTo-Json | Set-Content $state

# 2. The app, the login on everything, only reachable on this PC (the tunnel connects to it).
# Everything it saves is in the data folder, apart from the code: logins and client
# files, quotes and their PDFs and pictures (office), each company's price list (catalog).
$env:VISUALIZE_DATA_DIR = $Data
$env:VISUALIZE_PROJECTS_DIR = Join-Path $Data 'visualizer'
$env:STATIC_TRACE_DATA_DIR = Join-Path $Data 'office'
$env:CATALOG_STORE_DIR = Join-Path $Data 'catalog'
$env:STATIC_TRACE_LOGIN = 'everything'
if ($LocalOnly) { Remove-Item env:VIZ_SECURE_COOKIE -ErrorAction SilentlyContinue } else { $env:VIZ_SECURE_COOKIE = '1' }
Remove-Item env:VIZ_AUTH -ErrorAction SilentlyContinue
$keys = @{ OPENAI_API_KEY = 'openai.key'; GEMINI_API_KEY = 'gemini.key' }
$ours = @()  # set here, so taken out of this window again below
if ($AllowPaidEngines) {
  foreach ($name in $keys.Keys) {
    $saved = Join-Path $Data $keys[$name]
    if ((Test-Path "env:$name") -or -not (Test-Path $saved)) { continue }
    try {
      $lock = (Get-Content $saved -Raw).Trim() | ConvertTo-SecureString
      Set-Item "env:$name" (New-Object Management.Automation.PSCredential 'key', $lock).GetNetworkCredential().Password
      $ours += $name
    } catch { Write-Warning "$saved can't be opened by this Windows account, so that engine stays off." }
  }
  $on = @($keys.Keys | Where-Object { Test-Path "env:$_" } | ForEach-Object { $_ -replace '_API_KEY', '' })
  if ($on.Count) { Write-Host "Paid engines on: $($on -join ', '). What they may spend is on the Credits page." }
  else { Write-Host 'No keys found, so paid engines are off.' }
} else {
  Remove-Item env:OPENAI_API_KEY, env:GEMINI_API_KEY -ErrorAction SilentlyContinue
  Write-Host 'Paid engines are off (start with -AllowPaidEngines to use them).'
}
if ($Foreground) {
  Write-Host "Static Trace on this PC only: http://127.0.0.1:$Port/   (stop it to end; your data: $Data)"
  Push-Location $repo
  try { & $Python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port $Port }
  finally {
    Pop-Location
    foreach ($name in $ours) { Remove-Item "env:$name" -ErrorAction SilentlyContinue }
  }
  exit $LASTEXITCODE
}
Start-Process -FilePath $Python -WorkingDirectory $repo -WindowStyle Hidden `
  -ArgumentList '-m', 'uvicorn', 'main:app', '--app-dir', 'backend', '--host', '127.0.0.1', '--port', $Port, '--proxy-headers', '--forwarded-allow-ips', '127.0.0.1' `
  -RedirectStandardOutput (Join-Path $logs 'app.log') -RedirectStandardError (Join-Path $logs 'app.err.log')
foreach ($name in $ours) { Remove-Item "env:$name" }
foreach ($i in 1..60) { if (Test-Up $health) { break }; Start-Sleep -Milliseconds 500 }
if (-not (Test-Up $health)) {
  Stop-Ours 'app' $Port | Out-Null
  if (-not $AppOnly) { throw "The app did not start, so nothing is online. See $logs\app.err.log" }
  throw "The app did not start, so the public address shows an error until it does. See $logs\app.err.log"
}
Write-Host "App running on http://127.0.0.1:$Port"
if ($LocalOnly) {
  Write-Host "On this PC only: http://127.0.0.1:$Port/"
  Write-Host 'Stop it with: powershell -ExecutionPolicy Bypass -File deploy\stop_from_pc.ps1'
  exit 0
}
if ($AppOnly) {
  Write-Host "App restarted. Same address: $(Get-Content $urlFile -ErrorAction SilentlyContinue)/"
  exit 0
}

# 3. The public address
$tlog = Join-Path $logs 'tunnel.log'
Remove-Item $tlog, $urlFile -ErrorAction SilentlyContinue
Start-Process -FilePath $Cloudflared -WindowStyle Hidden `
  -ArgumentList 'tunnel', '--no-autoupdate', '--url', "http://127.0.0.1:$Port", '--logfile', $tlog
$url = $null
foreach ($i in 1..60) {
  Start-Sleep -Milliseconds 500
  if (Test-Path $tlog) { $m = Select-String -Path $tlog -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' | Select-Object -First 1; if ($m) { $url = $m.Matches[0].Value; break } }
}
if (-not $url) {
  # Not half online: the tunnel could still come up later, with nobody knowing its address.
  Stop-Ours 'tunnel' $Port | Out-Null
  Stop-Ours 'app' $Port | Out-Null
  throw "No public address, so nothing is online. See $tlog"
}
Set-Content $urlFile $url
try { Set-Clipboard $url } catch {}
Write-Host ''
Write-Host "Online at: $url/   (copied)"
Write-Host 'Give this to salespeople with their login. It changes if the PC or the tunnel restarts.'
Write-Host 'Stop it all with: powershell -ExecutionPolicy Bypass -File deploy\stop_from_pc.ps1'
