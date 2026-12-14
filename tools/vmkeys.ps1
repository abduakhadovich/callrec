param([string[]]$Keys, [string]$Shot = "$PSScriptRoot\vm.png")
$vb = "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe"
$map = @{
  tab='0f 8f'; enter='1c 9c'; space='39 b9'; esc='01 81'; bksp='0e 8e'
  down='e0 50 e0 d0'; up='e0 48 e0 c8'; left='e0 4b e0 cb'; right='e0 4d e0 cd'
  stab='2a 0f 8f aa'; home='e0 47 e0 c7'; end='e0 4f e0 cf'
}
foreach ($k in $Keys) {
  if ($k -like 'wait:*') { Start-Sleep -Seconds ([int]$k.Substring(5)); continue }
  if ($k -like 'str:*') { & $vb controlvm callrec-server keyboardputstring $k.Substring(4); Start-Sleep -Milliseconds 300; continue }
  $sc = $map[$k]; if (-not $sc) { throw "unknown key $k" }
  & $vb controlvm callrec-server keyboardputscancode $sc.Split(' ')
  Start-Sleep -Milliseconds 250
}
Start-Sleep -Milliseconds 2000
& $vb controlvm callrec-server screenshotpng $Shot
