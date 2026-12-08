# Quality upgrade plan: from template videos to real-asset videos

Goal: scripts become videos with real imagery, motion and mood, not only stick figures and 14 icons. CPU-only i3, 16 GB RAM, slow renders are fine, offline-first, cloud optional.

## 0. Where the tool stands today

Strong: validated storyboard contract, offline fallback, shared preview/export renderer, Kokoro narration with word timing, caption styles, scene cache, project workspace, 42 passing tests.

Limit: the only things a scene can show are 6 templates x 7 actions x 14 props, chosen by regex keywords (`fallback_visual`) or by a small Qwen model that just picks from that list. Only one bundled still (`blue-marble`), matched by hard-coded words. So every topic outside "phone/clock/brain/goal/..." looks alike.

Fix: add a **media layer** (real stills and clips, with licences recorded) and a **richer director output** (what the scene should show, not which template). Keep everything validated against the schema; never execute model output.

## 1. How the reference repos work, and what to take

| Repo | What it really is | Take | Leave |
| --- | --- | --- | --- |
| explainer-video (MIT) | No scene library. An agent hand-writes one HTML/GSAP page per video, TTS per segment, Playwright real-time recording, ffmpeg mux. No captions, no music, no QC. | `__done` handshake, ffprobe-measured segment durations, TTS cache keyed by voice+text hash. | Freeform HTML (violates your no-executed-model-code rule), Edge TTS (cloud), CDN GSAP. Your tool is already ahead here. |
| chalkboard (MIT) | Typed SceneScript JSON (13 element types), RoughJS sketch look, Graphviz auto-layout, Piper TTS, mood-tagged CC0 music with sidechain ducking, `cinematic` format with Ken Burns + transitions, deterministic **layout repair pass**, optional vision self-critique, stub provider for tests. | Graphviz-WASM auto-diagrams, layout-repair pass, sidechain ducking, mood-tagged music, cinematic format ideas, stub provider. | Paid `gpt-image-2`, OpenAI vision critique. |
| OpenMontage (AGPL, ideas only) | Agent-driven: research -> proposal -> script -> scene_plan -> assets -> edit -> compose -> publish. Schema-checked checkpoints, human approval gates, **slideshow-risk score** (repetition, decorative visuals, weak motion, shot intent, typography overreliance), post-render check (ffprobe, 4 sampled frames, audio levels, subtitles), provider selector with local fallback. | The slideshow-risk check, post-render self-review, checkpoint-per-stage with resume, selector-with-fallback pattern. | Its code (AGPL: write your own), CLIP/BLIP, Remotion-first, paid video models. |
| MoneyPrinterTurbo (MIT) | Script -> LLM search terms -> Pexels/Pixabay/Coverr per term -> crop to clip length (3 s) -> concat -> BGM. No relevance scoring, no scene planning, no QC. | Per-term search with 24 h cache, URL de-dup, pick smallest rendition that fills the canvas, rotate terms in script order, orientation filtering, API-key rotation/redaction, subtitle `pop_spring` animation. | Its randomness: it is a slideshow generator, which is the low-quality outcome you want to avoid. |

Takeaway: none of them solves "good-looking" by itself. OpenMontage's gates and Chalkboard's layout repair are the most useful quality ideas. MoneyPrinterTurbo's stock fetching is the most useful asset idea. Combine them with your stronger typed storyboard.

## 2. Is the prompt library worth it?

Facts (703 entries): 369 motion, 117 3D, 116 explainer, 101 interactive. Median prompt is 221 characters; 478 are under 300. 207 are partial. Tags: canvas 267, svg 183, three.js 131, shader 92, gsap 86. Only 9 mention voiceover, 5 subtitles; they are almost all "ask Claude to write a self-contained HTML/JS animation".

Verdict: **moderate value, not as prompts for your director, high value as a design-vocabulary mine.**

- They are instructions for a model to write code. Your rules forbid executing model-generated code, so they cannot be run as-is. 3D (117) and interactive (101) need renderers you do not have, so ignore those 218 for now.
- Most are one-line "go all out" prompts with no design content. The useful ones are the long, specific ones (about 56 over 1,500 characters).
- Their real value: they show **what good motion/explainer videos contain** (camera moves, pacing, typographic treatments, palettes, reveal patterns).

