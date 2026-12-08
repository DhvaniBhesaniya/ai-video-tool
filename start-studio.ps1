param(
    [ValidateRange(1024, 65535)][int]$Port = 8765,
    [switch]$NoBrowser,
    [switch]$SetupOnly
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
    if ($SetupOnly) { throw "Stop the studio running at $address with Stop_Studio.cmd -Port $Port before rebuilding it." }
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

foreach ($tool in @('node', 'npm.cmd')) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        throw "Install Node.js with npm, open a new PowerShell window, and run Start_Studio.cmd again. See START_STOP_SERVER.md."
    }
}
$missingMediaTools = @('ffmpeg', 'ffprobe') | Where-Object { -not (Get-Command $_ -ErrorAction SilentlyContinue) }
if ($missingMediaTools) {
    Write-Warning "MP4 export requires $($missingMediaTools -join ' and ') on PATH. Studio setup and storyboarding are available."
}

$freshVenv = -not (Test-Path -LiteralPath $python)
if ($freshVenv) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        Run-Checked py -3.12 -m venv .venv
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        Run-Checked python -m venv .venv
    } else {
        throw 'Install Python 3.12, open a new PowerShell window, and run Start_Studio.cmd again. See START_STOP_SERVER.md.'
    }
}

& $python -c "from importlib.util import find_spec; raise SystemExit(find_spec('pip') is None)"
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Installing pip in the studio virtual environment.'
    Run-Checked $python -m ensurepip --upgrade
}

$requirementsHash = (Get-FileHash -LiteralPath 'requirements.txt').Hash
$npmHash = (Get-FileHash -LiteralPath 'package-lock.json').Hash
$pythonStamp = Join-Path $runtime 'requirements.sha256'
$npmStamp = Join-Path $runtime 'package-lock.sha256'
if ($freshVenv -or (Get-Content -LiteralPath $pythonStamp -ErrorAction SilentlyContinue) -ne $requirementsHash) {
    Write-Host 'Installing the studio Python dependencies.'
    Run-Checked $python -m pip install -r requirements.txt --cache-dir .studio/pip-cache
    Set-Content -LiteralPath $pythonStamp -Value $requirementsHash
}
if (-not (Test-Path -LiteralPath 'node_modules/vite/bin/vite.js') -or
    (Get-Content -LiteralPath $npmStamp -ErrorAction SilentlyContinue) -ne $npmHash) {
    Write-Host 'Installing the studio browser app dependencies.'
    Run-Checked npm.cmd ci --ignore-scripts --no-audit --no-fund --cache .studio/npm-cache
    Set-Content -LiteralPath $npmStamp -Value $npmHash
}
Run-Checked node node_modules/vite/bin/vite.js build
& $python -c 'from studio.frames import browser_ready; raise SystemExit(not browser_ready())'
if ($LASTEXITCODE -ne 0) {
    if ($env:STUDIO_BROWSER) { throw 'STUDIO_BROWSER must point to an installed Chromium browser.' }
    Run-Checked $python -m playwright install --only-shell chromium
}
if ($SetupOnly) {
    Write-Host 'Studio setup is complete. Run Start_Studio.cmd to open the studio.'
    return
}

$serverArguments = @('-m', 'studio.server', '--port', $Port)
if ($NoBrowser) { $serverArguments += '--no-browser' }
& $python @serverArguments
if ($LASTEXITCODE -ne 0) {
    $exitCode = $LASTEXITCODE
    $serverLog = if ($Port -eq 8765) { 'server.stderr.log' } else { "server-$Port.stderr.log" }
    Get-Content -LiteralPath (Join-Path $runtime $serverLog) -Tail 12 -ErrorAction SilentlyContinue
    throw "The studio server on port $Port exited with code $exitCode. Check .studio/$serverLog."
}
