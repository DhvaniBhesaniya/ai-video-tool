import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

FPS = 24
SIZES = {"16:9": (1280, 720), "9:16": (720, 1280)}
Template = Literal["question_hook", "character_problem", "concept_diagram", "cause_effect", "steps", "comparison"]
Motion = Literal["enter", "think", "point", "pulse", "reveal", "highlight"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class VideoRequest(StrictModel):
    script: str = Field(min_length=1, max_length=4000)
    aspect: Literal["16:9", "9:16"] = "16:9"

    @field_validator("script")
    @classmethod
    def check_script(cls, value: str) -> str:
        if not value.split():
            raise ValueError("Enter a script before generating a storyboard.")
        return value


class Caption(StrictModel):
    text: str
    start: int
    end: int


class Scene(StrictModel):
    id: str
    template: Template
    motion: Motion
    narration: str
    start: int
    end: int
    captions: list[Caption]


class Storyboard(StrictModel):
    script: str
    aspect: Literal["16:9", "9:16"]
    width: int
    height: int
    fps: int
    duration_in_frames: int
    timing: Literal["estimated", "audio_duration"]
    scenes: list[Scene]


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


def make_storyboard(request: VideoRequest, audio_seconds: float | None = None) -> Storyboard:
    # Keep the source verbatim and retain every word in reading order in the captions.
    sentences = re.split(r"(?<=[.!?।])\s+|\n+", request.script.strip())
    groups = []
    for sentence in sentences:
        words = sentence.split()
        groups.extend(words[start : start + 24] for start in range(0, len(words), 24))
    word_count = sum(map(len, groups))
    estimated_seconds = max(2, word_count / 2.35)
    duration = round((audio_seconds if audio_seconds is not None else estimated_seconds) * FPS)
    if audio_seconds is not None and duration < word_count:
        raise ValueError("The narration is too short to allocate caption timing for this script.")

    scenes = []
    words_read = 0
    for index, words in enumerate(groups):
        narration = " ".join(words)
        template, motion = visual_for(narration, index)
        start = round(duration * words_read / word_count)
        captions = []
        for offset in range(0, len(words), 7):
            chunk = words[offset : offset + 7]
            caption_start = round(duration * words_read / word_count)
            words_read += len(chunk)
            end = round(duration * words_read / word_count)
            captions.append(Caption(text=" ".join(chunk), start=caption_start, end=end))
        scenes.append(Scene(
            id=f"scene-{index + 1}", template=template, motion=motion, narration=narration,
            start=start, end=end, captions=captions,
        ))
    width, height = SIZES[request.aspect]
    return Storyboard(
        script=request.script, aspect=request.aspect, width=width, height=height, fps=FPS,
        duration_in_frames=duration, timing="audio_duration" if audio_seconds is not None else "estimated",
        scenes=scenes,
    )
