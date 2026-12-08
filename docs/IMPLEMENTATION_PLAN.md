# Local AI Video Studio implementation plan

Keep this repository as the product. The existing FastAPI and React app already covers script entry, scene preview and export jobs. Preserve those entry points and build a CPU-first animation pipeline around them.

The Windows laptop reports an Intel Core i3-1125G4, 16 GiB RAM and about 213 GiB free on D:. Ollama 0.40.21, Qwen3.5 2B and 4B Q4_K_M, Python 3.12, FFmpeg and Edge are installed. The first slice uses the 2B model by default, Kokoro ONNX for English narration and the Windows voice as a fallback. Supplied recordings cover other voices and languages. Use vector animation for the initial styles. Measure any heavier model separately before making it part of the workflow.

## 1. Establish a reproducible workflow

- Audit the neighboring checkouts and record their exact local revisions and reuse decisions.
- Audit and install the relevant project-scoped development skills. Add the custom skills requested in the skills brief.
- Provide a Windows launcher that installs dependencies on first run and serves the studio on loopback. Verify that it works from this D: checkout.

## 2. Deliver a narrated Stickman proof of concept

- Publish the typed storyboard schema. Let a local Ollama model select registered visuals while preserving the script. Use the existing deterministic planner when the model is unavailable.
- Render the same SVG scenes in preview and in headless Chromium. Capture frame-indexed images and encode H.264 with FFmpeg.
- Make speech automatic with local Kokoro and Windows narration. Time generated captions from synthesized phrase durations and retain support for uploaded narration. Add bundled CC0 music and mix it under speech.
- Export a 10–15 second sample, SRT, storyboard and provenance. Verify the local app plus both aspect ratios and validate streams, dimensions, duration and audio.

## 3. Improve creative quality

- Compare additional Kokoro voices and revise phrase breaks to improve delivery. Add pronunciation controls and benchmark Hindi/Hinglish engines using representative scripts.
- Expand scene-specific props and visual motion. Use one script to compare our renders with Chalkboard and Explainer Video, then build Whiteboard, Motion Graphics and Kinetic Typography before Cartoon and Illustrated Documentary.
- Add a scene regeneration workflow, caption alignment for external recordings and checks for safe areas, empty visuals, clipping and silence. Verify with representative landscape and Shorts exports.

## 4. Package for regular production

- Add a scene review step and persist the choices needed to reproduce an export. Add thumbnail, title, description and chapter suggestions.
- Run longer projects with a realistic local memory budget, reliable cancellation and useful error recovery. Use review-ready samples as the quality gate for each style.

## First slice verification

The launcher, five Python tests and Vite build passed. Browser verification covered desktop at 1440×960 and mobile at 390×844. Desktop testing exercised storyboard refresh, scene seeking, playback and MP4 export. The mobile pass exercised portrait preview and checked for horizontal clipping.

| Sample | Output | Elapsed |
| --- | --- | --- |
| Four scenes, offline rules, Kokoro and Upbeat | 1280×720, 10.33 seconds | 24.2 seconds |
| Four scenes, local Qwen 2B, Kokoro and Calm | 1080×1920, 10.33 seconds | 38.8 seconds |
| One scene, Microsoft David Desktop | 1280×720, 2.71 seconds | 7.2 seconds |
| One scene, uploaded WAV | 1280×720, 2.71 seconds | 6.4 seconds |
| One scene, silent | 1280×720, 2.00 seconds | 5.2 seconds |

Each export passed its technical checks. The initial director comparison on the same four-scene script returned valid plans in 16.6 seconds for 2B and 37.8 seconds for 4B. The 4B varied layouts more, and both needed explicit prop cues. The observed peak working set for the studio’s Python process was 285 MiB, excluding Ollama and browser subprocesses. These are individual runs on this laptop.

## Creative-quality milestone

- The library now has distinct shot layouts for character action, countdowns, process diagrams, comparisons, checklists and step sequences. The same actions can be rendered in a dark Stickman composition or in Whiteboard with progressive drawing and a marker cue.
- Quality and Fast select the installed Qwen3.5 4B and 2B models respectively. Explicit script references keep recognisable objects and actions attached to the nearest relevant scene.
- The timed Kokoro model synthesizes an entire scene at once when its phonemes support caption placement. For a representative 3.7-second line, full precision took 2.8 seconds on this laptop and the timed INT8 build took 27.6 seconds. The setup pins the full-precision model. It ships with Heart, Michael and Emma presets and the app mixes optional scene cues under speech.

