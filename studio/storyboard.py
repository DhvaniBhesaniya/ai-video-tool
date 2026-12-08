import re
from collections.abc import Sequence
from math import ceil
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from .prompt_library import PRESETS, validate_preset

FPS = 24
MAX_SCRIPT_CHARS = 16_000
MAX_VIDEO_SECONDS = 600
SIZES = {"16:9": (1280, 720), "9:16": (720, 1280)}
Template = Literal["question_hook", "character_problem", "concept_diagram", "cause_effect", "steps", "comparison"]
Motion = Literal["enter", "think", "point", "pulse", "reveal", "highlight"]
Prop = Literal[
    "default", "phone", "checklist", "clock", "stairs", "lightbulb", "chart",
    "brain", "book", "target", "plant", "battery", "reward", "cloud", "gear",
]
Action = Literal["auto", "scroll", "climb", "connect", "compare", "organize", "countdown", "spotlight"]
Style = Literal["stickman", "whiteboard", "motion_graphics", "kinetic_typography"]
Planner = Literal["rules", "ollama", "provider"]
ModelTier = Literal["quality", "fast"]
ProviderId = Annotated[str, StringConstraints(pattern=r"^(?:local-ollama|[a-f0-9]{32})$")]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PresetRequest(StrictModel):
    style: Style = "stickman"
    prompt_preset: str | None = Field(default=None, max_length=60)

    @model_validator(mode="after")
    def check_preset(self):
        validate_preset(self.prompt_preset, self.style)
        return self


class VideoRequest(PresetRequest):
    script: str = Field(min_length=1, max_length=MAX_SCRIPT_CHARS)
    aspect: Literal["16:9", "9:16"] = "16:9"
    resolution: Literal["720p", "1080p"] = "720p"
    planner: Planner = "rules"
    model_tier: ModelTier = "quality"
    provider_id: ProviderId | None = None

    @field_validator("script")
    @classmethod
    def check_script(cls, value: str) -> str:
        if not value.split():
            raise ValueError("Enter a script before generating a storyboard.")
        return value.replace("\r\n", "\n").replace("\r", "\n")


class Caption(StrictModel):
    text: str
    start: int
    end: int


class Visual(StrictModel):
    template: Template
    motion: Motion
    prop: Prop = "default"
    secondary: Prop = "default"
    action: Action = "auto"


class Metric(StrictModel):
    start: float = Field(ge=0, le=1_000_000_000)
    end: float = Field(ge=0, le=1_000_000_000)
    unit: Literal["", "%"]
    start_label: str
    end_label: str


class Scene(Visual):
    id: str
    narration: str
    start: int
    end: int
    captions: list[Caption]
    metric: Metric | None = None


class DirectorProvider(StrictModel):
    id: ProviderId
    name: str = Field(min_length=1, max_length=100)


class Storyboard(StrictModel):
    script: str
    aspect: Literal["16:9", "9:16"]
    width: int
    height: int
    fps: int
    style: Style = "stickman"
    prompt_preset: str | None = None
    duration_in_frames: int
    timing: Literal["estimated", "audio_duration", "narration_phrases", "narration_aligned"]
    planner: Planner = "rules"
    director_model: str | None = None
    director_provider: DirectorProvider | None = None
    planner_note: str | None = None
    scenes: list[Scene]


class ReviewedScene(StrictModel):
    narration: str = Field(min_length=1, max_length=MAX_SCRIPT_CHARS)
    visual: Visual


class ReviewedStoryboard(StrictModel):
    scenes: list[ReviewedScene] = Field(min_length=1, max_length=2_000)
    planner: Planner = "rules"
    director_model: str | None = Field(default=None, max_length=200)
    director_provider: DirectorProvider | None = None
    planner_note: str | None = Field(default=None, max_length=500)
    prompt_preset: str | None = Field(default=None, max_length=60)

    def for_request(self, request: VideoRequest) -> tuple[Visual, ...]:
        if request.prompt_preset != self.prompt_preset:
            raise ValueError("The prompt preset changed. Update the storyboard and review it again.")
        return self.for_script(request.script)

    def for_script(self, script: str) -> tuple[Visual, ...]:
        if [scene.narration for scene in self.scenes] != [" ".join(group) for group in script_groups(script)]:
            raise ValueError("The reviewed scenes no longer match the script. Update the storyboard and review it again.")
        return tuple(scene.visual for scene in self.scenes)


