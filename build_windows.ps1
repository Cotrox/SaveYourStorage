param(
    [switch]$PackageOnly,
    [switch]$Store,
    [string]$StoreConfig = (Join-Path $PSScriptRoot "packaging\store.local.psd1"),
    [string]$InnoSetup,
    [string]$MakeAppx,
    [string]$Publisher = "CN=SaveYourStorage",
    [string]$SignTool,
    [string]$Certificate
)

$ErrorActionPreference = "Stop"
$version = (Get-Content -LiteralPath (Join-Path $PSScriptRoot "VERSION") -Raw).Trim()
$dist = Join-Path $PSScriptRoot "dist"

if ($Store -and -not (Test-Path -LiteralPath $StoreConfig -PathType Leaf)) {
    throw "Configura packaging\store.local.psd1 prima di creare il pacchetto Store."
}

if (-not $PackageOnly) {
    & (Join-Path $PSScriptRoot "build_exe.bat")
    if ($LASTEXITCODE -ne 0) { throw "Build PyInstaller fallita." }
}
foreach ($file in @("SaveYourStorage-Standalone.exe", "SaveYourStorage\SaveYourStorage.exe", "SaveYourStorage\_internal\web\index.html")) {
    if (-not (Test-Path -LiteralPath (Join-Path $dist $file) -PathType Leaf)) {
        throw "Build PyInstaller incompleta. Esegui lo script senza -PackageOnly."
    }
}

& (Join-Path $PSScriptRoot "packaging\build_msix.ps1") -Version $version -Store:$Store -StoreConfig $StoreConfig -Publisher $Publisher -MakeAppx $MakeAppx -SignTool $SignTool -Certificate $Certificate
if ($Store) { return }
& (Join-Path $PSScriptRoot "packaging\build_setup.ps1") -Version $version -Compiler $InnoSetup

foreach ($file in @("SaveYourStorage.msix", "SaveYourStorage-Standalone.exe", "SaveYourStorage-Setup.exe")) {
    Get-Item -LiteralPath (Join-Path $dist $file) | Select-Object -ExpandProperty FullName
}
