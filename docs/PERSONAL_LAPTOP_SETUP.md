# Personal laptop: setup, downloads and acceptance tests

This is the checklist for the personal laptop (Intel i3, 16 GB RAM, Windows). It can be followed by hand or handed to Codex.
Quality matters more than speed: every step prefers the higher-quality option and accepts slow renders.

Work through the parts in order. Record results in the **Results** table at the end so the next build session can tune
settings from real numbers.

## Costs: where you could ever pay

Everything here is free. You can only be charged if you do one of these yourself:

- **Cloudflare:** upgrade to the Workers Paid plan or add a payment method for Workers AI. On the free plan, requests stop
  when the daily allowance is used up.
- **Hugging Face:** buy credits or subscribe to PRO. The studio never calls Hugging Face's paid cloud models; the token is
  only used to download files.
- **Google (Gemini):** enable billing on the Google Cloud project behind your AI Studio key.

Leave all three on their free plans.

---

## Part 1. Get the code and keys onto the laptop

1. **Bring the code.** Open the `ai-video-tool` checkout after pulling the latest changes.
2. **Bring the full prompt archive (optional).** `ai-prompt/` is not tracked by git. Copy it, or clone
   `https://github.com/yihui-dev/awesome-opus5-5-videos` into `ai-prompt/awesome-opus5-5-videos` at revision
   `92aee2f586ac0715cb3cbcb6384834f98a33383d`. Only needed to re-run prompt curation.
3. **Create `.env`.** Copy `.env.example` to `.env` (same folder as `README.md`). Fill in the keys you already have:
   `GEMINI_API_KEYS`, `GROQ_API_KEY`, `UNSPLASH_ACCESS_KEY`, `SMITHSONIAN_API_KEY`. Never commit `.env`; it is git-ignored.
4. **Start the studio** with `Start_Studio.cmd` (installs dependencies on the first run), and check that it opens.
5. **Run the tests:** `.venv\Scripts\python -m unittest discover -s tests` should report about 96 tests, `OK`.
   No network is needed for the tests.
6. **Kokoro voices (required).** Run `setup-kokoro.ps1` once. Without it, narration falls back to the much weaker Windows
   voice. Check: in **Audio**, the Kokoro voices (Heart, Michael, Emma) are selectable, and a 10-second test export sounds
   natural.
7. **Ollama (required as the safety net).** Install Ollama, then in its own terminal run `ollama serve` and make sure
   `qwen3.5:4b-q4_K_M` and `qwen3.5:2b-q4_K_M` are pulled (`ollama list`). These may already be on this laptop. Ollama is
   what the Auto director falls back to when Gemini and Groq hit their free limits, and the only planner for
   **Auto · private**.

## Part 2. Cloudflare Workers AI (free cloud image generation)

1. Sign up at `https://dash.cloudflare.com/sign-up` (free plan, no card needed).
2. **Account ID:** open the dashboard; the 32-character Account ID is on the account home page sidebar and in the URL.
3. **API token:** *My Profile → API Tokens → Create Token → Workers AI* template (permission **Account · Workers AI**).
   Limit it to your one account. Do not add other permissions.
4. Put both in `.env`:

   ```text
   CLOUDFLARE_ACCOUNT_ID=<32 characters>
   CLOUDFLARE_API_TOKEN=<token>
   CLOUDFLARE_IMAGE_MODEL=flux-1-schnell
   ```

5. **Check today's free allowance** on the Workers AI pricing page and note it in Results. (It was a daily "neurons"
   allowance when last read; the exact number was not verified for this guide.)
6. Restart the studio. In **Visuals**, a selected scene now shows **AI image prompt** and **Generate AI image (Cloudflare)**.

The studio only calls three allowlisted models: `flux-1-schnell` (Apache-2.0, best quality per free unit, square output
that is cropped and upscaled), `sdxl-lightning` and `sdxl-base` (CreativeML Open RAIL++-M, native wide sizes). Every
generated image is cropped to the video's aspect ratio, upscaled to 2560 pixels with FFmpeg, and recorded in the manifest
with model, licence and prompt. Engines that accept a seed also record it there.

## Part 3. Local Stable Diffusion (offline, free, slow)

The studio drives **stable-diffusion.cpp** (`sd.exe`), a single program that runs on CPU, or on the Intel Iris Xe graphics
through Vulkan. No Python packages or GPU drivers beyond the normal Intel driver are needed.

### 3.1 Download the program

From `https://github.com/leejet/stable-diffusion.cpp/releases` download the latest Windows builds:

