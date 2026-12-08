# Start and stop Local AI Video Studio

## First-time setup

1. Open PowerShell in the folder that contains `Start_Studio.cmd`.

2. Check Python 3.12 and Node.js with npm. If you already have a studio virtual environment, you can also check Python with `.\.venv\Scripts\python.exe --version`.

   ```powershell
   py -3.12 --version
   node --version
   npm.cmd --version
   ```

   Install any missing tools with WinGet, then open a new PowerShell window so it picks up the updated `PATH`. [Python package](https://github.com/microsoft/winget-pkgs/tree/master/manifests/p/Python/Python/3/12) · [Node.js LTS package](https://github.com/microsoft/winget-pkgs/tree/master/manifests/o/OpenJS/NodeJS/LTS)

   ```powershell
   winget install --exact --source winget --id Python.Python.3.12
   winget install --exact --source winget --id OpenJS.NodeJS.LTS
   ```

3. Run setup from the project folder. It prepares `.venv`, installs project dependencies, builds the browser app, and checks for Edge, Chrome, or Playwright Chromium. Uncached downloads need internet access on the first run. Wait for **Studio setup is complete**.

   ```powershell
   .\Start_Studio.cmd -SetupOnly
   ```

4. On the laptop where you will export MP4s, check `ffmpeg` and `ffprobe`. If either is missing, install the package below. The studio editor and offline storyboards are available before this step. [FFmpeg Windows builds](https://ffmpeg.org/download.html#build-windows) · [FFmpeg package](https://github.com/microsoft/winget-pkgs/tree/master/manifests/g/Gyan/FFmpeg)

   ```powershell
   winget install --exact --source winget --id Gyan.FFmpeg
   ```

   Open a new PowerShell window after the install and run both version commands.

   ```powershell
   ffmpeg -version
   ffprobe -version
   ```

## Start the studio

From the project folder, double-click **Start_Studio.cmd** or run the following in PowerShell. A normal start also runs setup checks, so the same command works after pulling changes.

```powershell
.\Start_Studio.cmd
```

Keep the launcher window open. It prints the local address and opens **Projects**. To skip opening a browser tab, use the following command and open [Local AI Video Studio](http://127.0.0.1:8765) manually.

```powershell
.\Start_Studio.cmd -NoBrowser
```

Create a project and add a video. In **Script**, choose **Exact script**, paste the words to narrate and click **Update storyboard**. **Auto · best available AI** uses configured cloud providers and local Ollama. Choose **Offline rules** for a storyboard without a model or **Auto · private** to use local models. Use **Visuals**, **Captions** and **Audio** to adjust the result, then **Export MP4**. [Provider setup](docs/PERSONAL_LAPTOP_SETUP.md)

## Stop the studio

Double-click **Stop_Studio.cmd** in the project folder. You can also run the command in a second PowerShell window.

```powershell
.\Stop_Studio.cmd
```

The studio stops accepting requests, finishes active work such as an MP4 export, and closes its server. If you started it from PowerShell, that window returns to its prompt. You can also press **Ctrl+C** in the startup window. To start again, run **Start_Studio.cmd**.

If you choose a different port, pass the same **-Port** value to both commands. Run the second command from another terminal.

```powershell
.\Start_Studio.cmd -Port 8876
.\Stop_Studio.cmd -Port 8876
```

If the stop command reports that it cannot find a Studio session and you started the studio before updating, press **Ctrl+C** in the original startup window and then start it again. For a different port, check the corresponding log, such as **.studio\server-8876.stderr.log**.

## Start local Ollama in a separate terminal

1. On the personal laptop, install Ollama if needed and open a separate PowerShell window. If the Ollama tray app is already serving port `11434`, quit it from the tray before starting your own terminal instance. If another project is using that instance, use the running endpoint or choose another port for the studio. [Ollama on Windows](https://docs.ollama.com/windows)
2. If you keep your models in a custom folder, set the location in this Ollama window before running `ollama serve`, for example `$env:OLLAMA_MODELS = 'D:\path\to\your\ollama\models'`. Run the following and leave the window open. [Ollama local configuration](https://docs.ollama.com/faq)

   ```powershell
   $env:OLLAMA_HOST = '127.0.0.1:11434'
   $env:OLLAMA_NO_CLOUD = '1'
   ollama serve
   ```

3. In another PowerShell tab, check that the server responds and lists your model. [Ollama model list API](https://docs.ollama.com/api/tags)

   ```powershell
   (Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 5).models |
       Select-Object -ExpandProperty name
   ```

   If no studio model is listed, download one from the same tab. The 2B model is enough to get started. The initial model download needs internet access. [Qwen3.5 2B](https://ollama.com/library/qwen3.5:2b-q4_K_M) · [Qwen3.5 4B](https://ollama.com/library/qwen3.5:4b-q4_K_M)

   ```powershell
   $env:OLLAMA_HOST = '127.0.0.1:11434'
   ollama pull qwen3.5:2b-q4_K_M
   # Optional Quality model
   ollama pull qwen3.5:4b-q4_K_M
   ```

4. In the studio, open **AI settings → Local Ollama**. Enter `http://127.0.0.1:11434` in **Server base URL**. Use **Refresh models** and choose a model or enter its exact ID. An empty model field picks an installed model automatically, preferring the Qwen3.5 2B model. Click **Test Connection**, then **Save provider**. In the video editor, choose **Local Ollama** under **Director** and click **Update storyboard**.

When another app needs the default port, set `$env:OLLAMA_HOST = '127.0.0.1:11435'` in the Ollama terminal and use `http://127.0.0.1:11435` in the studio settings and the model-list command. For a failed connection test, check that the URL matches the terminal and that the chosen model appears in the model list. For a studio startup failure, check `.studio\server.stderr.log` and `.studio\server.stdout.log`.

## Use another local or hosted AI provider

For another AI server on this computer, start it independently and select **Local OpenAI-compatible** in **AI settings → Add provider**. Enter the loopback API base URL, including `/v1` if the server uses it, and choose the model. For example, if you already use LM Studio, select an installed model with `lms load` and start the local server in its own PowerShell window. [LM Studio model loading](https://lmstudio.ai/docs/cli/local-models/load) · [LM Studio server CLI](https://lmstudio.ai/docs/cli/serve/server-start)

```powershell
lms load
lms server start --port 1234 --bind 127.0.0.1
```

Enter `http://127.0.0.1:1234/v1`, choose the model, and click **Test Connection** before saving. The model must support JSON chat output. [LM Studio API endpoints](https://lmstudio.ai/docs/developer/openai-compat) · [LM Studio structured output](https://lmstudio.ai/docs/developer/openai-compat/structured-output)

For a hosted provider, choose **Hosted OpenAI-compatible**. Enter its HTTPS base URL, exact model ID and API key. Click **Test Connection** and **Save provider**. The test sends a fixed sample sentence. When you select a hosted provider for storyboard generation, it receives the relevant script text. Windows protects saved keys for the current Windows user. Enter the key on each laptop where you use it. [Windows credential protection](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata)

## Set up Kokoro narration

After setup, run the following from the project folder if you want the Kokoro voices. The first run downloads the voice package and model. Restart the studio and choose a Kokoro voice under **Narrator**. You can also use a Windows voice, upload a recording, or choose **Silent**.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup-kokoro.ps1
```

## Troubleshoot startup

**`No module named pip`** means the existing `.venv` was created without pip. The launcher now repairs it in place. For a manual repair, run the following with the project’s Python. `ensurepip` uses the bundled installer and works offline. [Python ensurepip](https://docs.python.org/3.12/library/ensurepip.html)

```powershell
.\.venv\Scripts\python.exe -m ensurepip --upgrade
.\.venv\Scripts\python.exe -m pip --version
.\Start_Studio.cmd -SetupOnly
```

If `.venv\Scripts\python.exe` itself fails to run, stop the studio, keep a backup of that environment and run setup again. Projects and exports are stored separately under `.studio`.

```powershell
Rename-Item -LiteralPath '.venv' -NewName ('.venv-backup-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
.\Start_Studio.cmd -SetupOnly
```

If the launcher reaches server startup and the browser page still fails to open, check the server log and the local health endpoint.

```powershell
Get-Content -LiteralPath '.studio\server.stderr.log' -Tail 30
Invoke-RestMethod 'http://127.0.0.1:8765/api/health'
```

## Stop Ollama or LM Studio

Ollama and LM Studio run separately from the Studio server. For `ollama serve`, press **Ctrl+C** in the Ollama terminal. If you started Ollama from the Windows tray, use **Quit Ollama** from its tray menu. Use the following command for LM Studio.

```powershell
lms server stop
```

## Manage projects, videos and renders

Open **Edit project**, **Edit video** or **Edit render** to change a name or delete the selected item. Deleting a project includes all its videos. Deleting a video includes its draft, studio recordings and render history. Deleting one render keeps the video and its other renders. A queued or running export blocks deletion of that render, its video and its project.

Confirmed deletions move the selected folder to `.studio\trash\`. Each Trash entry contains an `item` folder and `origin.json`, which gives the original path relative to `.studio`. To recover a folder, stop the studio and move `item` back to that exact path, using its original folder name if the path is free. Copies imported from old renders can be deleted from the library while the originals remain under `.studio\jobs\`.

In **AI settings**, open a provider to edit it or choose **Delete provider** to remove its saved configuration and API key from the studio. If it was the default, the studio selects the built-in Local Ollama profile when enabled, or Offline rules when no enabled built-in profile is available.

## Verify on the personal laptop

1. Start the studio with Ollama stopped. Generate a storyboard and confirm that the editor reports the offline fallback while keeping **Local Ollama** selected.
2. Start Ollama in its own terminal, enter its URL and check **Test Connection** with both installed Qwen models. In **Script**, try **Generate script** on a creative brief, edit its narration, then update the storyboard. Regenerate a scene from **Visuals**. Confirm that the source script stays in order and that the preview shows the expected model. Stop each service separately and confirm the other keeps running.
3. Create two projects, save different scripts and visuals, and attach a recording to one video. Reopen both after a studio restart. Use **Preview legacy imports** to import one previous export and confirm that its original file still opens.
4. Export a 60-second landscape test and a portrait test with **Karaoke** or **Punch** selected. Play both from their video pages. Check audio and sample frames near scene and caption transitions. Compare `word_aligned_cues` in `qc.json` with the visible word highlights. Confirm streams, dimensions and duration with FFprobe.

   ```powershell
   ffprobe -version
   ffprobe -v error -show_format -show_streams -of json '.\video.mp4'
   ```
