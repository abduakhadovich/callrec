# Python 3.11.9 ni faqat joriy foydalanuvchi uchun jim o'rnatadi (admin kerak emas).
$exe = 'E:\CallRec-dev\downloads\python-3.11.9-amd64.exe'
Write-Host "Python o'rnatilmoqda (1-2 daqiqa)..."
Start-Process -Wait -FilePath $exe -ArgumentList '/quiet', 'InstallAllUsers=0', 'PrependPath=0', 'Include_launcher=0', 'Include_test=0', 'Include_doc=0', 'Shortcuts=0', 'AssociateFiles=0'
$py = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'
if (Test-Path $py) {
  & $py -c "import sys, tkinter; print('OK', sys.version.split()[0], 'tk', tkinter.TkVersion)"
  Write-Host 'PYTHON-INSTALL-DONE' -ForegroundColor Green
} else {
  Write-Host 'PYTHON-INSTALL-FAILED' -ForegroundColor Red
}