How to use it to the maximum:
1. **Mine, don't mirror.** Offline script: filter explainer + motion, non-partial, > 600 chars (about 150-250 entries). Use a model once, in a dev-time job, to extract per entry: scene types, transition style, palette, typography, pacing, easing. Output a hand-reviewed `design-patterns.json` of 30-60 reusable "looks". This is your own content, which avoids licence tangles (record the source slugs in provenance).
2. **Turn patterns into registered components**, e.g. "recipe ingredient pour", "timeline history", "counter/stat reveal", "map callout", "layered diagram build". Each becomes a typed scene template with parameters.
3. **Feed 3-5 matching patterns into the director's prompt** by style and topic (retrieval), instead of the current 7 generic presets.
4. **Keep the browsing UI** as a reference shelf for you, but do not expand it.
5. Skip: 3D/interactive for now; revisit if you add a Three.js scene type.

## 3. Asset sources (what gives "high-level stock")

Rule from AGENTS.md: record origin, revision, licence, hash for every asset; check asset rights separately from code rights. Store in `.studio/assets/` with a `manifest.json` per asset (`source_url`, `author`, `licence`, `licence_url`, `sha256`, `fetched_at`, `query`).

### Free online sources (free keys, you sign up, I wire them)
| Source | Content | Key | Notes |
| --- | --- | --- | --- |
| Pexels API | photos + video | free key | Good all-round; attribution not required but keep record. Do not redistribute assets standalone. |
| Pixabay API | photos, video, illustrations, vectors, music | free key | Check current terms; no key rotation abuse. |
| Unsplash API | photos | free key | Demo tier is rate limited; hotlink/attribution rules apply. Photos only. |
| Wikimedia Commons | photos, diagrams, maps, history | none | Licences vary per file (CC0/CC-BY/CC-BY-SA); the API gives licence + author, store them and show credit in the video description. |
| NASA Images, Library of Congress, Smithsonian Open Access, Met Museum Open Access, Rijksmuseum | space, history, art | none or free | Largely public domain / CC0. Great for documentaries. |
| Internet Archive / Prelinger | old footage, film | none | Check per-item licence. |
| Openverse | CC-licensed meta-search | none | Filter to CC0/CC-BY. |
| Coverr | stock video | free key | Mostly vertical/horizontal b-roll. |
| Mixkit / Pixabay Music / Free Music Archive / Jamendo | music | varies | Prefer CC0/Pixabay licence; CC-BY needs credit. |
| freesound.org | SFX | free key | Filter CC0. |
| Kenney.nl, OpenGameArt, SVG Repo, unDraw, Openmoji, Twemoji | icons, vector props | none | Kenney = CC0; unDraw/SVG Repo licences vary, record each. |

I'd start with **Pexels + Pixabay + Wikimedia Commons + NASA**, then add the rest.

Legal caveats I can't settle for you: YouTube monetisation with stock is generally fine for these licences, but check each provider's current terms before relying on them. Avoid images of recognisable people, logos and trademarks.

### Local generated images (free, slow, optional)
- Stable Diffusion 1.5 + LCM LoRA (4 steps) or SD-Turbo via **FastSD CPU** / stable-diffusion.cpp / OpenVINO. On an i3-1125G4 expect roughly 20 seconds to a few minutes per 512x512 image (my estimate, to be measured here). Upscale with Real-ESRGAN-ncnn or Lanczos.
- Use for backgrounds and mood plates, not hero shots; generate overnight in a queue and cache by prompt hash.
- Licence: SD 1.5 CreativeML OpenRAIL-M, SD-Turbo non-commercial research licence (do **not** use it for monetised channels). Check any model before use.

### Paid/optional cloud (you said optional)
Hosted image/video models and LLMs behind the existing "AI providers" setting. Not required for any milestone.

### What I need from you (free)
1. Pexels, Pixabay and (optional) Unsplash, Freesound API keys.
2. A decision on cloud LLM: optional Gemini or Groq free-tier key for better scene planning than Qwen 4B.
3. Install, if you agree: Piper (extra voices), faster-whisper `base`/`small` (word alignment of uploaded audio), FastSD CPU (optional).
4. Your video niches (horror, psychology, tech, finance, history, ...) so we pick asset categories and palettes.

