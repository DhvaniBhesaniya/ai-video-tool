# Local AI Video Studio

Turn a script or creative brief into a video with scene planning, English narration, styled captions, music and sound effects. Choose Cinematic, Stickman, Whiteboard, Motion Graphics or Kinetic Typography.

1. Run `Start_Studio.cmd`, create a project and add a video. In **Script**, choose **Exact script** for the words the narrator should say. Choose **Creative brief** to describe the video, then click **Generate script** to get narration you can edit. [Windows setup and startup](START_STOP_SERVER.md#first-time-setup)
2. Click **Update storyboard**. Open **Visuals** to choose a style, aspect ratio, resolution and per-scene details. Use **Captions** and **Audio** to set the caption look, narrator and mix while keeping the preview visible.
3. Choose **Play with audio** to preview the timed animation with narration, music and scene effects. Click **Export MP4**, then play the finished video from the preview or find it with the SRT captions, storyboard, quality report and asset manifest in **Exports**.

Use **Edit project**, **Edit video** and **Edit render** to rename or delete items. Deleting a project, video or render moves its studio files to Trash after confirmation. [Studio Trash and recovery](START_STOP_SERVER.md#manage-projects-videos-and-renders)

## Use the prompt library

Open **Visuals → Prompt library** in a video editor. Filter **Studio presets**, choose a preset, and click **Update storyboard**. The preset sets the visual style and guides scene choices. It stays with the video draft and its exports. **Clear preset** leaves the current script and style available for further editing.

**Source prompts** searches and filters the entries bundled in `prompt-library/videos.json`. Each entry shows its creator and whether it contains the full prompt or a description. The app reads the text from disk and displays it offline. [Source audit and reuse](docs/LOCKED_UPSTREAMS.md#prompt-library-source)

The original Markdown prompt files are also backed up in `prompt-library/prompts/` for offline reading.

## Edit a scene or make a longer video

After **Update storyboard**, use the scene picker to change a layout, animation, prop or still. **Regenerate scene** asks the selected director for another version of that shot. **Visuals** lets you attach a local JPEG or PNG. Cinematic scenes can also use the bundled NASA Blue Marble photo. The studio animates its scene layouts and stills using the same renderer for preview and export. [Bundled still and asset source notes](docs/LOCKED_UPSTREAMS.md#caption-reference-and-scene-images)

Export uses the reviewed storyboard. Later exports reuse identical scene clips and matching Kokoro narration from local caches. AI generates the narration draft and scene plan. The visuals are built from the studio’s registered layouts, graphics and still images.

The script box accepts production prompts up to 40,000 characters and narration up to 16,000 characters. For a one- to five-minute untimed script, open **Audio** and enter a target from 60 to 300 seconds. Leave the field blank for the natural narration length. The same tab adjusts narration, music and effect levels and trims the start and end of an uploaded recording. [Production prompts and scene timing](docs/PROMPT_SCRIPT.md)

The default director, **Auto · best available AI**, can use Gemini, Groq and local Ollama. Choose **Auto · private** for local planning, or **Offline rules** for planning without a model. Open **AI settings** to test Ollama or add other local or hosted OpenAI-compatible profiles. The director chooses actions and props from the registered scene library and preserves the source narration in order. [Windows setup](START_STOP_SERVER.md) · [Provider setup](docs/PERSONAL_LAPTOP_SETUP.md)

For a Motion Graphics comparison, use a phrase such as “Completion went from 20% to 65%.” The renderer pulls both values from the script. Kinetic Typography animates each caption as the main on-screen text and still exports the SRT file.

**Captions** offers Clean, Karaoke, Punch, Boxed, One Word and Off. Karaoke, Punch and One Word use measured word starts when available. Kokoro uses its matched phoneme boundaries and Windows voices can supply speech progress events. The silent storyboard preview and uploaded recordings use phrase timing. The exported MP4 includes the audio and selected caption style, with a separate SRT for editing or upload.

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
