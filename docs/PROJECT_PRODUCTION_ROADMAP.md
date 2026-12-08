# Project-based video production roadmap

The studio will open into a project library. A project such as **Horror Stories** can contain multiple videos, with their own scripts, drafts, renditions and YouTube details. Project defaults carry the channel’s visual and editorial choices into new videos. Each finished export records the settings that produced it.

## Storage and reuse audit from the personal laptop

| What was checked | Current finding |
| --- | --- |
| Renders and drafts | The studio uses a single `.studio/jobs` directory with 17 completed jobs and three failed jobs in this checkout. The editor draft lives in the browser’s local storage. |
| AI models | Kokoro files are already under `ai-video-tool\.studio\models\kokoro` and total 425.4 MiB. This session’s `OLLAMA_MODELS` points to `D:\clip-tool\LocalClipAI\models\ollama`, where manifests exist for the two listed Qwen models. That store totals about 4.9 GiB. |
| Executables and temporary files | Ollama and Python resolve to executables on C:. Node resolves to a C: path, and FFmpeg and FFprobe resolve under `D:\clip-tool`. The launcher inherits Windows `TEMP` and `TMP` on C:. It already assigns an in-repo Playwright browser location and explicit pip and npm caches. |
| Downloads | Completed files are already saved under D:. The separate browser download button uses the browser’s download destination. |
| Reclaimable project space | Skill-audit working copies and archives total 82.4 MiB. The project pip and npm caches total 95.4 MiB. Together these are about 178 MiB of D: cleanup candidates. Scene and narration caches add about 21 MiB and can save time on revisions. |

Keep the other repositories and the ClipAI model store outside the studio’s cleanup scope. The confirmed direct reuse from a neighboring repository is Chalkboard’s three CC0 music tracks. All three asset hashes match the local Chalkboard copies. Chalkboard’s scene and sketch workflow and Explainer Video’s narration caching and external audio workflow informed the implementation. MoneyPrinterTurbo, Agentic Video MVP and OpenMontage were evaluated as references. The studio’s production code is maintained in this repository. [Upstream revisions and reuse](LOCKED_UPSTREAMS.md)

## Proposed layout

Keep one data root under `D:\ai-videos-tools\ai-video-tool\.studio\`. The repository already ignores this directory.

```text
.studio/
  projects/
    horror-stories--<project-id>/
      project.json
      branding/
      editorial-memory/
      videos/
        the-last-train--<video-id>/
          video.json
          source/
            assets/
          drafts/
            draft.json
          renders/
            <render-id>/
              job.json
              settings.json
              video.mp4
              captions.srt
              storyboard.json
              qc.json
              manifest.json
          publishing/
            <render-id>/
              youtube.json
              upload-details.txt
              thumbnail.png
  models/
    ollama/
    kokoro/
  runtime/
    tools/
    browser/
    profile/
    scratch/
    logs/
  cache/