The same five-scene script passed desktop and mobile browser checks and both exports passed the technical report with phoneme-aligned captions.

| Sample | Director planning | Export from the reviewed preview | Output duration |
| --- | --- | --- | --- |
| 720p landscape Whiteboard with Emma | 33.5 seconds with Qwen3.5 4B | 32.3 seconds | 12.83 seconds |
| 1080p portrait Stickman with Michael | 12.1 seconds with Qwen3.5 2B | 38.3 seconds | 15.21 seconds |

## Motion Graphics and Kinetic Typography

- Motion Graphics turns explicit “from … to …” comparisons into animated bars. The values come from the script, and percent comparisons use a 100% scale. Scenes with general concepts use diagrams or grouped motion graphics.
- Kinetic Typography animates the current speech cue as the main visual, using the director’s motion choice and emphasizing numbers or a key word. Exports keep the SRT and check that the moving words stay inside the safe area.

The Windows launcher and 14 tests passed. All four styles previewed in both orientations. The 720p Motion Graphics sample took 18.8 seconds to plan with Qwen3.5 4B and 22.2 seconds to export from its preview. The 1080p Kinetic Typography Short took 11.5 seconds to plan with Qwen3.5 2B and 26.3 seconds to export from its preview. Both MP4s played in the browser and passed technical checks.

## Longer projects and scene review

- The director receives overlapping context between batches. The studio preserves script order and accepts up to 16,000 characters, with a 10-minute media ceiling.
- The scene picker can change layouts, animations and props or regenerate one scene using its neighboring narration. Export preserves the reviewed visual choices when it applies final speech timings. The local draft remembers the script, storyboard and mix settings.
- The audio panel adjusts the narration, music and sound-effect levels, trims uploaded recordings, and optionally fits narration to a 60–300 second target using bounded tempo changes. Uploaded recordings still use estimated caption timings.
- The renderer streams browser frames into short H.264 scene clips. It assembles those clips and mixes the soundtrack in a separate pass. The scene cache holds up to 2 GiB, and the Kokoro narration cache holds up to 512 MiB.

The Windows launcher and 19 tests passed. A 50-scene, 733-word Motion Graphics project produced a 300-second 720p MP4 with Kokoro narration, music, effects and aligned captions in 559.4 seconds. Browser playback and seeking at 4:55 passed. The 10-scene, 60-second browser export took 113.4 seconds after its Qwen3.5 2B storyboard preview. Regenerating and editing one scene yielded a 23.3-second re-export with one clip rendered and nine reused. An uploaded recording trimmed to 5.5 seconds also passed media validation.

External-recording alignment and Hindi/Hinglish voice evaluation remain in phase 3. Cartoon and Illustrated Documentary are the remaining visual styles.

## Preview-first editor and timed caption styles

- The editor keeps the preview and export controls in view while switching between Script, Visuals, Captions, Audio and Exports. Desktop and phone browser checks cover playback, scene selection, tab navigation, saving and export history.
- Exact Script uses the supplied narration. Creative Brief uses the selected AI provider to draft editable narration and suggest a registered visual style. The browser check simulates the AI response.
- Cinematic scenes can animate a bundled or uploaded still. Clean, Karaoke, Punch, Boxed and One Word captions share a renderer between preview and export. Compatible speech engines supply word starts for the export. Uploaded recordings still use estimated phrase timing.
- Two build-laptop samples passed MP4 technical QC with Windows narration and music. The 1080×1920 Cinematic sample ran 8.67 seconds and the 1280×720 Motion Graphics sample ran 10.58 seconds. Each tracked three word-aligned cues. Live model and Kokoro checks for this editor remain assigned to the personal laptop.

## Next delivery order

1. The project workspace now persists drafts, recordings and render history on the server. The browser supports legacy render import and restoration of an earlier browser draft.
2. **AI settings** now includes manually started local Ollama, an editable base URL, model selection, multiple enabled profiles and **Test Connection**. Local and hosted OpenAI-compatible APIs are supported through the chat adapter. Native adapters for other protocols are follow-up work.
3. Run live provider and render acceptance on the personal laptop. Continue the workspace-drive milestone for studio scratch, browser profiles, portable tools and cleanup.
4. Add per-video YouTube packages, project feedback, watermarks and separate endings. Evaluate stock footage and generated visuals for topics beyond the built-in scenes and uploaded stills.

See the [production roadmap](PROJECT_PRODUCTION_ROADMAP.md#2-add-ai-provider-settings) for provider requirements and acceptance checks, and the [Windows server guide](../START_STOP_SERVER.md) for the startup steps available in this checkout.
