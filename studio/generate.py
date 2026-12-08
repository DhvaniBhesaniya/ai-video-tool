"""AI still generation for scenes that stock search cannot show.

Two engines, both optional:

* **Cloudflare Workers AI** (cloud, free daily allowance): needs CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN in `.env`.
  Only models on the allowlist below can be called; the account must stay on the free plan to avoid charges.
* **Local stable-diffusion.cpp** (offline, slow on CPU): needs SD_CPP_EXE and SD_MODEL in `.env`.

Every image is cropped to the video's aspect ratio and upscaled with FFmpeg to a 2560-pixel long side, then saved through
`images.save_image` with a provenance record: engine, model, licence, commercial flag, prompt, settings and seed where supported.
The prompt is built from scene data and sent as plain text; nothing the model returns is executed.
"""
import base64
import json
import logging
import random
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Literal

from .assets import AssetError, USER_AGENT, image_size
from .images import ROOT, MAX_IMAGE_BYTES, SceneImage, save_image
from .secrets import secret

log = logging.getLogger(__name__)
Engine = Literal["cloudflare", "local"]
LONG_SIDE = 2560
CLOUD_TIMEOUT = 120
LOCAL_TIMEOUT = 45 * 60
NEGATIVE = ("text, words, letters, watermark, logo, signature, caption, blurry, lowres, jpeg artifacts, deformed, "
            "disfigured, extra fingers, extra limbs, bad anatomy, cropped, frame, border")
STYLE_SUFFIX = {
    "cinematic": "cinematic film still, natural light, 35mm photograph, shallow depth of field, rich detail, film grain",
    "motion_graphics": "clean modern illustration, bold shapes, soft gradients, high detail",
    "whiteboard": "hand-drawn ink sketch on warm paper, clean lines",
    "kinetic_typography": "atmospheric cinematic background, soft focus, negative space for text",
    "stickman": "simple flat illustration, clean shapes, soft colours",
}


@dataclass(frozen=True)
class Model:
    key: str
    engine: Engine
    name: str
    model_id: str
    licence: str
    licence_url: str
    commercial_ok: bool
    note: str = ""


CLOUDFLARE_MODELS = {
    "flux-1-schnell": Model("flux-1-schnell", "cloudflare", "FLUX.1 [schnell]", "@cf/black-forest-labs/flux-1-schnell",
                            "Apache-2.0", "https://huggingface.co/black-forest-labs/FLUX.1-schnell", True,
                            "Best quality per free unit; square output, cropped and upscaled."),
    "sdxl-lightning": Model("sdxl-lightning", "cloudflare", "SDXL-Lightning", "@cf/bytedance/stable-diffusion-xl-lightning",
                            "CreativeML Open RAIL++-M", "https://huggingface.co/ByteDance/SDXL-Lightning", True,
                            "Fast SDXL variant; supports wide sizes."),
    "sdxl-base": Model("sdxl-base", "cloudflare", "Stable Diffusion XL 1.0", "@cf/stabilityai/stable-diffusion-xl-base-1.0",
                       "CreativeML Open RAIL++-M", "https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0", True,
                       "Slower, more steps; supports wide sizes."),
}


def cloudflare_ready() -> bool:
    return bool(secret("CLOUDFLARE_ACCOUNT_ID") and secret("CLOUDFLARE_API_TOKEN"))


def local_ready() -> bool:
    exe, model = secret("SD_CPP_EXE"), secret("SD_MODEL")
    return bool(exe and model and Path(exe).is_file() and Path(model).is_file())


def local_model() -> Model:
    path = Path(secret("SD_MODEL") or "model")
    return Model("local", "local", secret("SD_MODEL_NAME") or path.stem, path.name,
                 secret("SD_MODEL_LICENCE") or "Check the model card", secret("SD_MODEL_LICENCE_URL") or "",
                 secret("SD_MODEL_COMMERCIAL").lower() in {"1", "true", "yes"})


def status() -> dict:
    return {
        "cloudflare": cloudflare_ready(), "local": local_ready(),
        "cloudflare_model": secret("CLOUDFLARE_IMAGE_MODEL") or "flux-1-schnell",
        "local_model": local_model().name if local_ready() else None,
        "models": [{"key": model.key, "name": model.name, "licence": model.licence, "commercial_ok": model.commercial_ok,
                    "note": model.note} for model in CLOUDFLARE_MODELS.values()],
    }


