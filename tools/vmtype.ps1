param([string]$Text, [switch]$Enter)
# Types text into the VM using PS/2 scancodes (US layout), one key per call pair.
$vb = "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe"
$plain = @{
 '1'=0x02;'2'=0x03;'3'=0x04;'4'=0x05;'5'=0x06;'6'=0x07;'7'=0x08;'8'=0x09;'9'=0x0a;'0'=0x0b;'-'=0x0c;'='=0x0d
 'q'=0x10;'w'=0x11;'e'=0x12;'r'=0x13;'t'=0x14;'y'=0x15;'u'=0x16;'i'=0x17;'o'=0x18;'p'=0x19;'['=0x1a;']'=0x1b
 'a'=0x1e;'s'=0x1f;'d'=0x20;'f'=0x21;'g'=0x22;'h'=0x23;'j'=0x24;'k'=0x25;'l'=0x26;';'=0x27;"'"=0x28;'`'=0x29
 '\'=0x2b;'z'=0x2c;'x'=0x2d;'c'=0x2e;'v'=0x2f;'b'=0x30;'n'=0x31;'m'=0x32;','=0x33;'.'=0x34;'/'=0x35;' '=0x39
}
$shifted = @{
 '!'='1';'@'='2';'#'='3';'$'='4';'%'='5';'^'='6';'&'='7';'*'='8';'('='9';')'='0';'_'='-';'+'='='
 '{'='[';'}'=']';':'=';';'"'="'";'~'='`';'|'='\';'<'=',';'>'='.';'?'='/'
}
$codes = New-Object System.Collections.Generic.List[string]
foreach ($ch in $Text.ToCharArray()) {
  $c = [string]$ch; $shift = $false
  if ($c -cmatch '^[A-Z]$') { $shift = $true; $c = $c.ToLower() }
  elseif ($shifted.ContainsKey($c)) { $shift = $true; $c = $shifted[$c] }
  if (-not $plain.ContainsKey($c)) { throw "no scancode for '$ch'" }
  $sc = $plain[$c]
  if ($shift) { $codes.Add('2a') }
  $codes.Add('{0:x2}' -f $sc); $codes.Add('{0:x2}' -f ($sc -bor 0x80))
  if ($shift) { $codes.Add('aa') }
}
if ($Enter) { $codes.Add('1c'); $codes.Add('9c') }
# send in small chunks so the guest keyboard buffer does not overflow
for ($i = 0; $i -lt $codes.Count; $i += 12) {
  $chunk = $codes.GetRange($i, [Math]::Min(12, $codes.Count - $i))
  & $vb controlvm callrec-server keyboardputscancode $chunk.ToArray()
  Start-Sleep -Milliseconds 120
}
