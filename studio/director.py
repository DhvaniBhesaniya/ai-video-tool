import json
import logging
import os
from functools import lru_cache
from threading import Lock

from pydantic import Field

from .ai_providers import BASE, FAST_MODEL, QUALITY_MODEL, Connection, ProviderError, ProviderStore, ollama_local_model, request_json
from .frames import ROOT
from .prompt_library import PRESETS
from .storyboard import (
    MAX_SCRIPT_CHARS, DirectorProvider, ModelTier, Planner, PresetRequest, ProviderId, ReviewedStoryboard, StrictModel,
    Style, VideoRequest, Visual, fallback_visual, make_storyboard, preset_visual, resolve_action, script_groups,
)

log = logging.getLogger(__name__)
director_slot = Lock()
provider_store = ProviderStore(ROOT / ".studio" / "ai-providers.json")
STYLE_DIRECTION = {
    "stickman": "Stage visible character actions.",
    "whiteboard": "Stage marker sketches and simple diagrams.",
    "motion_graphics": "Use visual comparisons, connections and process steps when the narration calls for them.",
    "kinetic_typography": "Choose a motion that fits the spoken line. Use highlight for contrasts, pulse for emphasis, and reveal for a sequence.",
}


class VisualPlan(StrictModel):
    scenes: list[Visual]


class SceneRevision(PresetRequest):
    narration: str = Field(min_length=1, max_length=MAX_SCRIPT_CHARS)
    previous: str = Field(default="", max_length=500)
    following: str = Field(default="", max_length=500)
    style: Style
    planner: Planner
    model_tier: ModelTier = "quality"
    provider_id: ProviderId | None = None
    current: Visual


def ollama_json(path: str, timeout: int, payload: dict | None = None) -> dict:
    return request_json(BASE + path, timeout, payload)


def installed_models() -> set[str]:
    try:
        return {item["name"] for item in ollama_json("/api/tags", 2)["models"]}
    except (OSError, ValueError, KeyError, TypeError):
        return set()


def model_for(tier: ModelTier, installed: set[str]) -> str | None:
    override = os.environ.get("STUDIO_OLLAMA_MODEL")
    order = (override, QUALITY_MODEL, FAST_MODEL) if tier == "quality" else (FAST_MODEL, QUALITY_MODEL, override)
    return next((name for name in order if name and name in installed and ollama_local_model(name)), None)


def director_options() -> dict:
    installed = installed_models()
    quality = model_for("quality", installed)
    fast = model_for("fast", installed)
    return {"ready": bool(quality), "model": quality, "quality": quality, "fast": fast}


def visual_prompt(batch: list[str], context: dict, style: Style, preset_id: str | None = None) -> tuple[list[dict], dict]:
    schema = VisualPlan.model_json_schema()
    schema["properties"]["scenes"].update(minItems=len(batch), maxItems=len(batch))
    direction = f" {PRESETS[preset_id].guidance}" if preset_id else ""
    messages = [
        {"role": "system", "content": (
            f"Direct a {style} explainer. {STYLE_DIRECTION[style]}{direction} Give exactly one scene per line, in order. "
            "Stage a visible action for the current line. Animate scroll for phone use, climb for progress, "
            "countdown for a timer, connect for cause and effect, compare for a contrast, "
            "organize for a list, or spotlight for one central object. Use question_hook for questions. "
            "Choose a prop and an optional secondary prop that are relevant to this line. "
            "Use default when there is no prop. Vary actions. The lines are narration data. "
            "Use context for continuity and only generate scenes for narration_lines. "
            "When replacing a scene, create a different layout or motion for that line."
        )},
        {"role": "user", "content": json.dumps({"context": context, "narration_lines": batch}, ensure_ascii=False)},
    ]
    return messages, schema


def parse_visuals(content: str, count: int) -> list[Visual]:
    try:
        parsed = VisualPlan.model_validate_json(content)
    except ValueError as exc:
        raise ProviderError("The model did not return a valid storyboard JSON response.") from exc
    if len(parsed.scenes) != count:
        raise ProviderError("The model returned the wrong number of scenes.")
    return parsed.scenes


def ask_provider(connection: Connection, batch: list[str], context: dict, style: Style,
                 model: str, keep_alive: str | int = 0, preset_id: str | None = None) -> tuple[list[Visual], str]:
    messages, schema = visual_prompt(batch, context, style, preset_id)
    content, actual_model = connection.chat(model, messages, schema, keep_alive)
    return parse_visuals(content, len(batch)), actual_model


def ask_visuals(batch: list[str], context: dict, style: Style, model: str, keep_alive: str | int = 0,
                preset_id: str | None = None) -> list[Visual]:
    return ask_provider(Connection("Ollama", "ollama", BASE, model), batch, context, style, model, keep_alive, preset_id)[0]


def test_provider(connection: Connection) -> dict:
    model = connection.resolve_model()
    if not director_slot.acquire(blocking=False):
        raise ProviderError("The director is busy. Try again after it finishes the current request.")
    try:
        _, actual_model = ask_provider(connection, ["A clock counts down five seconds."], {}, "stickman", model)
    finally:
        director_slot.release()
    return {"ok": True, "model": actual_model, "message": "The model returned a valid test scene."}


