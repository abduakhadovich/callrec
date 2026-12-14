# CallRec Client'ni o'chirish. Administrator huquqi kerak - Uninstall.cmd o'zi so'raydi.
# Standart holatda C:\ProgramData\CallRec SAQLANADI (navbatda yuklanmagan yozuvlar bo'lishi mumkin).
#   -Purge  -> u ham o'chiriladi (yuklanmagan yozuvlar bo'lsa rad etadi, -Force bilan majburan)
param([switch]$Purge, [switch]$Force)
$ErrorActionPreference = 'Stop'
$dst = Join-Path $env:ProgramFiles 'CallRec'
$data = Join-Path $env:ProgramData 'CallRec'
$task = 'CallRec Client'

if (Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue) {
    Stop-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $task -Confirm:$false
    Write-Host "Avtoyuklash vazifasi o'chirildi."
}
Get-Process CallRec -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 2
if (Test-Path $dst) { Remove-Item $dst -Recurse -Force; Write-Host "O'chirildi: $dst" }

$pending = @(Get-ChildItem (Join-Path $data 'queue'), (Join-Path $data 'tmp') -File -Recurse -ErrorAction SilentlyContinue |
             Where-Object { $_.DirectoryName -notlike '*rejected*' })
if ($pending.Count) {
    Write-Host "DIQQAT: serverga yuklanmagan $($pending.Count) ta fayl bor: $data\queue" -ForegroundColor Yellow
}
if ($Purge) {
    if ($pending.Count -and -not $Force) { throw "Yuklanmagan yozuvlar bor - ma'lumot papkasi o'chirilmadi (-Force bilan majburan)." }
    if (Test-Path $data) { Remove-Item $data -Recurse -Force; Write-Host "O'chirildi: $data" }
} else {
    Write-Host "Saqlab qolindi: $data (sozlama va navbat). To'liq o'chirish: uninstall.ps1 -Purge"
}
Write-Host "CallRec o'chirildi." -ForegroundColor Green