- `...-bin-win-avx2-x64.zip` (CPU), and
- `...-bin-win-vulkan-x64.zip` (Intel graphics through Vulkan; often faster on this laptop, test both).

Unzip each into its own folder, for example `D:\ai-videos-tools\runtime\tools\sd-cpp-avx2\` and `...\sd-cpp-vulkan\`.
Check: `sd.exe --help` prints the options.

### 3.2 Download a model (quality first)

Pick one to start; try the others later and compare in the Results table. Read each model card's licence before use and
copy it into `.env` (`SD_MODEL_LICENCE`, `SD_MODEL_COMMERCIAL`).

| Option | Files | Quality | Expected speed on this i3 (estimate, measure it) | Licence |
| --- | --- | --- | --- | --- |
| **A. SDXL base + Lightning 8-step LoRA** (recommended first) | `sd_xl_base_1.0.safetensors` (~6.9 GB) from `stabilityai/stable-diffusion-xl-base-1.0`; `sdxl_lightning_8step_lora.safetensors` from `ByteDance/SDXL-Lightning`; `sdxl_vae.safetensors` (fp16-fix VAE) | High, 1344x768 native | several minutes per image | CreativeML Open RAIL++-M |
| **B. Photoreal SDXL Lightning merge** (e.g. RealVisXL Lightning, Juggernaut XL Lightning) | one checkpoint file | Highest photorealism | similar to A | per model card; check commercial terms |
| **C. FLUX.1 [schnell] GGUF** (experiment) | `flux1-schnell-Q4_0.gguf`, `ae.safetensors`, `clip_l.safetensors`, `t5xxl` Q8 GGUF | Excellent prompt following | likely 10-30+ minutes per image and ~12-14 GB RAM | Apache-2.0 |
| **D. SD 1.5 + LCM LoRA** (fallback) | `v1-5` checkpoint + `lcm-lora-sdv1-5` | Medium, 512-768 px | about a minute | CreativeML OpenRAIL-M |

Hugging Face downloads of these public models work without a token. If a model page asks you to accept its licence
("gated"), accept it on the website and create a **fine-grained token with only "Read access to contents of all public
gated repos you can access"**; put it in `.env` as `HF_TOKEN` and use it with `huggingface-cli download` or the browser.

Optional: shrink a model so it uses less RAM and loads faster:

```powershell
sd.exe -M convert -m sd_xl_base_1.0.safetensors -o sdxl_base_q8_0.gguf --type q8_0
```

### 3.3 Test it by hand first

Option A example (adjust paths):

```powershell
sd.exe -m D:\models\sd_xl_base_1.0.safetensors --vae D:\models\sdxl_vae.safetensors `
  --lora-model-dir D:\models\lora -p "foggy railway platform at night, cinematic film still <lora:sdxl_lightning_8step_lora:1>" `
  -n "text, watermark, logo" --steps 8 --cfg-scale 1.5 --sampling-method euler -W 1344 -H 768 -s 42 -o test.png
```

Time it, open `test.png`, and note the time and Task Manager's peak memory in Results. Repeat with the Vulkan build.

### 3.4 Connect it to the studio

```text
SD_CPP_EXE=D:\ai-videos-tools\runtime\tools\sd-cpp-vulkan\sd.exe
SD_MODEL=D:\models\sd_xl_base_1.0.safetensors
SD_VAE=D:\models\sdxl_vae.safetensors
SD_LORA_DIR=D:\models\lora
SD_PROMPT_SUFFIX=<lora:sdxl_lightning_8step_lora:1>
SD_STEPS=8
SD_CFG=1.5
SD_SAMPLER=euler
SD_MODEL_NAME=SDXL 1.0 + Lightning 8-step
SD_MODEL_LICENCE=CreativeML Open RAIL++-M
SD_MODEL_LICENCE_URL=https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0
SD_MODEL_COMMERCIAL=true
```

Restart the studio. With **Director → Auto · private**, generation always uses the local engine; otherwise Cloudflare is
used first when configured. Local generation runs at below-normal priority, so the laptop stays usable; the studio stops a
single image after 45 minutes.

## Part 4. Upscaling and optional extras

- **Real-ESRGAN (recommended for quality; being wired in).** Generated images come out around 1024-1344 pixels and are
  enlarged to 2560 for slow zooms. FFmpeg's Lanczos enlargement is soft; Real-ESRGAN rebuilds detail. Download the Windows
  `realesrgan-ncnn-vulkan` zip from `https://github.com/xinntao/Real-ESRGAN/releases`, unzip it, and try
  `realesrgan-ncnn-vulkan.exe -i test.png -o test_x4.png -n realesrgan-x4plus`. Note the time in Results and compare the two
  images side by side.
