from typing import Annotated

from pydantic import Field, model_validator

from .storyboard import MAX_VIDEO_SECONDS, StrictModel

Level = Annotated[float, Field(ge=0, le=150)]
TrimTime = Annotated[float, Field(ge=0, le=MAX_VIDEO_SECONDS)]
TargetTime = Annotated[int, Field(ge=60, le=300)]


class AudioEdit(StrictModel):
    narration_level: Level = 100
    music_level: Level | None = None
    effects_level: Level = 70
    trim_start: TrimTime = 0
    trim_end: TrimTime | None = None
    target_seconds: TargetTime | None = None

    @model_validator(mode="after")
    def check_trim(self):
        if self.trim_end is not None and self.trim_end <= self.trim_start:
            raise ValueError("The audio trim end must be after its start.")
        return self


def target_tempo(natural: float, target: int) -> float:
    tempo = natural / target
    if not .75 <= tempo <= 1.35:
        raise ValueError(
            f"Narration is {natural:.0f} seconds and the target is {target} seconds. "
            "Choose a target closer to the narration length, or edit the script or recording."
        )
    return tempo


def stretch_cues(ends: list[int], target_frames: int) -> list[int]:
    original = ends[-1]
    if len(ends) > target_frames:
        raise ValueError("The target is too short for the number of captions.")
    result = []
    boundary = 0
    for index, end in enumerate(ends):
        upper = target_frames - (len(ends) - index - 1)
        boundary = min(upper, max(boundary + 1, round(end * target_frames / original)))
        result.append(boundary)
    return result
