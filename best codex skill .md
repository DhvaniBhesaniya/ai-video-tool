# Best Codex Skills for Your Local AI Video Studio

Your project is not a normal video editor. It is a **local automated video-generation system** where you provide a script and the software turns it into stickman psychology, whiteboard, 2D cartoon, motion-graphics, illustrated-documentary or kinetic-typography videos with narration, captions and final MP4 output. That matches the faceless-video direction in the transcript you shared, especially the emphasis on simple visual formats, AI narration and low-editing workflows. fileciteturn0file0

The important distinction is that **Codex skills are not the video software itself**. A skill is a `SKILL.md` package that teaches Codex a reusable workflow; FFmpeg, Playwright, Ollama, Kokoro, Chromium and your renderer are still runtime software that the project must install separately. OpenAI's current documentation describes skills exactly this way: reusable instructions plus optional scripts, references and assets. citeturn955815search5turn955815search8

## What I would install first

For this project, I would deliberately keep the skill set small. OpenAI itself warns that installing too many overlapping skills consumes discovery context and can make triggering less predictable. citeturn955815search5turn955815search7

| Priority | Skill | Source | Recommendation |
|---|---|---|---|
| Essential | `skill-creator` | OpenAI | Already built into Codex |
| Essential | `skill-installer` | OpenAI | Already built into Codex |
| Essential | `playwright` / Playwright CLI skill | Microsoft/OpenAI ecosystem | Install |
| Essential | `ffmpeg` | ianinspire/agent-skills2 | Install after audit |
| Useful | `frontend-testing-debugging` | OpenAI Plugins | Install |
| Useful | `remotion-best-practices` family | Remotion | Optional |
| Later | motion/audio specialised skills | qiyascc/ai-skills | Optional after audit |
| Avoid initially | all-in-one autonomous video generators | assorted third parties | Don't make them architecture dependencies |

`skill-creator` and `skill-installer` are system skills in the older OpenAI skills catalogue and are intended respectively for creating reusable skills and installing skills from GitHub. The installer defaults to `$CODEX_HOME/skills`, normally `~/.codex/skills`, although OpenAI's newer skill documentation standardises repo-local skills under `.agents/skills` and user-wide skills under `~/.agents/skills`. For this project I recommend the **newer repo-scoped `.agents/skills/` convention**, because your custom video workflows belong with this codebase. citeturn397427view1turn397427view2turn955815search1turn955815search5

### Playwright

This is one of the most important skills for our architecture because the renderer we discussed is based around **HTML/SVG/Canvas scenes rendered by Chromium**. Playwright lets Codex launch the application, inspect generated scenes, capture screenshots, automate browser flows and test visual output. Microsoft's official Playwright CLI publishes an Agent Skill specifically covering browser sessions, snapshots, traces, test generation and video recording. citeturn551233search5

For our system, Playwright would help Codex test things such as:

```text
script
   ↓
storyboard JSON
   ↓
HTML/SVG scene
   ↓
Chromium render
   ↓
screenshots
   ↓
visual QA
   ↓
frames/video
```

It is far more relevant than a generic "video editing" skill because the browser renderer is part of the deterministic engine.

The official Playwright CLI can install its agent skill with:

```powershell
playwright-cli install --skills=agents
```

This creates the `.agents/skills/playwright-cli` layout supported by agents that understand the Agent Skills standard. citeturn551233search5

### FFmpeg

FFmpeg is the backbone of the final media pipeline:

```text
scene frames
+ narration.wav
+ captions
+ music
+ SFX
      ↓
    FFmpeg
      ↓
final-video.mp4
```

I found a genuinely relevant third-party skill at:

```text
github.com/ianinspire/agent-skills2
ffmpeg/SKILL.md
```

Its documented scope covers FFmpeg/FFprobe inspection, transcoding, filters, rendering, audio cleanup and output acceptance, and the skill declares an MIT licence. citeturn664102search4

