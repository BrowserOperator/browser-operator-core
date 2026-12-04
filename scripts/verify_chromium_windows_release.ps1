param(
    [Parameter(Mandatory=$true)][string]$ChromiumSource,
    [Parameter(Mandatory=$true)][string]$Installer,
    [Parameter(Mandatory=$true)][string]$Artifacts,
    [Parameter(Mandatory=$true)][ValidatePattern('^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$')][string]$Version,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-f0-9]{40}$')][string]$FrontendRevision
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$repo = Split-Path $PSScriptRoot
# Fail before installation if the caller/source/pinned frontend differ.
$sourceVersion = (Get-Content (Join-Path $ChromiumSource 'chrome\VERSION') | ForEach-Object { ($_ -split '=')[1] }) -join '.'
if ($sourceVersion -ne $Version) { throw 'Requested engine differs from Chromium source' }
if (Test-Path (Join-Path $repo '.git')) {
    $actualFrontendRevision = (& git -C $repo rev-parse HEAD).Trim()
    if ($LASTEXITCODE -ne 0 -or $actualFrontendRevision -ne $FrontendRevision) { throw 'Frontend checkout differs from pinned source' }
}
# Portable qualification inputs are hashed by the reviewed desktop harness.
$frontendRevision = $FrontendRevision
$productText = Get-Content (Join-Path $repo 'front_end\panels\ai_chat\core\Version.ts') -Raw
$productVersion = [regex]::Match($productText, "version: ['`"]([0-9]+\.[0-9]+\.[0-9]+)['`"]").Groups[1].Value
if (!$productVersion) { throw 'Cannot identify product version' }
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) -or $identity.Groups.Value -notcontains 'S-1-5-4' -or (Get-Process -Id $PID).SessionId -eq 0) { throw 'Run installed GUI qualification as a non-admin interactive desktop user' }
$installerHash = (Get-FileHash -LiteralPath $Installer -Algorithm SHA256).Hash.ToLower()

$identities = Get-Content (Join-Path $repo 'config\updater\windows-identities.json') -Raw | ConvertFrom-Json
$browserId = '{'+$identities.browser+'}'
$updaterId = '{'+$identities.updater+'}'
$installRoot = Join-Path $env:LOCALAPPDATA 'BrowserOperator\Browser Operator\Application'
$exe = Join-Path $installRoot 'chrome.exe'
$ownership = Join-Path $env:LOCALAPPDATA 'BrowserOperatorQualification\installation.json'
$currentSid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
if (Test-Path $exe) {
    if (!(Test-Path $ownership)) { throw 'Refusing to replace an installation not created by this qualification' }
    $owned = Get-Content $ownership -Raw | ConvertFrom-Json
    if ($owned.sid -ne $currentSid -or $owned.path -ne $exe) { throw 'Existing qualification ownership differs' }
    # Chromium intentionally retains same-version files during repair. A new
    # candidate with the same engine version must be tested as a fresh installation.
    $uninstaller = Join-Path $installRoot "$Version\Installer\setup.exe"
    if (!(Test-Path -LiteralPath $uninstaller)) { throw 'Owned installation has no uninstaller; preserve it for inspection' }
    $uninstall = Start-Process -FilePath $uninstaller -ArgumentList @('--uninstall','--force-uninstall','--verbose-logging') -PassThru
    $null = $uninstall.Handle
    if (!$uninstall.WaitForExit(120000) -or $uninstall.ExitCode -notin @(0,19)) { throw 'Owned qualification uninstall failed; do not replace unknown files' }
    for ($n=0; $n -lt 30 -and (Test-Path -LiteralPath $exe); $n++) { Start-Sleep -Seconds 1 }
    if (Test-Path -LiteralPath $exe) { throw 'Owned browser remains after uninstall' }

} else {
    New-Item -ItemType Directory -Force (Split-Path $ownership) | Out-Null
    @{sid=$currentSid; path=$exe} | ConvertTo-Json | Set-Content -Encoding utf8 $ownership
}
New-Item -ItemType Directory -Force $Artifacts | Out-Null
if ((Get-AuthenticodeSignature -LiteralPath $Installer).Status -ne 'NotSigned') { throw 'This qualification is for the explicitly approved unsigned internal candidate' }
$beforeGoogleUpdate = Test-Path 'HKCU:\Software\Google\Update'
$beforeChromiumUpdate = Test-Path 'HKCU:\Software\Chromium\Update'
$process = Start-Process -FilePath $Installer -ArgumentList @('--do-not-launch-chrome','--enable-logging','--verbose-logging') -PassThru
$null = $process.Handle
if (!$process.WaitForExit(600000)) { throw 'Candidate installer timed out' }
if ($process.ExitCode -ne 0) { throw "Candidate installer failed: $($process.ExitCode)" }
if (!(Test-Path $exe)) { throw 'Installer did not create the branded per-user browser' }
$expectedSetup = Join-Path (Split-Path $Installer) 'UpdaterSetup.exe'
$installedSetup = Join-Path $installRoot "$Version\UpdaterSetup.exe"
if ((Get-FileHash -LiteralPath $expectedSetup -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $installedSetup -Algorithm SHA256).Hash) { throw 'Installed updater setup differs from the candidate payload' }
$expectedUpdater = Join-Path (Split-Path $Installer) 'updater.exe'
$installedUpdater = Join-Path $env:LOCALAPPDATA "BrowserOperator\BrowserOperatorUpdater\$Version\updater.exe"
if ((Get-FileHash -LiteralPath $expectedUpdater -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $installedUpdater -Algorithm SHA256).Hash) { throw 'Installed updater executable differs from the candidate payload' }

