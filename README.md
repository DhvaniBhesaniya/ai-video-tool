# Local AI Video Studio

Paste a script, preview the generated stickman storyboard, and export an H.264 MP4 locally. The first build covers the health checks and deterministic renderer from the handoff. It includes landscape and portrait formats, animated captions, optional supplied narration, and downloadable storyboard, SRT, QC and asset manifest files.

## Run on Windows

See [Start and stop the server](START_STOP_SERVER.md) for the commands to use on this machine.

Install Python 3.12, Node.js 24 or later, and FFmpeg. Add the directory containing both `ffmpeg.exe` and `ffprobe.exe` to `PATH`. Node 24 was used for this build.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci
npm.cmd run build
.\.venv\Scripts\python.exe -m uvicorn studio.app:app --host 127.0.0.1 --port 8765
```

Open [the local studio](http://127.0.0.1:8765). The sample script loads automatically. Edit it and choose **Update storyboard** to refresh the preview, then use **Export MP4**. Add a WAV, MP3, M4A, FLAC, OGG or AAC file if you want narration. The preview plays the silent animation. The final export uses the supplied audio duration and estimates caption timings from word counts, so review the captions against the narration.

Remotion can download its matching headless browser on its first render. To use an existing Chromium browser and keep the first render offline, set `STUDIO_BROWSER` to its executable before starting Uvicorn.

```powershell
$env:STUDIO_BROWSER = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
```

The studio runs one export at a time and saves output under `.studio/jobs/`. Leave the server running until the export finishes. Visit [health](http://127.0.0.1:8765/api/health) to check dependency discovery.

## Development

- `studio/` contains the FastAPI app, storyboard planning and export pipeline.
- `renderer/` contains the React/Remotion composition used by the browser preview and file exporter.
- `frontend/` contains the local studio interface.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
npm.cmd run build
```

Piper voice generation, Ollama direction, music mixing and word-level audio alignment are pending. The repository contains the handoff summary. Its linked detailed specification and `AGENTS.md` were unavailable during this implementation. Review [Remotion licensing](https://www.remotion.dev/license) for your use.
