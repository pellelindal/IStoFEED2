param(
    [string]$ProjectRoot = "C:\temp\Test Script\IStoFEED2",
    [string]$PythonExe = "python",
    [string]$ConfigPath = "config.json",
    [string]$LogPath = "logs\integration.log"
)

$ErrorActionPreference = "Stop"

function Resolve-PathRelative([string]$BasePath, [string]$TargetPath) {
    if ([System.IO.Path]::IsPathRooted($TargetPath)) {
        return $TargetPath
    }
    return (Join-Path -Path $BasePath -ChildPath $TargetPath)
}

$resolvedProjectRoot = (Resolve-Path $ProjectRoot)
$resolvedConfig = Resolve-PathRelative -BasePath $resolvedProjectRoot -TargetPath $ConfigPath
$resolvedLog = Resolve-PathRelative -BasePath $resolvedProjectRoot -TargetPath $LogPath

if (-not (Test-Path $resolvedConfig)) {
    throw "Configuration file not found at '$resolvedConfig'."
}

$logDirectory = Split-Path -Path $resolvedLog -Parent
if (-not (Test-Path $logDirectory)) {
    New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
}

Push-Location $resolvedProjectRoot
try {
    $start = Get-Date
    Write-Host ("[{0}] Starting ImageShop -> FEED integration run..." -f $start.ToString("s"))

    $arguments = @("main.py", "--config", $resolvedConfig, "--log-file", $resolvedLog)
    & $PythonExe $arguments
    $exitCode = $LASTEXITCODE

    if ($exitCode -ne 0) {
        throw "Integration exited with code $exitCode."
    }

    $finish = Get-Date
    Write-Host ("[{0}] Integration completed successfully." -f $finish.ToString("s"))
}
catch {
    Write-Error $_
    exit 1
}
finally {
    Pop-Location
}
