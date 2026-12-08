"""Prompt Script: one document with video settings, narration and optional per-scene instructions.

    ---
    title: The Last Train
    format: 9:16            # or 16:9, shorts, landscape
    style: cinematic
    captions: karaoke
    voice: kokoro_michael
    music: calm
    direction: auto          # a direction card id, auto, or your own words
    mood: dark, slow, tense
    avoid: gore, real faces
    ---
    ## Scene 1
    NARRATION: It was 11:47 PM when the last train left the station.
    VISUAL: empty platform at night, fog, flickering lamp
    CAMERA: slow push in
    TRANSITION: fade
    TEXT: 11:47 PM
    SEARCH: foggy train platform night; old station lamp

Parsing is deterministic code. Only NARRATION is spoken, in the order written. Everything else is optional; a plain script
without headings is returned unchanged. Unknown keys and values are reported as warnings, never executed.
"""
import re
from dataclasses import dataclass, field

from .storyboard import MAX_SCRIPT_CHARS, SceneDirective, script_groups

KEYS = {
    "narration": "narration", "vo": "narration", "voiceover": "narration", "voice over": "narration", "say": "narration",
    "visual": "visual", "visuals": "visual", "animation": "visual", "show": "visual", "image": "visual", "shot": "visual", "broll": "visual", "b-roll": "visual",
    "camera": "camera", "cam": "camera", "move": "camera",
    "transition": "transition", "cut": "transition",
    "text": "headline", "headline": "headline", "on-screen": "headline", "on-screen text": "headline", "onscreen": "headline", "title": "headline",
    "search": "queries", "query": "queries", "queries": "queries", "stock": "queries",
    "sfx": "sfx", "sound": "sfx", "music": "music_cue",
}
CAMERAS = [
    (r"push|zoom in|dolly in|move in|close", "push_in"), (r"pull|zoom out|dolly out|reveal|wide", "pull_out"),
    (r"pan left|left", "pan_left"), (r"pan right|right|pan|track", "pan_right"), (r"static|still|hold|lock", "static"),
]
TRANSITIONS = [
    (r"fade|dissolve|cross|black", "fade"), (r"flash|white|strobe", "flash"), (r"zoom|punch", "zoom"),
    (r"slide|wipe|swipe|whip|push", "slide"), (r"cut|hard|none", "cut"),
]
FORMATS = {"16:9": "16:9", "landscape": "16:9", "youtube": "16:9", "horizontal": "16:9", "wide": "16:9",
           "9:16": "9:16", "portrait": "9:16", "vertical": "9:16", "shorts": "9:16", "reels": "9:16", "short": "9:16", "tiktok": "9:16"}
STYLES = {"stickman": "stickman", "stick figure": "stickman", "whiteboard": "whiteboard", "motion graphics": "motion_graphics",
          "motion_graphics": "motion_graphics", "kinetic typography": "kinetic_typography", "kinetic_typography": "kinetic_typography",
          "kinetic": "kinetic_typography", "typography": "kinetic_typography", "cinematic": "cinematic", "documentary": "cinematic",
          "stock": "cinematic"}
CAPTIONS = {"clean", "karaoke", "pop", "boxed", "one_word", "off"}
VOICES = {
    "none": "none", "windows": "windows", "kokoro": "kokoro", "kokoro_michael": "kokoro_michael", "kokoro_emma": "kokoro_emma",
    "kokoro/heart": "kokoro", "kokoro/michael": "kokoro_michael", "kokoro/emma": "kokoro_emma", "heart": "kokoro",
    "michael": "kokoro_michael", "emma": "kokoro_emma"}
