param(
    [switch]$PackageOnly,
    [string]$InnoSetup,
    [string]$MakeAppx,
    [string]$Publisher = "CN=SaveYourStorage",
    [string]$SignTool,
    [string]$Certificate
)

$ErrorActionPreference = "Stop"
$version = (Get-Content -LiteralPath (Join-Path $PSScriptRoot "VERSION") -Raw).Trim()
$dist = Join-Path $PSScriptRoot "dist"

if (-not $PackageOnly) {
    & (Join-Path $PSScriptRoot "build_exe.bat")
    if ($LASTEXITCODE -ne 0) { throw "Build PyInstaller fallita." }
}
foreach ($file in @("SaveYourStorage-Standalone.exe", "SaveYourStorage\SaveYourStorage.exe", "SaveYourStorage\_internal\web\index.html")) {
    if (-not (Test-Path -LiteralPath (Join-Path $dist $file) -PathType Leaf)) {
        throw "Build PyInstaller incompleta. Esegui lo script senza -PackageOnly."
    }
}

& (Join-Path $PSScriptRoot "packaging\build_msix.ps1") -Version $version -Publisher $Publisher -MakeAppx $MakeAppx -SignTool $SignTool -Certificate $Certificate
& (Join-Path $PSScriptRoot "packaging\build_setup.ps1") -Version $version -Compiler $InnoSetup

foreach ($file in @("SaveYourStorage.msix", "SaveYourStorage-Standalone.exe", "SaveYourStorage-Setup.exe")) {
    Get-Item -LiteralPath (Join-Path $dist $file) | Select-Object -ExpandProperty FullName
}
