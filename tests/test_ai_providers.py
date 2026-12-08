import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from pydantic import ValidationError

from studio import director
from studio.ai_providers import (BASE, FAST_MODEL, LOCAL_ID, QUALITY_MODEL, Connection, ProviderError, ProviderSave,
                                 ProviderStore, ProviderTest, request_json)
from studio.storyboard import ReviewedScene, ReviewedStoryboard, VideoRequest, Visual


def simulated_chat(url, _timeout, payload=None, key=None):
    if url.endswith("/api/tags"):
        return {"models": [{"name": model} for model in [QUALITY_MODEL, FAST_MODEL, "gemma4:cloud"]]}
    groups = json.loads(payload["messages"][-1]["content"])["narration_lines"]
    content = json.dumps({"scenes": [{"template": "steps", "motion": "point"}] * len(groups)})
    if url.endswith("/api/chat"):
        return {"message": {"content": content}, "model": payload["model"]}
    if url.endswith("/chat/completions") and key == "fixture-key":
        return {"choices": [{"message": {"content": content}}], "model": "fixture-version"}
    raise ProviderError("Authentication failed.")


def fixture_protection(value, *, decrypt):
    return bytes(byte ^ 0x5A for byte in value)


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.store = ProviderStore(Path(self.temporary.name) / "ai-providers.json")
        director.choose_provider_visuals.cache_clear()
        self.addCleanup(director.choose_provider_visuals.cache_clear)

    @patch("studio.ai_providers.dpapi", side_effect=fixture_protection)
    def test_keys_are_protected_and_bound_to_the_saved_endpoint(self, protection):
        hosted = ProviderSave(name="Hosted fixture", scope="hosted", adapter="openai", base_url="https://example.com/v1/",
                              model="fixture", api_key="fixture-key")
        settings = self.store.save(None, hosted)
        public = settings["providers"][-1]
        provider_id = public["id"]
        self.assertEqual(settings["default"], LOCAL_ID)
        self.assertTrue(public["has_key"])
        self.assertNotIn("fixture-key", self.store.path.read_text(encoding="utf-8"))
        self.assertNotIn("protected_key", public)
        restarted = ProviderStore(self.store.path)
        self.assertEqual(restarted.set_default(provider_id)["default"], provider_id)
        with patch("studio.ai_providers.request_json", side_effect=simulated_chat) as api:
            result = director.test_provider(restarted.connection(provider_id))
            self.assertEqual(result["model"], "fixture-version")
            self.assertEqual(api.call_args.args[0], "https://example.com/v1/chat/completions")
        moved = ProviderTest(name=hosted.name, scope="hosted", adapter="openai", id=provider_id,
                             base_url="https://different.example/v1", model="fixture")
        with self.assertRaisesRegex(ProviderError, "Enter an API key"):
            restarted.candidate(moved)
        disabled = hosted.model_copy(update={"api_key": None, "clear_key": True, "enabled": False})
        after = restarted.save(provider_id, disabled)
        self.assertFalse(after["providers"][-1]["has_key"])
        self.assertEqual(after["default"], LOCAL_ID)
        self.assertEqual(protection.call_count, 2)

    def test_custom_ollama_endpoint_uses_selected_tiers_and_filters_cloud_models(self):
        self.assertEqual(self.store.read().default, LOCAL_ID)
        self.assertEqual(self.store.connection(LOCAL_ID).base_url, BASE)
        edit = ProviderSave(name="Private server", base_url="http://localhost:11435/")
        published = self.store.save(LOCAL_ID, edit)
        self.assertEqual(published["providers"][0]["base_url"], "http://127.0.0.1:11435")
        with patch("studio.ai_providers.request_json", side_effect=simulated_chat) as api:
            connection = self.store.connection(LOCAL_ID)
            self.assertEqual(connection.models(), [FAST_MODEL, QUALITY_MODEL])
            self.assertEqual(director.test_provider(connection)["model"], FAST_MODEL)
            self.assertEqual(api.call_args.args[0], "http://127.0.0.1:11435/api/chat")
            self.store.save(LOCAL_ID, edit.model_copy(update={"model": QUALITY_MODEL}))
            self.assertEqual(director.test_provider(self.store.connection(LOCAL_ID))["model"], QUALITY_MODEL)
        with self.assertRaisesRegex(ProviderError, "locally installed"):
            Connection("Local", "ollama", BASE, "gemma4:cloud").resolve_model()
        with self.assertRaises(ValidationError):
            ProviderSave(name="Not local", base_url="https://example.com")

    @patch("studio.ai_providers.dpapi", side_effect=fixture_protection)
    def test_removing_default_provider_removes_credentials_and_chooses_a_local_fallback(self, _protection):
        hosted = ProviderSave(name="Hosted fixture", scope="hosted", adapter="openai", base_url="https://example.com/v1",
                              model="fixture", api_key="fixture-key", make_default=True)
        saved = self.store.save(None, hosted)
        hosted_id = saved["default"]
        self.assertIsNotNone(self.store.find(self.store.read(), hosted_id).protected_key)
        self.assertEqual(self.store.remove(hosted_id)["default"], LOCAL_ID)
        persisted = ProviderStore(self.store.path).read()
        self.assertEqual([provider.id for provider in persisted.providers], [LOCAL_ID])
        with self.assertRaises(ProviderError):
            self.store.connection(hosted_id)
        self.assertEqual(self.store.remove(LOCAL_ID), {"default": "rules", "providers": []})

    def test_selected_provider_keeps_script_order_and_cache_separates_settings(self):
        settings = ProviderSave(name="Local Ollama", base_url="http://127.0.0.1:11435", model=FAST_MODEL)
        self.store.save(LOCAL_ID, settings)
        script = "First, look at the clock. Next, check the phone.\nFinally, climb the stairs."
        request = VideoRequest(script=script, planner="provider", provider_id=LOCAL_ID)
        with patch.object(director, "provider_store", self.store), patch("studio.ai_providers.request_json", side_effect=simulated_chat) as api:
            plan = director.create_storyboard(request)
            self.assertEqual(plan.planner, "provider")
            self.assertEqual(plan.director_model, FAST_MODEL)
            self.assertEqual(plan.director_provider.id, LOCAL_ID)
            self.assertEqual([scene.narration for scene in plan.scenes], [
                "First, look at the clock.", "Next, check the phone.", "Finally, climb the stairs."])
            self.assertEqual(director.create_storyboard(request), plan)
            self.assertEqual(api.call_count, 1)
            self.store.save(LOCAL_ID, settings.model_copy(update={"base_url": "http://127.0.0.1:11436"}))
            self.assertEqual(director.create_storyboard(request), plan)
            self.assertEqual(api.call_count, 2)
            self.assertEqual(api.call_args.args[0], "http://127.0.0.1:11436/api/chat")
            reviewed = ReviewedStoryboard(planner=plan.planner, director_provider=plan.director_provider,
                                          director_model=plan.director_model, scenes=[
                                              ReviewedScene(narration=scene.narration, visual=Visual(
                                                  template=scene.template, motion=scene.motion, prop=scene.prop,
                                                  secondary=scene.secondary, action=scene.action)) for scene in plan.scenes])
            exported = director.create_storyboard(request, reviewed=reviewed, target_seconds=60)
            self.assertEqual(exported.director_provider, plan.director_provider)
            self.assertEqual(api.call_count, 2)

    def test_offline_and_invalid_generation_never_try_another_provider(self):
        self.store.save(LOCAL_ID, ProviderSave(name="Local Ollama", base_url=BASE, model=FAST_MODEL))
        request = VideoRequest(script="Check the phone.", planner="provider", provider_id=LOCAL_ID)
        with patch.object(director, "provider_store", self.store), patch("studio.ai_providers.request_json",
                side_effect=ProviderError("The service could not be reached.")) as api:
            plan = director.create_storyboard(request)
            self.assertEqual(plan.planner, "rules")
            self.assertIn("Used offline rules", plan.planner_note)
            self.assertEqual(plan.script, request.script)
            self.assertEqual(api.call_count, 1)
            self.assertEqual(api.call_args.args[0], BASE + "/api/chat")
        with patch.object(director, "provider_store", self.store), patch("studio.ai_providers.request_json",
                return_value={"message": {"content": '{"scenes":[{"template":"arbitrary_html","motion":"enter"}]}'}}):
            self.assertIn("valid storyboard JSON", director.create_storyboard(request).planner_note)
            with self.assertRaisesRegex(ProviderError, "valid storyboard JSON"):
                director.test_provider(self.store.connection(LOCAL_ID))

    def test_transport_errors_are_actionable_without_provider_body(self):
        endpoint = "https://provider.example/v1/chat/completions"
        for response, expected in [
            (HTTPError(endpoint, 401, "Failure", {}, io.BytesIO(b"private body")), "Authentication failed"),
            (HTTPError(endpoint, 404, "Failure", {}, io.BytesIO()), "model or API endpoint"),
            (URLError(TimeoutError()), "timed out"),
            (URLError(ConnectionRefusedError()), "could not be reached"),
        ]:
            with self.subTest(error=response), patch("studio.ai_providers.http.open", side_effect=response):
                with self.assertRaisesRegex(ProviderError, expected):
                    request_json(endpoint, 2, key="fixture-key")

    def test_chat_schema_falls_back_to_compatible_json_mode(self):
        connection = Connection("Hosted", "openai", "https://provider.example/v1", "fixture", entered_key="fixture-key")

        def accepts_json_mode(url, timeout, payload, key):
            mode = payload["response_format"]
            if mode["type"] == "json_schema":
                visual = mode["json_schema"]["schema"]["$defs"]["Visual"]
                self.assertEqual(set(visual["required"]), set(visual["properties"]))
                self.assertNotIn("default", visual["properties"]["prop"])
                raise ProviderError("Only JSON mode supported.", status=400)
            self.assertEqual(mode["type"], "json_object")
            return simulated_chat(url, timeout, payload, key)

        with patch("studio.ai_providers.request_json", side_effect=accepts_json_mode) as api:
            self.assertEqual(director.test_provider(connection)["model"], "fixture-version")
            self.assertEqual(api.call_count, 2)


if __name__ == "__main__":
    unittest.main()
