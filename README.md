# Local AI Video Studio

Turn a finished script into an animated video with local scene planning, English narration, captions, music and scene sound effects. Choose Stickman, Whiteboard, Motion Graphics or Kinetic Typography.

1. Run `Start_Studio.cmd`, create a project and add a video. Paste your script or use the sample. [Windows setup and startup](START_STOP_SERVER.md#first-time-setup)
2. Choose a visual style, landscape or portrait, 720p or 1080p, a narrator and a music bed. Use **Update storyboard** to review the scenes.
3. Click **Export MP4**. Open the video again from its project to see the saved draft and render history. Play or download the MP4, SRT, storyboard, quality report and asset manifest.

Use **Edit project**, **Edit video** and **Edit render** to rename or delete items. Deleting a project, video or render moves its studio files to Trash after confirmation. [Studio Trash and recovery](START_STOP_SERVER.md#manage-projects-videos-and-renders)

## Use the prompt library

Open **Prompt library** in a video editor. Filter **Studio presets**, choose a preset, and click **Update storyboard**. The preset sets the visual style and guides scene choices. It stays with the video draft and its exports. **Clear preset** leaves the current script and style available for further editing.

**Source prompts** searches and filters all 703 entries from `prompt-library/videos.json`, which is part of the project. Each entry shows its creator and whether it contains the full prompt or a description. The app reads the text from disk and displays it offline. [Source audit and reuse](docs/LOCKED_UPSTREAMS.md#prompt-library-source)

The original Markdown prompt files are also backed up in `prompt-library/prompts/` for offline reading.

## Edit a scene or make a longer video

After **Update storyboard**, use the scene picker to change a layout, animation or prop. **Regenerate scene** asks the selected director for another version of that shot. Export uses the reviewed storyboard. Later exports reuse identical scene clips and matching Kokoro narration from local caches.

The script box accepts up to 16,000 characters. For one- to five-minute videos, paste the full script and open **Audio mix and length**. Enter a target from 60 to 300 seconds or leave the field blank for the natural narration length. A target should be close to the natural read time so speech keeps a reasonable pace. The same panel adjusts narration, music and effect levels and trims the start and end of an uploaded recording.

Start Ollama yourself in a separate terminal. Open **AI settings** to enter the local server URL, choose the model and click **Test Connection**. Local Ollama is the default and **Offline rules** handles unavailable connections. You can add and enable other local or hosted OpenAI-compatible profiles in the same settings. The director chooses actions and props from the registered scene library and preserves the source narration in order. [Windows setup and personal-laptop checks](START_STOP_SERVER.md)

For a Motion Graphics comparison, use a phrase such as “Completion went from 20% to 65%.” The renderer pulls both values from the script. Kinetic Typography animates each caption as the main on-screen text and still exports the SRT file.

Heart, Michael and Emma are local Kokoro voices. The timed model supports scene-length delivery and uses phoneme boundaries for captions when the groups match. Other generated sections use synthesized phrase durations. A Windows voice or your own recording can replace Kokoro. Uploaded recordings use estimated caption timings. The preview plays the animation and the exported MP4 includes audio.

After running `Start_Studio.cmd -SetupOnly`, add Kokoro with the following command.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup-kokoro.ps1
```

## Development

- `studio/` contains the local API, Ollama director, narration, Playwright capture and FFmpeg assembly.
- `renderer/Video.jsx` is shared by preview and export.
- `schemas/storyboard.schema.json` defines the storyboard contract.
- `tests/fixtures/stickman-script.txt` is the short sample script.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
npm.cmd run build
.\.venv\Scripts\python.exe -m unittest discover -s tests -p smoke_workspace.py
```

The browser check runs against isolated project storage and simulates model and media commands. Use the personal-laptop checklist for live inference, audio and MP4 acceptance. [Verification steps](START_STOP_SERVER.md#verify-on-the-personal-laptop)

See the [implementation plan](docs/IMPLEMENTATION_PLAN.md) and [upstream revisions and reuse](docs/LOCKED_UPSTREAMS.md).
