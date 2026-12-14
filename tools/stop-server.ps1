# CallRec server VM'ni to'g'ri (ACPI) o'chiradi. Kompyuterni o'chirishdan oldin ishga tushirish tavsiya etiladi.
$vb = 'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe'
$vm = 'callrec-server'
function Get-VmState { (& $vb showvminfo $vm --machinereadable | Select-String '^VMState=').ToString().Split('=')[1].Trim('"') }

if ((Get-VmState) -ne 'running') { Write-Host "VM yoniq emas."; exit 0 }
Write-Host "VM o'chirilmoqda (ACPI)..."
& $vb controlvm $vm acpipowerbutton
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep 3
    if ((Get-VmState) -eq 'poweroff') { Write-Host "VM to'g'ri o'chdi."; exit 0 }
}
Write-Host "VM 90 soniyada o'chmadi. Holat: $(Get-VmState)" -ForegroundColor Yellow
exit 1
