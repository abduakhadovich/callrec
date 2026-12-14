# 4-bosqich: serverni haqiqiy Asterisk ATS ga ulash. AMI paroli yashirin kiritiladi va faqat serverdagi
# /opt/callrec/.env (600, callrec) ga yoziladi — ekranda, buyruq qatorida va bu kompyuterda saqlanmaydi.
#   powershell -ExecutionPolicy Bypass -File tools\set-ami.ps1
#   powershell -ExecutionPolicy Bypass -File tools\set-ami.ps1 -Disable     # AMI ni o'chirish
#
# ATS tomonida (/etc/asterisk/manager.conf) oldindan kerak:
#   [general]  enabled = yes, port = 5038, bindaddr = 0.0.0.0
#   [callrec]  secret = <parol>, deny = 0.0.0.0/0.0.0.0, permit = 192.168.0.250/255.255.255.255,
#              read = call, write = system      (keyin: asterisk -rx "manager reload")
param([switch]$Disable, [string]$AmiHost, [string]$Port, [string]$User)
# (Sinov uchun: $env:CALLREC_AMI_TEST_SECRET berilsa parol so'ralmaydi - faqat soxta AMI bilan ishlatiladi.)
$ErrorActionPreference = 'Stop'
$key = Join-Path $env:USERPROFILE '.ssh\callrec_server'
$srv = 'server_admin@192.168.56.10'

function ConvertFrom-Secure([Security.SecureString]$s) {
    $b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
    try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
}

if ($Disable) {
    $lines = ''
} else {
    $h = if ($AmiHost) { $AmiHost } else { Read-Host "ATS (Asterisk) IP manzili" }
    if ($h -notmatch '^[A-Za-z0-9.-]+$') { throw "manzil noto'g'ri" }
    $p = if ($Port) { $Port } else { Read-Host "AMI porti [5038]" }; if (-not $p) { $p = '5038' }
    if ($p -notmatch '^\d{1,5}$') { throw "port noto'g'ri" }
    $u = if ($User) { $User } else { Read-Host "AMI foydalanuvchisi [callrec]" }; if (-not $u) { $u = 'callrec' }
    if ($u -notmatch '^[A-Za-z0-9._-]+$') { throw "foydalanuvchi nomi noto'g'ri" }
    $s = if ($env:CALLREC_AMI_TEST_SECRET) { $env:CALLREC_AMI_TEST_SECRET } else { ConvertFrom-Secure (Read-Host "AMI paroli (yashirin)" -AsSecureString) }
    if (-not $s -or $s -match '[\r\n]') { throw "parol bo'sh yoki noto'g'ri" }
    $re = if ($AmiHost) { '' } else { Read-Host "Kanal nomidan ichki raqam regex [Enter = ^(?:PJSIP|SIP|IAX2)/(\d{2,6})-]" }
    $lines = "AMI_HOST=$h`nAMI_PORT=$p`nAMI_USER=$u`nAMI_SECRET=$s`n"
    if ($re) { $lines += "AMI_EXT_RE=$re`n" }
    $s = $null
}

# Yangi AMI_ qatorlari stdin orqali yuboriladi; .env zaxiralanadi; eski AMI_ qatorlari almashtiriladi
# Server qismi alohida skript sifatida yuboriladi (PowerShell 5.1 native argumentdagi " belgilarini buzadi).
# Ma'lumot stdin orqali boradi; PowerShell unga BOM va CRLF qo'shadi - skript ularni tozalaydi.
$sh = @'
set -e
umask 077
f=/opt/callrec/.env
cp -a "$f" "$f.bak-ami-$(date +%Y%m%d%H%M%S)"
grep -v '^AMI_' "$f" > /tmp/.callrec-env || true
tr -d '\r' | LC_ALL=C sed '1s/^\xEF\xBB\xBF//' | { grep '^AMI_[A-Z_]*=' || true; } >> /tmp/.callrec-env
install -m 600 -o callrec -g callrec /tmp/.callrec-env "$f"
rm -f /tmp/.callrec-env
systemctl restart callrec
echo "AMI qatorlari: $(grep -c '^AMI_' "$f")"
'@
$tmp = Join-Path $env:TEMP 'callrec-setami.sh'
[IO.File]::WriteAllText($tmp, ($sh -replace "`r`n", "`n"), (New-Object Text.UTF8Encoding($false)))
& scp -q -i $key -o BatchMode=yes $tmp "${srv}:/tmp/callrec-setami.sh"
Remove-Item $tmp
if ($LASTEXITCODE -ne 0) { throw "skript serverga yuborilmadi" }
$lines | ssh -i $key -o BatchMode=yes $srv 'sudo bash /tmp/callrec-setami.sh; rc=$?; rm -f /tmp/callrec-setami.sh; exit $rc'
$rc = $LASTEXITCODE
$lines = $null
if ($rc -ne 0) { throw "serverga yozib bo'lmadi" }

Write-Host "Server qayta ishga tushdi, AMI holati tekshirilmoqda..."
Start-Sleep 8
$st = ssh -i $key -o BatchMode=yes $srv "curl -sk https://127.0.0.1/api/health"
Write-Host $st
if ($Disable) { Write-Host "AMI o'chirildi." -ForegroundColor Yellow }
elseif ($st -match '"connected":true') { Write-Host "TAYYOR: server ATS ga ulandi." -ForegroundColor Green }
else { Write-Host "Ulanmadi. Sababini ko'rish: ssh ... `"sudo journalctl -u callrec -n 20 | grep AMI`"" -ForegroundColor Red }
