# "CallRec backup pull" vazifasini yaratadi: har kuni 13:00 (kompyuter o'chiq bo'lsa - yoqilganda) backup-pull.ps1.
# Boshqa manzil:  backup-task-install.ps1 -Dest "F:\CallRec-backup"
# O'chirish:      Unregister-ScheduledTask -TaskName 'CallRec backup pull' -Confirm:$false
param([string]$Dest = 'E:\CallRec-backup', [string]$At = '13:00')
$name   = 'CallRec backup pull'
$script = Join-Path $PSScriptRoot 'backup-pull.ps1'
$user   = "$env:USERDOMAIN\$env:USERNAME"
$action   = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`" -Dest `"$Dest`""
$trigger  = New-ScheduledTaskTrigger -Daily -At $At
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
            -RunOnlyIfNetworkAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2)
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal `
    -Description "CallRec: server yozuvlari va baza zaxiralarini $Dest ga olib keladi (tools\backup-pull.ps1)" -Force | Out-Null
Write-Host "Vazifa yaratildi: $name, har kuni $At -> $Dest"
