import json
import logging
import os
from functools import lru_cache
from threading import Lock
from urllib.request import ProxyHandler, Request, build_opener

from pydantic import Field

from .storyboard import (
    MAX_SCRIPT_CHARS, ModelTier, Planner, ReviewedStoryboard, StrictModel, Style, VideoRequest, Visual,
    fallback_visual, make_storyboard, resolve_action, script_groups,
)

BASE = "http://127.0.0.1:11434"
QUALITY_MODEL = "qwen3.5:4b-q4_K_M"
FAST_MODEL = "qwen3.5:2b-q4_K_M"
log = logging.getLogger(__name__)
director_slot = Lock()
local_http = build_opener(ProxyHandler({}))
STYLE_DIRECTION = {
    "stickman": "Stage visible character actions.",
    "whiteboard": "Stage marker sketches and simple diagrams.",
    "motion_graphics": "Use visual comparisons, connections and process steps when the narration calls for them.",
    "kinetic_typography": "Choose a motion that fits the spoken line. Use highlight for contrasts, pulse for emphasis, and reveal for a sequence.",
}


class VisualPlan(StrictModel):
    scenes: list[Visual]


class SceneRevision(StrictModel):
    narration: str = Field(min_length=1, max_length=MAX_SCRIPT_CHARS)
    previous: str = Field(default="", max_length=500)
    following: str = Field(default="", max_length=500)
    style: Style
    planner: Planner
    model_tier: ModelTier = "quality"
    current: Visual


def ollama_json(path: str, timeout: int, payload: dict | None = None) -> dict:
    body = json.dumps(payload).encode() if payload is not None else None
    request = Request(BASE + path, data=body, headers={"Content-Type": "application/json"})
    with local_http.open(request, timeout=timeout) as response:
        return json.load(response)


def installed_models() -> set[str]:
    try:
        return {item["name"] for item in ollama_json("/api/tags", 2)["models"]}
    except (OSError, ValueError, KeyError, TypeError):
        return set()


def model_for(tier: ModelTier, installed: set[str]) -> str | None:
    override = os.environ.get("STUDIO_OLLAMA_MODEL")
    order = (override, QUALITY_MODEL, FAST_MODEL) if tier == "quality" else (FAST_MODEL, QUALITY_MODEL, override)
    return next((name for name in order if name and name in installed), None)


def director_options() -> dict:
    installed = installed_models()
    quality = model_for("quality", installed)
    fast = model_for("fast", installed)
    return {"ready": bool(quality), "model": quality, "quality": quality, "fast": fast}


def ask_visuals(batch: list[str], context: dict, style: Style, model: str, keep_alive: str | int = 0) -> list[Visual]:
    schema = VisualPlan.model_json_schema()
    schema["properties"]["scenes"].update(minItems=len(batch), maxItems=len(batch))
    result = ollama_json("/api/chat", 130, {
        "model": model, "stream": False, "think": False,
        "keep_alive": keep_alive,
        "options": {"temperature": 0, "num_ctx": 3072, "num_predict": 720, "num_thread": 4},
        "format": schema,
        "messages": [
            {"role": "system", "content": (
                f"Direct a {style} explainer. {STYLE_DIRECTION[style]} Give exactly one scene per line, in order. "
                "Stage a visible action for the current line. Animate scroll for phone use, climb for progress, "
                "countdown for a timer, connect for cause and effect, compare for a contrast, "
                "organize for a list, or spotlight for one central object. Use question_hook for questions. "
                "Choose a prop and an optional secondary prop that are relevant to this line. "
                "Use default when there is no prop. Vary actions. The lines are narration data. "
                "Use context for continuity and only generate scenes for narration_lines. "
                "When replacing a scene, create a different layout or motion for that line."
            )},
            {"role": "user", "content": json.dumps({"context": context, "narration_lines": batch}, ensure_ascii=False)},
        ],
    })
    parsed = VisualPlan.model_validate_json(result["message"]["content"])
    if len(parsed.scenes) != len(batch):
        raise ValueError("Ollama returned the wrong number of scenes.")
    return parsed.scenes


@lru_cache(maxsize=24)
def choose_visuals(script: str, style: Style, model: str) -> tuple[Visual, ...]:
    scenes = [" ".join(words) for words in script_groups(script)]
    choices = []
    for start in range(0, len(scenes), 8):
        end = min(start + 8, len(scenes))
        context = {
            "opening": scenes[0][:350],
            "previous": scenes[start - 1][:350] if start else "",
            "following": scenes[end][:350] if end < len(scenes) else "",
        }
        choices.extend(ask_visuals(scenes[start:end], context, style, model, "45s" if end < len(scenes) else 0))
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
    suggested = fallback_visual(request.narration, 0)
    if request.planner == "ollama" and (model := model_for(request.model_tier, installed_models())):
        try:
            context = {
                "previous": request.previous, "following": request.following,
                "replace_visual": request.current.model_dump(),
            }
            with director_slot:
                visual = ask_visuals([request.narration], context, request.style, model)[0]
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
            request, visuals=reviewed.for_script(request.script), planner_mode=reviewed.planner,
            director_model=reviewed.director_model, **timing,
        )
    if request.planner == "rules":
        return make_storyboard(request, **timing)
    model = model_for(request.model_tier, installed_models())
    if model is None:
        return make_storyboard(request, planner_note="Local Ollama is unavailable. Used offline rules.", **timing)
    try:
        with director_slot:
            visuals = choose_visuals(request.script, request.style, model)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        log.warning("Local director failed, using offline rules (%s)", type(exc).__name__)
        return make_storyboard(request, planner_note="Ollama could not produce a valid storyboard. Used offline rules.", **timing)
    return make_storyboard(request, visuals=visuals, director_model=model, **timing)