## 4. Pipeline design

```
script
 -> beat splitter (LLM or rules; by meaning, 8-25 words, not fixed 24)
 -> director v2 (per beat: JSON, schema validated)
      scene_type, mood, setting, subjects[], search_queries[2-4], image_prompt,
      camera (ken_burns | push | pan | static), transition, on_screen_text,
      emphasis_words[], sfx[], diagram? (graphviz-like nodes/edges)
 -> asset resolver
      1. user uploads / project library  2. local cache (hash)
      3. Pexels/Pixabay/Wikimedia/NASA search (per query, cached 24 h, de-duped)
      4. optional local diffusion queue  5. registered SVG/props fallback
      score = keyword overlap + orientation + resolution + duration + novelty (no repeat)
 -> review UI: top 4 candidates per scene, accept/swap/regenerate (existing scene picker)
 -> deterministic layout (shared preview/export)
 -> render (Chromium frames -> FFmpeg clips -> concat + audio mix)
 -> QC gate (section 6) -> export + provenance manifest
```

Schema additions (all optional, backward compatible with existing drafts): `Scene.media: [{asset_id, kind: image|video|svg, crop, ken_burns:{from,to}, in, out}]`, `Scene.mood`, `Scene.transition`, `Scene.overlay_text`. Reviewed-storyboard hash must include media choices so cached clips invalidate correctly.

Asset-to-scene matching without CLIP (too heavy): lexical match of director `search_queries` against provider tags/titles/alt text, plus small-model re-rank using only titles (text, cheap), plus hard filters (orientation, >= output size, licence allowed).

## 5. Rendering quality settings

| Setting | Recommendation |
| --- | --- |
| Final | 1080p (landscape 1920x1080, Shorts 1080x1920), 24 or 30 fps, H.264 High, CRF 18-20, `-preset slow` (time is OK), yuv420p, AAC 192k, +faststart |
| Source stills | >= 2x output for Ken Burns (so 3840 wide for 1080p). Reject smaller. |
| Ken Burns | 3-6% zoom over scene, alternate directions, ease in/out; never zoom into upscaled blur |
| Stock video | Prefer 1080p, trim 3-6 s per shot, slow-mo 0.8x only if source is 50/60 fps |
| Shot length | 3-6 s average; no scene > 8 s without a change; change something (image, camera, text) every 3-4 s |
| Transitions | Mostly cuts and 8-12 frame crossfades. Whip/zoom sparingly. Never the same transition 3 times in a row |
| Colour | One palette per video, a light colour grade/LUT applied to all stock so mixed sources feel consistent, subtle grain/vignette |
| Captions | 2 lines max, safe area 90% width / 80% height (Shorts: keep out of bottom 20%), 40+ px at 1080p, outline or box for contrast; word highlight when timing exists |
| Voice | Kokoro, one voice per video; loudness -16 LUFS (YouTube-safe) via `loudnorm` |
| Music | -22 to -26 dB under speech, sidechain ducking, fade in/out; mood-matched |
| Hindi/Hinglish | Evaluate Kokoro Hindi voices and Piper hi voices on your scripts; verify before promising |

## 6. Quality gates (automated, from OpenMontage/Chalkboard ideas)

Per storyboard (before render): slideshow-risk score = repeated template/asset runs, scenes with no media, same camera move x3, text-only scenes > 20%, scenes > 8 s, asset reuse, low resolution. Fail with a readable list.
Per render (after): ffprobe streams/dimensions/duration vs expected, 4+ sampled frames checked for black/blank/clipped text, audio loudness, silence > 1.5 s, caption in safe area, SRT present. Required by AGENTS.md before marking an export complete.
Tests: asset-resolver unit tests with a stub provider (no network), scoring tests, schema back-compat tests, deterministic timing tests.

## 7. Best settings by video type

