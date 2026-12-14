# CallRec Client o'rnatuvchisi (9-bosqich). Administrator huquqi kerak - Install.cmd o'zi so'raydi.
#   - dastur:     C:\Program Files\CallRec  (CallRec.exe + ffmpeg.exe)
#   - ma'lumot:   C:\ProgramData\CallRec    (sozlama, navbat, jurnal; foydalanuvchilarga yozish huquqi)
#   - avtoyuklash: "CallRec Client" vazifasi - har qanday foydalanuvchi kirganda va keyin har 5 daqiqada
#     (dastur yopilib/o'ldirilib qolsa qayta yoqiladi; ikkinchi nusxa ochilmaydi)
# Qayta ishga tushirish = yangilash: eski versiya to'xtatiladi, sozlama va navbat saqlanadi.
param([switch]$NoStart)
$ErrorActionPreference = 'Stop'
$src = Join-Path $PSScriptRoot 'app'
$dst = Join-Path $env:ProgramFiles 'CallRec'
$data = Join-Path $env:ProgramData 'CallRec'
$task = 'CallRec Client'

$id = [Security.Principal.WindowsIdentity]::GetCurrent()
if (-not (New-Object Security.Principal.WindowsPrincipal $id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Administrator sifatida ishga tushiring (Install.cmd ni ishlating)."
}
if (-not (Test-Path (Join-Path $src 'CallRec.exe'))) { throw "app\CallRec.exe topilmadi" }

Write-Host "1/4 Eski versiya to'xtatilmoqda..."
if (Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue) {
    Stop-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $task -Confirm:$false
}
Get-Process CallRec -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 2
# Diqqat: yozuv paytida to'xtatilsa, WAV keyingi ishga tushishda tiklanadi (client buni o'zi qiladi)

Write-Host "2/4 Fayllar nusxalanmoqda: $dst"
if (Test-Path $dst) { Remove-Item $dst -Recurse -Force }
Copy-Item $src $dst -Recurse
# Program Files: foydalanuvchilar faqat o'qiydi (standart huquqlar meros qilinadi)

Write-Host "3/4 Ma'lumot papkasi: $data"
New-Item -ItemType Directory -Force $data | Out-Null
$acl = Get-Acl $data
$users = New-Object Security.Principal.SecurityIdentifier 'S-1-5-32-545'   # BUILTIN\Users (tildan mustaqil)
$rule = New-Object Security.AccessControl.FileSystemAccessRule($users, 'Modify', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
$acl.AddAccessRule($rule)
Set-Acl $data $acl
# Avvalgi (dev) o'rnatishdan qolgan ffmpeg kerak emas - dastur papkasidagisi ishlatiladi

Write-Host "4/4 Avtoyuklash vazifasi: $task"
$exe = Join-Path $dst 'CallRec.exe'
$action = New-ScheduledTaskAction -Execute $exe -WorkingDirectory $dst
$trig = New-ScheduledTaskTrigger -AtLogOn
$trig.Repetition = (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5)).Repetition
$principal = New-ScheduledTaskPrincipal -GroupId 'S-1-5-32-545' -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
Register-ScheduledTask -TaskName $task -Action $action -Trigger $trig -Principal $principal -Settings $settings `
    -Description "CallRec: operator qo'ng'iroqlarini yozish (o'rnatuvchi yaratgan)" | Out-Null

$ver = (Get-Item $exe).VersionInfo.ProductVersion
Write-Host "O'rnatildi: CallRec $ver" -ForegroundColor Green
if (-not $NoStart) {
    Start-ScheduledTask -TaskName $task
    Write-Host "Dastur ishga tushirildi. Birinchi marta ro'yxatdan o'tish oynasi chiqadi (admin kaliti kerak)."
}
