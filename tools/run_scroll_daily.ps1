param([string]$ConfigPath)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'scheduled_task_action.ps1')
$root = Split-Path -Parent $PSScriptRoot
$configFile = Resolve-ScrollScheduledConfig $ConfigPath
$config = Get-Content -LiteralPath $configFile -Raw | ConvertFrom-Json
$agentDirectory = if ($config.agent.directory) { $config.agent.directory } else { 'data/agent' }
$directory = [IO.Path]::GetFullPath($agentDirectory, (Split-Path -Parent $configFile))
$logs = Join-Path $directory 'task'
New-Item -ItemType Directory -Path $logs -Force | Out-Null
$log = Join-Path $logs ((Get-Date -Format 'yyyy-MM-dd') + '.log')
$env:PYTHONIOENCODING = 'utf-8'
$runtime = Join-Path $root '.venv/Scripts/python.exe'
Push-Location -LiteralPath $root
$runExit = 1
try {
    ('Started: ' + [DateTimeOffset]::Now.ToString('o')) | Out-File -LiteralPath $log -Append -Encoding utf8
    foreach ($dependency in @('ffmpeg', 'ffprobe', 'node')) {
        $resolved = Get-Command $dependency -ErrorAction Stop
        ('Dependency: ' + $dependency + '=' + $resolved.Source) | Out-File -LiteralPath $log -Append -Encoding utf8
    }
    & $runtime -X utf8 -I (Join-Path $root 'launch_scroll.py') --config $configFile daily --deliver --scheduled *>> $log
    $runExit = $LASTEXITCODE
}
catch { $_.Exception.Message | Out-File -LiteralPath $log -Append -Encoding utf8 }
finally { Pop-Location }
@{exit_code=$runExit; ended=[DateTimeOffset]::Now.ToString('o'); log=$log} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $logs 'last.json') -Encoding utf8
exit $runExit