def build_prompt(subject: str, style: str = "cinematic", mood: str = "", avoid: str = "") -> tuple[str, str]:
    """Prompt and negative prompt from scene data. People-free by default to avoid likeness and consent problems."""
    subject = re.sub(r"\s+", " ", subject).strip()[:400] or "an atmospheric establishing shot"
    parts = [subject, STYLE_SUFFIX.get(style, STYLE_SUFFIX["cinematic"])]
    if mood.strip():
        parts.append(mood.strip()[:120])
    negative = NEGATIVE + (", " + avoid.strip()[:200] if avoid.strip() else "")
    return ", ".join(parts), negative


def ffmpeg_fit(raw: bytes, aspect: str, work: Path) -> bytes:
    """Centre-crop to the video's aspect ratio and Lanczos-upscale to a 2560-pixel long side, as a high-quality JPEG."""
    if not shutil.which("ffmpeg"):
        raise AssetError("FFmpeg is required to prepare generated images.")
    source, target = work / "source.img", work / "fitted.jpg"
    source.write_bytes(raw)
    width, height = (LONG_SIDE, LONG_SIDE * 9 // 16) if aspect != "9:16" else (LONG_SIDE * 9 // 16, LONG_SIDE)
    ratio = f"{width}/{height}"
    crop = f"crop='min(iw,ih*{ratio})':'min(ih,iw/({ratio}))'"
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(source), "-vf", f"{crop},scale={width}:{height}:flags=lanczos",
         "-q:v", "2", str(target)], capture_output=True, text=True, timeout=120)
    if result.returncode or not target.is_file():
        raise AssetError("FFmpeg could not prepare the generated image.")
    data = target.read_bytes()
    if len(data) > MAX_IMAGE_BYTES:
        raise AssetError("The prepared image is too large.")
    return data


def cloudflare_generate(prompt: str, negative: str, aspect: str, seed: int, model: Model) -> tuple[bytes, dict]:
    from urllib.error import HTTPError, URLError
    from urllib.request import Request

    from .assets import http

    account, token = secret("CLOUDFLARE_ACCOUNT_ID"), secret("CLOUDFLARE_API_TOKEN")
    if not re.fullmatch(r"[0-9a-f]{32}", account or ""):
        raise AssetError("CLOUDFLARE_ACCOUNT_ID should be the 32-character account id from the Cloudflare dashboard.")
    if model.key == "flux-1-schnell":
        payload = {"prompt": prompt[:2048], "steps": 8}
        settings = {"steps": 8}
    else:
        width, height = (1344, 768) if aspect != "9:16" else (768, 1344)
        steps = 8 if model.key == "sdxl-lightning" else 20
        payload = {"prompt": prompt[:2048], "negative_prompt": negative, "width": width, "height": height,
                   "num_steps": steps, "seed": seed, **({"guidance": 7.0} if model.key == "sdxl-base" else {})}
        settings = {"steps": steps, "width": width, "height": height}
    request = Request(f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model.model_id}",
                      data=json.dumps(payload).encode(), method="POST",
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": USER_AGENT})
    try:
        with http.open(request, timeout=CLOUD_TIMEOUT) as response:
            kind = response.headers.get("Content-Type", "")
            body = response.read(MAX_IMAGE_BYTES * 2)
    except HTTPError as exc:
        with exc:
            detail = exc.read(2000).decode("utf-8", "replace")
        if exc.code == 429 or "neuron" in detail.lower() or "limit" in detail.lower():
            raise AssetError("Cloudflare's free daily allowance is used up. Try again tomorrow or use the local engine.") from None
        if exc.code in {401, 403}:
            raise AssetError("Cloudflare rejected the token. It needs the Workers AI permission for this account.") from None
        raise AssetError(f"Cloudflare returned HTTP {exc.code}.") from None
    except (URLError, TimeoutError, OSError):
        raise AssetError("Cloudflare Workers AI could not be reached.") from None
    if "json" in kind:
        try:
            raw = base64.b64decode(json.loads(body)["result"]["image"], validate=True)
        except (ValueError, KeyError, TypeError):
            raise AssetError("Cloudflare returned no image.") from None
    else:
        raw = body
    return raw, settings