$registry = [Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::CurrentUser,[Microsoft.Win32.RegistryView]::Registry32)
foreach ($app in @($browserId,$updaterId)) {
    $key = $registry.OpenSubKey('Software\BrowserOperator\Update\Clients\'+$app)
    if (!$key) { throw "Missing native updater registration: $app" }
    try { if ($key.GetValue('pv') -ne $Version) { throw "Incorrect registered native version: $app" } } finally { $key.Dispose() }
}
$registry.Dispose()
if (!$beforeGoogleUpdate -and (Test-Path 'HKCU:\Software\Google\Update')) { throw 'Installer wrote Google updater identity' }
if (!$beforeChromiumUpdate -and (Test-Path 'HKCU:\Software\Chromium\Update')) { throw 'Installer wrote Chromium updater identity' }
$node = Join-Path $ChromiumSource 'third_party\node\win\node.exe'
$profile = Join-Path $Artifacts 'disposable-profile'
$port = 9445
$browser = Start-Process -FilePath $exe -ArgumentList @('--no-first-run','--no-default-browser-check','--force-renderer-accessibility','--remote-debugging-address=127.0.0.1',"--remote-debugging-port=$port",('--user-data-dir="{0}"' -f $profile),'--enable-logging','--v=1','about:blank') -PassThru
$null = $browser.Handle
try {
    $endpoint = "http://127.0.0.1:$port"
    $ready = $false
    for ($n=0; $n -lt 60; $n++) {
        try { $null=Invoke-RestMethod "$endpoint/json/version"; $ready=$true; break } catch { Start-Sleep -Seconds 1 }
    }
    if (!$ready) { throw 'Installed browser did not start its local qualification endpoint' }
    & (Join-Path $PSScriptRoot 'verify_chromium_windows_toolbar.ps1') -BrowserPid $browser.Id -Endpoint $endpoint -Artifacts $Artifacts
    & $node (Join-Path $PSScriptRoot 'verify_chromium_release.mjs') $endpoint $Version $Artifacts $productVersion
    if ($LASTEXITCODE -ne 0) { throw 'Installed AI tools, native update entry, or privileged-URL tests failed' }
    & $node (Join-Path $PSScriptRoot 'verify_chromium_windows_update.mjs') $endpoint $Artifacts $Version
    if ($LASTEXITCODE -ne 0) { throw 'Installed native updater check failed' }
    @{passed=$true; engine=$Version; product_version=$productVersion; frontend_revision=$frontendRevision; installer_sha256=$installerHash; native_update_check_passed=$true; native_toolbar_passed=$true; installed_executable=$exe; browser_app_id=$browserId; updater_app_id=$updaterId; signed=$false; publication=$false; os=[Environment]::OSVersion.VersionString; windows_10_11_client_tested=$false} | ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $Artifacts 'installed-windows-report.json')
} finally {
    if (!$browser.HasExited) { & "$env:SystemRoot\System32\taskkill.exe" /PID $browser.Id /T /F | Out-Null }
    $updaterRoot = Join-Path $env:LOCALAPPDATA 'BrowserOperator\BrowserOperatorUpdater'
    if (Test-Path $updaterRoot) {
        Get-ChildItem $updaterRoot -Filter '*.log' -Recurse -ErrorAction SilentlyContinue | ForEach-Object { Copy-Item $_.FullName (Join-Path $Artifacts ('updater-'+$_.Name)) -Force }
    }
}
