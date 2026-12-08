import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from studio import assets
from studio.images import scene_images


def jpeg(width, height):
    segment = b"\xff\xc0" + (17).to_bytes(2, "big") + b"\x08" + height.to_bytes(2, "big") + width.to_bytes(2, "big") + b"\x03" + b"\x00" * 9
    return b"\xff\xd8" + segment + b"\x00" * 64 + b"\xff\xd9"


def hit(provider="unsplash", ident="1", title="person climbing stairs", width=3000, height=2000, commercial=True,
        url="https://images.unsplash.com/photo-1", query="climbing stairs"):
    return assets.StockHit(provider, ident, title, "Ana", f"https://example.com/{ident}", url, (url,), width, height,
                           "Unsplash License", "https://unsplash.com/license", commercial, f"Photo by Ana on {provider}", query)


class StockTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        patcher = patch.object(assets, "CACHE_DIR", self.root / "cache")
        patcher.start()
        self.addCleanup(patcher.stop)
        keys = patch.object(assets, "available_providers", return_value={name: True for name in assets.PROVIDERS})
        keys.start()
        self.addCleanup(keys.stop)

    def providers(self, **returns):
        return patch.dict(assets.PROVIDERS, {name: (lambda q, a, c, rows=rows: rows) for name, rows in returns.items()})

    def test_licences_are_classified_for_commercial_use_and_attribution(self):
        self.assertEqual(assets.classify("CC0"), (True, False))
        self.assertEqual(assets.classify("Public domain"), (True, False))
        self.assertEqual(assets.classify("CC BY-SA 4.0"), (True, True))
        self.assertEqual(assets.classify("CC BY-NC 4.0"), (False, True))
        self.assertEqual(assets.classify("CC BY-ND 2.0"), (False, True))
        self.assertEqual(assets.classify("Unsplash License"), (True, True))

    def test_search_filters_unsafe_small_and_non_commercial_results(self):
        rows = [hit(ident="ok"), hit(ident="nc", commercial=False), hit(ident="small", width=800, height=600),
                hit(ident="bad", title="suspect shooting scene"), hit(ident="portrait", width=2000, height=3000)]
        with self.providers(unsplash=rows):
            found, errors = assets.search_stock(["climbing stairs"], "16:9", providers=("unsplash",))
        self.assertEqual({item.id for item in found}, {"ok", "portrait"})
        self.assertEqual(found[0].id, "ok")  # landscape beats portrait for 16:9
        self.assertEqual(errors, {})

    def test_vague_fallback_word_does_not_beat_the_scene_subject(self):
        by_query = {"steam train crossing a bridge": [hit(ident="train", title="a train on a bridge in the hills")],
                    "steam": [hit(ident="cup", title="a steaming cup of coffee with steam")]}
        with patch.dict(assets.PROVIDERS, {"unsplash": lambda q, a, c: [assets.replace(row, query=q) for row in by_query.get(q, [])]}):
            found, _ = assets.search_stock(["steam train crossing a bridge", "steam"], "16:9", providers=("unsplash",))
        self.assertEqual([item.id for item in found], ["train", "cup"])

    def test_wikimedia_is_not_searched_unless_requested(self):
        calls = []
        with patch.dict(assets.PROVIDERS, {"wikimedia": lambda *a: calls.append(a) or [], "unsplash": lambda *a: []}):
            assets.search_stock(["old map"], "16:9")
            self.assertEqual(calls, [])
            assets.search_stock(["old map"], "16:9", providers=(*assets.AUTO_PROVIDERS, "wikimedia"))
            self.assertEqual(len(calls), 1)

    def test_provider_failure_is_reported_not_raised(self):
        def broken(*_args):
            raise assets.AssetError("HTTP 429")

        with patch.dict(assets.PROVIDERS, {"unsplash": broken, "pixabay": lambda *a: [hit("pixabay", "p", url="https://pixabay.com/x.jpg")]}):
            found, errors = assets.search_stock(["stairs"], "16:9", providers=("unsplash", "pixabay"))
        self.assertEqual([item.id for item in found], ["p"])
        self.assertEqual(errors, {"unsplash": "HTTP 429"})

    def test_results_are_cached_between_searches(self):
        calls = []
        with patch.dict(assets.PROVIDERS, {"unsplash": lambda *a: calls.append(1) or [hit()]}):
            assets.search_stock(["stairs"], "16:9", providers=("unsplash",))
            assets.search_stock(["stairs"], "16:9", providers=("unsplash",))
        self.assertEqual(len(calls), 1)

    def test_hourly_quota_blocks_after_limit(self):
        now = [0.0]
        counter = assets.Quota(clock=lambda: now[0])
        with patch.dict(assets.HOURLY_LIMITS, {"unsplash": 2}):
            self.assertEqual([counter.allow("unsplash") for _ in range(3)], [True, True, False])
            now[0] += 3601
            self.assertTrue(counter.allow("unsplash"))
            self.assertTrue(counter.allow("pixabay"))

    def test_image_size_reads_jpeg_and_png(self):
        self.assertEqual(assets.image_size(jpeg(1600, 900)), (1600, 900))
        png = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + (1920).to_bytes(4, "big") + (1080).to_bytes(4, "big") + b"\x00" * 20
        self.assertEqual(assets.image_size(png), (1920, 1080))
        self.assertIsNone(assets.image_size(b"GIF89a"))

    def test_download_saves_image_with_licence_record(self):
        video = self.root / "video"
        with patch.object(assets, "fetch", return_value=jpeg(2400, 1600)):
            image = assets.download_hit(hit(), video)
        self.assertEqual(len(image.id), 64)
        self.assertEqual(image.provenance["licence"], "Unsplash License")
        stored = scene_images(video)[image.id]
        self.assertEqual(stored.provenance["attribution"], "Photo by Ana on unsplash")
        self.assertTrue(stored.provenance["commercial_ok"])
        self.assertEqual(stored.metadata()["provenance"]["provider"], "unsplash")

    def test_images_save_and_load_in_folders_longer_than_windows_path_limit(self):
        import shutil

        from studio.images import long_path

        top = self.root / ("project-with-a-long-name--" + "a" * 32)
        video = top / "videos" / ("video-with-a-long-name--" + "b" * 60)
        self.addCleanup(lambda: shutil.rmtree(long_path(top.resolve() / ("x" * 200)).parent, ignore_errors=True))
        with patch.object(assets, "fetch", return_value=jpeg(2400, 1600)):
            image = assets.download_hit(hit(), video)
        stored = scene_images(video)[image.id]
        self.assertEqual(stored.provenance["provider"], "unsplash")
        self.assertEqual(stored.path.read_bytes()[:2], jpeg(2400, 1600)[:2])
        self.assertGreater(len(str(stored.path)), 260)

    def test_download_rejects_foreign_hosts_and_tiny_images(self):
        video = self.root / "video"
        with patch.object(assets, "fetch") as fetched:
            with self.assertRaisesRegex(assets.AssetError, "host is not allowed"):
                assets.download_hit(hit(url="https://evil.example/x.jpg"), video)
            with self.assertRaisesRegex(assets.AssetError, "host is not allowed"):
                assets.download_hit(hit(url="http://images.unsplash.com/x.jpg"), video)
            fetched.assert_not_called()
        with patch.object(assets, "fetch", return_value=jpeg(640, 480)):
            with self.assertRaisesRegex(assets.AssetError, "too small"):
                assets.download_hit(hit(), video)

    def test_download_tries_next_rendition_when_one_fails(self):
        video = self.root / "video"
        first = hit(provider="nasa", url="https://images-assets.nasa.gov/a~large.jpg")
        both = assets.StockHit(**{**first.public(), "download_urls": ("https://images-assets.nasa.gov/a~large.jpg",
                                                                          "https://images-assets.nasa.gov/a~medium.jpg"),
                                  "notes": ()})
        replies = [assets.AssetError("HTTP 404"), jpeg(1600, 1000)]

        def fake(url, **_options):
            reply = replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return reply

        with patch.object(assets, "fetch", side_effect=fake):
            self.assertEqual(assets.download_hit(both, video).provenance["provider"], "nasa")

    def test_fill_gives_each_scene_a_different_image(self):
        video = self.root / "video"
        rows = [hit(ident="a", url="https://images.unsplash.com/a"), hit(ident="b", url="https://images.unsplash.com/b")]
        scenes = [{"id": "scene-1", "queries": ["stairs"]}, {"id": "scene-2", "queries": ["stairs"]}, {"id": "scene-3", "queries": []}]
        pictures = {"https://images.unsplash.com/a": jpeg(2000, 1200), "https://images.unsplash.com/b": jpeg(2100, 1200)}
        with self.providers(unsplash=rows), patch.object(assets, "fetch", side_effect=lambda url, **_o: pictures[url]):
            done, errors = assets.fill_scenes(scenes, video, "16:9", providers=("unsplash",))
        self.assertEqual([item["scene_id"] for item in done], ["scene-1", "scene-2"])
        self.assertEqual(len({item["image"]["id"] for item in done}), 2)
        self.assertEqual(errors, {})


