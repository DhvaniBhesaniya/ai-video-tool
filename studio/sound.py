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
STORY_EVENTS = {
    "payday": ((.21, "alert"), (.50, "coin")),
    "empty_wallet": ((.42, "drop"),),
    "introduce": ((.33, "pop"),),
    "bills": ((.22, "drop"), (.55, "drop"), (.78, "drop")),
    "spending": ((.22, "pop"), (.44, "pop"), (.66, "drop")),
    "save_first": ((.27, "coin"), (.59, "coin")),
    "budget_split": ((.14, "coin"), (.40, "drop"), (.68, "pop")),
    "savings_growth": ((.20, "coin"), (.48, "coin"), (.80, "alert")),
    "train": ((.24, "rail"), (.48, "rail"), (.66, "rail")),
    "crossing": ((.35, "rail"), (.53, "rail")),
    "tree_forest": ((.10, "pencil"), (.42, "bird"), (.74, "wind")),
    "tree_stretch": ((.09, "pencil"), (.38, "wind"), (.72, "pencil")),
    "tree_roots": ((.10, "wind"), (.43, "pencil"), (.70, "pencil")),
    "tree_mentor": ((.18, "pencil"), (.50, "wind"), (.75, "bird")),
    "tree_rest": ((.12, "rain"), (.30, "rain"), (.60, "wind"), (.78, "bird")),
    "tree_growth": ((.10, "pencil"), (.39, "wind"), (.70, "bird")),
    "tree_reflection": ((.16, "pencil"), (.45, "wind"), (.70, "bird")),
}


def cue_sound(kind: str) -> array:
    tone, duration, amplitude = {
        "pop": (580, .105, .12), "step": (108, .14, .14),
        "tick": (950, .066, .085), "stroke": (235, .19, .095),
        "coin": (1320, .16, .085), "alert": (880, .21, .095),
        "drop": (190, .15, .115), "rail": (95, .22, .105),
        "pencil": (1250, .34, .075), "wind": (95, 1.32, .054),
        "bird": (2450, .43, .041), "rain": (280, 1.40, .075),
    }[kind]
    rng = random.Random(42)
    samples = array("h")
    previous = 0
    for index in range(round(duration * SAMPLE_RATE)):
        seconds = index / SAMPLE_RATE
        envelope = min(seconds / .009, 1) * (1 - seconds / duration) ** 2.2
        sine = math.sin(math.tau * tone * seconds * (1.05 - seconds)) * .78
        if kind in {"coin", "alert"}:
            sine = .51 * sine + .27 * math.sin(math.tau * tone * 1.5 * seconds)
        texture = (rng.random() - .5) * (.65 if kind in {"stroke", "rail"} else .22)
        if kind in {"pencil", "wind", "rain"}:
            noise = rng.random() - .5
            previous = .94 * previous + .06 * noise
            envelope = math.sin(math.pi * seconds / duration) ** 1.5
            sine = {"pencil": noise * .40, "wind": previous * 1.6, "rain": .27 * noise + .30 * previous}[kind]
            texture = 0
        elif kind == "bird":
            phrase = seconds * 5
            sine = .55 * math.sin(math.tau * (tone * seconds + 65 * math.sin(phrase * math.pi)))
            envelope *= math.sin(phrase * math.pi) ** 4
        samples.append(round(32767 * amplitude * envelope * (sine + texture)))
    return samples


def write_piano(path: Path, seconds: float) -> None:
    """Synthesize a quiet felt-piano bed with a gradual rise and a resolved ending."""
    rate = 24000
    length = round(seconds * rate)
    mix = array("f", [0.0]) * length
    phrases = ((48, 55, 60, 64, 67, 64), (45, 52, 57, 60, 64, 60),
               (41, 48, 53, 57, 60, 57), (43, 50, 55, 59, 62, 59))
    note_gap = .56
    outro = max(0, seconds - 3)
    samples_by_note = {}
    for index in range(math.ceil(outro / note_gap) + 1):
        start = index * note_gap
        ending = start >= outro
        note = 60 if ending else phrases[index // 6 % len(phrases)][index % 6]
        if note not in samples_by_note:
            frequency = 440 * 2 ** ((note - 69) / 12)
            samples = array("f")
            for j in range(round(rate * 1.8)):
                t = j / rate
                angle = math.tau * frequency * t
                tone = math.sin(angle) + .31 * math.sin(angle * 2) + .082 * math.sin(angle * 3)
                samples.append(tone * min(t / .018, 1) * math.exp(-2.55 * t) * (1 - t / 1.8))
            samples_by_note[note] = samples
        offset = round(start * rate)
        lift = .17 + .09 * min(start / max(1, outro), 1)
        if index % 6 == 0:
            lift *= .78
        for j, sample in enumerate(samples_by_note[note][:max(0, length - offset)]):
            mix[offset + j] += lift * sample
        if ending:
            break
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        output.writeframes(array("h", (round(32767 * max(-.85, min(.85, sample))) for sample in mix)).tobytes())


def write_sound_design(plan: Storyboard, path: Path) -> bool:
    samples = {
        name: cue_sound(name)
        for name in ("pop", "step", "tick", "stroke", "coin", "alert", "drop", "rail", "pencil", "wind", "bird", "rain")
    }
    total = round(plan.duration_in_frames * SAMPLE_RATE / plan.fps)
    cues = []
    for scene in plan.scenes:
        if scene.action == "story" and scene.beat:
            events = STORY_EVENTS.get(scene.beat.kind, ())
        else:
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