For your project this is a better fit than skills aimed purely at manual editing because FFmpeg will be executing deterministic render recipes produced by our application.

I would install it **project-scoped**, after reviewing its `SKILL.md` and scripts:

```text
$skill-installer install https://github.com/ianinspire/agent-skills2/tree/main/ffmpeg
```

The built-in installer supports GitHub directory URLs as well as repository/path installation. citeturn397427view1

However, don't let this skill generate arbitrary unrestricted shell commands from model output in production. Your application should expose controlled FFmpeg templates from your own Python/TypeScript code.

### Frontend testing and debugging

Your application will almost certainly have a local interface for:

```text
Paste script
Choose style
Choose voice
Choose aspect ratio
Generate
Preview scenes
Export MP4
```

OpenAI's current `openai/plugins` repository includes the verified `frontend-testing-debugging` skill under:

```text
plugins/build-web-apps/skills/frontend-testing-debugging
```

It covers local development servers, UI regressions, interaction bugs, console errors, responsive layouts and visual QA, falling back to Playwright when a richer browser integration is unavailable. citeturn401486search1

This is useful for developing the **studio UI**, but it should not participate in your video rendering pipeline.

The source can be installed using a compatible skill installer, or copied into:

```text
YOUR_PROJECT\.agents\skills\frontend-testing-debugging\
```

OpenAI currently recommends repo-specific skills in `.agents/skills`. citeturn955815search1turn955815search5

## Remotion and animation skills

There is a strong temptation to base the entire system on Remotion. I would instead make it **an optional rendering backend**, not the core architecture.

Remotion maintains an official agent-skill ecosystem. Its router skill is:

```text
remotion-best-practices
```

and it routes work to specialised skills such as:

```text
remotion-create
remotion-markup
remotion-render
remotion-captions
remotion-multimedia
remotion-studio
remotion-docs
```

The official skill explicitly covers video creation, multimedia, captions and rendering. citeturn397427view3

The agent-plugin portion is MIT licensed, but the Remotion runtime itself uses its own licensing scheme and warns that a commercial licence may be required in some circumstances. That makes it unsuitable as the **only** foundation for your "free forever / zero mandatory subscription" requirement without checking your future usage carefully. citeturn664102search2turn664102search11

I would therefore structure your system as:

```text
Renderer interface
├── SVG/HTML renderer        ← PRIMARY
├── Canvas renderer          ← PRIMARY
└── Remotion renderer        ← OPTIONAL
```

That preserves your ability to make unlimited local videos with the core engine even if you later decide not to use Remotion.

There are also third-party animation skill collections. One verified example is `qiyascc/ai-skills`, an MIT-licensed repository containing motion-rendering and sound-design workflows. Its `Motion Render Pro` focuses on frame-exact motion graphics, while `Motion Sound Design` covers event-based sound design and mastering. citeturn397427view4turn664102search26

Those are interesting **later**, but I would not install them at the beginning because they overlap substantially with capabilities we should encode in our own deterministic project skills.

## The most important skills should actually be ours

For this project, the best solution is not to collect twenty public skills. It is to create about **six small custom skills specifically for our engine**.

OpenAI recommends project skills for precisely this situation: repeatable repository-specific workflows that contain specialised instructions, scripts and references. citeturn955815search3turn397427view2

I recommend creating these.

### `video-storyboard-director`

Purpose:

```text
SCRIPT
 ↓
structured storyboard.json
```

It should never generate executable JavaScript or Python.

Example output:

```json
{
  "video": {
    "aspectRatio": "16:9",
    "fps": 30,
    "style": "stickman_psychology"
  },
  "scenes": [
    {
      "id": "scene_001",
      "narration": "Your brain does not hate work.",
      "duration": 4.8,
      "visual": {
        "template": "desk_procrastination",
        "character": "person_01",
        "emotion": "overwhelmed"
      },
      "motion": {
        "camera": "slow_push",
        "character": "phone_scroll"
      }
    }
  ]
}
```

