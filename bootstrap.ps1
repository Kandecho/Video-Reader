param(
    [string]$Python = '3.12',
    [ValidateSet('mcp','vision','asr')][string[]]$Features = @('mcp','vision'),
    [switch]$FullRuntime,
    [string]$ConfigPath
)
$ErrorActionPreference = 'Stop'
$configFile = if ($ConfigPath) {
    $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ConfigPath)
} else { Join-Path $PSScriptRoot 'config.json' }
if (Test-Path -LiteralPath $configFile -PathType Container) { throw 'ConfigPath must name a file.' }
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw 'Install uv, or use Python 3.11+ venv + pip as documented in docs/installation.md.'
}
Push-Location -LiteralPath $PSScriptRoot
try {
    $runtimePython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $runtimePython)) {
        & uv venv --python $Python (Join-Path $PSScriptRoot '.venv')
        if ($LASTEXITCODE -ne 0) { throw 'Python environment creation failed' }
    }
    if ($FullRuntime) {
        & uv pip install --python $runtimePython -r (Join-Path $PSScriptRoot 'requirements-runtime-windows.txt')
        if ($LASTEXITCODE -ne 0) { throw 'Locked runtime installation failed' }
        & uv pip install --python $runtimePython --no-deps -e $PSScriptRoot
    } else {
        $installTarget = if ($Features.Count) { $PSScriptRoot + '[' + ($Features -join ',') + ']' } else { $PSScriptRoot }
        & uv pip install --python $runtimePython -e $installTarget
    }
    if ($LASTEXITCODE -ne 0) { throw 'Component installation failed' }
    if (-not (Test-Path -LiteralPath $configFile)) {
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($configFile)) | Out-Null
        [IO.File]::Copy((Join-Path $PSScriptRoot 'config.example.json'), $configFile, $false)
    }
    & $runtimePython (Join-Path $PSScriptRoot 'tools/build_plugins.py') --core-root $PSScriptRoot --config $configFile
    if ($LASTEXITCODE -ne 0) { throw 'Plugin generation failed' }
    & $runtimePython -I (Join-Path $PSScriptRoot 'launch.py') --config $configFile doctor
    if ($LASTEXITCODE -ne 0) { throw 'Capability check failed' }
} finally { Pop-Location }