MUSIC = {"none", "calm", "upbeat", "wonder", "piano"}
LINE = re.compile(r"^\s*\[?\s*([A-Za-z][A-Za-z -]{0,14}?)\s*[:：]\s*(.*?)\s*\]?\s*$")
HEADING = re.compile(r"^\s*#{1,4}\s*(?:scene|shot|part|beat)\b.*$", re.I)
BRIEF_FIELDS = {
    "title": "title", "duration": "duration", "length": "duration", "visual style": "look",
    "creative direction": "direction", "audio direction": "audio", "video format": "format",
}
BRIEF_KEY = "|".join([*BRIEF_FIELDS, "final on-screen text"])
BOLD_BRIEF = re.compile(rf"\*\*((?:scene\s+\d+\b|(?:{BRIEF_KEY})\s*:)(?:(?!\*\*)[^\n])*)\*\*", re.I)
BOLD_SCENE_FIELD = re.compile(rf"\*\*((?:{'|'.join(key for key in KEYS if key != 'title')})\s*:)\*\*", re.I)
BRIEF_SCENE = re.compile(r"^\s*(?:#{1,4}\s*)?scene\s+(\d+)\b.*$", re.I)
TIMED_SCENE = re.compile(r"^\s*(?:#{1,4}\s*)?scene\s+\d+\s*\([^)\n]*[-–—][^)\n]*\)", re.I | re.M)
BRIEF_FIELD = re.compile(rf"^\s*({BRIEF_KEY})\s*:\s*(.*?)\s*$", re.I)
PLAIN_BRIEF = re.compile(r"^\s*(?:title|visual style|creative direction|audio direction|video format)\s*:", re.I | re.M)
SCENE_TIME = re.compile(r"\(([^()]+?)\s*[-–—]\s*([^()]+?)\)")


@dataclass
class Block:
    narration: list[str] = field(default_factory=list)
    values: dict[str, str] = field(default_factory=dict)


@dataclass
class Parsed:
    is_prompt_script: bool
    script: str
    settings: dict
    directives: list[SceneDirective] | None
    warnings: list[str]

    def public(self) -> dict:
        authored = bool(self.directives and all(item.authored for item in self.directives))
        return {"is_prompt_script": self.is_prompt_script, "script": self.script, "settings": self.settings,
                "directives": [item.model_dump() for item in self.directives] if self.directives is not None else None,
                "warnings": self.warnings, "scene_count": len(script_groups(self.script, authored=authored))}


def match(value: str, table: list[tuple[str, str]]) -> str | None:
    return next((name for pattern, name in table if re.search(pattern, value, re.I)), None)


def seconds(value: str) -> int | None:
    text = value.strip().lower()
    if found := re.fullmatch(r"(\d{1,2}):(\d{2})", text):
        return int(found.group(1)) * 60 + int(found.group(2))
    if found := re.fullmatch(r"(\d+(?:\.\d+)?)\s*(s|sec|secs|seconds?|m|min|mins|minutes?)?", text):
        number = float(found.group(1))
        return round(number * 60 if found.group(2) and found.group(2).startswith("m") else number)
    return None


def split_front_matter(text: str) -> tuple[dict[str, str], str, bool]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    start = next((index for index, line in enumerate(lines) if line.strip()), None)
    if start is None or lines[start].strip() != "---":
        return {}, "\n".join(lines), False
    header: dict[str, str] = {}
    for index in range(start + 1, len(lines)):
        line = lines[index].split(" #", 1)[0].strip()
        if line == "---":
            return header, "\n".join(lines[index + 1:]), True
        if ":" in line:
            key, value = line.split(":", 1)
            header[key.strip().lower()] = value.strip()
    return {}, "\n".join(lines), False


