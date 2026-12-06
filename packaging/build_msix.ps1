param(
    [string]$Version,
    [string]$Publisher = "CN=SaveYourStorage",
    [string]$MakeAppx = "",
    [string]$SignTool = "",
    [string]$Certificate = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$source = Join-Path $root "dist\SaveYourStorage"
$workspace = Join-Path $root "build\msix"
$output = Join-Path $root "dist\SaveYourStorage.msix"

if (-not (Test-Path -LiteralPath (Join-Path $source "SaveYourStorage.exe") -PathType Leaf)) {
    throw "Build non trovato. Esegui prima build_exe.bat."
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

$msix = Join-Path $workspace "SaveYourStorage.msix"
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

Move-Item -LiteralPath $msix -Destination $output -Force
Write-Host "MSIX creato: $output"