if __name__ == "__main__":
    unittest.main()


class AdapterTests(unittest.TestCase):
    def test_openverse_keeps_only_reusable_licences_on_known_hosts(self):
        rows = {"results": [
            {"id": "1", "license": "by", "license_version": "2.0", "url": "https://live.staticflickr.com/a.jpg", "title": "Fog",
             "creator": "Ana", "width": 2048, "height": 1365, "foreign_landing_url": "https://flickr.com/a", "source": "flickr"},
            {"id": "2", "license": "by-nd", "license_version": "2.0", "url": "https://live.staticflickr.com/b.jpg", "title": "No edits"},
            {"id": "3", "license": "cc0", "url": "https://unknown.example/c.jpg", "title": "Odd host"},
        ]}
        with patch.object(assets, "get_json", return_value=rows):
            hits = assets.openverse("fog", "16:9", 4)
        self.assertEqual([(hit.id, hit.licence, hit.commercial_ok) for hit in hits], [("1", "CC BY 2.0", True)])

    def test_smithsonian_uses_cc0_high_resolution_media(self):
        row = {"id": "x1", "title": "Steam Locomotive", "unitCode": "NMAH", "content": {"descriptiveNonRepeating": {
            "record_link": "https://collections.si.edu/x1", "online_media": {"media": [{
                "type": "Images", "usage": {"access": "CC0"}, "content": "https://ids.si.edu/ids/deliveryService?id=X",
                "thumbnail": "https://ids.si.edu/t", "resources": [
                    {"label": "High-resolution JPEG", "url": "https://ids.si.edu/ids/download?id=X.jpg", "width": 4000, "height": 3000}]}]}}}}
        with patch.object(assets, "secret", return_value="key"), patch.object(assets, "get_json", return_value={"response": {"rows": [row]}}):
            hit = assets.smithsonian("train", "16:9", 3)[0]
        self.assertEqual((hit.licence, hit.width), ("CC0", 4000))
        self.assertEqual(hit.download_urls[0], "https://ids.si.edu/ids/deliveryService?id=X.jpg&max=2560")

    def test_fetch_follows_redirects_only_to_allowed_hosts(self):
        from email.message import Message
        from urllib.error import HTTPError

        def redirect(location):
            headers = Message()
            headers["Location"] = location
            return HTTPError("https://ids.si.edu/a", 307, "Temporary Redirect", headers, None)

        class Body:
            def __init__(self, data):
                self.data = data

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self, _limit):
                return self.data

        calls = []

        def opener(request, timeout):
            calls.append(request.full_url)
            if request.full_url.startswith("https://ids.si.edu"):
                raise redirect("https://smithsonian-open-access.s3-us-west-2.amazonaws.com/x.jpg")
            return Body(b"image")

        allowed = assets.HOSTS["smithsonian"]
        with patch.object(assets.http, "open", side_effect=opener):
            self.assertEqual(assets.fetch("https://ids.si.edu/a", allowed_hosts=allowed), b"image")
            with self.assertRaisesRegex(assets.AssetError, "HTTP 307"):
                assets.fetch("https://ids.si.edu/a", allowed_hosts={"ids.si.edu"})
        self.assertEqual(len(calls), 3)


