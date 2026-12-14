# CallRec: serverdagi yozuvlar (/data/recordings) va baza zaxiralarini (/data/backups/db) shu kompyuterga olib keladi.
# Faqat yangi yoki hajmi o'zgargan fayllar olinadi (qo'shib boriladi, hech narsa o'chirilmaydi).
# Har kuni 13:00 da "CallRec backup pull" vazifasi ishga tushiradi (tools\backup-task-install.ps1).
#
# MUHIM: sukut bo'yicha manzil E:\CallRec-backup — u VM bilan BIR XIL SSD'da. Disk buzilishidan himoya uchun
# tashqi disk/NAS ko'rsating:  backup-pull.ps1 -Dest "F:\CallRec-backup"   (yoki vazifani shu parametr bilan qayta o'rnating)
param(
    [string]$Dest = 'E:\CallRec-backup',
    [string]$Server = '192.168.56.10',   # host-only boshqaruv kanali (LAN dagi IP to'qnashuviga bog'liq emas)
    [string]$User = 'server_admin',
    [string]$Key = "$env:USERPROFILE\.ssh\callrec_server"
)
$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = New-Object Text.UTF8Encoding($false) } catch {}  # operator papka nomlari UTF-8
New-Item -ItemType Directory -Force $Dest | Out-Null
$log = Join-Path $Dest 'backup.log'
function Write-Log($m) { $line = "{0:yyyy-MM-dd HH:mm:ss}  {1}" -f (Get-Date), $m; Add-Content -Path $log -Value $line -Encoding UTF8; Write-Host $line }
$opt = @('-i', $Key, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15')
$sshArgs = $opt + "$User@$Server"

try {
    # 1) Serverdagi fayllar ro'yxati: <hajm>\t<yo'l /data ga nisbatan>
    $remote = & ssh @sshArgs "cd /data && find recordings backups/db -type f ! -name '.*' ! -name '*.part' -printf '%s\t%p\n'"
    if ($LASTEXITCODE -ne 0) { throw "serverga ulanib bo'lmadi (ssh kodi $LASTEXITCODE)" }

    # 2) Yo'q yoki hajmi farq qiladigan fayllar
    $need = New-Object System.Collections.Generic.List[string]
    $totalRemote = 0; $bytes = 0; $sizes = @{}
    foreach ($ln in $remote) {
        if (-not $ln) { continue }
        $size, $rel = $ln -split "`t", 2
        $totalRemote++
        $local = Join-Path $Dest ($rel -replace '/', '\')
        if (-not (Test-Path -LiteralPath $local) -or (Get-Item -LiteralPath $local).Length -ne [int64]$size) {
            $need.Add($rel); $bytes += [int64]$size; $sizes[$rel] = [int64]$size
        }
    }
    if ($need.Count -eq 0) { Write-Log "yangi fayl yo'q (serverda $totalRemote ta fayl)"; exit 0 }

    # 3) Ro'yxatni serverga yuborib, tar oqimi bilan bir martada olib kelish (cmd quvuri baytlarni buzmaydi)
    $lst = Join-Path $env:TEMP 'callrec-pull.lst'
    [IO.File]::WriteAllText($lst, (($need -join "`n") + "`n"), (New-Object Text.UTF8Encoding($false)))
    & scp -q @opt $lst "${User}@${Server}:/tmp/callrec-pull.lst"
    if ($LASTEXITCODE -ne 0) { throw "ro'yxat yuborilmadi" }
    $cmd = "ssh -i `"$Key`" -o BatchMode=yes $User@$Server `"tar --format=pax -C /data -cf - -T /tmp/callrec-pull.lst`" | tar -xf - -C `"$Dest`""
    cmd /c $cmd
    if ($LASTEXITCODE -ne 0) { throw "tar oqimida xato (kod $LASTEXITCODE)" }
    & ssh @sshArgs "rm -f /tmp/callrec-pull.lst" | Out-Null
    Remove-Item $lst -ErrorAction SilentlyContinue

    # 4) Tekshiruv: olingan har bir fayl hajmi serverdagidek
    $bad = @($need | Where-Object {
        $lp = Join-Path $Dest ($_ -replace '/', '\')
        -not (Test-Path -LiteralPath $lp) -or (Get-Item -LiteralPath $lp).Length -ne $sizes[$_]
    })
    if ($bad.Count) { throw "$($bad.Count) ta fayl kelmadi yoki hajmi mos emas, masalan: $($bad[0])" }
    Write-Log ("olindi: {0} ta fayl, {1:N1} MB (serverda jami {2} ta)" -f $need.Count, ($bytes / 1MB), $totalRemote)
    exit 0
}
catch {
    Write-Log "XATO: $($_.Exception.Message)"
    exit 1
}

