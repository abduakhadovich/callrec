# Admin kalitini serverdan olib, ekranga chiqarmasdan clipboard ga qo'yadi.
$key = ssh -i (Join-Path $env:USERPROFILE '.ssh\callrec_server') -o BatchMode=yes server_admin@192.168.56.10 "sudo sed -n 's/^ADMIN_KEY=//p' /opt/callrec/.env"
if ($key) {
  Set-Clipboard -Value $key.Trim()
  Write-Host "Admin kaliti clipboard ga ko'chirildi. Ro'yxatdan o'tish oynasida 'Admin kaliti' maydoniga Ctrl+V bilan qo'ying." -ForegroundColor Green
} else {
  Write-Host "Kalitni olib bo'lmadi." -ForegroundColor Red
}
