param(
    [ValidateSet('ui', 'api', 'worker')]
    [string]$Service = 'ui',
    [switch]$NoReload
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot

if ($Service -eq 'ui') {
    Set-Location (Join-Path $projectRoot 'ui')
    & npm.cmd run dev -- --host 127.0.0.1 --port 5172 --strictPort
} else {
    Set-Location (Join-Path $projectRoot 'api')
    $python = Join-Path $projectRoot 'api/venv/Scripts/python.exe'
    if (!(Test-Path $python)) {
        throw 'Create api/venv and install api/requirements-windows.txt first.'
    }
    if (!(Test-Path '.env')) {
        throw 'Configure api/.env before starting the backend.'
    }
    $env:NLTK_DATA = Join-Path $projectRoot 'api/internal/core/unstructured/nltk_data'
    $env:PYTHONUTF8 = '1'
    if ($Service -eq 'worker') {
        & $python -m celery -A app.http.app.celery worker --pool=solo --concurrency=1 --loglevel=INFO --hostname=windows-dev@%h
    } else {
        $flaskArgs = @('-m', 'flask', '--app', 'app.http.app', 'run', '--host', '127.0.0.1', '--port', '5001', '--debug')
        if ($NoReload) { $flaskArgs += '--no-reload' }
        & $python @flaskArgs
    }
}
exit $LASTEXITCODE
