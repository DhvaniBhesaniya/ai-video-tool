# Local AI Video Studio specification

I created the full implementation-ready Markdown handoff for Codex as requested: [Download `LOCAL_AI_VIDEO_STUDIO_SPEC.md`](sandbox:/mnt/data/LOCAL_AI_VIDEO_STUDIO_SPEC.md).

## What the specification decides

The recommended system is **not** a heavyweight local text-to-video model. On an unknown Intel i3 with 16 GB RAM and assumed integrated graphics, that would be too slow and unreliable for a practical production workflow. The specification instead defines an **AI-directed deterministic animation studio**: a local LLM converts your polished script into a strict storyboard, original vector assets and templates generate scenes, Playwright renders them, local TTS creates narration, and FFmpeg produces the final MP4. This gives you a realistic path to zero mandatory API cost and no per-video software limit, while keeping the unavoidable limits of CPU time, disk space, heat and electricity explicit.

The architecture supports all six requested formats: **Stickman psychology, Whiteboard explainer, 2D cartoon, Motion graphics, Illustrated documentary, and Kinetic typography**. The build order starts with Stickman because it gives the cleanest end-to-end test of the complete pipeline before adding complexity.

## Repository research and decisions

I independently rechecked the repositories instead of relying on our previous conversation. Chalkboard is currently an MIT-licensed whiteboard/explainer project whose documented stack includes Node, FFmpeg/ffprobe, Playwright Chromium and optional local Piper narration; its architecture is a useful reference for our whiteboard renderer. citeturn984491view0

`Mng-dev-ai/explainer-video` is also MIT licensed and explicitly documents Codex support. It generates HTML animation, records it through Playwright and combines it with narration through FFmpeg; it also supports supplying an external audio file and caches narration. Its workflow is useful, but I deliberately **did not recommend copying its unrestricted AI-written HTML approach**, because our system should accept only schema-validated scene instructions rather than execute arbitrary model-generated code. citeturn984491view1turn799882search4

MoneyPrinterTurbo remains useful as a reference or future B-roll/stock-video adapter rather than the primary animation renderer. Its current repository is MIT licensed, supports Windows, Python 3.11+, WebUI/CLI workflows, configurable `MPT_HOME`, subtitles, music and automated composition. citeturn984491view4turn443288search0

OpenMontage is substantially broader, but the current repository is AGPL-3.0 licensed, so the specification recommends **referencing its production ideas rather than incorporating its code into the core project** unless you deliberately want AGPL obligations. citeturn799882search6turn799882search2

Agentic Video MVP does describe essentially the stick-figure concept we discussed—local script-to-video with Ollama/Mistral and Manim—but at verification time GitHub showed no releases and essentially no adoption, so it is treated as a concept reference rather than a production foundation. citeturn984491view3

## Core technology choices

The primary renderer in the specification is **SVG/HTML + Playwright + FFmpeg** rather than Remotion. Playwright is Apache-2.0 licensed and supports Windows; Rough.js is MIT licensed and is well suited to sketch/whiteboard effects. citeturn101524search6turn101524search8turn101524search9

Remotion remains a possible optional renderer, but its current license is not a conventional permissive open-source license: individuals and certain very small companies can use it free commercially, while larger for-profit organizations require a company license. That makes it less desirable as a mandatory architectural dependency for a tool you may eventually grow beyond personal use. citeturn443288search2turn443288search3

For local reasoning, the specification supports **Ollama first and llama.cpp as a fallback**. Ollama is MIT licensed, while llama.cpp is also MIT licensed and officially provides Windows CPU and other Windows builds. citeturn995148search5turn995148search6turn101524search0turn101524search1

For captions/alignment, `whisper.cpp` is an optional MIT-licensed component rather than something the tool runs unnecessarily for every render. citeturn995148search4

For narration, I changed an important detail from our earlier discussion. The archived `rhasspy/piper` repository was MIT licensed, but current Piper development moved to `OHF-Voice/piper1-gpl`, whose engine is GPL-3.0-or-later. More importantly, Piper’s own licensing documentation warns that individual voice-model rights vary and specifically notes restrictions around some common Lessac-derived voices. Therefore the specification does **not** blindly make Piper the commercial default. citeturn443288search4turn995148search2turn995148search3

Kokoro is instead the preferred TTS adapter candidate, with its current Python package metadata listing Apache-2.0; however, the specification still requires every actual model and voice to have recorded provenance, license and hash before commercial use. citeturn995148search0turn995148search1

## What Codex receives

The file contains the complete product and engineering handoff: repository tree, Windows setup approach, `D:\LocalAIVideoStudio` storage layout, PowerShell environment setup, CPU/RAM/disk throttling, benchmark protocol, provider interfaces, offline fallback behavior, TTS architecture, Hindi/Hinglish handling, narration timing, loudness targets, storyboard JSON schema, security constraints, vector character system, animation grammar, per-style renderer rules, caption rules, music handling, asset provenance, job orchestration, caching, cancellation, resume behavior, final encoding, UI screens, API endpoints, configuration example, golden sample project, QA rules, testing strategy, acceptance criteria, milestone gates, Must/Should/Could priorities, critical pseudocode, an `AGENTS.md`, and the **first exact prompt to give Codex**.

The specification also explicitly directs Codex to build in this order:

**script → offline narration → deterministic storyboard → Stickman SVG scenes → synchronized captions → FFmpeg MP4 → QA**, then add the local LLM planner, scene regeneration and the other five styles.

That order is important because it ensures you get a functioning video generator early instead of spending weeks building AI integrations before the rendering pipeline actually works.

## YouTube-specific safeguards

The transcript you supplied is centered on low-editing faceless formats such as stickman self-improvement, deep explainers, simplified educational content, psychology/philosophy, sleepy facts and quiz formats, so the architecture is deliberately optimized for explanatory and psychology-oriented videos rather than cinematic AI generation. fileciteturn0file0

The specification also accounts for current YouTube policy. YouTube says monetized content should be original and authentic, and its current policy explicitly identifies mass-produced, repetitive or generic AI-templated videos as potentially ineligible for monetization. This means our automation must create materially different substance and visuals rather than simply changing text in the same template hundreds of times. citeturn728945search0turn728945search1

YouTube currently requires disclosure when AI-generated or meaningfully altered material appears realistic enough to be mistaken for reality, while non-realistic animation and ordinary production assistance generally do not require the same disclosure. Disclosure itself does not automatically make a video ineligible for monetization. citeturn728945search3turn728945search4turn728945search5

## Important verification limitation

One part of your request could not be completed automatically: the research environment exposed current repositories, licenses and documentation but did **not** reliably expose each repository’s exact current Git HEAD SHA. Rather than inventing commit hashes, the specification includes a `verify_upstreams.ps1` task that Codex must run during initial setup to record the exact SHA, date and license for every upstream dependency into `docs/LOCKED_UPSTREAMS.md`. This is the reproducible and safer approach.

The downloadable specification is self-contained, so your new Codex project does not need this conversation as context.