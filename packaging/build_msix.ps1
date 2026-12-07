param(
    [string]$Version,
    [switch]$Store,
    [string]$StoreConfig = (Join-Path $PSScriptRoot "store.local.psd1"),
    [string]$Publisher = "CN=SaveYourStorage",
    [string]$MakeAppx = "",
    [string]$SignTool = "",
    [string]$Certificate = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$source = Join-Path $root "build\staging\SaveYourStorage"
$workspace = Join-Path $root "build\msix"
$packageName = "SaveYourStorage.msix"
$outputFolder = if ($Store -and $Certificate) { "Store-Test" }
    elseif ($Store) { "Store" }
    else { "Local" }
$outputDir = Join-Path $root "dist\$outputFolder"

if ($Store) {
    if (-not (Test-Path -LiteralPath $StoreConfig -PathType Leaf)) {
        throw "Configura i dati effettivi di Partner Center in packaging\store.local.psd1. Vedi packaging\STORE.md."
    }
    $storeIdentity = Import-PowerShellDataFile -LiteralPath $StoreConfig
    foreach ($field in @("PackageIdentityName", "Publisher", "PublisherDisplayName", "DisplayName")) {
        if ([string]::IsNullOrWhiteSpace($storeIdentity[$field])) {
            throw "Valore Partner Center mancante in ${StoreConfig}: $field. Vedi packaging\STORE.md."
        }
    }
    $Publisher = $storeIdentity.Publisher
}

if (-not (Test-Path -LiteralPath (Join-Path $source "SaveYourStorage.exe") -PathType Leaf)) {
    throw "Build non trovato. Esegui prima build_exe.bat."
}
$requiredPython = [version](Get-Content -LiteralPath (Join-Path $root ".python-version") -Raw).Trim()
$runtimePath = Join-Path $source ("_internal\python{0}{1}.dll" -f $requiredPython.Major, $requiredPython.Minor)
$runtime = Get-Item -LiteralPath $runtimePath -ErrorAction SilentlyContinue
if (-not $runtime -or [version]$runtime.VersionInfo.ProductVersion -ne $requiredPython) {
    throw "Ricompila l'eseguibile con Python $requiredPython prima di generare un MSIX."
}
foreach ($file in @("_internal\_tcl_data\init.tcl", "_internal\_tk_data\tk.tcl", "_internal\PRIVACY.md")) {
    if (-not (Test-Path -LiteralPath (Join-Path $source $file) -PathType Leaf)) {
        throw "File mancante dal pacchetto: $file. Ricompila prima l'eseguibile."
    }
}

if (-not $Version) {
    $Version = (Get-Content -LiteralPath (Join-Path $root "VERSION") -Raw).Trim()
}
$Version = $Version -replace '^v', ''
if ($Version -notmatch '^\d+\.\d+\.\d+$') {
    throw "La versione deve avere il formato major.minor.patch."
}

if (-not $MakeAppx) {
    $MakeAppx = (Get-Command makeappx.exe -ErrorAction SilentlyContinue).Source
}
if (-not $MakeAppx) {
    $sdk = Join-Path "${env:ProgramFiles(x86)}" "Windows Kits\10\bin"
    $MakeAppx = Get-ChildItem -LiteralPath $sdk -Directory -ErrorAction SilentlyContinue |
        Where-Object Name -Match '^\d+\.\d+\.\d+\.\d+$' |
        Sort-Object { [version]$_.Name } -Descending |
        ForEach-Object { Join-Path $_.FullName "x64\makeappx.exe" } |
        Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
        Select-Object -First 1
}
if (-not $MakeAppx) {
    throw "makeappx.exe non trovato. Installa Windows SDK o passa -MakeAppx."
}
$MakeAppx = (Get-Command $MakeAppx -CommandType Application).Source

New-Item -ItemType Directory -Path $workspace -Force | Out-Null
$manifestPath = Join-Path $workspace "AppxManifest.xml"
[xml]$manifest = Get-Content -LiteralPath (Join-Path $PSScriptRoot "AppxManifest.xml") -Raw
$manifest.Package.Identity.SetAttribute("Publisher", $Publisher)
$manifest.Package.Identity.SetAttribute("Version", "$Version.0")
if ($Store) {
    $manifest.Package.Identity.SetAttribute("Name", $storeIdentity.PackageIdentityName)
    $manifest.Package.Properties.GetElementsByTagName("PublisherDisplayName")[0].InnerText = $storeIdentity.PublisherDisplayName
    $manifest.Package.Properties.GetElementsByTagName("DisplayName")[0].InnerText = $storeIdentity.DisplayName
    $manifest.Package.Applications.Application.VisualElements.SetAttribute("DisplayName", $storeIdentity.DisplayName)
}
$manifest.Save($manifestPath)

$mapping = Join-Path $workspace "mapping.txt"
$lines = @(
    "[Files]"
    '"{0}" "AppxManifest.xml"' -f $manifestPath
    '"{0}" "Assets\StoreLogo.png"' -f (Join-Path $root "assets\store-logo.png")
    '"{0}" "Assets\Square150x150Logo.png"' -f (Join-Path $root "assets\square150x150-logo.png")
    '"{0}" "Assets\Square44x44Logo.png"' -f (Join-Path $root "assets\square44x44-logo.png")
    Get-ChildItem -LiteralPath $source -File -Recurse | ForEach-Object {
        '"{0}" "{1}"' -f $_.FullName, $_.FullName.Substring($source.Length + 1)
    }
)
Set-Content -LiteralPath $mapping -Value $lines -Encoding Unicode

$msix = Join-Path $workspace $packageName
$packLog = Join-Path $workspace "makeappx.log"
& $MakeAppx pack /f $mapping /p $msix /o | Set-Content -LiteralPath $packLog
if ($LASTEXITCODE -ne 0) {
    Get-Content -LiteralPath $packLog -Tail 20 | Write-Host
    throw "Creazione MSIX fallita. Log: $packLog"
}

if ($Certificate) {
    if (-not $SignTool) {
        $SignTool = Join-Path (Split-Path -Parent $MakeAppx) "signtool.exe"
        if (-not (Test-Path -LiteralPath $SignTool -PathType Leaf)) {
            $SignTool = (Get-Command signtool.exe -ErrorAction SilentlyContinue).Source
        }
    }
    if (-not $SignTool) { throw "signtool.exe non trovato." }
    & $SignTool sign /fd SHA256 /a /f $Certificate $msix
    if ($LASTEXITCODE -ne 0) { throw "Firma MSIX fallita." }
}

New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
$output = Join-Path $outputDir $packageName
Move-Item -LiteralPath $msix -Destination $output -Force
Write-Host "MSIX creato: $output"