| Type | Visuals | Pace | Audio | Notes |
| --- | --- | --- | --- | --- |
| Horror stories | dark stock/photos, fog/noise overlays, slow push-ins, heavy vignette, minimal text | slow, 5-7 s shots | low drone, sparse SFX, quiet music | avoid gore/real people; generated plates work well |
| Psychology/self-help | stickman/whiteboard + calm stock + big-word callouts | 4-5 s | calm music | use Kinetic text for the key line |
| History/documentary | public-domain archive stills, maps, Ken Burns, date captions | 5-8 s | orchestral/ambient | Wikimedia/LoC/NASA; show source credits |
| Tech/AI explainers | UI-like graphics, diagrams (Graphviz), stats, motion graphics | 3-4 s | upbeat | animated bars, node graphs |
| Finance/business | charts, counters, city/office stock | 3-4 s | upbeat/neutral | only numbers spoken in script |
| Shorts (9:16) | one subject per shot, big captions, 2-3 s cuts | fast | punchy | hook in first 2 s, loop ending |

## 8. Phased roadmap

**Phase A: media foundation (about 1 week of work)**
1. `studio/assets.py`: manifest schema, hash, licence fields, local library, cache.
2. Provider adapters (Pexels, Pixabay, Wikimedia, NASA) with stub; keys stored with existing secret mechanism; per-query 24 h cache.
3. Schema: scene `media`, backward compatible; Ken Burns + image/video layers in `renderer/` shared by preview/export.
4. Tests + provenance in render manifest.

**Phase B: director v2**
5. Beat splitter by meaning; director returns queries, mood, camera, transition.
6. Resolver scoring, de-dup, top-4 candidates in the Visuals tab.
7. Mine prompt library to `design-patterns.json`; retrieve per style/topic.

**Phase C: look and feel**
8. Palette + colour grade pass, vignette/grain, transitions set, text callout components, Graphviz-WASM diagram scene, 10-20 more registered scene components from mined patterns.
9. Mood-tagged music + sidechain ducking, loudnorm, optional SFX from Freesound (CC0).

**Phase D: gates and polish**
10. Slideshow-risk + post-render QC; layout-repair pass.
11. Optional local diffusion queue; optional cloud LLM planner.
12. Hindi/Hinglish voice benchmark; external audio alignment with faster-whisper.

## 9. Performance on an i3 / 16 GB

Prefetch and cache all media before render; downscale stock to output size once; render scene clips one at a time (already done); keep the LLM and Chromium from running together (director first, then unload); diffusion runs in a separate queue, never during render. Expect 5-15 minutes of render per minute of video at 1080p with stock; that is acceptable per your note.

## 10. Risks

- Licence drift: provider terms change; store the licence snapshot with each asset.
- Irrelevant footage: keyword matching is imperfect, hence top-4 review in the UI and a "no-match falls back to registered art" rule.
- Network dependence: stock fetch is the only online step; once cached, renders are offline.
- AGPL: do not copy OpenMontage code.
- Faces/trademarks in stock: filter by tags/title; user review.

---

# Part 2: "Give a detailed prompt script, get a finished video"

## 11. The Prompt Script format (the input you imagine)

One document holds everything. Anything you leave out, the director fills in; anything you write is treated as a hard instruction and validated, not guessed.

```text
---
title: The Last Train
length: 6:00            # 10s .. 10min; director sizes scenes to fit
format: 16:9            # or 9:16
style: cinematic        # registered style, or "auto"
mood: dark, slow, tense
palette: desaturated teal + amber
voice: kokoro/michael   # language: en | hi | hinglish
music: mystery, low
captions: karaoke
assets: stock+generated # stock | generated | uploaded | svg-only | mixed
avoid: gore, real faces, logos
---
## Scene 1 (hook, 0:00-0:12)
NARRATION: It was 11:47 PM when the last train left the station.
VISUAL: empty platform at night, fog, flickering lamp
CAMERA: slow push-in
SFX: distant train horn
## Scene 2
NARRATION: ...
```

Rules: the narration stays in reading order and is the only spoken text; `VISUAL/CAMERA/SFX/TEXT/TRANSITION/MUSIC` lines are optional per-scene overrides; a bare script with no directives still works (director decides everything). Parsing is deterministic code, not a model, and everything is validated against the storyboard contract. A "Brief mode" (already exists) can expand a short idea into this format for you to edit.

## 12. Length tiers (10 seconds to 10 minutes)