```

Display names can contain spaces. Stable IDs and sanitized folder names keep files addressable after a project rename or restart. The workspace uses versioned JSON manifests. Each `draft.json` saves the current script, storyboard and mix together. Uploaded recordings are stored in the video's `source/assets` folder and render settings are saved with each MP4. Planned project defaults and branding fit in the project folder.

## 1. Build the project workspace

- Create, select and rename projects. Add a video to the selected project and reopen it with its script, reviewed storyboard, assets and mix settings. Replace browser-only draft persistence with server-side project storage.
- Save each render to its video folder and register it in the library. Show draft, rendering, failed and ready statuses, with thumbnail or preview, duration, format and render history. Include **Open folder** for each video and export.
- Add an idempotent import preview for legacy jobs. Place confirmed imports in **Imported Studio Videos** by default. Verify playable MP4s, keep old links usable during the transition, and make repeat imports resolve existing records.

**Done when** Horror Stories and a second project each show their own videos, switching or restarting restores the right draft, and a completed 60-second export can be found and played from its project page.

**Build status.** The library, editor persistence, render history and legacy import are implemented. Projects, videos and render revisions can be renamed and moved to the studio Trash. Automated desktop and mobile checks use simulated export files. Live playback and export acceptance are on the personal-laptop checklist.

## 2. Add AI provider settings

- Add **Settings → AI Providers** so the user can save and enable several named configurations, choose a default and select an enabled configuration in the editor. Default to **Local Ollama** at `http://127.0.0.1:11434`. Keep that selection when Ollama is offline, show its status, and use **Offline rules** as the fallback. Keep **Offline rules** selectable directly. A provider failure should never switch the user to a cloud provider automatically.
- For local AI, let the user enter the server base URL, refresh the model list, and choose an installed model or enter its exact ID when discovery is unavailable. Offer the existing Qwen3.5 2B and 4B presets when present. Support Ollama's native API first and add a local OpenAI-compatible option for servers that expose that interface. Run and manage every local AI service in its own terminal. Keep studio startup and shutdown independent of those processes. [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)
- For hosted AI, let the user opt in and choose a provider, model ID, API key and base URL where supported. Start with an OpenAI-compatible adapter for services that expose that API. Add native adapters for other APIs as needed. Show the selected provider before sending script text to a hosted service. Store credentials server-side using an OS-backed secret store and show only whether a key is saved. Keep keys out of draft data, logs, browser storage and exports.
- Give each configuration a **Test Connection** button. From the backend, test the configured URL and credentials with a short structured request to the selected model using sample text. Show the responding model and result, or an actionable error for an unreachable service, invalid credentials, a missing model, a timeout, or incompatible output. Allow testing edited values before saving them.
- Use the selected provider for storyboard creation and scene regeneration. Validate every response against the registered visual contract, preserve the source narration and scene order, and use reviewed scenes when exporting. Record the actual provider and model or the offline fallback in generation metadata. Keep existing drafts readable and key cached generation by provider configuration and model.

**Done when** a fresh setup defaults to local AI, a manually started local server can be tested and used at an edited URL, and switching between enabled models and providers works after restart. Verify both installed Ollama tiers, a compatible hosted provider through a mocked test, clear failures for unavailable or incompatible providers, and offline storyboard generation with Ollama stopped. Verify that stopping either service leaves the other running and that local fallback sends no cloud requests.

