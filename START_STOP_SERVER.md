# Start and stop Local AI Video Studio

Double-click **Start Studio.cmd**. The first launch sets up the Python environment and builds the browser app. The studio opens at [http://127.0.0.1:8765](http://127.0.0.1:8765).

Python 3.12, Node.js 20.19 or a compatible newer release, and FFmpeg with `ffprobe` should be on PATH. The launcher uses installed Edge or Chrome and installs Playwright’s headless Chromium when neither is available. Set `STUDIO_BROWSER` to select a specific Chromium executable.

To run without opening a browser tab:

```powershell
& '.\Start Studio.cmd' -NoBrowser
```

Press **Ctrl+C** in the launcher window to stop. Give active exports time to finish first. Logs and finished renders are under `.studio\`.