| Tier | Plan | Notes |
| --- | --- | --- |
| 10-60 s (Shorts) | 4-12 scenes, 2-3 s cuts, hook in 2 s, big captions | 1080x1920; fully reviewable scene by scene; can render at final quality |
| 1-3 min | 10-35 scenes | draft at 720p then final at 1080p |
| 3-10 min | 35-150 scenes, chapter markers, B-roll variety rules, music changes per chapter | render in resumable chunks, overnight; cache each scene clip; one scene change re-renders only that clip |

Always: a fast **draft render** (low-res, stills only, no transitions) to approve pacing, then the slow **final render**. Never lose progress: every stage writes a checkpoint (script parsed, storyboard, assets resolved, narration, clips) and can resume.

## 13. Global free sources by job (verify each provider's current limits and terms before relying on them; I could not check them live)

| Job | Free options |
| --- | --- |
| LLM director (optional) | Google AI Studio (Gemini) free tier, Groq, Cerebras, Mistral free tier, OpenRouter `:free` models, Cloudflare Workers AI, NVIDIA NIM, GitHub Models. Local: Ollama Qwen 2B/4B (already working). Via the existing OpenAI-compatible profile or the FreeLLMAPI router |
| Stock photo/video | Pexels, Pixabay, Unsplash (photos), Coverr, Mixkit |
| History/science/art | Wikimedia Commons, NASA Images, Library of Congress, Smithsonian Open Access, Met Open Access, Rijksmuseum, Europeana, Internet Archive, Openverse |
| Icons/vector/illustration | Kenney (CC0), OpenMoji, Twemoji, SVG Repo, unDraw, Lucide, Tabler icons |
| Generated images | Local FastSD CPU / SD 1.5 + LCM (slow, free); Cloudflare Workers AI (FLUX-schnell/SDXL free allowance); Pollinations (keyless FLUX); Hugging Face Inference free; AI Horde (crowd GPUs, queued); Gemini image free tier |
| Music | Pixabay Music, Free Music Archive, Jamendo, Incompetech (CC-BY), YouTube Audio Library (manual download), your bundled CC0 tracks |
| SFX | Freesound (filter CC0), Pixabay SFX, Mixkit SFX |
| Voice | Local Kokoro (done), Piper (many languages incl. Hindi), Google Cloud TTS / Azure free monthly quotas; ElevenLabs free tier is limited and has commercial restrictions; Edge TTS is unofficial and online, so keep it optional |
| Alignment | Local faster-whisper `base`/`small` for uploaded narration |
| Fonts | Google Fonts (OFL), bundled locally |

Practical stack for best quality at zero cost: Gemini or Groq (planning) + Pexels/Pixabay/Wikimedia/NASA (real imagery) + Cloudflare or local diffusion (gap-filling plates) + Kokoro/Piper (voice) + Pixabay/FMA (music) + Freesound (SFX), all cached and licence-logged.

## 14. How we get closest to "the dream"

1. **Prompt Script parser + validator** (section 11).
2. **Director v2** produces per-scene visual intent, search queries, camera, transition, mood.
3. **Asset resolver** with fallbacks: uploaded -> cache -> stock search -> generated plate -> registered SVG art. The tool never shows an empty scene.
4. **Style packs** (cinematic horror, documentary, explainer, motion graphics, shorts, kinetic type) that bundle palette, fonts, transitions, caption look, music mood, pacing rules. This is where the mined prompt-library patterns live.
5. **Auto-review loop**: slideshow-risk + frame QC; auto-swap weak scenes (low resolution, repeated asset, no match) and re-render only those.
6. **One-click variants**: same script as 16:9 and 9:16, different style packs.
7. **Honest limit**: stock + generated stills + motion graphics can look polished and cinematic; true generated video of specific actions (a character walking, a specific event) is not realistic on an i3 or free tiers. The tool should say when a scene can't be shown literally and use a metaphor/atmospheric shot instead.

## 15. Questions for you (answers shape the first build)

1. Main niches/channels and languages (English, Hindi, Hinglish)?
2. Which AI/asset accounts will you create keys for (Pexels, Pixabay, Gemini, Groq, Cloudflare, Freesound, Unsplash)?
3. Cloud allowed for scripts (privacy), or must scripts stay on this laptop?
4. Monetised channel? (decides which licences and image models are allowed)
5. Typical length and orientation split (Shorts vs 5-10 min)?
6. How much hands-on review do you want: fully automatic, or approve scenes first?
7. Any reference videos/channels whose look you want to match?

