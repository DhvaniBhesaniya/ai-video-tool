# Upstream revisions and reuse

The local repositories next to `ai-video-tool` were inspected at these revisions.

| Checkout | Revision | License file | Application decision |
| --- | --- | --- | --- |
| [Chalkboard](https://github.com/Atharva-Kanherkar/chalkboard/tree/1a37083c1955e1df845a9c02736b7c1ebf3c28c3) | `1a37083c1955e1df845a9c02736b7c1ebf3c28c3` | MIT code | Reuse three CC0 music tracks. Reference its typed scenes, sketch drawing and audio mix for Whiteboard. |
| [Explainer Video](https://github.com/Mng-dev-ai/explainer-video/tree/1a534c29ac89cfc5d8ecb68402cbe41b6ef897e4) | `1a534c29ac89cfc5d8ecb68402cbe41b6ef897e4` | MIT | Reference narration caching and externally supplied audio. Keep the render engine on registered scene components. |
| [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo/tree/79f2496a94d65d8b6ffb084997de5495f7384d4b) | `79f2496a94d65d8b6ffb084997de5495f7384d4b` | MIT | Reference word alignment, subtitle wrapping and optional stock-footage composition. |
| [Agentic Video MVP](https://github.com/coosoti/agentic-video-mvp/tree/70cefffd41f1b53492a5f240fb719fad16f2964b) | `70cefffd41f1b53492a5f240fb719fad16f2964b` | MIT | Reference its gesture and Manim scene ideas. Retain the studio’s SVG stick figures. |
| [OpenMontage](https://github.com/tjebastin/openmontage/tree/f633b5f428b9be9a2afecba851dfddd101619756) | `f633b5f428b9be9a2afecba851dfddd101619756` | AGPL-3.0 | Reference the storyboard and pacing review ideas. The core implementation uses original code. |

## Bundled music and voice

The tracks are from Chalkboard’s synthesized [CC0 music library](https://github.com/Atharva-Kanherkar/chalkboard/blob/1a37083c1955e1df845a9c02736b7c1ebf3c28c3/packages/renderer/assets/README.md). Each export records the track's source and SHA-256.

| File | SHA-256 |
| --- | --- |
| `calm.mp3` | `ac52dbf64bb29ece3b3b5951b29b353e5ca1089b1dac97f527c54f8673da2170` |
| `upbeat.mp3` | `644edd92369335944acadbdeded5830b8eaac937a98fdda56f02b86e65c557ee` |
| `wonder.mp3` | `2f6ca394b789abb806ed297bf941185f71918845deaac2b3732ee953a2991d4d` |

Kokoro ONNX is [MIT-licensed](https://pypi.org/project/kokoro-onnx/0.6.1/). The [duration-enabled release](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1) distributes weights from [Kokoro-82M under Apache-2.0](https://huggingface.co/hexgrad/Kokoro-82M). The setup script pins the model and voice hashes. The downloaded files stay in the project’s runtime cache.

## Caption reference and scene images

The studio's caption profiles draw on the Personal Clipper presets in `backend/src/clipper/captions/presets.py` at `230942aa385dd7a97fc570bb621875843e9891f1`. That checkout uses the MIT license. The reference file's SHA-256 is `e29e9bb48753cdccde584d89919c806ef686a31bc49d9192163cc96e0ac190d1`. The studio implements the profiles in its own shared React renderer.

`assets/stills/blue-marble.jpg` is the Apollo 17 photograph `AS17-148-22727`, captured December 7, 1972. Credit NASA Johnson Space Center, Earth Science and Remote Sensing Unit. The NASA image is public domain in the United States. The bundled JPEG has SHA-256 `13419b34c17722be52b4a71a7f0beb3ecc8673183c8a2cee8572d5cd9bbe3f93`. The render manifest records the source, credit and hash. [NASA source and revision](https://svs.gsfc.nasa.gov/30613) · [NASA media usage](https://www.nasa.gov/nasa-brand-center/images-and-media/)

For project-specific stills, Pexels is one source for media that can be incorporated into edited videos under its terms. Save the source and check the terms for the intended use before uploading a still. [Pexels terms](https://www.pexels.com/terms-of-service/)

## Project skills

| Skill | Audited revision | Notes |
| --- | --- | --- |
| [Playwright CLI](https://github.com/microsoft/playwright/tree/485eddcf96c1d14afefe719a1215e61c7a3c7b6c/packages/playwright-core/src/tools/skills/playwright-cli) | `485eddcf96c1d14afefe719a1215e61c7a3c7b6c` | Apache-2.0. Command documentation and references. Browser storage and upload examples are separate from the studio runtime. |
| [FFmpeg](https://github.com/ianinspire/agent-skills2/tree/92c327e525da69c9ad3812fd223a1770e977c2e3/ffmpeg) | `92c327e525da69c9ad3812fd223a1770e977c2e3` | MIT. Standard-library Python helpers launch local media tools and act on selected files. The visual handoff helper can replace its output directory with explicit overwrite. |
| [Frontend Testing Debugging](https://github.com/openai/plugins/tree/981b02c0c44058b595f3b4180002c3ae3c806d40/plugins/build-web-apps/skills/frontend-testing-debugging) | `981b02c0c44058b595f3b4180002c3ae3c806d40` | Markdown and UI metadata. The snapshot has no standalone license for this skill, so the local installation is excluded from Git. |

The eight studio-specific skills live in `.agents/skills/`. The launcher manages runtime dependencies separately.

## Prompt library source

The prompts come from `awesome-opus5-5-videos` at `92aee2f586ac0715cb3cbcb6384834f98a33383d` (MIT, `prompt-library/LICENSE`). The
full archive of all 703 prompts, with creator credits and source URLs, is kept in `ai-prompt/awesome-opus5-5-videos/`.
[Pinned source and credits](https://github.com/yihui-dev/awesome-opus5-5-videos/tree/92aee2f586ac0715cb3cbcb6384834f98a33383d)

On 2026-12-08 the studio's copy was curated with `scripts/curate_prompt_library.py`:

1. A keyword filter removed partial prompts and 3D, shader, game, interactive and web-UI prompts, leaving 88 candidates.
2. The Auto AI router (Groq `openai/gpt-oss-120b`, with Gemini as fallback) scored each candidate 0-10 for a narrated
   stock-photo and motion-graphics studio, and rewrote the useful ones as direction cards in its own words. 79 were reviewed;
   9 were not because of free-tier rate limits. Scores: 0-2 for 54 prompts, 3-6 for 15, 7-8 for 10.
3. The 10 prompts scoring 7 or more became `prompt-library/directions.json`. `prompt-library/videos.json` and
   `prompt-library/prompts/` now hold only those 10 source prompts; the other 693 copies were removed from the studio copy.

Each card records the source slug, author, post URL and reviewing model. `prompt-library/studio-directions.json` holds seven
studio-written cards (horror, mystery, history, nature and space, psychology, finance shorts, kids and mythology) for genres
the library did not cover. The studio never executes prompt text; cards only guide the director as data.

The **Guided walkthrough**, **Speech emphasis**, **Phrase reveal**, **Feature spotlight** and **Story reveal** presets were
written earlier from library ideas in the studio's own words. [Process reference](https://x.com/Ror_Fly/status/2102853258582880547) · [Typography reference](https://x.com/Gdgtify/status/2105570411870130294) · [Feature reference](https://x.com/UtsavChopra30/status/2108510252404560359) · [Story reference](https://x.com/N01ennn/status/2108520767092597182)