def read_settings(header: dict[str, str], warnings: list[str]) -> dict:
    settings: dict = {}
    for key, value in header.items():
        low = value.lower().strip()
        if key in {"format", "aspect", "ratio", "orientation"}:
            if low in FORMATS:
                settings["aspect"] = FORMATS[low]
            else:
                warnings.append(f"Unknown format '{value}'. Use 16:9 or 9:16.")
        elif key == "resolution":
            if low in {"720p", "1080p"}:
                settings["resolution"] = low
            else:
                warnings.append(f"Unknown resolution '{value}'. Use 720p or 1080p.")
        elif key == "style":
            if low in STYLES:
                settings["style"] = STYLES[low]
            elif low != "auto":
                warnings.append(f"Unknown style '{value}'.")
        elif key in {"captions", "caption"}:
            name = low.replace(" ", "_").replace("-", "_")
            if name in CAPTIONS:
                settings["caption_look"] = name
            else:
                warnings.append(f"Unknown caption style '{value}'.")
        elif key == "voice":
            if low in VOICES:
                settings["voice"] = VOICES[low]
            else:
                warnings.append(f"Unknown voice '{value}'. Choose it in the Audio tab.")
        elif key == "music":
            first = low.split(",")[0].strip()
            if first in MUSIC:
                settings["music"] = first
            else:
                warnings.append(f"No bundled '{value}' music track. Choose calm, upbeat, wonder or none.")
        elif key in {"length", "duration"}:
            if (number := seconds(value)) and 5 <= number <= 600:
                settings["length_seconds"] = number
            else:
                warnings.append(f"Could not read length '{value}'. Use 45s, 2 min or 6:00 (up to 10 minutes).")
        elif key == "title":
            settings["title"] = value[:100]
        elif key in {"direction", "mood", "palette", "avoid", "tone", "look"}:
            settings[key] = value[:400]
        elif key in {"language", "lang"}:
            settings["language"] = value[:20]
        else:
            warnings.append(f"Ignored unknown setting '{key}'.")
    notes = "; ".join(f"{key}: {settings[key]}" for key in ("mood", "tone", "look", "palette", "avoid") if settings.get(key))
    direction = settings.get("direction", "").strip()
    if direction and notes:
        settings["direction_value"] = f"{direction} | {notes}"
    elif direction or notes:
        settings["direction_value"] = direction or notes
    return settings


def directive_for(block: Block, warnings: list[str], number: int) -> SceneDirective:
    values = block.values
    data: dict = {}
    if visual := values.get("visual", "").strip():
        data["visual"] = visual[:300]
    if camera := values.get("camera", "").strip():
        found = match(camera, CAMERAS)
        data["camera"] = found or "auto"
        if not found:
            warnings.append(f"Scene {number}: unknown camera '{camera}'.")
    if transition := values.get("transition", "").strip():
        found = match(transition, TRANSITIONS)
        data["transition"] = found or "auto"
        if not found:
            warnings.append(f"Scene {number}: unknown transition '{transition}'.")
    if headline := values.get("headline", "").strip():
        if len(headline) > 60:
            warnings.append(f"Scene {number}: on-screen text was shortened to 60 characters.")
        data["headline"] = headline[:60].strip()
    if queries := values.get("queries", "").strip():
        data["queries"] = [item.strip()[:60] for item in re.split(r"[;|]", queries) if len(item.strip()) >= 2][:4]
    return SceneDirective(**data)


