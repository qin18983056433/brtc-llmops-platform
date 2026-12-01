$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
foreach ($service in @('ui', 'api', 'worker')) {
    $pidFile = Join-Path $projectRoot "api/tmp/dev/$service.pid"
    if (!(Test-Path $pidFile)) { continue }
    $launcherId = [int](Get-Content $pidFile)
    $launcher = Get-CimInstance Win32_Process -Filter "ProcessId=$launcherId"
    if ($launcher -and $launcher.CommandLine -match 'scripts[/\\]dev\.ps1' -and
        $launcher.CommandLine -match "\b$service\b") {
        & taskkill.exe /PID $launcherId /T /F
    }
}
