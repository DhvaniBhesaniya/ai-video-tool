$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Run Start_Studio.cmd -SetupOnly before installing Kokoro.' }
& $python -c "from importlib.util import find_spec; raise SystemExit(find_spec('pip') is None)"
if ($LASTEXITCODE -ne 0) { throw 'Run Start_Studio.cmd -SetupOnly to prepare pip before installing Kokoro.' }
$location = if ($env:STUDIO_KOKORO_DIR) { $env:STUDIO_KOKORO_DIR } else { '.studio/models/kokoro' }
$modelRoot = (New-Item -ItemType Directory -Force -Path $location).FullName
$release = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1'
$null = New-Item -ItemType Directory -Force -Path (Join-Path $modelRoot 'timed')
$files = @{
    'timed/kokoro-v1.0.onnx' = 'BEB0D1848DEE9A49DA392CC3DF26958D46CFA35D321EDF434F52949153F0DF3A'
    'voices-v1.0.bin' = 'BCA610B8308E8D99F32E6FE4197E7EC01679264EFED0CAC9140FE9C29F1FBF7D'
}
foreach ($file in $files.Keys) {
    $destination = Join-Path $modelRoot $file
    if (Test-Path -LiteralPath $destination) {
        if ((Get-FileHash -LiteralPath $destination).Hash -eq $files[$file]) { continue }
        throw "Checksum mismatch at $destination. Move the existing file before rerunning this installer."
    }
    $partial = "$destination.partial"
    $name = Split-Path -Leaf $file
    & curl.exe --fail --location --silent --show-error --max-time 180 --output $partial "$release/$name"
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $partial).Hash -ne $files[$file]) {
        throw "Could not verify downloaded file $file."
    }
    Move-Item -LiteralPath $partial -Destination $destination
}
& $python -m pip install 'kokoro-onnx==0.6.1' --cache-dir .studio/pip-cache
if ($LASTEXITCODE -ne 0) { throw 'Kokoro ONNX could not be installed.' }
Write-Host 'Kokoro English voices and the speech-timing model are ready.'