class StockApiTests(unittest.TestCase):
    def setUp(self):
        from uuid import UUID

        from studio import app as studio_app
        from studio.projects import NewVideo, Workspace

        self.app, self.uuid = studio_app, UUID
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        root = Path(self.temporary.name)
        workspace = Workspace(root / "projects", root / "jobs")
        for target, value in ((studio_app, "workspace"), (assets, "CACHE_DIR")):
            patcher = patch.object(target, value, workspace if value == "workspace" else root / "cache")
            patcher.start()
            self.addCleanup(patcher.stop)
        _, info = workspace.create_project("Stock test")
        self.project = UUID(info["id"])
        self.video = UUID(workspace.create_video(self.project, NewVideo(name="Clip"))["id"])

    def test_search_and_fill_endpoints_use_stock_providers(self):
        rows = [hit(ident="a", url="https://images.unsplash.com/a")]
        keys = {name: name == "unsplash" for name in assets.PROVIDERS}
        with patch.dict(assets.PROVIDERS, {"unsplash": lambda *a: rows}), patch.object(assets, "available_providers", return_value=keys):
            found = self.app.stock_search(self.app.StockQuery(queries=["stairs"]))
            self.assertEqual([item["id"] for item in found["hits"]], ["a"])
            with patch.object(assets, "fetch", return_value=jpeg(2000, 1200)):
                filled = self.app.stock_fill(self.project, self.video, self.app.StockFill(
                    scenes=[self.app.StockScene(id="scene-1", queries=["stairs"])]))
        self.assertEqual(filled["assignments"][0]["scene_id"], "scene-1")
        listed = self.app.list_images(self.project, self.video)
        self.assertEqual([item["provenance"]["provider"] for item in listed if "provenance" in item], ["unsplash"])

    def test_use_endpoint_rejects_untrusted_download_hosts(self):
        from fastapi import HTTPException

        pick = self.app.StockPick(**{**hit(url="https://evil.example/x.jpg").public()})
        with self.assertRaises(HTTPException) as raised:
            self.app.stock_use(self.project, self.video, pick)
        self.assertEqual(raised.exception.status_code, 422)
