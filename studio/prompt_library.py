import json
import logging
import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Preset:
    id: str
    title: str
    category: str
    style: str
    guidance: str
    template: str
    motion: str
    action: str


PRESETS = {preset.id: preset for preset in (
    Preset("guided-walkthrough", "Guided walkthrough", "Explainers", "whiteboard",
           "Reveal one step at a time. Show the action or object named in the current line and use simple diagrams for the rest.",
           "steps", "reveal", "organize"),
    Preset("cause-and-effect", "Cause and effect", "Explainers", "whiteboard",
           "Draw a clear link when the line describes a cause and an outcome. Give other lines a single focal point.",
           "concept_diagram", "point", "spotlight"),
    Preset("before-and-after", "Before and after", "Motion Graphics", "motion_graphics",
           "Make stated contrasts easy to see. Compare only values spoken in the script and emphasize the main takeaway.",
           "concept_diagram", "highlight", "spotlight"),
    Preset("feature-spotlight", "Feature spotlight", "Product Demos", "motion_graphics",
           "Center one feature or benefit in each shot. Show the action from the narration and reveal the strongest stated benefit clearly.",
           "concept_diagram", "pulse", "spotlight"),
    Preset("speech-emphasis", "Speech emphasis", "Typography", "kinetic_typography",
           "Emphasize the key word or number in each spoken phrase. Give the text room to read and keep the original wording.",
           "concept_diagram", "highlight", "auto"),
    Preset("phrase-reveal", "Phrase reveal", "Typography", "kinetic_typography",
           "Build the spoken text in readable phrases and reveal it in order. Use emphasis only when the line calls for it.",
           "concept_diagram", "reveal", "auto"),
    Preset("story-reveal", "Story reveal", "Storytelling", "stickman",
           "Hold attention on one character or object. Reveal changes as the narration reaches them and save emphasis for the turning point.",
           "character_problem", "reveal", "spotlight"),
)}

REFERENCE_FILE = Path(__file__).resolve().parent.parent / "prompt-library" / "videos.json"
REFERENCE_CATEGORIES = {"motion": "Motion Graphics", "explainer": "Explainers", "3d": "3D Scenes", "interactive": "Interactive"}
REFERENCE_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
REFERENCE_PAGE_SIZE = 12
MAX_INDEX_BYTES = 8 * 1024 * 1024


def validate_preset(preset_id: str | None, style: str) -> None:
    if preset_id is None:
        return
    preset = PRESETS.get(preset_id)
    if not preset or preset.style != style:
        raise ValueError("Choose an available prompt preset for the selected visual style.")


def studio_presets() -> list[dict]:
    return [asdict(preset) for preset in PRESETS.values()]


@dataclass(frozen=True)
class Reference:
    slug: str
    title: str | None
    author: str
    category: str
    tags: tuple[str, ...]
    partial: bool
    prompt: str

    def listing(self) -> dict:
        return {"slug": self.slug, "title": self.title, "author": self.author, "category": self.category,
                "tags": self.tags, "partial": self.partial}


@lru_cache(maxsize=2)
def read_index(path: Path, _mtime_ns: int, size: int) -> dict[str, Reference] | None:
    if size > MAX_INDEX_BYTES:
        return None
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise ValueError("Expected a list in the prompt index.")
    except (OSError, ValueError):
        log.warning("The local reference prompt index could not be read.")
        return None
    references = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        slug, category, author, prompt = (row.get(key) for key in ("slug", "category", "author", "prompt"))
        if not all(isinstance(value, str) for value in (slug, category, author, prompt)):
            continue
        if category not in REFERENCE_CATEGORIES or len(slug) > 100 or not REFERENCE_SLUG.fullmatch(slug) or not prompt.strip():
            continue
        title, tags = row.get("title"), row.get("tech_tags")
        references[slug] = Reference(
            slug, title.strip()[:160] if isinstance(title, str) and title.strip() else None,
            author[:80], category, tuple(tag[:30] for tag in tags[:12] if isinstance(tag, str)) if isinstance(tags, list) else (),
            row.get("prompt_partial") is not False, prompt[:24_000],
        )
    return references


def reference_index() -> dict[str, Reference] | None:
    try:
        stat = REFERENCE_FILE.stat()
    except OSError:
        return None
    return read_index(REFERENCE_FILE, stat.st_mtime_ns, stat.st_size)


def search_references(category: str | None, query: str, offset: int) -> dict:
    index = reference_index()
    search = query.casefold().split()
    matches = []
    for item in (index or {}).values():
        if category and item.category != category:
            continue
        if search:
            searchable = " ".join((item.title or "", item.author, *item.tags, item.prompt)).casefold()
            if not all(term in searchable for term in search):
                continue
        matches.append(item)
    end = offset + REFERENCE_PAGE_SIZE
    return {"available": index is not None, "categories": REFERENCE_CATEGORIES, "total": len(matches),
            "items": [item.listing() for item in matches[offset:end]],
            "previous_offset": max(0, offset - REFERENCE_PAGE_SIZE) if offset else None,
            "next_offset": end if end < len(matches) else None}


def get_reference(slug: str) -> dict | None:
    item = (reference_index() or {}).get(slug)
    return {**item.listing(), "prompt": item.prompt} if item else None
