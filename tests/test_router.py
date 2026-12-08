import json
import unittest
from unittest.mock import patch

from studio import director, router
from studio.ai_providers import Connection, ProviderError
from studio.storyboard import VideoRequest, fallback_queries

SCRIPT = "Why is it so hard to start? You scroll on your phone. Then climb one small step at a time."


class FakeConnection(Connection):
    """Connection whose chat() replays scripted outcomes: a JSON scene count, or an exception."""


def candidate(kind, outcome, calls, *, cloud=True):
    def chat(model, messages, schema, keep_alive=0):
        calls.append(kind)
        if isinstance(outcome, Exception):
            raise outcome
        count = len(json.loads(messages[-1]["content"])["narration_lines"])
        return json.dumps({"scenes": [{"template": "steps", "motion": "point", "queries": ["stairs"]}] * count}), model

    connection = Connection(kind, "openai", "https://example.invalid", "m")
    object.__setattr__(connection, "chat", chat)
    return router.Candidate(kind, kind, kind.title(), connection, "m", cloud)


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


class RouterTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.health = router.Health(clock=self.clock)
        self.calls = []

    def test_long_scripts_prefer_gemini_and_quick_edits_prefer_groq(self):
        pool = [candidate(kind, None, self.calls) for kind in ("groq", "gemini")]
        self.assertEqual(router.ranked(pool, "plan", 9_000)[0].kind, "gemini")
        self.assertEqual(router.ranked(pool, "plan", 400)[0].kind, "groq")
        self.assertEqual(router.ranked(pool, "scene", 9_000)[0].kind, "groq")

    def test_private_mode_never_selects_cloud_providers(self):
        pool = [candidate("gemini", None, self.calls), candidate("ollama-fast", None, self.calls, cloud=False)]
        self.assertEqual([item.kind for item in router.ranked(pool, "plan", 100, private=True)], ["ollama-fast"])

    def test_preferred_provider_stays_first_for_consistency(self):
        pool = [candidate("gemini", None, self.calls), candidate("groq", None, self.calls)]
        self.assertEqual(router.ranked(pool, "plan", 9_000, prefer="groq")[0].kind, "groq")

    def test_rate_limit_falls_over_and_recovers_after_cooldown(self):
        pool = [candidate("gemini", ProviderError("limited", status=429), self.calls), candidate("groq", None, self.calls)]
        validate = lambda content: json.loads(content)
        answer = router.run(pool, [{"content": json.dumps({"narration_lines": ["a"]})}], {}, validate, self.health)
        self.assertEqual(answer.candidate.kind, "groq")
        self.assertEqual(answer.attempts, ("Gemini: rate limited",))
        self.assertFalse(self.health.usable("gemini"))
        self.clock.now += 121
        self.assertTrue(self.health.usable("gemini"))

    def test_rejected_key_is_disabled_for_the_session(self):
        self.health.failed("gemini", ProviderError("no", status=401))
        self.clock.now += 10_000
        self.assertFalse(self.health.usable("gemini"))

    def test_invalid_output_falls_over_and_repeated_failures_cool_down(self):
        pool = [candidate("gemini", None, self.calls), candidate("groq", None, self.calls)]

        def validate(content):
            if json.loads(content)["scenes"] and self.calls[-1] == "gemini":
                raise ProviderError("bad json")

        message = [{"content": json.dumps({"narration_lines": ["a"]})}]
        for _ in range(2):
            self.assertEqual(router.run(pool, message, {}, validate, self.health).candidate.kind, "groq")
        self.assertFalse(self.health.usable("gemini"))

    def test_all_failures_raise_a_summary(self):
        pool = [candidate("gemini", ProviderError("down"), self.calls)]
        with self.assertRaisesRegex(ProviderError, "Gemini: unavailable"):
            router.run(pool, [{"content": "{}"}], {}, json.loads, self.health)

    def test_pick_model_prefers_newest_flash(self):
        ids = ["models/gemini-2.0-flash", "models/gemini-2.5-flash", "models/gemini-2.5-flash-lite", "models/gemini-2.5-pro"]
        self.assertEqual(router.pick_model(ids, (r"gemini-[\d.]+-flash$", r"gemini")), "gemini-2.5-flash")
        self.assertIsNone(router.pick_model(["x"], (r"gemini",)))


class AutoPlannerTests(unittest.TestCase):
    def setUp(self):
        director.AUTO_CACHE.clear()
        director.router_health.reset()
        self.addCleanup(director.AUTO_CACHE.clear)
        self.addCleanup(director.router_health.reset)

    def test_auto_plan_uses_best_provider_and_records_it(self):
        calls = []
        pool = [candidate("groq", ProviderError("limited", status=429), calls), candidate("gemini", None, calls)]
        with patch.object(director, "auto_candidates", return_value=pool):
            plan = director.create_storyboard(VideoRequest(script=SCRIPT, planner="auto"))
        self.assertEqual((plan.planner, plan.director_model), ("auto", "Gemini · m"))
        self.assertIn("Groq: rate limited", plan.planner_note)
        self.assertTrue(all(scene.queries == ["stairs"] for scene in plan.scenes))

    def test_auto_plan_falls_back_to_rules_when_nothing_works(self):
        with patch.object(director, "auto_candidates", return_value=[]):
            plan = director.create_storyboard(VideoRequest(script=SCRIPT, planner="auto"))
        self.assertEqual(plan.planner, "rules")
        self.assertIn("Used offline rules", plan.planner_note)

    def test_private_auto_plan_never_calls_cloud(self):
        calls = []
        pool = [candidate("gemini", None, calls)]
        with patch.object(director, "auto_candidates", return_value=pool):
            plan = director.create_storyboard(VideoRequest(script=SCRIPT, planner="auto", private=True))
        self.assertEqual((calls, plan.planner), ([], "rules"))

    def test_rules_planner_fills_search_queries(self):
        plan = director.create_storyboard(VideoRequest(script=SCRIPT))
        self.assertTrue(all(1 <= len(scene.queries) <= 3 for scene in plan.scenes))

    def test_fallback_queries_drop_filler_words(self):
        self.assertEqual(fallback_queries("You scroll on your phone."), ["scroll phone", "scroll", "phone"])
        self.assertEqual(fallback_queries("It is."), [])


if __name__ == "__main__":
    unittest.main()