---

# Build status (updated 2026-12-08, built on the tool-building laptop)

## Done and tested here (68 automated tests pass)

| Area | What exists | Files |
| --- | --- | --- |
| Secrets | Keys live in a git-ignored `.env` (see `.env.example`); `info.txt` is untracked and ignored. Values are never logged or returned by the API. | `studio/secrets.py`, `.gitignore` |
| Auto AI router | New **Auto** director. A deterministic policy ranks Gemini, Groq, FreeLLMAPI, saved profiles and local Ollama per task (plan, brief, scene). Long scripts prefer Gemini, quick edits prefer Groq. Rate-limited providers cool down, rejected keys are disabled for the session, bad JSON falls over to the next provider, and everything ends in offline rules. The first provider that succeeds is pinned for the rest of the video. **Auto · private** uses only local AI. | `studio/router.py`, `studio/director.py` |
| Search phrases | Each scene carries up to 4 stock-search `queries` (from the AI, or a keyword fallback). They do not change cached clips. | `studio/storyboard.py` |
| Stock assets | Unsplash, Pixabay, Pexels, NASA and (opt-in) Wikimedia adapters. Parallel search, 24 h cache, Unsplash hourly cap, commercial-licence filter, sensitive-content filter, minimum resolution, per-provider download host allowlist, JPEG/PNG verification, duplicate avoidance across scenes. | `studio/assets.py`, `studio/app.py` |
| Provenance | Every stock still stores provider, author, licence, commercial flag, source URL, query, size and fetch time next to the image; the render manifest copies licence and attribution. | `studio/images.py`, `studio/render.py` |
| UI | Director list has **Auto** and **Auto · private**; Visuals tab has **Find stock images for all scenes** and an opt-in Wikimedia checkbox. Built with Vite (not yet clicked through in a browser). | `frontend/` |
| Verified export | Two stock stills (Unsplash + NASA) rendered to a 1280x720 H.264 MP4, 6.4 s, licence records in the manifest, frames inspected. | |

## Findings from live checks

- Groq's edge blocks Python's default `User-Agent` (HTTP 403, code 1010). Fixed by sending `LocalAIVideoStudio/1.0`.
- Gemini model access differs per key: `gemini-2.5-flash` returned 404 on one key and worked on the other; `gemini-3.8-flash` returned 503 under load. The router now keeps up to three chat models per provider.
- Generic Wikimedia queries can return real people and sensitive news photos, so automatic fill excludes it unless the user opts in.
- Stock photos may show brand logos (a sample showed visible shoe branding). Review scenes before publishing.
- Pexels was not issuing new API keys; Pixabay's docs page was rate-limiting. Neither is needed to run.
- Ollama was not running on this laptop, so the local path of the router was tested with stubs only.

## Step 2 (also 2026-12-08): prompt scripts, camera and transitions, more sources, curated directions

| Area | What exists | Files |
| --- | --- | --- |
| Prompt Script | Front-matter settings + `## Scene` blocks with NARRATION, VISUAL, CAMERA, TRANSITION, TEXT, SEARCH. Deterministic parser with warnings; plain scripts unchanged; Hindi works. Update storyboard applies it automatically. Guide: [PROMPT_SCRIPT.md](PROMPT_SCRIPT.md). | `studio/prompt_script.py`, `frontend/promptScript.js` |
| Scene contract | `camera` (push in, pull out, pan left/right, static), `transition` (cut, fade, slide, zoom, flash) and `headline` on every scene. `auto` resolves deterministically by scene position in the backend, because each scene is rendered as its own clip. User instructions override the AI; reviewed scenes are never re-overridden. | `studio/storyboard.py`, `renderer/Video.jsx` |
| Director | Receives per-line `visual_hints` and a `creative_direction`; asked to choose camera, transition and headline. | `studio/director.py` |
| Creative directions | Prompt-library prompts are scored 0-10 by the AI router and the useful ones rewritten as short direction cards (`prompt-library/directions.json`). A video can use `auto` (deterministic best match by genre words and style), a card id, or its own words; mood/palette/avoid are appended. | `studio/directions.py`, `scripts/curate_prompt_library.py` |
| Stock sources | Added Smithsonian Open Access (CC0, your key) and Openverse (keyless CC search). Both are opt-in "documentary sources" with Wikimedia. Redirects are followed only to each provider's allowed hosts. Ranking now trusts each provider's own relevance order. | `studio/assets.py` |
| Verified export | Prompt script with fade, flash, push-in, pan and two headlines exported to 1280x720 H.264 (5.96 s); frames inspected. | |