def local_generate(prompt: str, negative: str, aspect: str, seed: int, work: Path) -> tuple[bytes, dict]:
    if not local_ready():
        raise AssetError("Set SD_CPP_EXE and SD_MODEL in .env to use local generation.")
    width, height = (1344, 768) if aspect != "9:16" else (768, 1344)
    steps = int(secret("SD_STEPS") or 8)
    cfg = float(secret("SD_CFG") or 2.0)
    sampler = secret("SD_SAMPLER") or "euler"
    target = work / "local.png"
    if tag := secret("SD_PROMPT_SUFFIX"):  # e.g. <lora:sdxl_lightning_8step_lora:1> for a Lightning LoRA
        prompt = f"{prompt}, {tag}"
    args = [secret("SD_CPP_EXE"), "-m", secret("SD_MODEL"), "-p", prompt, "-n", negative, "--steps", str(steps),
            "--cfg-scale", str(cfg), "--sampling-method", sampler, "-W", str(width), "-H", str(height), "-s", str(seed),
            "-o", str(target)]
    if vae := secret("SD_VAE"):
        args += ["--vae", vae]
    if threads := secret("SD_THREADS"):
        args += ["-t", threads]
    if lora_dir := secret("SD_LORA_DIR"):
        args += ["--lora-model-dir", lora_dir]
    started = time.monotonic()
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=LOCAL_TIMEOUT, encoding="utf-8", errors="replace",
                                creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
    except subprocess.TimeoutExpired:
        raise AssetError("Local generation took longer than 45 minutes and was stopped.") from None
    if result.returncode or not target.is_file():
        log.warning("stable-diffusion.cpp failed: %s", result.stderr[-800:])
        raise AssetError("Local generation failed. Check SD_CPP_EXE, SD_MODEL and the studio log.")
    return target.read_bytes(), {"steps": steps, "cfg": cfg, "sampler": sampler, "width": width, "height": height,
                                 "seconds": round(time.monotonic() - started, 1)}


def choose_engine(requested: str, private: bool) -> Engine:
    if requested == "cloudflare":
        if private:
            raise AssetError("Private mode keeps prompts on this laptop. Use the local engine.")
        if not cloudflare_ready():
            raise AssetError("Add CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN to .env first.")
        return "cloudflare"
    if requested == "local":
        if not local_ready():
            raise AssetError("Set SD_CPP_EXE and SD_MODEL in .env to use local generation.")
        return "local"
    if cloudflare_ready() and not private:
        return "cloudflare"
    if local_ready():
        return "local"
    raise AssetError("No image generator is set up. See docs/PERSONAL_LAPTOP_SETUP.md.")


def generate_still(video: Path, subject: str, *, aspect: str = "16:9", style: str = "cinematic", mood: str = "",
                   avoid: str = "", engine: str = "auto", private: bool = False, seed: int | None = None) -> SceneImage:
    chosen = choose_engine(engine, private)
    prompt, negative = build_prompt(subject, style, mood, avoid)
    seed = seed if seed is not None else random.randint(1, 2_147_483_647)
    with tempfile.TemporaryDirectory(prefix="gen-", dir=ROOT / ".studio" if (ROOT / ".studio").is_dir() else None) as folder:
        work = Path(folder)
        if chosen == "cloudflare":
            model = CLOUDFLARE_MODELS.get(secret("CLOUDFLARE_IMAGE_MODEL") or "flux-1-schnell", CLOUDFLARE_MODELS["flux-1-schnell"])
            raw, settings = cloudflare_generate(prompt, negative, aspect, seed, model)
        else:
            model = local_model()
            raw, settings = local_generate(prompt, negative, aspect, seed, work)
        if not image_size(raw):
            raise AssetError("The generator returned an unreadable image.")
        fitted = ffmpeg_fit(raw, aspect, work)
    size = image_size(fitted) or (0, 0)
    provenance = {
        "provider": f"generated:{chosen}", "source_url": model.licence_url, "author": f"AI-generated ({model.name})",
        "licence": model.licence, "licence_url": model.licence_url, "commercial_ok": model.commercial_ok,
        "attribution": f"AI-generated image ({model.name})", "query": subject[:80], "width": size[0], "height": size[1],
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "generated": True,
        "model": model.model_id, "prompt": prompt, "negative_prompt": negative, "settings": settings,
        "upscaled": "ffmpeg lanczos crop-and-scale",
    }
    if model.key != "flux-1-schnell":
        provenance["seed"] = seed
    title = re.sub(r"[^\w\s-]", "", subject)[:60].strip() or "Generated image"
    try:
        return save_image(video, f"AI · {title}.jpg", BytesIO(fitted), provenance=provenance)
    except OSError as exc:
        raise AssetError("The video folder is no longer available.") from exc