- **FreeLLMAPI (truly optional).** Gemini and Groq already cover cloud planning and Ollama covers offline planning.
  FreeLLMAPI only adds more fallback capacity, and it routes scripts through many third-party free tiers with mixed terms.
  If you run it locally, add `FREELLMAPI_KEY` (and `FREELLMAPI_BASE_URL` if not `http://127.0.0.1:3001/v1`).

## Part 5. Acceptance tests

Run these in order. Each line says what should happen.

| # | Test | Expected |
| --- | --- | --- |
| 1 | `python -m unittest discover -s tests` | About 96 tests, `OK` |
| 2 | Start studio, create project "Test", video "Prompt script" | Editor opens, Director shows **Auto · best available AI** |
| 3 | Paste the example from [PROMPT_SCRIPT.md](PROMPT_SCRIPT.md), press **Update storyboard** | Note "Prompt script applied", style/format/captions change, storyboard appears, "Directed by Groq/Gemini ..." under the preview |
| 4 | Visuals → **Find stock images for all scenes** | Most scenes get a real photo in seconds; note lists any skipped provider |
| 5 | Tick documentary sources, use a history script (e.g. a steam railway story), find stock again | Smithsonian/Wikimedia/Openverse results appear; check for real people and remove any |
| 6 | Select a scene, edit **AI image prompt**, **Generate AI image (Cloudflare)** | Image appears within about a minute; manifest later shows `generated:cloudflare`, FLUX licence |
| 7 | **Generate AI images for scenes without a still** on a 5-scene video | Progress note counts up; every remaining scene gets an image |
| 8 | Switch Director to **Auto · private**, generate one scene | Uses the local engine; record time per image |
| 9 | Export 16:9 at 1080p with Kokoro voice and calm music | MP4 plays; check with `ffprobe` that it has video + audio, 1920x1080, and the expected duration |
| 10 | Export the same video at 9:16 | 1080x1920, captions inside the safe area, images not stretched |
| 11 | Open the render's `manifest.json` | Each still lists provider, author or model, licence and `commercial_ok`. Generated stills include the prompt and a seed where supported. |
| 12 | Long names: project and video names of 40+ characters, then add stock and generated images | Works (Windows long-path fix) |
| 13 | Stop the internet connection, use **Auto · private** with Ollama running | Storyboard is planned locally; no cloud call |
| 14 | Use Cloudflare until the daily allowance runs out (or simulate with a wrong token) | Clear message ("free daily allowance is used up" / "rejected the token"); no charge on the Cloudflare billing page |
| 15 | A 3-5 minute script end to end (prompt script → stock + generated → export 1080p) | Completes; record total time and peak memory |

## Part 6. Quality settings to try

- **Resolution:** export at 1080p. Stills are prepared at 2560 pixels on the long side so slow zooms stay sharp.
- **Generated images:** FLUX schnell on Cloudflare first. Locally, SDXL Lightning at 1344x768 with 8 steps; if images look
  soft, try 10-12 steps or the photoreal merge (option B).
- **Prompts:** describe what a camera would see (place, light, weather, objects). Keep people out of frame unless needed;
  the studio already adds "no text, no watermark" to every prompt.
- **Direction:** pick a direction card (for example *Night dread* for horror) so camera moves and transitions match the mood.

## Results (fill in)

| Item | Value |
| --- | --- |
| Cloudflare free allowance (from pricing page) | [10,000 neurons per day](https://developers.cloudflare.com/workers-ai/platform/pricing/) |
| Cloudflare FLUX: seconds per image | 5.5 seconds for the railway-platform test, including FFmpeg preparation to 2560 × 1440 |
| Cloudflare FLUX: images before the allowance ran out | |
| sd.cpp AVX2, option A: seconds per image, peak RAM | |
| sd.cpp Vulkan, option A: seconds per image, peak RAM | |
| Option B/C/D times (if tried) | |
| Best-looking engine and model for horror / history / explainer | |
| 1080p export time for a 60 s video | About 2 minutes 9 seconds with Kokoro narration, karaoke captions and calm music |
| 3-5 minute end-to-end time | |
| Problems seen (with screenshots) | |

The Windows setup check passed with 96 unit tests and the browser smoke test. Gemini Flash-Lite, Groq and Ollama each returned a valid sample storyboard. Unsplash and Smithsonian both returned stock results. FFprobe confirmed 7.125-second landscape and portrait exports with Kokoro audio, at 1920 × 1080 and 1080 × 1920 respectively. Both exports included SRT captions.
