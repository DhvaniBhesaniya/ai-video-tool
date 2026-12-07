# Start and stop Local AI Video Studio

## Start the server

Open PowerShell and run these commands. The project already has its Python environment and frontend build on this machine.

```powershell
Set-Location 'C:\dhvani-cs\personal\ai-video-toollll\ai-video-tool'

# Reuse the FFmpeg tools used to test this studio if FFmpeg is missing from PATH.
$studioMediaTools = 'C:\dhvani-cs\personal\clips\personal-clipper\.run\t15-tools'
if ((-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -or
     -not (Get-Command ffprobe -ErrorAction SilentlyContinue)) -and
    (Test-Path "$studioMediaTools\ffmpeg.exe") -and
    (Test-Path "$studioMediaTools\ffprobe.exe")) {
    $env:Path = "$studioMediaTools;$env:Path"
}

# Use the installed Edge browser for local rendering when available.
$studioEdge = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
if (Test-Path $studioEdge) {
    $env:STUDIO_BROWSER = $studioEdge
}

.\.venv\Scripts\python.exe -m uvicorn studio.app:app --host 127.0.0.1 --port 8765
```

Keep PowerShell open while using the [studio](http://127.0.0.1:8765). If the export button is disabled, check [server health](http://127.0.0.1:8765/api/health). Export requires both `ffmpeg.exe` and `ffprobe.exe` on `PATH`. If the local copies above are unavailable, add the directory containing your own FFmpeg installation to `PATH` before starting.

## Stop the server

1. Let any active export finish.
2. Switch to the PowerShell window where you started the server and press **Ctrl+C**.
3. Wait for the PowerShell prompt to return. The studio URL will now be unavailable. Finished exports remain under `.studio\jobs\`.

## Set up a fresh copy

With Python 3.12 and Node.js 24 or later installed, run these commands once from the project directory before starting the server.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci
npm.cmd run build
```

If you installed Python through `uv`, use `uv venv --python 3.12 --seed .venv` in place of the first command.
