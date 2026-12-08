"""Creative direction cards distilled from the prompt library.

A card is short, reusable style guidance (mood, pacing, camera, transitions, palette) written in the studio's own words,
with a credit back to the prompt that inspired it. A video can name a card, ask for `auto` (best match for the script),
or give its own free-text direction. The text only guides the director; the storyboard contract still validates everything.
"""
import json
import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field

from .storyboard import Camera, Style, StrictModel, Transition

log = logging.getLogger(__name__)
CARDS_FILE = Path(__file__).resolve().parent.parent / "prompt-library" / "directions.json"
# Hand-written cards for genres the prompt library does not cover (horror, mystery, history, kids...). Never overwritten
# by scripts/curate_prompt_library.py.
STUDIO_CARDS_FILE = CARDS_FILE.with_name("studio-directions.json")
Genre = Literal["horror", "mystery", "story", "history", "documentary", "science", "space", "nature", "tech", "ai", "business",
                "finance", "psychology", "self_help", "education", "kids", "product", "news", "music", "travel", "sports", "health"]
CARD_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class DirectionCard(StrictModel):
    id: str = Field(min_length=2, max_length=60, pattern=CARD_ID.pattern)
    title: str = Field(min_length=2, max_length=60)
    use_for: list[Genre] = Field(min_length=1, max_length=6)
    mood: list[str] = Field(default_factory=list, max_length=4)
    styles: list[Style] = Field(min_length=1, max_length=5)
    camera: Camera = "auto"
    transition: Transition = "auto"
    pacing: Literal["slow", "medium", "fast"] = "medium"
    palette: str = Field(default="", max_length=80)
    guidance: str = Field(min_length=20, max_length=500)
    score: int = Field(ge=0, le=10)
    source: dict = Field(default_factory=dict)

    def text(self) -> str:
        parts = [self.guidance, f"Pacing: {self.pacing}."]
        if self.mood:
            parts.append("Mood: " + ", ".join(self.mood) + ".")
        if self.palette:
            parts.append(f"Palette: {self.palette}.")
        return " ".join(parts)[:1_000]


GENRE_WORDS: dict[str, str] = {
    "horror": r"ghost|haunt\w*|scream|blood|dark|night|creep\w*|fear|terror|demon|curse\w*|abandon\w*",
    "mystery": r"myster\w*|secret|vanish\w*|unknown|clue|detective|unsolved",
    "story": r"once|story|journey|hero|village|king|girl|boy|friend",
    "history": r"century|ancient|empire|war|king|queen|histor\w*|\b1[0-9]{3}\b|dynasty|revolution",
    "documentary": r"documentar\w*|real|evidence|record\w*|investigat\w*",
    "science": r"atom|cell|energy|physics|chemistr\w*|experiment|scien\w*|molecule|gravity",
    "space": r"planet|moon|star|galax\w*|orbit|nasa|universe|rocket|astronaut",
    "nature": r"forest|ocean|river|animal|wildlife|tree|mountain|climate",
    "tech": r"software|computer|internet|code|device|digital|robot|chip",
    "ai": r"\bai\b|artificial intelligence|model|neural|machine learning|agent",
    "business": r"company|startup|market\w*|brand|customer|sales|business",
    "finance": r"money|invest\w*|stock|price|bank|econom\w*|inflation|rupee|dollar",
    "psychology": r"brain|habit|mind|emotion|motivat\w*|procrastinat\w*|stress|anxiety",
    "self_help": r"goal|success|discipline|productiv\w*|focus|routine",
    "education": r"learn\w*|lesson|explain\w*|student|school|step",
    "health": r"health|body|sleep|diet|exercise|doctor|disease",
    "travel": r"city|travel|country|trip|culture|food",
}


@lru_cache(maxsize=4)
def _load(path: str, mtime: float) -> tuple[DirectionCard, ...]:
    try:
        rows = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    cards = []
    for row in rows if isinstance(rows, list) else []:
        try:
            cards.append(DirectionCard.model_validate(row))
        except ValueError:
            log.warning("Skipped an invalid direction card")
    return tuple(cards)


def cards() -> tuple[DirectionCard, ...]:
    found: dict[str, DirectionCard] = {}
    for path in (STUDIO_CARDS_FILE, CARDS_FILE):
        try:
            loaded = _load(str(path), path.stat().st_mtime)
        except OSError:
            continue
        for card in loaded:
            found.setdefault(card.id, card)
    return tuple(found.values())


def genres_for(script: str) -> dict[str, int]:
    return {genre: len(re.findall(rf"\b(?:{pattern})", script, re.I)) for genre, pattern in GENRE_WORDS.items()}


def best_card(script: str, style: str, pool: tuple[DirectionCard, ...] | None = None) -> DirectionCard | None:
    """Deterministic pick: genre keyword hits in the script, style fit, then the card's quality score."""
    pool = cards() if pool is None else pool
    hits = genres_for(script)
    ranked = []
    for card in pool:
        relevance = sum(hits.get(genre, 0) for genre in card.use_for)
        fit = 2 if style in card.styles else 0
        ranked.append((relevance * 3 + fit + card.score / 10, card.id, card))
    ranked.sort(key=lambda row: (-row[0], row[1]))
    return ranked[0][2] if ranked and ranked[0][0] >= 3 else None


def resolve_direction(value: str | None, script: str, style: str) -> tuple[DirectionCard | None, str | None]:
    """`None`/empty -> no guidance; `auto` -> best card; a card id -> that card; anything else -> user's own words."""
    if not value or not value.strip():
        return None, None
    head, _, extra = value.strip().partition(" | ")
    head, extra = head.strip(), extra.strip()
    card = None
    if head.lower() == "auto":
        card = best_card(script, style)
    elif CARD_ID.match(head):
        card = next((item for item in cards() if item.id == head), None)
    if card:
        return card, (card.text() + (f" Also: {extra}" if extra else ""))[:1_200]
    if head.lower() == "auto":
        return None, extra[:1_200] or None
    return None, value.strip()[:1_200]


def listing() -> list[dict]:
    return [card.model_dump(exclude={"source"}) | {"credit": card.source.get("author", "")} for card in cards()]
