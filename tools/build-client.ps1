# 9-bosqich: Client o'rnatish paketini yig'ish (PyInstaller, Inno Setup'siz).
#   powershell -ExecutionPolicy Bypass -File tools\build-client.ps1
# Natija: CallRec\dist\CallRec-Setup-<versiya>\ (Install.cmd, Uninstall.cmd, app\) va shu nomli .zip
# Operator kompyuterida: zip'ni oching -> Install.cmd (admin) -> birinchi ishga tushishda ro'yxatdan o'tish.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$py = 'E:\CallRec-dev\venv\Scripts\python.exe'
$ffmpeg = 'C:\ProgramData\CallRec\bin\ffmpeg.exe'   # gyan.dev essentials (downloads\ffmpeg.zip dan)
$client = Join-Path $root 'client\callrec_client.py'
$work = 'E:\CallRec-dev\build'
$dist = Join-Path $root 'dist'

$ver = (Select-String -Path $client -Pattern '^VERSION = "([\d.]+)"').Matches[0].Groups[1].Value
if (-not $ver) { throw "VERSION topilmadi" }
$v4 = (($ver.Split('.') + @('0', '0', '0', '0'))[0..3]) -join ', '
Write-Host "CallRec client $ver yig'ilmoqda..."

New-Item -ItemType Directory -Force $work | Out-Null
# ikonka (tizim panelidagi bilan bir xil) va Windows versiya ma'lumoti
& $py -c "import sys; sys.path.insert(0, r'$root\client'); import callrec_client as c; c.make_icon((40,160,70,255)).save(r'$work\callrec.ico', sizes=[(16,16),(32,32),(48,48),(64,64)])"
if ($LASTEXITCODE) { throw "ikonka yaratilmadi" }
@"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($v4), prodvers=($v4)),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('CompanyName', 'CallRec'),
    StringStruct('FileDescription', 'CallRec - operator qongiroqlarini yozish'),
    StringStruct('FileVersion', '$ver'),
    StringStruct('ProductName', 'CallRec Client'),
    StringStruct('ProductVersion', '$ver'),
    StringStruct('OriginalFilename', 'CallRec.exe')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])]
)
"@ | Set-Content "$work\version.txt" -Encoding utf8

# onedir: tez ishga tushadi, antivirus kamroq shubhalanadi (onefile har safar %TEMP% ga ochadi)
& $py -m PyInstaller --noconfirm --clean --log-level WARN --noconsole --onedir --name CallRec `
    --icon "$work\callrec.ico" --version-file "$work\version.txt" `
    --collect-data soundcard --collect-data _soundfile_data --hidden-import pystray._win32 `
    --distpath "$work\dist" --workpath "$work\tmp" --specpath $work $client
if ($LASTEXITCODE) { throw "PyInstaller xato" }

$pkg = Join-Path $dist "CallRec-Setup-$ver"
if (Test-Path $pkg) { Remove-Item $pkg -Recurse -Force }
New-Item -ItemType Directory -Force $pkg | Out-Null
Copy-Item "$work\dist\CallRec" (Join-Path $pkg 'app') -Recurse
Copy-Item $ffmpeg (Join-Path $pkg 'app\ffmpeg.exe')
foreach ($f in 'install.ps1', 'uninstall.ps1', 'Install.cmd', 'Uninstall.cmd') {
    $t = [IO.File]::ReadAllText((Join-Path $root "client\installer\$f"))
    if ($t -match '[^\x00-\x7F]') { throw "$f da ASCII bo'lmagan belgi bor (PowerShell 5.1 noto'g'ri o'qiydi)" }
    [IO.File]::WriteAllText((Join-Path $pkg $f), ($t -replace "`r?`n", "`r`n"), (New-Object Text.ASCIIEncoding))
}
@"
CallRec Client $ver - o'rnatish
================================
1. Install.cmd ni ishga tushiring (administrator huquqi so'raladi).
2. Dastur C:\Program Files\CallRec ga o'rnatiladi va har bir foydalanuvchi
   Windows'ga kirganda o'zi ishga tushadi (yopilsa 5 daqiqada qayta yonadi).
3. Birinchi ishga tushishda ro'yxatdan o'tish oynasi chiqadi: F.I.Sh., ichki raqam
   va admin kaliti kiritiladi. Server: https://192.168.0.250
4. Soat yonidagi doira: yashil - ulangan, qizil - yozilmoqda, kulrang - aloqa yo'q.
Yangilash: yangi paketning Install.cmd sini ishga tushirish (sozlama saqlanadi).
O'chirish: Uninstall.cmd (yuklanmagan yozuvlar C:\ProgramData\CallRec da qoladi).
"@ | Set-Content (Join-Path $pkg "O'QING.txt") -Encoding utf8

$zip = "$pkg.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path "$pkg\*" -DestinationPath $zip -CompressionLevel Optimal
$mb = [math]::Round((Get-Item $zip).Length / 1MB, 1)
Write-Host "TAYYOR: $zip ($mb MB)" -ForegroundColor Green