The LLM chooses values only from a validated schema.

This is a critical security and reliability principle:

```text
LLM
        ↓
JSON specification
        ↓
validator
        ↓
trusted renderer

NOT

LLM
        ↓
arbitrary Python/JavaScript
        ↓
execute
```

That design gives you reproducibility and substantially limits what model output can execute.

### `svg-scene-renderer`

Responsible for:

```text
stickman psychology
whiteboard animation
2D cartoons
simple illustrated documentaries
```

It should know our internal SVG component library:

```text
characters/
expressions/
poses/
props/
backgrounds/
arrows/
charts/
speech-bubbles/
icons/
```

It should translate validated storyboard objects into deterministic SVG/HTML.

### `motion-graphics-renderer`

Responsible for:

```text
kinetic typography
charts
animated call-outs
numbers
timeline animations
icons
zoom/pan
parallax
```

Again, it should compose trusted components rather than write unrestricted code.

### `local-voice-pipeline`

Responsible for:

```text
script
 ↓
Kokoro/Piper
 ↓
WAV
 ↓
normalisation
 ↓
timestamps
```

This is where we encode the exact TTS rules for your project.

It should support adapters such as:

```text
Kokoro
Piper
future local engines
```

rather than hard-coding one voice engine everywhere.

### `caption-aligner`

Responsible for:

```text
narration.wav
      +
script
      ↓
timing
      ↓
captions.json
      ↓
SRT/ASS
```

It can initially use TTS-generated timestamps when available and fall back to `whisper.cpp` when necessary.

### `ffmpeg-mastering`

This would sit **above** the general FFmpeg skill.

It would know our exact approved render operations:

```text
frame assembly
audio mixing
music ducking
subtitle burn-in
H.264 export
AAC audio
thumbnail frame extraction
final media validation
```

It could expose scripts such as:

```text
scripts/render_video.py
scripts/mix_audio.py
scripts/check_output.py
```

instead of permitting Codex to invent FFmpeg command lines every time.

### `video-visual-qa`

This is extremely important if you want very little manual editing.

It should automatically detect:

```text
text outside safe area
caption collisions
empty scenes
missing assets
tiny fonts
black frames
incorrect duration
audio clipping
silence
wrong resolution
wrong aspect ratio
render failures
```

A future version can sample frames and ask a local vision model to identify semantic problems.

## Architecture I recommend Codex builds

For your Intel i3 / 16 GB machine, the overall system should look like this:

```text
                    LOCAL AI VIDEO STUDIO

                            SCRIPT
                              │
                              ▼
                 ┌─────────────────────┐
                 │ Local LLM Director  │
                 │ Ollama / llama.cpp  │
                 └──────────┬──────────┘
                            │
                            ▼
                     storyboard.json
                            │
                     schema validation
                            │
              ┌─────────────┼──────────────┐
              │             │              │
              ▼             ▼              ▼
        SVG Renderer   Canvas Renderer   Typography
              │             │              │
              └─────────────┼──────────────┘
                            │
                            ▼
                    HTML scene files
                            │
                            ▼
                      Playwright
                    Chromium rendering
                            │
                            ▼
                      image frames
                            │
                            │
       SCRIPT ──► Kokoro ───┼──► WAV
                            │
                            ▼
                       captions
                            │
                            ▼
                         FFmpeg
                            │
                            ▼
                    FINAL VIDEO.MP4
                            │
                            ▼
                      Automated QA
```

This design is compatible with your six styles:

| Style | Main renderer |
|---|---|
| Stickman psychology | SVG |
| Whiteboard explainer | SVG |
| 2D cartoon | SVG / Canvas |
| Motion graphics | HTML / Canvas / SVG |
| Illustrated documentary | SVG + still-image motion |
| Kinetic typography | HTML/CSS/SVG |

The beauty is that **one engine can produce all six styles**. They are mostly different component libraries, layouts, animation presets and visual rules rather than six completely different programs.

