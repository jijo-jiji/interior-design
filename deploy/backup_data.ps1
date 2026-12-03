# A copy of Static Trace's data (clients, photos, AI pictures, designs, quotes,
# logins) as one dated zip a day, the last 30 kept.
#
#   powershell -ExecutionPolicy Bypass -File deploy\backup_data.ps1             # back up now
#   powershell -ExecutionPolicy Bypass -File deploy\backup_data.ps1 -Install    # every day, by itself
#   powershell -ExecutionPolicy Bypass -File deploy\backup_data.ps1 -Uninstall  # stop doing it daily
#
# The zips go to StaticTraceBackups next to the data: that saves you from a
# deleted client or a bad update, NOT from this PC's disk dying. For that, give a
# second place on another disk or a synced cloud folder (-CopyTo E:\Backups, say);
# -Install remembers it.
# Left out: the logs, and the *.key files (the login secret and the paid engines'
# keys, locked to this Windows account, so useless anywhere else).
# To restore: stop the app (deploy\stop_from_pc.ps1), unzip over the data folder,
# start it again. Everyone logs in again (a new login secret is made).
param(
  [string]$Data = "$env:USERPROFILE\StaticTraceData",
  [string]$To = "$env:USERPROFILE\StaticTraceBackups",
  [string]$CopyTo = '',
  [int]$Keep = 30,
  [switch]$Install,
  [switch]$Uninstall
)
$ErrorActionPreference = 'Stop'
$task = 'Static Trace daily backup'

if ($Uninstall) {
  Unregister-ScheduledTask -TaskName $task -Confirm:$false -ErrorAction SilentlyContinue
  Write-Host "The daily backup is off. Zips already made stay in $To."
  return
}
if ($Install) {
  $args_ = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSCommandPath`" -Data `"$Data`" -To `"$To`" -Keep $Keep"
  if ($CopyTo) { $args_ += " -CopyTo `"$CopyTo`"" }
  $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $args_
  $trigger = New-ScheduledTaskTrigger -Daily -At '1:00pm'
  # Runs later if the PC was off at 1 pm; only while this user is logged in (no password stored).
  $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1)
  Register-ScheduledTask -TaskName $task -Action $action -Trigger $trigger -Settings $settings `
    -Description 'Zips the Static Trace data folder once a day (deploy\backup_data.ps1).' -Force | Out-Null
  Write-Host "Daily backup on: every day at 1 pm (or when the PC is next on), into $To$(if ($CopyTo) { " and $CopyTo" })."
  Write-Host 'Making the first one now...'
}

if (-not (Test-Path $Data)) { throw "No data folder at $Data." }
New-Item -ItemType Directory -Force $To | Out-Null
$stamp = Get-Date -Format 'yyyy-MM-dd_HHmm'
$zip = Join-Path $To "StaticTraceData_$stamp.zip"
$log = Join-Path $To 'backup.log'
# Copy first (robocopy reads files the app has open), then zip the copy.
$stage = Join-Path ([IO.Path]::GetTempPath()) "StaticTraceBackup_$stamp"
try {
  robocopy $Data $stage /E /XD logs /XF *.key *.tmp /R:2 /W:2 /NFL /NDL /NJH /NJS /NP | Out-Null
  if ($LASTEXITCODE -ge 8) { throw "Copying the data failed (robocopy $LASTEXITCODE)." }
  Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $zip -Force
  $mb = [math]::Round((Get-Item $zip).Length / 1MB, 1)
  $copied = ''
  if ($CopyTo) {
    New-Item -ItemType Directory -Force $CopyTo | Out-Null
    Copy-Item $zip $CopyTo -Force
    Get-ChildItem $CopyTo -Filter 'StaticTraceData_*.zip' | Sort-Object Name -Descending | Select-Object -Skip $Keep | Remove-Item -Force
    $copied = " and $CopyTo"
  }
  Get-ChildItem $To -Filter 'StaticTraceData_*.zip' | Sort-Object Name -Descending | Select-Object -Skip $Keep | Remove-Item -Force
  "$(Get-Date -Format s)  ok  $zip ($mb MB)$copied" | Add-Content $log
  Write-Host "Backed up: $zip ($mb MB)$copied"
} catch {
  "$(Get-Date -Format s)  FAILED  $($_.Exception.Message)" | Add-Content $log
  throw
} finally {
  Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
}