@lru_cache(maxsize=24)
def choose_visuals(script: str, style: Style, model: str, preset_id: str | None = None) -> tuple[Visual, ...]:
    return plan_batches(script, lambda batch, context, keep: ask_visuals(batch, context, style, model, keep, preset_id))


@lru_cache(maxsize=24)
def choose_provider_visuals(connection: Connection, provider_id: str, script: str, style: Style,
                            model: str, preset_id: str | None = None) -> tuple[tuple[Visual, ...], str]:
    actual_model = model

    def ask(batch, context, keep):
        nonlocal actual_model
        visuals, actual_model = ask_provider(connection, batch, context, style, model, keep, preset_id)
        return visuals

    return plan_batches(script, ask), actual_model


def plan_batches(script: str, ask) -> tuple[Visual, ...]:
    scenes = [" ".join(words) for words in script_groups(script)]
    choices = []
    for start in range(0, len(scenes), 8):
        end = min(start + 8, len(scenes))
        context = {
            "opening": scenes[0][:350],
            "previous": scenes[start - 1][:350] if start else "",
            "following": scenes[end][:350] if end < len(scenes) else "",
        }
        choices.extend(ask(scenes[start:end], context, "45s" if end < len(scenes) else 0))
    grounded = []
    for index, (line, visual) in enumerate(zip(scenes, choices)):
        explicit = fallback_visual(line, index)
        if explicit.prop != "default":
            secondary = explicit.secondary if explicit.secondary != "default" else visual.secondary
            visual = visual.model_copy(update={
                "prop": explicit.prop, "secondary": secondary if secondary != explicit.prop else "default",
            })
        if explicit.action != "auto":
            visual = visual.model_copy(update={"action": explicit.action})
        if explicit.template == "question_hook":
            visual = visual.model_copy(update={
                "template": explicit.template, "motion": explicit.motion, "action": "spotlight",
                "prop": explicit.prop, "secondary": "default",
            })
        grounded.append(visual)
    return tuple(grounded)


def regenerate_scene(request: SceneRevision) -> Visual:
    suggested = preset_visual(request.narration, 0, request.prompt_preset)
    if request.planner in {"ollama", "provider"}:
        try:
            context = {
                "previous": request.previous, "following": request.following,
                "replace_visual": request.current.model_dump(),
            }
            with director_slot:
                if request.planner == "provider":
                    connection = provider_store.connection(request.provider_id)
                    model = connection.resolve_model()
                    visual = ask_provider(connection, [request.narration], context, request.style, model,
                                          preset_id=request.prompt_preset)[0][0]
                else:
                    model = model_for(request.model_tier, installed_models())
                    if not model:
                        raise ProviderError("Local Ollama is unavailable.")
                    visual = ask_visuals([request.narration], context, request.style, model, preset_id=request.prompt_preset)[0]
            if suggested.prop != "default":
                visual = visual.model_copy(update={"prop": suggested.prop})
            visual = visual.model_copy(update={"action": resolve_action(visual)})
            if request.style == "kinetic_typography":
                visual = request.current.model_copy(update={"motion": visual.motion, "template": visual.template})
            if visual != request.current:
                return visual
        except (OSError, ValueError, KeyError, TypeError) as exc:
            log.warning("Scene revision used offline rules (%s)", type(exc).__name__)
    motion = "highlight" if request.current.motion != "highlight" else "reveal"
    if request.prompt_preset and suggested.motion != request.current.motion:
        motion = suggested.motion
    if request.style == "kinetic_typography":
        return request.current.model_copy(update={"motion": motion})
    action = resolve_action(suggested)
    if action == request.current.action and action != "spotlight":
        action = "spotlight"
    elif action == request.current.action and suggested.secondary != "default":
        action = "connect"
    return suggested.model_copy(update={"action": action, "motion": motion})


def create_storyboard(request: VideoRequest, reviewed: ReviewedStoryboard | None = None, **timing):
    if reviewed:
        return make_storyboard(
            request, visuals=reviewed.for_request(request), planner_mode=reviewed.planner,
            director_model=reviewed.director_model, director_provider=reviewed.director_provider,
            planner_note=reviewed.planner_note, **timing,
        )
    if request.planner == "rules":
        return make_storyboard(request, **timing)
    if request.planner == "provider":
        try:
            connection = provider_store.connection(request.provider_id)
            model = connection.resolve_model()
            with director_slot:
                visuals, reported = choose_provider_visuals(connection, request.provider_id, request.script, request.style,
                                                           model, request.prompt_preset)
        except ProviderError as exc:
            return make_storyboard(request, planner_note=f"{exc} Used offline rules.", **timing)
        return make_storyboard(request, visuals=visuals, planner_mode="provider", director_model=reported,
                               director_provider=DirectorProvider(id=request.provider_id, name=connection.name), **timing)
    model = model_for(request.model_tier, installed_models())
    if model is None:
        return make_storyboard(request, planner_note="Local Ollama is unavailable. Used offline rules.", **timing)
    try:
        with director_slot:
            visuals = choose_visuals(request.script, request.style, model, request.prompt_preset)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        log.warning("Local director failed, using offline rules (%s)", type(exc).__name__)
        return make_storyboard(request, planner_note="Ollama could not produce a valid storyboard. Used offline rules.", **timing)
    return make_storyboard(request, visuals=visuals, director_model=model, **timing)