Curation result: of 703 prompts, 88 passed the keyword filter, 79 were scored (9 hit free-tier limits), and 10 scored 7 or
more. Those 10 are the library now; 7 studio-written cards cover horror, mystery, history, nature/space, psychology,
finance shorts and kids/mythology, which the library lacked. The full archive is in `ai-prompt/` (not tracked by git; to
re-curate elsewhere, clone the pinned upstream into that folder and run `scripts/curate_prompt_library.py`).

Bugs found by the browser check and fixed: Windows paths over 260 characters broke saving stills for videos with longer
project/video names (now uses the extended-length path prefix); stock fill had no time budget (now at most 4 downloads and
45 s per scene, with download failures reported in the UI); a one-word fallback search ("steam") could beat the scene's real
subject ("steam train crossing a bridge"), giving a coffee cup (ranking now favours the most specific phrase).

Live findings this step: Gemini image models return 429 on the free tier (no free image generation with these keys);
Pollinations works keyless but watermarks images and returns 1024x576; the Met collection search moved to v1.1 and its object
endpoint was not found; Library of Congress blocks scripted clients; Smithsonian titles describe museum objects, so automatic
fill uses it only when documentary sources are ticked.

## Step 3 (2026-12-08): AI image generation, built and tested with stubs only

| Area | What exists | Files |
| --- | --- | --- |
| Engines | Cloudflare Workers AI (allowlist: FLUX.1 schnell, SDXL-Lightning, SDXL base) and local stable-diffusion.cpp (any checkpoint, optional VAE and LoRA). `auto` uses Cloudflare unless the Director is **Auto · private**, then local. | `studio/generate.py` |
| Quality | Prompts are built from the scene's VISUAL hint (or first search phrase), the style and the user's mood, with a fixed negative prompt (no text, watermarks or deformities). Output is centre-cropped to the video aspect and Lanczos-upscaled to 2560 px. | `studio/generate.py` |
| Provenance | Engine, model id, licence, commercial flag, prompt, negative prompt, seed and settings are stored with each image and copied into the render manifest. | `studio/images.py`, `studio/render.py` |
| UI | Per-scene editable **AI image prompt** + **Generate AI image**, and **Generate AI images for scenes without a still**. Hidden until an engine is configured. | `frontend/` |
| Setup | Step-by-step downloads, keys, model choices and 15 acceptance tests: [PERSONAL_LAPTOP_SETUP.md](PERSONAL_LAPTOP_SETUP.md). | |

Not verified live: no Cloudflare token or local model exists on the tool-building laptop. Cloudflare's free allowance,
response formats and per-image times must be confirmed on the personal laptop (tests 6-8 and 14).

## Not built yet

Stock video clips; beat splitter by meaning; colour grade and palette; Piper and Hindi voices; slideshow-risk and post-render
QC gates; Real-ESRGAN upscaling for generated images; music mood
matching and ducking; FreeLLMAPI live test (code path exists, needs `FREELLMAPI_KEY`); visual-only scenes without narration.

## Handoff for the personal laptop (Codex)

1. Copy `.env.example` to `.env` and add keys there (never commit it). Optional: `PIXABAY_API_KEY`, `PEXELS_API_KEY`, `SMITHSONIAN_API_KEY`, `FREELLMAPI_*`.
2. `python -m unittest discover -s tests` (89 tests; no network needed).
3. Start the studio, paste the example from [PROMPT_SCRIPT.md](PROMPT_SCRIPT.md), press **Update storyboard**, then
   **Visuals → Find stock images for all scenes**; check the manifest `visuals.stills[].rights` after an export.
4. With Ollama running, confirm **Auto · private** plans without any cloud call.
5. Verify the exported MP4 streams, dimensions and duration (AGENTS.md).