def brief_settings(header: dict[str, str], warnings: list[str]) -> dict:
    settings = read_settings({key: header[key] for key in ("title", "duration", "look", "direction") if key in header}, warnings)
    look = header.get("look", "").lower()
    for name in ("whiteboard", "kinetic typography", "motion graphics", "stickman", "cinematic"):
        if name in look:
            settings["style"] = STYLES[name]
            break
    format_text = header.get("format", "").lower()
    dimensions = re.search(r"\b(1080|1920|1280|720)\s*[×x]\s*(1080|1920|1280|720)\b", format_text)
    if dimensions:
        width, height = map(int, dimensions.groups())
        if (width, height) in {(1080, 1920), (1920, 1080), (720, 1280), (1280, 720)}:
            settings["aspect"] = "9:16" if width < height else "16:9"
            settings["resolution"] = "1080p" if min(width, height) == 1080 else "720p"
    elif re.search(r"\b(?:9:16|vertical|portrait)\b", format_text):
        settings["aspect"] = "9:16"
    elif re.search(r"\b(?:16:9|landscape)\b", format_text):
        settings["aspect"] = "16:9"
    if not dimensions and (resolution := re.search(r"\b(?:1080p|720p)\b", format_text)):
        settings["resolution"] = resolution[0]
    if re.search(r"\b(?:subtitles|captions)\b", format_text):
        settings["caption_look"] = "clean"

    audio = header.get("audio", "").lower()
    if re.search(r"\b(?:no|without)\s+(?:narration|voiceover)\b|\bsilent narration\b", audio):
        settings["voice"] = "none"
    elif re.search(r"\b(?:narration|narrator|voice|voiceover|voice-over)\b", audio):
        settings["voice"] = next((voice for name, voice in (
            ("michael", "kokoro_michael"), ("emma", "kokoro_emma"), ("male", "kokoro_michael"),
        ) if re.search(rf"\b{name}\b", audio)), "kokoro")
    if re.search(r"\b(?:no|without)\s+(?:background\s+)?music\b", audio):
        settings["music"] = "none"
    elif re.search(r"\bpiano\b", audio):
        settings["music"] = "piano"
    elif re.search(r"\bmusic\b", audio):
        settings["music"] = "upbeat" if re.search(r"\b(?:upbeat|energetic)\b", audio) else "calm"
    if re.search(r"\b(?:sound effects?|sfx|birdsongs?|wind|rainfall|pencil)\b", audio):
        settings["sound_effects"] = not bool(re.search(r"\b(?:no|without)\s+(?:sound effects?|sfx)\b", audio))
    return settings


def unquote(text: str) -> str:
    text = text.strip()
    if len(text) >= 2 and (text[0], text[-1]) in {('"', '"'), ("\u201c", "\u201d")}:
        return text[1:-1].strip()
    return text


def parse_brief(text: str) -> Parsed | None:
    """Read a Markdown production brief with numbered scenes and quoted or labelled narration."""
    if not (BOLD_BRIEF.search(text) or TIMED_SCENE.search(text) or PLAIN_BRIEF.search(text)):
        return None
    normalized = BOLD_BRIEF.sub(
        lambda match: "\n" + match[1] + ("\n" if BRIEF_SCENE.match(match[1]) else ""), text,
    )
    normalized = BOLD_SCENE_FIELD.sub(r"\n\1", normalized)
    normalized = re.sub(r'(?im)^((?:\s*#{1,4}\s*)?\s*scene\s+\d+\s*\([^)\n]*\))\s+(?=["“])', r"\1\n", normalized)
    normalized = re.sub(
        r'((?:\*\*)?)(?<!\w)(final on-screen text\s*:)(?:\*\*)?', r"\n\2", normalized, flags=re.I,
    )
    lines = normalized.splitlines()
    if not any(BRIEF_SCENE.match(line) for line in lines):
        return None
    headers: dict[str, str] = {}
    blocks: list[Block] = []
    timings = []
    current = None
    field = None
    for raw in lines:
        line = raw.strip()
        if not line or line == "---":
            continue
        if BRIEF_SCENE.match(line):
            current = Block()
            blocks.append(current)
            field = "narration"
            interval = SCENE_TIME.search(line)
            timings.append(tuple(map(seconds, interval.groups())) if interval else None)
            continue
        if metadata := BRIEF_FIELD.match(line):
            name, value = metadata.groups()
            key = name.lower()
            field = "headline" if key == "final on-screen text" and current else BRIEF_FIELDS.get(key)
            if field == "headline":
                current.values[field] = value.strip("*_ ")
            elif field:
                headers[field] = value.strip("*_ ")
            continue
        if current and (label := LINE.match(line.strip("*"))) and KEYS.get(label[1].lower()) is not None:
            field = KEYS[label[1].lower()]
            value = label[2].strip("*_ ")
            if field == "narration":
                current.narration.append(value)
            else:
                current.values[field] = value
            continue
        if field in headers:
            headers[field] = f"{headers[field]} {line.strip('*_ ')}".strip()
        elif current and field == "narration":
            current.narration.append(line)
        elif current and field:
            current.values[field] = f"{current.values.get(field, '')} {line.strip('*_ ')}".strip()

    warnings: list[str] = []
    settings = brief_settings(headers, warnings)
    valid_times = all(
        interval and interval[0] is not None and interval[1] is not None
        and 0 <= interval[0] < interval[1] <= 600
        and interval[0] == (timings[index - 1][1] if index and timings[index - 1] else 0)
        for index, interval in enumerate(timings)
    )
    if any(timings) and not valid_times:
        warnings.append("Scene ranges must start at zero and join without gaps. Scene timing uses the narration.")
    script, directives = [], []
    for index, block in enumerate(blocks):
        spoken = unquote(" ".join(block.narration))
        if not spoken:
            warnings.append(f"Scene {index + 1} has no narration and was skipped.")
            continue
        directive = directive_for(block, warnings, index + 1)
        script.append(spoken)
        directives.append(directive.model_copy(update={"authored": True,
                                                      "end_seconds": timings[index][1] if valid_times else None}))
    if len(directives) != len(blocks):
        directives = [item.model_copy(update={"end_seconds": None}) for item in directives]
    return Parsed(True, "\n\n".join(script), settings, directives, warnings)


