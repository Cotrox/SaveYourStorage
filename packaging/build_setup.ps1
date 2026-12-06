param(
    [Parameter(Mandatory = $true)]
    [string]$Version,
    [string]$Compiler
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

if (-not $Compiler) {
    $Compiler = (Get-Command ISCC.exe -CommandType Application -ErrorAction SilentlyContinue).Source
}
if (-not $Compiler) {
    $tools = Join-Path $root "build\inno-setup"
    $portable = Join-Path $tools "6.7.4"
    $candidates = @(
        (Join-Path $portable "ISCC.exe"),
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    )
    $Compiler = $candidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
}
if (-not $Compiler) {
    New-Item -ItemType Directory -Force -Path $tools | Out-Null
    $bootstrap = Join-Path $tools "innosetup-6.7.4.exe"
    $url = "https://github.com/jrsoftware/issrc/releases/download/is-6_7_4/innosetup-6.7.4.exe"
    $checksum = "A549929319F9120716677C685535CA4671E4B937B5FDC87E2585F32D8EB30E8C"
    if (-not (Test-Path -LiteralPath $bootstrap) -or
        (Get-FileHash -LiteralPath $bootstrap -Algorithm SHA256).Hash -ne $checksum) {
        $download = "$bootstrap.download"
        try {
            Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $download
            if ((Get-FileHash -LiteralPath $download -Algorithm SHA256).Hash -ne $checksum) {
                throw "Checksum inatteso per Inno Setup."
            }
            Move-Item -LiteralPath $download -Destination $bootstrap -Force
        }
        finally {
            Remove-Item -LiteralPath $download -ErrorAction SilentlyContinue
        }
    }
    $arguments = "/PORTABLE=1 /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER /DIR=`"$portable`" /TASKS= /MERGETASKS=!fileassoc,!desktopicon,!addtopath"
    $process = Start-Process -FilePath $bootstrap -ArgumentList $arguments -WindowStyle Hidden -Wait -PassThru
    $Compiler = Join-Path $portable "ISCC.exe"
    if ($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $Compiler -PathType Leaf)) {
        throw "Preparazione del compilatore Inno Setup fallita."
    }
}

& $Compiler /Q "/DAppVersion=$Version" (Join-Path $PSScriptRoot "SaveYourStorage.iss")
if ($LASTEXITCODE -ne 0) { throw "Creazione del setup Windows fallita." }
