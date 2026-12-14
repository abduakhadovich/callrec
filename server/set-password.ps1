# server_admin uchun yangi parol qo'yadi (eski parol kerak emas, SSH kalit orqali).
# Parol faqat shu oynada yoziladi va to'g'ridan-to'g'ri serverga yuboriladi.
$ErrorActionPreference = 'Stop'
$key  = Join-Path $env:USERPROFILE '.ssh\callrec_server'
$user = 'server_admin'
$srv  = '192.168.56.10'   # host-only boshqaruv kanali

function ConvertFrom-Secure([Security.SecureString]$s) {
  $b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
  try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) }
  finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
}

Write-Host ""
Write-Host "Klaviatura ENG holatida bo'lsin. Har bir belgi * bo'lib ko'rinadi." -ForegroundColor Yellow
while ($true) {
  $p1 = ConvertFrom-Secure (Read-Host "Yangi parol" -AsSecureString)
  $p2 = ConvertFrom-Secure (Read-Host "Yana bir marta" -AsSecureString)
  if ($p1.Length -lt 8)        { Write-Host "Kamida 8 belgi bo'lsin." -ForegroundColor Red; continue }
  if ($p1 -match '[^\x21-\x7E]') { Write-Host "Faqat lotin harflari, raqamlar va belgilar (bo'sh joysiz)." -ForegroundColor Red; continue }
  if ($p1 -cne $p2)            { Write-Host "Ikki parol bir xil emas, qaytadan." -ForegroundColor Red; continue }
  break
}

"${user}:$p1" | ssh -i $key -o BatchMode=yes "$user@$srv" "sudo chpasswd && sudo passwd -S $user"
$p1 = $null; $p2 = $null
if ($LASTEXITCODE -eq 0) {
  Write-Host ""
  Write-Host "TAYYOR. VM oynasida kirish:  login: $user   parol: hozir yozganingiz" -ForegroundColor Green
} else {
  Write-Host "Xato: parol o'zgarmadi." -ForegroundColor Red
}