## Put the important rules in `AGENTS.md`

Skills should handle specialised workflows. Cross-cutting project rules should go into your repository's `AGENTS.md`.

OpenAI explicitly recommends `AGENTS.md` for durable repository guidance, while skills are better for reusable task-specific workflows. citeturn955815search0turn955815search4

Your root file should contain rules approximately like this:

```markdown
# Local AI Video Studio

## Product goal

Build an offline-first automated faceless-video generator.

Input:
- script
- video style
- voice
- output format

Output:
- finished MP4
- subtitles
- thumbnail
- generation metadata

The user should not need timeline editing.

## Supported styles

- stickman psychology
- whiteboard explainer
- 2D cartoon
- motion graphics
- illustrated documentary
- kinetic typography

## Hardware target

Primary target:
- Windows 10/11
- Intel Core i3 class CPU
- 16 GB RAM
- integrated graphics supported
- no CUDA requirement

Do not introduce a mandatory GPU dependency.

## Cost requirement

Core generation must:
- run locally
- require no paid API
- have no per-video charge
- work without a subscription

Cloud APIs may only be optional adapters.

## AI safety boundary

Never directly execute arbitrary model-generated:
- Python
- JavaScript
- PowerShell
- shell commands

AI output must be structured data validated against schemas.

Renderers execute only trusted templates and components.

## Rendering architecture

Preferred:
1. SVG
2. HTML/CSS
3. Canvas
4. Chromium/Playwright
5. FFmpeg

Remotion may exist only as an optional renderer.

## AI architecture

Support provider interfaces.

Preferred local providers:
- Ollama
- llama.cpp

Do not tightly couple business logic to a single model.

## Voice

Preferred local:
- Kokoro
- Piper

Cloud TTS must remain optional.

## Video quality

Every render must be validated for:
- resolution
- duration
- audio
- frame integrity
- subtitle safe area
- missing assets

## Development

Use typed schemas.
Write unit tests for deterministic components.
Use fixture storyboards for renderer tests.
Keep generated media out of Git.
Store models and large caches outside C: where configurable.
```

That one file will influence Codex on **every task** in this project, which is exactly what we want. OpenAI advises keeping `AGENTS.md` focused and using skills for workflows rather than stuffing every process into global guidance. citeturn955815search0turn955815search7

## How I would install and audit skills

Do **not** blindly install random skills because a GitHub README says they work with Codex. A skill can contain scripts and can instruct the agent to execute them. OpenAI's skill format deliberately supports executable scripts, so third-party skills should be treated like third-party software. citeturn397427view2turn955815search8

Before installing any third-party skill:

```text
1. inspect SKILL.md
2. inspect scripts/
3. inspect package.json / requirements
4. inspect network/API dependencies
5. inspect licence
6. check whether it executes downloaded code
7. check whether it reads secrets
8. check shell commands
9. record commit SHA
10. install from that exact revision
```

Your repository should preferably contain something like:

```text
third-party-skills.lock
```

with entries such as:

```yaml
- name: ffmpeg
  repository: ianinspire/agent-skills2
  path: ffmpeg
  revision: <audited-git-sha>
  licence: MIT
```

Then Codex should not silently upgrade it.

For the current OpenAI conventions, use:

```text
PROJECT\
    .agents\
        skills\
```

for project-specific skills and:

```text
C:\Users\<your-user>\.agents\skills\
```

for skills you want available across projects. OpenAI documents `.agents/skills` for repo skills and `~/.agents/skills` for user-wide skills. citeturn955815search1turn955815search2

Codex CLI can show available skills with:

```text
/skills
```

and a specific skill can be explicitly selected using `$skill-name`. Codex can also trigger skills automatically from their `description`. citeturn955815search5

One small complication is that older `$skill-installer` documentation uses `~/.codex/skills`; newer OpenAI documentation prefers `.agents/skills` / `~/.agents/skills`. For a new project in December 2026, I would follow the newer `.agents/skills` convention and use `$skill-installer` primarily for fetching and inspecting candidate skills. citeturn397427view1turn955815search5

