param(
    [switch]$PackageOnly,
    [switch]$Store,
    [switch]$LocalMsix,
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

if ($Store -and $LocalMsix) { throw "Scegli -Store oppure -LocalMsix." }
$storeBuild = -not $LocalMsix
if ($storeBuild -and -not (Test-Path -LiteralPath $StoreConfig -PathType Leaf)) {
    throw "Configura $StoreConfig per Partner Center oppure usa -LocalMsix per una build di prova."
}

if (-not $PackageOnly) {
    & (Join-Path $PSScriptRoot "build_exe.bat")
    if ($LASTEXITCODE -ne 0) { throw "Build PyInstaller fallita." }
}
$portable = Join-Path $dist "Portable\SaveYourStorage.exe"
$source = Join-Path $PSScriptRoot "build\staging\SaveYourStorage"
foreach ($file in @($portable, (Join-Path $source "SaveYourStorage.exe"), (Join-Path $source "_internal\web\index.html"))) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "Build PyInstaller incompleta. Esegui lo script senza -PackageOnly."
    }
}

& (Join-Path $PSScriptRoot "packaging\build_msix.ps1") -Version $version -Store:$storeBuild -StoreConfig $StoreConfig -Publisher $Publisher -MakeAppx $MakeAppx -SignTool $SignTool -Certificate $Certificate
& (Join-Path $PSScriptRoot "packaging\build_setup.ps1") -Version $version -Compiler $InnoSetup

Get-Item -LiteralPath $portable, (Join-Path $dist "Setup\SaveYourStorage.exe") |
    Select-Object -ExpandProperty FullName
