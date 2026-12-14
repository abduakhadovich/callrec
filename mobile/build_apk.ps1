# APK ni yig'ish: .\build_apk.ps1  -> ..\dist\CallRec-mobile-<versiya>-debug.apk
$ErrorActionPreference = 'Stop'
$root = if ($env:ANDROID_TOOLS) { $env:ANDROID_TOOLS } else { Join-Path $env:USERPROFILE 'Android' }
$env:JAVA_HOME = "$root\jdk17"
$env:ANDROID_HOME = "$root\sdk"
$env:Path = "$root\jdk17\bin;$env:Path"
Push-Location $PSScriptRoot
try {
    & "$root\gradle-8.9\bin\gradle.bat" --no-daemon -q assembleDebug
    if ($LASTEXITCODE -ne 0) { throw "Gradle xato bilan tugadi ($LASTEXITCODE)" }
    $ver = (Select-String -Path app\build.gradle.kts -Pattern 'versionName = "(.+)"').Matches[0].Groups[1].Value
    New-Item -ItemType Directory -Force ..\dist | Out-Null
    $out = "..\dist\CallRec-mobile-$ver-debug.apk"
    Copy-Item app\build\outputs\apk\debug\app-debug.apk $out -Force
    "Tayyor: $((Resolve-Path $out).Path)"
} finally { Pop-Location }