def parse(text: str) -> Parsed:
    warnings: list[str] = []
    header, body, has_header = split_front_matter(text)
    if not has_header and (brief := parse_brief(body)):
        return brief
    settings = read_settings(header, warnings) if has_header else {}
    lines = body.split("\n")
    structured = any(HEADING.match(line) for line in lines) or any(
        (found := LINE.match(line)) and KEYS.get(found.group(1).strip().lower()) == "narration" for line in lines)
    if not structured:
        script = body.strip()
        return Parsed(has_header, script, settings, None, warnings)

    has_headings = any(HEADING.match(line) for line in lines)
    blocks: list[Block] = []
    current: Block | None = None
    last_key = "narration"
    for raw in lines:
        line = raw.strip()
        if HEADING.match(line):
            current = Block()
            blocks.append(current)
            last_key = "narration"
            continue
        if not line or line.startswith("<!--"):
            continue
        found = LINE.match(line)
        key = KEYS.get(found.group(1).strip().lower()) if found else None
        if key == "narration" and current is not None and current.narration and not has_headings:
            current = None  # without headings, every NARRATION line starts a new scene
        if current is None:
            current = Block()
            blocks.append(current)
        if key:
            value = found.group(2)
            last_key = key
            if key == "narration":
                current.narration.append(value)
            else:
                current.values[key] = f"{current.values[key]} {value}".strip() if key in current.values else value
        elif last_key == "narration":
            current.narration.append(line)
        else:
            current.values[last_key] = f"{current.values.get(last_key, '')} {line}".strip()

    narrations, directives = [], []
    for number, block in enumerate(blocks, 1):
        spoken = " ".join(part.strip() for part in block.narration if part.strip())
        if not spoken:
            if block.values:
                warnings.append(f"Scene {number} has no NARRATION and was skipped. Every scene needs spoken words for now.")
            continue
        directive = directive_for(block, warnings, number)
        for index, _group in enumerate(script_groups(spoken)):
            # Instructions apply to every caption group of the scene; the entrance and text belong to its first group.
            directives.append(directive if index == 0 else directive.model_copy(update={
                "transition": "cut", "headline": ""}))
        narrations.append(spoken)
    script = "\n\n".join(narrations)
    if len(script) > MAX_SCRIPT_CHARS:
        warnings.append(f"The narration is longer than {MAX_SCRIPT_CHARS} characters and needs to be shortened.")
    if len(directives) != len(script_groups(script)):
        warnings.append("Scene instructions could not be matched to the narration and were dropped.")
        directives = None
    return Parsed(True, script, settings, directives, warnings)
