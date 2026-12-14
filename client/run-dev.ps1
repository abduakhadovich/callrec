# Sinov uchun: admin kalitini clipboard ga qo'yadi va Client dasturni ishga tushiradi.
& (Join-Path $PSScriptRoot 'copy-admin-key.ps1')
& 'E:\CallRec-dev\venv\Scripts\python.exe' (Join-Path $PSScriptRoot 'callrec_client.py') --console
