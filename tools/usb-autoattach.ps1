<#
.SYNOPSIS
  Keep a USB device (default: the nRF54L15 DK's SEGGER J-Link) attached to WSL.

.DESCRIPTION
  Registers a per-user Windows scheduled task that runs, hidden, at every logon:
      usbipd attach --wsl --hardware-id <VID:PID> --auto-attach
  usbipd then re-attaches the device to WSL whenever it is (re)plugged.
  No administrator rights are needed. The device must have been shared once
  with (admin):  usbipd bind --busid <x-y>   or   usbipd bind --hardware-id <VID:PID>

  Called by the Makefile:  make usb-autoattach-on | usb-autoattach-off | usb-autoattach-status

.EXAMPLE
  powershell -File usb-autoattach.ps1 -Action Enable -HardwareId 1366:1069
#>
param(
  [ValidateSet('Enable', 'Disable', 'Status')]
  [string]$Action = 'Status',
  [string]$HardwareId = '1366:1069'
)

$ErrorActionPreference = 'Stop'
$TaskName = "usbipd-autoattach-$($HardwareId -replace ':', '-')"

function Get-AttachProcesses {
  Get-CimInstance Win32_Process -Filter "Name='usbipd.exe'" |
    Where-Object { $_.CommandLine -match '--auto-attach' -and $_.CommandLine -match [regex]::Escape($HardwareId) }
}

function Show-Status {
  $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
  if ($task) {
    $info = $task | Get-ScheduledTaskInfo
    Write-Host "Scheduled task '$TaskName': $($task.State) (last run $($info.LastRunTime), result $($info.LastTaskResult))"
  } else {
    Write-Host "Scheduled task '$TaskName': not registered (auto-attach disabled)"
  }
  $procs = @(Get-AttachProcesses)
  Write-Host "usbipd auto-attach processes for ${HardwareId}: $($procs.Count)"
  usbipd list | Select-String -Pattern 'BUSID', $HardwareId | ForEach-Object { Write-Host "  $_" }
}

switch ($Action) {
  'Enable' {
    $usbipd = (Get-Command usbipd.exe).Source
    # conhost --headless runs the console program without opening a window.
    $taskAction = New-ScheduledTaskAction -Execute 'conhost.exe' `
      -Argument "--headless `"$usbipd`" attach --wsl --hardware-id $HardwareId --auto-attach"
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
    $settings = New-ScheduledTaskSettingsSet `
      -ExecutionTimeLimit ([TimeSpan]::Zero) `
      -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
      -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
      -MultipleInstances IgnoreNew
    $principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited

    Register-ScheduledTask -TaskName $TaskName -Action $taskAction -Trigger $trigger `
      -Settings $settings -Principal $principal -Force `
      -Description "Keep USB device $HardwareId attached to WSL (usbipd auto-attach). Remove with: make usb-autoattach-off" | Out-Null

    if (-not (Get-AttachProcesses)) { Start-ScheduledTask -TaskName $TaskName }
    Start-Sleep -Seconds 2
    Write-Host "Enabled: $HardwareId will be attached to WSL automatically (now and at every logon)."
    Show-Status
  }
  'Disable' {
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
      Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
      Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    }
    Get-AttachProcesses | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Write-Host "Disabled: auto-attach for $HardwareId removed. The device stays attached until unplugged"
    Write-Host "or 'usbipd detach --hardware-id $HardwareId'."
    Show-Status
  }
  'Status' { Show-Status }
}
