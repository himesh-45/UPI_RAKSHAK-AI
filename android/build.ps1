# Builds android/build/upi-rakshak.apk with the tools that come with Android Studio.
# Usage (from the repo root):  powershell -File android\build.ps1
$ErrorActionPreference = "Stop"
$root  = Split-Path -Parent $MyInvocation.MyCommand.Path
$sdk   = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { "$env:LOCALAPPDATA\Android\Sdk" }
$jbr   = "$env:ProgramFiles\Android\Android Studio\jbr\bin"
$env:JAVA_HOME = Split-Path -Parent $jbr   # the Android tools need Java
$bt    = (Get-ChildItem "$sdk\build-tools" | Sort-Object Name | Select-Object -Last 1).FullName
$jar   = (Get-ChildItem "$sdk\platforms" -Directory | Sort-Object Name | Select-Object -Last 1).FullName + "\android.jar"
$out   = "$root\build"
function Check { if ($LASTEXITCODE -ne 0) { throw "Build step failed" } }
Remove-Item $out -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory "$out\res", "$out\classes" | Out-Null

& "$bt\aapt2.exe" compile --dir "$root\res" -o "$out\res"
Check
$flat = Get-ChildItem "$out\res" -Filter *.flat | ForEach-Object { $_.FullName }
& "$bt\aapt2.exe" link -o "$out\base.apk" -I $jar --manifest "$root\AndroidManifest.xml" `
    --min-sdk-version 24 --target-sdk-version 36 --version-code 3 --version-name 1.2 $flat

$sources = Get-ChildItem "$root\src" -Recurse -Filter *.java | ForEach-Object { $_.FullName }
& "$jbr\javac.exe" -source 8 -target 8 -Xlint:-options -classpath $jar -d "$out\classes" $sources
Check
$classes = Get-ChildItem "$out\classes" -Recurse -Filter *.class | ForEach-Object { $_.FullName }
& "$bt\d8.bat" --lib $jar --min-api 24 --output $out $classes
Check

Copy-Item "$out\base.apk" "$out\unsigned.apk"
Push-Location $out
& "$jbr\jar.exe" uf unsigned.apk classes.dex
Check
Pop-Location
& "$bt\zipalign.exe" -f 4 "$out\unsigned.apk" "$out\aligned.apk"
Check

$keystore = "$env:USERPROFILE\.android\debug.keystore"
if (-not (Test-Path $keystore)) {
    New-Item -ItemType Directory (Split-Path $keystore) -Force | Out-Null
    & "$jbr\keytool.exe" -genkeypair -keystore $keystore -storepass android -keypass android `
        -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Android Debug,O=Android,C=US"
}
& "$bt\apksigner.bat" sign --ks $keystore --ks-pass pass:android --key-pass pass:android `
    --out "$out\upi-rakshak.apk" "$out\aligned.apk"
Write-Host "Built $out\upi-rakshak.apk"