## Copy this entire prompt into your new Codex project

This is the prompt I would actually give Codex after creating an empty repository:

```text
You are helping me build an offline-first Local AI Video Studio for Windows.

Read this request completely before changing files.

GOAL
Build an automated faceless YouTube video generator.

I provide:
- a finished script
- desired style
- video format
- preferred voice

The program should produce:
- narration
- visual scenes
- animations
- subtitles
- music/SFX mix
- final MP4
- thumbnail
- generation metadata

I should not need to edit a timeline manually.

TARGET HARDWARE
Design for:
- Windows 10/11
- Intel Core i3-class CPU
- 16 GB RAM
- integrated graphics may be the only GPU
- approximately 200 GB secondary-drive storage available

The core system must not require CUDA or a discrete GPU.

SUPPORTED VIDEO STYLES
1. Stickman psychology
2. Whiteboard explainer
3. 2D cartoon
4. Motion graphics
5. Illustrated documentary
6. Kinetic typography

NON-NEGOTIABLE ARCHITECTURE

Core generation must:
- work locally
- have zero mandatory subscription cost
- permit unlimited local renders
- avoid per-video API charges
- keep cloud APIs optional only

Preferred stack:
- Python for orchestration/backend
- TypeScript where browser rendering benefits from it
- SVG
- HTML/CSS
- Canvas when required
- Playwright/Chromium
- FFmpeg
- Ollama and/or llama.cpp
- Kokoro TTS
- Piper TTS fallback
- optional whisper.cpp

DO NOT allow an LLM to generate arbitrary executable Python, JavaScript,
PowerShell, Bash, or shell commands and execute them.

The model should create only constrained structured specifications.

Use:
script
→ storyboard JSON
→ JSON Schema/Pydantic validation
→ deterministic renderer
→ rendered frames
→ FFmpeg
→ QA
→ final MP4

Render code and templates must be trusted source-controlled code.

SKILL SETUP

First inspect which Codex skills are already available.

Do not reinstall system skills such as skill-creator or skill-installer if
Codex already provides them.

Use project-scoped skills in:
.agents/skills/

Do not install anything globally unless absolutely necessary.

Investigate and, after source review, install ONLY these external skills if
they are compatible with the current Codex skill system:

1. Official Playwright agent skill / Playwright CLI skill.
2. FFmpeg skill from:
   https://github.com/ianinspire/agent-skills2/tree/main/ffmpeg
3. OpenAI frontend-testing-debugging skill from:
   https://github.com/openai/plugins/tree/main/plugins/build-web-apps/skills/frontend-testing-debugging

Treat all third-party skill content as untrusted until audited.

Before installing each:
- read SKILL.md
- read every script it may execute
- check dependencies
- check network calls
- check licence
- check secret/environment-variable access
- check command execution
- record repository commit SHA

Do not automatically install qiyascc skills, Remotion skills, all-in-one
video-generation skills, or other skill packs yet.

If Remotion is considered, keep it an OPTIONAL renderer only.

CUSTOM PROJECT SKILLS

Use $skill-creator to create these repo-local skills:

.agents/skills/video-storyboard-director
.agents/skills/svg-scene-renderer
.agents/skills/motion-graphics-renderer
.agents/skills/local-voice-pipeline
.agents/skills/caption-aligner
.agents/skills/ffmpeg-mastering
.agents/skills/video-visual-qa
.agents/skills/windows-cpu-performance

Keep each SKILL.md concise.

Put detailed information in:
references/

Put deterministic reusable utilities in:
scripts/

Do not duplicate large documentation inside SKILL.md.

CUSTOM SKILL RESPONSIBILITIES

video-storyboard-director
- transform a script into validated storyboard JSON
- select only registered scenes, components and animation presets
- never output executable code

svg-scene-renderer
- implement reusable SVG scene components
- support stick figures
- whiteboard drawings
- characters
- props
- charts
- arrows
- icons
- expressions
- speech bubbles
- backgrounds

motion-graphics-renderer
- kinetic typography
- charts
- counters
- camera moves
- transitions
- layout animation
- infographic sequences

local-voice-pipeline
- Kokoro adapter
- Piper adapter
- WAV output
- normalisation
- voice configuration
- duration metadata
- provider abstraction

caption-aligner
- create timing information
- consume TTS timestamps when available
- optional whisper.cpp fallback
- output JSON/SRT/ASS
- enforce caption safe areas

ffmpeg-mastering
- assemble frames
- mux narration
- music/SFX mixing
- ducking
- subtitle burn-in
- H.264 output
- AAC audio
- thumbnail frame extraction
- ffprobe validation

video-visual-qa
- detect blank frames
- incorrect aspect ratio
- missing visuals
- subtitle collisions
- text overflow
- unreadable font sizes
- silence
- clipping
- wrong duration
- corrupt MP4

windows-cpu-performance
- tune concurrency for 16 GB RAM
- avoid excessive Chromium workers
- control render cache
- provide low-memory rendering mode
- move models/cache/output to configurable secondary drive
- avoid CUDA assumptions

PROJECT GUIDANCE

Create AGENTS.md containing durable architecture rules.

It must state:
- offline-first
- CPU-friendly
- deterministic rendering
- validated AI output
- no arbitrary model-generated executable code
- no mandatory cloud APIs
- no mandatory subscription
- Remotion optional only
- tests required for deterministic render components
- quality checks required before accepting final MP4

PROJECT STRUCTURE

Design approximately:

apps/
  studio/

packages/
  core/
  storyboard/
  render-svg/
  render-canvas/
  audio/
  captions/
  ffmpeg/
  qa/
  providers/

assets/
  characters/
  props/
  icons/
  backgrounds/
  fonts/
  music/
  sfx/

schemas/
  storyboard.schema.json

tests/
  fixtures/
  render/
  integration/

.agents/
  skills/

Do not build the entire product immediately.

FIRST PHASE ONLY

1. Inspect environment.
2. Inspect currently available Codex skills.
3. Create AGENTS.md.
4. Create architecture documentation.
5. Audit the three proposed external skills.
6. Install only verified suitable project-scoped skills.
7. Scaffold the custom skills using $skill-creator.
8. Define storyboard schema.
9. Build one tiny vertical proof of concept:
   script
   → local/mock storyboard
   → SVG stickman scene
   → Kokoro or temporary local audio
   → Playwright frame rendering
   → FFmpeg MP4
   → automatic validation

Use a 10–15 second test clip.

Do not add a database.
Do not add authentication.
Do not add cloud deployment.
Do not add Kubernetes/Docker unless actually required.
Do not add paid services.
Do not optimise for enterprise scale.

After phase one, report:
- files created
- skills installed
- exact skill source revisions
- dependencies required
- what ran successfully
- benchmark CPU/RAM usage where possible
- failures
- next recommended phase

Do not claim something works unless you have actually run the relevant test.
```

That prompt gives Codex a much better starting point than telling it simply to "build an AI video generator".

The main principle is:

**use public skills to teach Codex general tools, and create our own skills for the architecture that differentiates the product.**

You do **not** need fifty skills. For this project, I'd begin with **Playwright + FFmpeg + frontend testing**, keep the built-in **skill-creator / skill-installer**, and create our own **storyboard, SVG rendering, motion, voice, caption, mastering and QA skills**. That produces a controlled system designed around your laptop rather than an unstable collection of unrelated AI video projects.

Installing these skills also does **not** give free model credits or magically make video generation unlimited. The unlimited part comes from choosing local runtimes such as Ollama/llama.cpp, local TTS, SVG/Chromium rendering and FFmpeg; the skills merely teach Codex how to build and operate those systems correctly. citeturn955815search5turn955815search8