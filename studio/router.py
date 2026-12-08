"""Automatic AI provider selection.

A deterministic policy (not a model) ranks the available providers for each kind of task, skips providers that are
rate-limited or rejected, and falls back down the list. Every answer is validated by the caller. Within one video the
first provider that succeeds is preferred for later batches so the style stays consistent.
"""
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from threading import Lock
from typing import Literal

from .ai_providers import Connection, ProviderError

log = logging.getLogger(__name__)
Task = Literal["plan", "brief", "scene", "queries"]
Kind = Literal["gemini", "groq", "freellm", "custom", "ollama-quality", "ollama-fast"]
CLOUD_KINDS = {"gemini", "groq", "freellm", "custom"}
SHORT_SCRIPT = 1_500
COOLDOWN = {"rate": 120.0, "server": 30.0, "invalid": 300.0}
INVALID_LIMIT = 2


@dataclass(frozen=True)
class Candidate:
    id: str
    kind: Kind
    name: str
    connection: Connection
    model: str
    cloud: bool

    def label(self) -> str:
        return f"{self.name} · {self.model}"


@dataclass
class Health:
    clock: Callable[[], float] = time.monotonic
    until: dict[str, float] = field(default_factory=dict)
    invalid: dict[str, int] = field(default_factory=dict)
    banned: set[str] = field(default_factory=set)
    lock: Lock = field(default_factory=Lock)

    def usable(self, candidate_id: str) -> bool:
        with self.lock:
            return candidate_id not in self.banned and self.clock() >= self.until.get(candidate_id, 0.0)

    def failed(self, candidate_id: str, error: ProviderError) -> str:
        with self.lock:
            if error.status in {401, 403}:
                self.banned.add(candidate_id)
                return "rejected key"
            if error.status == 429:
                self.until[candidate_id] = self.clock() + COOLDOWN["rate"]
                return "rate limited"
            self.until[candidate_id] = self.clock() + COOLDOWN["server"]
            if error.status is None or error.status >= 500 or error.status == 404:
                return "unavailable"
            return "rejected request"

    def bad_output(self, candidate_id: str) -> None:
        with self.lock:
            count = self.invalid.get(candidate_id, 0) + 1
            self.invalid[candidate_id] = count
            if count >= INVALID_LIMIT:
                self.until[candidate_id] = self.clock() + COOLDOWN["invalid"]
                self.invalid[candidate_id] = 0

    def succeeded(self, candidate_id: str) -> None:
        with self.lock:
            self.invalid.pop(candidate_id, None)

    def reset(self) -> None:
        with self.lock:
            self.until.clear(), self.invalid.clear(), self.banned.clear()


def preference(task: Task, script_chars: int) -> tuple[Kind, ...]:
    """Ranked provider kinds. Long scripts go to the biggest-context provider first; quick edits go to the fastest."""
    if task == "brief":
        return ("gemini", "freellm", "groq", "custom", "ollama-quality", "ollama-fast")
    if task in {"scene", "queries"} or script_chars <= SHORT_SCRIPT:
        return ("groq", "gemini", "freellm", "custom", "ollama-fast", "ollama-quality")
    return ("gemini", "groq", "freellm", "custom", "ollama-quality", "ollama-fast")


def ranked(candidates: list[Candidate], task: Task, script_chars: int = 0, *, private: bool = False,
           prefer: str | None = None, health: Health | None = None) -> list[Candidate]:
    order = {kind: index for index, kind in enumerate(preference(task, script_chars))}
    pool = [item for item in candidates if not (private and item.cloud) and (health is None or health.usable(item.id))]
    pool.sort(key=lambda item: order.get(item.kind, len(order)))
    if prefer:
        pool.sort(key=lambda item: item.id != prefer)
    return pool


@dataclass(frozen=True)
class Answer:
    content: str
    candidate: Candidate
    model: str
    attempts: tuple[str, ...]


def run(candidates: list[Candidate], messages: list[dict], schema: dict, validate: Callable[[str], object],
        health: Health, *, keep_alive: str | int = 0) -> Answer:
    """Try candidates in order until one returns output that `validate` accepts."""
    attempts = []
    for item in candidates:
        try:
            content, actual = item.connection.chat(item.model, messages, schema, keep_alive)
        except ProviderError as exc:
            reason = health.failed(item.id, exc)
            attempts.append(f"{item.name}: {reason}")
            log.info("Provider %s skipped (%s)", item.kind, reason)
            continue
        try:
            validate(content)
        except (ValueError, KeyError, TypeError):  # ProviderError is a ValueError
            health.bad_output(item.id)
            attempts.append(f"{item.name}: invalid output")
            continue
        health.succeeded(item.id)
        return Answer(content, item, actual, tuple(attempts))
    detail = "; ".join(attempts) or "no provider is available"
    raise ProviderError(f"No AI provider produced a usable answer ({detail}).")


NOT_CHAT = re.compile(r"tts|image|omni|embed|live|audio|vision|guard|whisper|transcri", re.I)


def pick_models(ids: list[str], patterns: tuple[str, ...], limit: int = 3) -> list[str]:
    """Chat model ids in preference order: each pattern's newest hits first, without repeats."""
    clean = [item.removeprefix("models/") for item in ids if not NOT_CHAT.search(item)]
    chosen: list[str] = []
    for pattern in patterns:
        hits = [item for item in clean if re.search(pattern, item, re.I) and item not in chosen]
        hits.sort(key=lambda item: ([int(n) for n in re.findall(r"\d+", item)], item), reverse=True)
        chosen.extend(hits)
    return chosen[:limit]


def pick_model(ids: list[str], patterns: tuple[str, ...]) -> str | None:
    return next(iter(pick_models(ids, patterns, 1)), None)
