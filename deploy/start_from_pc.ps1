# Puts the visualizer online from this PC, for free:
#   1. ComfyUI on the graphics card (free pictures), if it isn't running yet
#   2. the app, with logins on, on this PC only (127.0.0.1)
#   3. a Cloudflare quick tunnel: a public https address for it
#
#   powershell -ExecutionPolicy Bypass -File deploy\start_from_pc.ps1
#
# The address (https://....trycloudflare.com) changes every time the tunnel
# restarts, so client links sent before a restart stop working.
# Stop everything with deploy\stop_from_pc.ps1.
# Paid engines (OpenAI, Gemini) are switched off unless you add -AllowPaidEngines.
param(
  [int]$Port = 8013,
  [string]$Data = "$env:USERPROFILE\StaticTraceData",
  [string]$Cloudflared = "$env:USERPROFILE\cloudflared\cloudflared.exe",
  [string]$ComfyUI = "$env:USERPROFILE\ComfyUI\ComfyUI_windows_portable",
  [switch]$AllowPaidEngines,
  # Restart only the app (after an update), keeping the tunnel and its address.
  [switch]$AppOnly
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$logs = Join-Path $Data 'logs'
New-Item -ItemType Directory -Force $logs, (Join-Path $Data 'visualizer') | Out-Null
$pids = Join-Path $Data 'running.json'
$running = @{}
if ($AppOnly) {
  if (-not (Test-Path $pids)) { throw 'Nothing is running yet: start without -AppOnly.' }
  $old = Get-Content $pids -Raw | ConvertFrom-Json
  foreach ($p in $old.PSObject.Properties) { $running[$p.Name] = $p.Value }
  if ($running.app) { Stop-Process -Id $running.app -Force -ErrorAction SilentlyContinue; Start-Sleep -Seconds 1 }
}

function Test-Up($url) { try { Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 2 | Out-Null; $true } catch { $false } }

if (-not (Test-Path $Cloudflared)) { throw "cloudflared not found at $Cloudflared" }
if (-not (Test-Path (Join-Path $Data 'accounts.json'))) {
  Write-Warning "No logins yet. Make your company and your own login first, then run this again:"
  Write-Host "  powershell -ExecutionPolicy Bypass -File deploy\admin_from_pc.ps1 add-company mine `"Your company`" --quota 200"
  Write-Host "  powershell -ExecutionPolicy Bypass -File deploy\admin_from_pc.ps1 add-user mine you@example.com --name `"Your name`" --admin"
  exit 1
}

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
  $running.comfyui = $c.Id
} else {
  Write-Warning "ComfyUI not found at ${ComfyUI}. Pictures on the free engine won't work."
}

# 2. The app, logins on, only reachable on this PC (the tunnel connects to it)
$env:VISUALIZE_DATA_DIR = $Data
$env:VISUALIZE_PROJECTS_DIR = Join-Path $Data 'visualizer'
$env:VIZ_SECURE_COOKIE = '1'
Remove-Item env:VIZ_AUTH -ErrorAction SilentlyContinue
if (-not $AllowPaidEngines) {
  Remove-Item env:OPENAI_API_KEY, env:GEMINI_API_KEY -ErrorAction SilentlyContinue
  Write-Host 'Paid engines are off (start with -AllowPaidEngines to use them).'
}
$a = Start-Process -FilePath python -WorkingDirectory $repo -WindowStyle Hidden -PassThru `
  -ArgumentList '-m', 'uvicorn', 'main:app', '--app-dir', 'backend', '--host', '127.0.0.1', '--port', $Port, '--proxy-headers', '--forwarded-allow-ips', '127.0.0.1' `
  -RedirectStandardOutput (Join-Path $logs 'app.log') -RedirectStandardError (Join-Path $logs 'app.err.log')
$running.app = $a.Id
foreach ($i in 1..60) { if (Test-Up "http://127.0.0.1:$Port/health") { break }; Start-Sleep -Milliseconds 500 }
if (-not (Test-Up "http://127.0.0.1:$Port/health")) { $running | ConvertTo-Json | Set-Content $pids; throw "The app did not start. See $logs\app.err.log" }
Write-Host "App running on http://127.0.0.1:$Port"
if ($AppOnly) {
  $running | ConvertTo-Json | Set-Content $pids
  $url = Get-Content (Join-Path $Data 'public_url.txt') -ErrorAction SilentlyContinue
  Write-Host "App restarted. Same address: $url/visualize/"
  exit 0
}

# 3. The public address
$tlog = Join-Path $logs 'tunnel.log'
Remove-Item $tlog -ErrorAction SilentlyContinue
$t = Start-Process -FilePath $Cloudflared -WindowStyle Hidden -PassThru `
  -ArgumentList 'tunnel', '--no-autoupdate', '--url', "http://127.0.0.1:$Port", '--logfile', $tlog
$running.tunnel = $t.Id
$running | ConvertTo-Json | Set-Content $pids
$url = $null
foreach ($i in 1..60) {
  Start-Sleep -Milliseconds 500
  if (Test-Path $tlog) { $m = Select-String -Path $tlog -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' | Select-Object -First 1; if ($m) { $url = $m.Matches[0].Value; break } }
}
if (-not $url) { throw "No public address yet. See $tlog" }
Set-Content (Join-Path $Data 'public_url.txt') $url
try { Set-Clipboard $url } catch {}
Write-Host ''
Write-Host "Online at: $url/visualize/   (copied)"
Write-Host 'Give this to salespeople with their login. It changes if the PC or the tunnel restarts.'
Write-Host 'Stop it all with: powershell -ExecutionPolicy Bypass -File deploy\stop_from_pc.ps1'