def visual_for(text: str, index: int) -> tuple[Template, Motion]:
    if text.endswith("?"):
        return "question_hook", "think"
    if re.search(r"\b(instead|versus|unlike|rather than|compared)\b", text, re.I):
        return "comparison", "highlight"
    if re.search(r"\b(first|next|then|start|try|step)\b", text, re.I):
        return "steps", "reveal"
    if re.search(r"\b(because|so that|leads to|therefore|when)\b", text, re.I):
        return "cause_effect", "pulse"
    if re.search(r"\b(hard|worry|stuck|fear|overwhelm\w*|stress\w*)\b", text, re.I):
        return "character_problem", "think"
    return ("character_problem", "enter") if index == 0 else ("concept_diagram", "point")


def script_groups(script: str) -> list[list[str]]:
    sentences = re.split(r"(?<=[.!?।])\s+|\n+", script.strip())
    groups = []
    for sentence in sentences:
        words = sentence.split()
        groups.extend(words[start : start + 24] for start in range(0, len(words), 24))
    return groups


def caption_chunks(words: list[str]) -> list[list[str]]:
    count = ceil(len(words) / 7)
    if not count:
        return []
    size = ceil(len(words) / count)
    return [words[offset : offset + size] for offset in range(0, len(words), size)]


def fallback_visual(text: str, index: int) -> Visual:
    template, motion = visual_for(text, index)
    patterns = {
        "phone": r"phone|scroll\w*|texting",
        "checklist": r"tasks?|lists?|checklists?|plans?|documents?",
        "clock": r"minutes?|seconds?|timer|hours?",
        "stairs": r"steps?|climb\w*|stairs",
        "lightbulb": r"idea|learn\w*|realiz\w*",
        "chart": r"progress|increase\w*|growth",
        "brain": r"brain|thoughts?|mind|memory",
        "book": r"books?|read\w*|write|journal",
        "target": r"goals?|targets?|practice",
        "plant": r"grow\w*|seeds?|plants?|trees?",
        "battery": r"energy|tired|batter\w*|exhaust\w*",
        "reward": r"rewards?|prize|dopamine",
        "cloud": r"clouds?|rain\w*|weather",
        "gear": r"systems?|mechanisms?|machines?",
    }
    matches = []
    for prop, pattern in patterns.items():
        if match := re.search(rf"\b(?:{pattern})\b", text, re.I):
            matches.append((match.start(), prop))
    primary, secondary = ([prop for _, prop in sorted(matches)] + ["default", "default"])[:2]
    action = "auto"
    if template == "comparison":
        action = "compare"
    elif "phone" in (primary, secondary) and re.search(r"\b(scroll\w*|phone|texting)\b", text, re.I):
        action = "scroll" if primary == "phone" and template != "cause_effect" else "connect"
    elif primary == "clock":
        action = "countdown"
    elif primary == "stairs":
        action = "climb"
    elif primary == "checklist":
        action = "organize"
    elif secondary != "default" or template == "cause_effect":
        action = "connect"
    return Visual(template=template, motion=motion, prop=primary, secondary=secondary, action=action)


def preset_visual(text: str, index: int, preset_id: str | None) -> Visual:
    visual = fallback_visual(text, index)
    preset = PRESETS.get(preset_id) if preset_id else None
    if not preset or visual.action != "auto" or visual.template == "question_hook":
        return visual
    if preset.id == "cause-and-effect" and re.search(r"\b(?:causes?|triggers?|as a result|results? in)\b", text, re.I):
        return visual.model_copy(update={"template": "cause_effect", "motion": "pulse", "action": "connect"})
    if preset.id == "before-and-after" and re.search(r"\bbefore\b.*\bafter\b", text, re.I):
        return visual.model_copy(update={"template": "comparison", "motion": "highlight", "action": "compare"})
    if visual.prop == "default" and visual.motion in {"enter", "point"}:
        return Visual(template=preset.template, motion=preset.motion, action=preset.action)
    return visual