**Build status.** The native local Ollama adapter and the local and hosted OpenAI-compatible profiles are implemented. Local profiles use loopback URLs. The browser checks exercise both model tiers through simulated responses, test an optional hosted profile and verify offline fallback. Real provider and media verification uses the personal laptop. [Verification steps](../START_STOP_SERVER.md#verify-on-the-personal-laptop)

The video editor now has a categorized prompt library. Studio presets apply to the registered planner and persist with drafts and render settings. Source prompts can be browsed as text from the local catalogue in `prompt-library/`. Future renderer work can use selected reference ideas for new registered visuals when the existing style cannot express them. [Prompt source audit](LOCKED_UPSTREAMS.md#prompt-library-source)

## 3. Move studio-managed storage entirely under the workspace

- Set one validated workspace root for models, project files, uploads, export copies, caches, logs, browser profiles and tool scratch. Configure the launcher and its child processes to use D: temp and package locations. Keep portable runtime dependencies under `runtime/tools` as needed. Launch the studio browser with its own D: profile. Write **Save copy** and publishing packages server-side inside the selected video’s folder. Use the canonical MP4 for ordinary playback to avoid creating duplicate copies. [Playwright browser storage](https://playwright.dev/python/docs/api/class-browsertype)
- Stage the existing 2B and 4B models under `models/ollama` and verify their manifests and blobs. In the separate Ollama terminal, point `OLLAMA_MODELS` at that folder. If the default port is in use, run on a different loopback port and enter its URL in **Settings → AI Providers**. Exercise both models through that endpoint, verify where the standalone runtime writes its config, logs and scratch, and keep ClipAI’s model source usable. [Ollama on Windows](https://docs.ollama.com/windows)
- Add a storage screen with a byte-counted cleanup preview for studio-owned regenerated files. Start with dependency caches, audit staging archives and reviewed scratch files. Offer scene and narration cache cleanup separately. Check the resolved path before removal, skip in-use work, and report bytes actually recovered. Keep project files, render revisions, model weights, installed tools and reusable assets outside default cleanup.

**Done when** a clean launch, model call, import, export and **Save copy** trace shows studio-managed writes under `D:\ai-videos-tools\`. Verify the actual child processes as well as the launcher settings. Windows retains responsibility for OS-managed files such as paging and event logs. Storage cleanup should leave existing projects, working runtimes and the neighboring tools intact.

## 4. Generate a YouTube upload package per video

- Add a **Publishing** panel with AI-generated title options, opening hook options, an editable description, relevant tags and hashtags, thumbnail text or a selected frame, and chapters when the final cut supports them. Use the selected AI provider, the script, project preferences and the actual exported timeline. Keep an opening hook proposal editable before applying it to a future cut.
- Save generated and approved versions against a render ID. Offer copy buttons and a local upload package with approved details, thumbnail, captions and the matching MP4. Treat generating and approving the package as local work. A real upload would be a separate user-authorized action.
- Validate title, description and tag limits against YouTube’s requirements and build chapter timestamps from the rendered timeline. Give the title, description and thumbnail the main attention in the review UI. [YouTube video fields](https://developers.google.com/youtube/data/reference/rest/v3/videos) · [YouTube tags guidance](https://support.google.com/youtube/answer/146402) · [YouTube chapters](https://support.google.com/youtube/answer/9884579)

**Done when** the user can generate, edit, approve, reopen and copy the correct package for two separate videos in the same project.

## 5. Let the AI improve from the user’s choices

- Save approved titles, hooks, descriptions, rejected suggestions and short feedback as project-level editorial memory. Let the user view, edit or remove preferences such as horror pacing, language, tone and title style.
- Use a bounded selection of approved examples to guide the next local Ollama generation. Show which preferences and examples influenced a draft. Keep the feedback history and prompt versions tied to the project and video. Start with this local feedback loop using the existing models.
- Add optional manual entry or CSV import for published-video outcomes such as views, click-through rate and retention. Match reports to the video and date window. Use the measurements as context for review, with enough information to see which videos and versions were compared. [YouTube Analytics metrics](https://developers.google.com/youtube/analytics/metrics)

**Done when** an approved Horror Stories preference affects the next draft in that project, a second project keeps its own preferences, and removing an example removes it from future suggestions.

## 6. Add caption styles

- Add readable subtitle, bold Shorts, outlined, and word-highlight presets. Provide project defaults and video overrides for font size, colors, outline, background and position. Preview the same preset used for final rendering.
- Burn styled captions into the MP4 while keeping SRT available for upload and accessibility. Use word highlights when timing supports them and phrase-level animation for estimated cues. Keep Kinetic Typography’s full-screen text as its own existing visual style.
- Verify caption line wrapping and contrast in landscape and portrait, including dense passages and names. Recheck safe areas when project branding is enabled.

**Done when** two presets render visibly different captions from the same script in both orientations, preserve the underlying transcript and export the SRT.

## 7. Add project branding and a separate ending

- Add a text or transparent-logo watermark with position, size and opacity. Save a project default and allow a per-video change or disable. Copy brand assets into the project’s D: branding folder.
- Add an optional ending segment with its own duration, text, logo and optional audio, such as “Follow for more horror stories.” Let the user preview and edit it separately from the story. Show whether the ending is included in the chosen target duration or extends it.
- Preserve the effective branding and ending in each render’s manifest. Check caption, logo and platform safe areas and verify the ending and audio fades in both aspect ratios.

**Done when** two Horror Stories videos inherit the watermark and ending, an override applies to one video, and an older export retains its saved branding.

## Release checks

Start with the project workspace, AI settings and D: storage milestones. Set up D: scratch, browser profile and export paths before running the new project's first end-to-end render. Then deliver publishing and feedback as a second checkpoint, followed by caption styles and branding. At each checkpoint, run the automated suite and a browser workflow. Before calling the production workflow ready, repeat the existing 60-second and five-minute render checks with project storage enabled. Re-export one changed scene and verify the untouched clips are reused. Validate that the video page, folder, SRT, branding and publishing package point to the same render.
