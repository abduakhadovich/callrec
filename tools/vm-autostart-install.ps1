# Windows'ga kirilganda (shu foydalanuvchi) CallRec server VM'ni avtomatik yoqadigan vazifani yaratadi.
# O'chirish: tools\vm-autostart-remove.ps1
$name   = 'CallRec server VM autostart'
$script = Join-Path $PSScriptRoot 'start-server.ps1'
$user   = "$env:USERDOMAIN\$env:USERNAME"

$action   = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`""
$trigger  = New-ScheduledTaskTrigger -AtLogOn -User $user
$trigger.Delay = 'PT30S'   # tarmoq tayyor bo'lishi uchun 30 soniya kutadi
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 10)
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal `
    -Description 'CallRec: VirtualBox callrec-server VM ni fon rejimida yoqadi (tools\start-server.ps1)' -Force | Out-Null
Write-Host "Vazifa yaratildi: $name"
Write-Host "Skript: $script"
