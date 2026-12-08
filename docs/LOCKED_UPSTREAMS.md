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

## Project skills

| Skill | Audited revision | Notes |
| --- | --- | --- |
| [Playwright CLI](https://github.com/microsoft/playwright/tree/485eddcf96c1d14afefe719a1215e61c7a3c7b6c/packages/playwright-core/src/tools/skills/playwright-cli) | `485eddcf96c1d14afefe719a1215e61c7a3c7b6c` | Apache-2.0. Command documentation and references. Browser storage and upload examples are separate from the studio runtime. |
| [FFmpeg](https://github.com/ianinspire/agent-skills2/tree/92c327e525da69c9ad3812fd223a1770e977c2e3/ffmpeg) | `92c327e525da69c9ad3812fd223a1770e977c2e3` | MIT. Standard-library Python helpers launch local media tools and act on selected files. The visual handoff helper can replace its output directory with explicit overwrite. |
| [Frontend Testing Debugging](https://github.com/openai/plugins/tree/981b02c0c44058b595f3b4180002c3ae3c806d40/plugins/build-web-apps/skills/frontend-testing-debugging) | `981b02c0c44058b595f3b4180002c3ae3c806d40` | Markdown and UI metadata. The snapshot has no standalone license for this skill, so the local installation is excluded from Git. |

The eight studio-specific skills live in `.agents/skills/`. The launcher manages runtime dependencies separately.

## Prompt library source

The project includes `prompt-library/videos.json`, a byte-for-byte copy of `data/videos.json` from `awesome-opus5-5-videos` at `92aee2f586ac0715cb3cbcb6384834f98a33383d`. Its SHA-256 is `7d0273e1b39faf3ef9dcd59b039c333c0b477c9f97406d84f8ec08b4e771f1cb`. It contains the text of all 703 prompt files, including 496 marked as full prompts and 207 marked partial or original post. The upstream MIT license is in `prompt-library/LICENSE`. The JSON preserves creator credits and source URLs as archival metadata. The studio reads the prompt text, credits, and categories from disk and displays plain text. The supplied checkout held reference URLs for the original videos and previews. [Pinned source and credits](https://github.com/yihui-dev/awesome-opus5-5-videos/tree/92aee2f586ac0715cb3cbcb6384834f98a33383d)

`prompt-library/prompts/` backs up all 703 original Markdown files from the same revision. Every copied file matched its source SHA-256. The digest of the manifest sorted by relative path is `1328d039b06f84e110cd212f4e93da80322b241a820e406b482ed10157bf4e25`, using lowercase file hashes, two spaces, slash-separated relative paths, and LF line endings.

| Source category | Entries | Use in the studio |
| --- | ---: | --- |
| Motion Graphics | 369 | Emphasize one feature, stage a comparison, or time a reveal to the narration. |
| Explainers | 116 | Break a process into steps, use clear cause-and-effect diagrams, or guide the viewer with animated text. |
| 3D Scenes | 117 | Browse composition references for future styles. Rendering a 3D scene would require a dedicated renderer. |
| Interactive | 101 | Browse visual interaction ideas. Playable output would require a separate interactive runtime. |

The **Guided walkthrough** preset draws on the idea of showing a process as a series of actions. **Speech emphasis** and **Phrase reveal** draw on speech-led typography. **Feature spotlight** and **Story reveal** use the ideas of focusing on one feature or following one character through a change. The studio's preset wording, layouts and script content are its own. [Process reference](https://x.com/Ror_Fly/status/2102853258582880547) · [Typography reference](https://x.com/Gdgtify/status/2105570411870130294) · [Feature reference](https://x.com/UtsavChopra30/status/2108510252404560359) · [Story reference](https://x.com/N01ennn/status/2108520767092597182)
