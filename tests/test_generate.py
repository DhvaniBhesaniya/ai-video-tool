import base64
import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from studio import assets, generate
from studio.images import scene_images


def sample_image(folder: Path, size="1024x1024", name="sample.jpg") -> bytes:
    target = folder / name
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size={size}:duration=1", "-frames:v", "1",
                    str(target)], check=True, capture_output=True)
    return target.read_bytes()


class Response:
    def __init__(self, body: bytes, kind: str):
        self.body, self.headers = body, {"Content-Type": kind}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, _limit):
        return self.body


@unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is required")
class GenerateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.keys = {"CLOUDFLARE_ACCOUNT_ID": "0" * 32, "CLOUDFLARE_API_TOKEN": "token"}
        patcher = patch.object(generate, "secret", side_effect=lambda name, default="": self.keys.get(name, default))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_prompt_adds_style_and_negative_terms(self):
        prompt, negative = generate.build_prompt("foggy train platform at night", "cinematic", "dark, slow", "gore")
        self.assertTrue(prompt.startswith("foggy train platform at night, cinematic film still"))
        self.assertIn("dark, slow", prompt)
        self.assertTrue(negative.endswith("gore") and "watermark" in negative)

    def test_engine_choice_respects_privacy_and_setup(self):
        self.assertEqual(generate.choose_engine("auto", private=False), "cloudflare")
        with self.assertRaisesRegex(assets.AssetError, "No image generator"):
            generate.choose_engine("auto", private=True)
        with self.assertRaisesRegex(assets.AssetError, "Private mode"):
            generate.choose_engine("cloudflare", private=True)
        self.keys.clear()
        with self.assertRaisesRegex(assets.AssetError, "No image generator is set up"):
            generate.choose_engine("auto", private=False)

    def test_flux_json_image_is_cropped_upscaled_and_saved_with_provenance(self):
        raw = sample_image(self.root)
        body = json.dumps({"result": {"image": base64.b64encode(raw).decode()}}).encode()
        sent = []

        def fake_open(request, timeout):
            sent.append((request.full_url, json.loads(request.data)))
            return Response(body, "application/json")

        with patch.object(assets.http, "open", side_effect=fake_open):
            image = generate.generate_still(self.root / "video", "foggy platform", aspect="16:9", seed=7)
        url, payload = sent[0]
        self.assertTrue(url.endswith("/ai/run/@cf/black-forest-labs/flux-1-schnell"))
        self.assertEqual(payload["steps"], 8)
        self.assertNotIn("seed", payload)
        stored = scene_images(self.root / "video")[image.id]
        self.assertEqual((stored.provenance["width"], stored.provenance["height"]), (2560, 1440))
        self.assertEqual(stored.provenance["provider"], "generated:cloudflare")
        self.assertEqual((stored.provenance["licence"], stored.provenance["commercial_ok"]), ("Apache-2.0", True))
        self.assertNotIn("seed", stored.provenance)

    def test_sdxl_binary_image_and_portrait_size(self):
        self.keys["CLOUDFLARE_IMAGE_MODEL"] = "sdxl-lightning"
        raw = sample_image(self.root, "768x1344", "sdxl.png")
        sent = []

        def fake_open(request, timeout):
            sent.append(json.loads(request.data))
            return Response(raw, "image/png")

        with patch.object(assets.http, "open", side_effect=fake_open):
            image = generate.generate_still(self.root / "video", "lighthouse in a storm", aspect="9:16", seed=3)
        self.assertEqual((sent[0]["width"], sent[0]["height"], sent[0]["num_steps"]), (768, 1344, 8))
        self.assertEqual(sent[0]["seed"], 3)
        self.assertEqual(image.provenance["seed"], 3)
        self.assertEqual((image.provenance["width"], image.provenance["height"]), (1440, 2560))

    def test_cloudflare_quota_error_is_explained(self):
        from email.message import Message
        from io import BytesIO
        from urllib.error import HTTPError

        error = HTTPError("https://api.cloudflare.com", 429, "Too Many", Message(), BytesIO(b'{"errors":["neurons"]}'))
        with patch.object(assets.http, "open", side_effect=error):
            with self.assertRaisesRegex(assets.AssetError, "free daily allowance"):
                generate.generate_still(self.root / "video", "a quiet harbour", seed=1)

    def test_local_engine_runs_stable_diffusion_cpp_with_scene_settings(self):
        exe, model = self.root / "sd.exe", self.root / "model.safetensors"
        exe.write_bytes(b""), model.write_bytes(b"")
        self.keys.clear()
        self.keys.update({"SD_CPP_EXE": str(exe), "SD_MODEL": str(model), "SD_STEPS": "6", "SD_MODEL_LICENCE": "OpenRAIL++",
                          "SD_MODEL_COMMERCIAL": "true"})
        raw = sample_image(self.root, "1344x768", "local.png")
        calls = []
        real_run = subprocess.run

        def fake_run(args, **options):
            calls.append(args)
            Path(args[args.index("-o") + 1]).write_bytes(raw)
            return subprocess.CompletedProcess(args, 0, "", "")

        with patch.object(generate.subprocess, "run", side_effect=lambda args, **o: fake_run(args, **o) if args[0] == str(exe)
                          else real_run(args, **o)):
            image = generate.generate_still(self.root / "video", "old library interior", seed=11, private=True)
        args = calls[0]
        self.assertEqual([args[args.index(flag) + 1] for flag in ("--steps", "-W", "-H", "-s")], ["6", "1344", "768", "11"])
        self.assertEqual(image.provenance["provider"], "generated:local")
        self.assertTrue(image.provenance["commercial_ok"])

    def test_status_lists_only_allowlisted_cloud_models(self):
        self.assertEqual({item["key"] for item in generate.status()["models"]}, set(generate.CLOUDFLARE_MODELS))


if __name__ == "__main__":
    unittest.main()
