param(
    [ValidateRange(1024, 65535)][int]$Port = 8765,
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$address = "http://127.0.0.1:$Port"
$existing = $null
try {
    $existing = Invoke-RestMethod -Uri "$address/api/health" -TimeoutSec 2
} catch {
    # The usual startup path has no listener yet.
}
if ($existing.status -eq 'ok' -and $null -ne $existing.export_ready) {
    Write-Host "Local AI Video Studio is already running at $address."
    if (-not $NoBrowser) { Start-Process $address }
    return
}

$runtime = Join-Path $PSScriptRoot '.studio'
$null = New-Item -ItemType Directory -Force -Path $runtime
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $runtime 'browser'

function Run-Checked {
    param([string]$Program, [Parameter(ValueFromRemainingArguments)][string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program exited with code $LASTEXITCODE." }
}

foreach ($tool in @('ffmpeg', 'ffprobe', 'node')) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        throw "Install $tool and add it to PATH, then launch the studio again."
    }
}

$freshVenv = -not (Test-Path -LiteralPath $python)
if ($freshVenv) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        Run-Checked py -3.12 -m venv .venv
    } else {
        Run-Checked python -m venv .venv
    }
}
$requirementsHash = (Get-FileHash -LiteralPath 'requirements.txt').Hash
$npmHash = (Get-FileHash -LiteralPath 'package-lock.json').Hash
$pythonStamp = Join-Path $runtime 'requirements.sha256'
$npmStamp = Join-Path $runtime 'package-lock.sha256'
if ($freshVenv -or (Get-Content -LiteralPath $pythonStamp -ErrorAction SilentlyContinue) -ne $requirementsHash) {
    Run-Checked $python -m pip install -r requirements.txt --cache-dir .studio/pip-cache
    Set-Content -LiteralPath $pythonStamp -Value $requirementsHash
}
if (-not (Test-Path -LiteralPath 'node_modules/vite/bin/vite.js') -or
    (Get-Content -LiteralPath $npmStamp -ErrorAction SilentlyContinue) -ne $npmHash) {
    Run-Checked npm.cmd ci --ignore-scripts --no-audit --no-fund --cache .studio/npm-cache
    Set-Content -LiteralPath $npmStamp -Value $npmHash
}
Run-Checked node node_modules/vite/bin/vite.js build
& $python -c 'from studio.frames import browser_ready; raise SystemExit(not browser_ready())'
if ($LASTEXITCODE -ne 0) {
    if ($env:STUDIO_BROWSER) { throw 'STUDIO_BROWSER must point to an installed Chromium browser.' }
    Run-Checked $python -m playwright install --only-shell chromium
}

$stdout = Join-Path $runtime 'server.stdout.log'
$stderr = Join-Path $runtime 'server.stderr.log'
$server = Start-Process -FilePath $python -ArgumentList @('-m', 'uvicorn', 'studio.app:app', '--host', '127.0.0.1', '--port', $Port) -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
try {
    $healthy = $false
    for ($attempt = 0; $attempt -lt 40; $attempt++) {
        if ($server.HasExited) { break }
        try {
            $status = Invoke-RestMethod -Uri "$address/api/health" -TimeoutSec 2
            $healthy = $status.status -eq 'ok'
        } catch {
            Start-Sleep -Milliseconds 250
        }
        if ($healthy) { break }
    }
    if (-not $healthy -or $server.HasExited) {
        Get-Content -LiteralPath $stderr -Tail 12 -ErrorAction SilentlyContinue
        throw "The studio could not start on port $Port. Check .studio/server.stderr.log."
    }
    Write-Host "Local AI Video Studio is running at $address. Press Ctrl+C to stop."
    if (-not $NoBrowser) { Start-Process $address }
    Wait-Process -Id $server.Id
} finally {
    if (-not $server.HasExited) { Stop-Process -Id $server.Id }
}
