import math
import random
import wave
from array import array
from pathlib import Path

from .storyboard import Storyboard

SAMPLE_RATE = 24000
EVENTS = {
    "scroll": ((.19, "pop"), (.38, "pop"), (.56, "pop")),
    "climb": ((.36, "step"), (.72, "step"), (.86, "pop")),
    "connect": ((.33, "stroke"), (.56, "pop")),
    "compare": ((.25, "stroke"), (.47, "pop")),
    "organize": ((.19, "pop"), (.35, "pop"), (.49, "pop")),
    "countdown": ((.40, "tick"), (.65, "tick"), (.85, "tick")),
}


def cue_sound(kind: str) -> array:
    tone, duration, amplitude = {
        "pop": (580, .105, .12), "step": (108, .14, .14),
        "tick": (950, .066, .085), "stroke": (235, .19, .095),
    }[kind]
    rng = random.Random(42)
    samples = array("h")
    for index in range(round(duration * SAMPLE_RATE)):
        seconds = index / SAMPLE_RATE
        envelope = min(seconds / .009, 1) * (1 - seconds / duration) ** 2.2
        sine = math.sin(math.tau * tone * seconds * (1.05 - seconds)) * .78
        texture = (rng.random() - .5) * (.65 if kind == "stroke" else .22)
        samples.append(round(32767 * amplitude * envelope * (sine + texture)))
    return samples


def write_sound_design(plan: Storyboard, path: Path) -> bool:
    samples = {
        name: cue_sound(name)
        for name in ("pop", "step", "tick", "stroke")
    }
    total = round(plan.duration_in_frames * SAMPLE_RATE / plan.fps)
    cues = []
    for scene in plan.scenes:
        events = EVENTS.get(scene.action, ((.24, "stroke"),) if plan.style == "whiteboard" else ())
        for fraction, kind in events:
            frame = scene.start + fraction * (scene.end - scene.start)
            cues.append((round(frame * SAMPLE_RATE / plan.fps), samples[kind]))
    if not cues:
        return False
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        # Write silence between sparse cues. Skip overlaps on very short scenes.
        end = 0
        for start, clip in cues:
            if start < end:
                continue
            output.writeframesraw(bytes(2 * (start - end)))
            clip = clip[:total - start]
            output.writeframesraw(clip.tobytes())
            end = start + len(clip)
        output.writeframesraw(bytes(2 * (total - end)))
    return True