def resolve_action(visual: Visual) -> Action:
    if visual.action != "auto":
        return visual.action
    if visual.template == "comparison":
        return "compare"
    if visual.template == "cause_effect" or visual.secondary != "default":
        return "connect"
    if visual.template == "steps":
        return "climb"
    return "spotlight"


def comparison_metric(text: str) -> Metric | None:
    number = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
    percent = r"(?:\s*%|\s+percent\b)"
    ambiguous_suffix = r"(?![\w%/]|[.,]\d|\s*[%$£€]|\s+(?:percent|hundred|thousand|million|billion|trillion)\b)"
    match = re.search(
        rf"\bfrom\s+({number})({percent})?\s+to\s+({number})({percent})?{ambiguous_suffix}",
        text.rstrip(".!?"), re.I,
    )
    if not match:
        return None
    first, first_unit, last, last_unit = match.groups()
    if first_unit and not last_unit:
        return None
    unit = "%" if last_unit else ""
    start, end = (float(value.replace(",", "")) for value in (first, last))
    maximum = 100 if unit else 1_000_000_000
    if start > maximum or end > maximum or not max(start, end):
        return None
    return Metric(start=start, end=end, unit=unit, start_label=first + unit, end_label=last + unit)


def make_storyboard(
    request: VideoRequest,
    audio_seconds: float | None = None,
    *,
    caption_ends: Sequence[int] | None = None,
    visuals: Sequence[Visual] | None = None,
    planner_note: str | None = None,
    director_model: str | None = None,
    director_provider: DirectorProvider | None = None,
    narration_aligned: bool = False,
    planner_mode: Planner | None = None,
    target_seconds: float | None = None,
) -> Storyboard:
    groups = script_groups(request.script)
    word_count = sum(map(len, groups))
    estimated_seconds = max(2, word_count / 2.35)
    duration = round((audio_seconds if audio_seconds is not None else target_seconds or estimated_seconds) * FPS)
    if audio_seconds is not None and duration < word_count:
        raise ValueError("The narration is too short to allocate caption timing for this script.")
    if visuals is not None and len(visuals) != len(groups):
        raise ValueError("Visual choices must cover every scene.")
    if caption_ends is not None:
        expected = sum(len(caption_chunks(words)) for words in groups)
        if len(caption_ends) != expected or any(
            end <= start for start, end in zip([0, *caption_ends], caption_ends)
        ):
            raise ValueError("Narration timings must cover every caption in order.")
        duration = caption_ends[-1]
    if duration > MAX_VIDEO_SECONDS * FPS:
        raise ValueError("Videos can be up to 10 minutes. Shorten the script or use a shorter recording.")
    if duration < word_count:
        raise ValueError("The selected duration is too short to show this script's captions.")

    scenes = []
    words_read = 0
    end = 0
    timed_ends = iter(caption_ends or ())
    for index, words in enumerate(groups):
        narration = " ".join(words)
        visual = visuals[index] if visuals is not None else preset_visual(narration, index, request.prompt_preset)
        start = end
        captions = []
        for chunk in caption_chunks(words):
            caption_start = end
            words_read += len(chunk)
            end = next(timed_ends) if caption_ends is not None else round(duration * words_read / word_count)
            captions.append(Caption(text=" ".join(chunk), start=caption_start, end=end))
        scenes.append(Scene(
            id=f"scene-{index + 1}", narration=narration, **visual.model_dump(exclude={"action"}), action=resolve_action(visual),
            start=start, end=end, captions=captions,
            metric=comparison_metric(narration) if request.style == "motion_graphics" else None,
        ))
    width, height = SIZES[request.aspect]
    if request.resolution == "1080p":
        width, height = width * 3 // 2, height * 3 // 2
    timing = "narration_phrases" if caption_ends is not None else "audio_duration" if audio_seconds is not None else "estimated"
    if caption_ends is not None and narration_aligned:
        timing = "narration_aligned"
    return Storyboard(
        script=request.script, aspect=request.aspect, width=width, height=height, fps=FPS, style=request.style,
        prompt_preset=request.prompt_preset,
        duration_in_frames=duration, timing=timing, scenes=scenes,
        planner=planner_mode or ("ollama" if visuals is not None else "rules"),
        director_model=director_model, director_provider=director_provider, planner_note=planner_note,
    )
