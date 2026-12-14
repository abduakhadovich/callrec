# CallRec server VM'ni fon rejimida yoqadi (yoniq bo'lsa hech narsa qilmaydi).
# Windows'ga kirilganda "CallRec server VM autostart" vazifasi shu skriptni ishga tushiradi.
$ErrorActionPreference = 'Continue'
$vb  = 'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe'
$vm  = 'callrec-server'
$log = Join-Path $env:LOCALAPPDATA 'CallRec-vm.log'
function Write-Log($m) { "{0:yyyy-MM-dd HH:mm:ss}  {1}" -f (Get-Date), $m | Add-Content -Path $log -Encoding UTF8 }

$LanIp  = '192.168.0.250'       # operatorlar ulanadigan manzil
$VmMac  = '08-00-27-16-5f-44'   # VM NIC1 MAC (ARP bilan solishtirish uchun)

function Test-Lan {
    # LAN manzil javob beradimi va ARP bo'yicha aynan bizning VM mi (IP to'qnashuvini aniqlash)
    $ok  = Test-NetConnection $LanIp -Port 443 -InformationLevel Quiet -WarningAction SilentlyContinue
    $mac = (arp -a | Select-String ("\s" + [regex]::Escape($LanIp) + "\s") | ForEach-Object { ($_.Line.Trim() -split '\s+')[1] }) | Select-Object -First 1
    if ($mac -and $mac -ne $VmMac) { return "IP TO'QNASHUVI: $LanIp boshqa qurilmada (MAC $mac)" }
    if ($ok) { return "LAN $LanIp`:443 javob beradi" }
    return "LAN $LanIp`:443 JAVOB BERMAYAPTI"
}

$state = (& $vb showvminfo $vm --machinereadable | Select-String '^VMState=').ToString().Split('=')[1].Trim('"')
if ($state -eq 'running') { Write-Log ("VM allaqachon yoniq. " + (Test-Lan)); exit 0 }
Write-Log "VM holati: $state -> yoqilmoqda"
$out = (& $vb startvm $vm --type headless 2>&1 | Out-String).Trim()
$code = $LASTEXITCODE
Write-Log "startvm: $out"
if ($code -ne 0) { Write-Log "XATO: startvm kodi $code"; exit 1 }

# Server javob berishini kutish (3 daqiqagacha)
for ($i = 0; $i -lt 36; $i++) {
    Start-Sleep 5
    if (Test-Connection 192.168.56.10 -Count 1 -Quiet) {
        Start-Sleep 10   # nginx/uvicorn ishga tushishi uchun
        Write-Log ("Server yondi (192.168.56.10). " + (Test-Lan)); exit 0
    }
}
Write-Log "OGOHLANTIRISH: VM yoqildi, lekin 192.168.56.10 javob bermadi"
exit 0
