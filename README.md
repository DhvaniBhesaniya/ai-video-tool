# Local AI Video Studio

Turn a finished script into an animated video with local scene planning, English narration, captions, music and scene sound effects. Choose Stickman, Whiteboard, Motion Graphics or Kinetic Typography.

1. Double-click **Start Studio.cmd** and paste your script.
2. Choose a visual style, landscape or portrait, 720p or 1080p, a narrator and a music bed. Use **Update storyboard** to review the scenes.
3. Click **Export MP4**. Play or download the finished video, SRT, storyboard, quality report and asset manifest.

## Edit a scene or make a longer video

After **Update storyboard**, use the scene picker to change a layout, animation or prop. **Regenerate scene** asks the selected director for another version of that shot. Export uses the reviewed storyboard. Later exports reuse identical scene clips and matching Kokoro narration from local caches.

The script box accepts up to 16,000 characters. For one- to five-minute videos, paste the full script and open **Audio mix and length**. Enter a target from 60 to 300 seconds or leave the field blank for the natural narration length. A target should be close to the natural read time so speech keeps a reasonable pace. The same panel adjusts narration, music and effect levels and trims the start and end of an uploaded recording.

See the [Windows launcher guide](START_STOP_SERVER.md) for setup. **Ollama · Quality** prefers `qwen3.5:4b-q4_K_M`, and **Ollama · Fast** prefers `qwen3.5:2b-q4_K_M`. If only one is installed, both modes can use it. Set `STUDIO_OLLAMA_MODEL` before launching to use a different installed model for Quality. The director chooses actions and props in the registered scene library. The original narration stays in script order.

For a Motion Graphics comparison, use a phrase such as “Completion went from 20% to 65%.” The renderer pulls both values from the script. Kinetic Typography animates each caption as the main on-screen text and still exports the SRT file.

Heart, Michael and Emma are local Kokoro voices. The timed model supports scene-length delivery and uses phoneme boundaries for captions when the groups match. Other generated sections use synthesized phrase durations. A Windows voice or your own recording can replace Kokoro. Uploaded recordings use estimated caption timings. The preview plays the animation and the exported MP4 includes audio.

In a fresh checkout, launch once to create the environment, then add Kokoro with:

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
```

See the [implementation plan](docs/IMPLEMENTATION_PLAN.md) and [upstream revisions and reuse](docs/LOCKED_UPSTREAMS.md).
