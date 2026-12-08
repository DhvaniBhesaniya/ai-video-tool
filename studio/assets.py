"""Stock still discovery and download with licence records.

Each provider adapter turns a search phrase into `StockHit`s. Downloads are restricted to each provider's own HTTPS hosts,
verified as real JPEG/PNG data, capped in size, and saved through `images.save_image` together with a provenance record
(origin, author, licence, commercial flag, hash) that the render manifest copies into every export.
"""
import hashlib
import json
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field, replace
from html import unescape
from io import BytesIO
from pathlib import Path
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .images import MAX_IMAGE_BYTES, ROOT, SceneImage, save_image
from .secrets import secret

log = logging.getLogger(__name__)
USER_AGENT = "LocalAIVideoStudio/1.0 (local video tool)"
CACHE_DIR = ROOT / ".studio" / "stock-cache"
CACHE_SECONDS = 24 * 3600
MIN_LONG_SIDE = 1280
SEARCH_TIMEOUT = 20
DOWNLOAD_TIMEOUT = 30
SCENE_BUDGET_SECONDS = 45
MAX_DOWNLOADS_PER_SCENE = 4
HOURLY_LIMITS = {"unsplash": 40}  # demo apps allow 50 requests an hour; stay under it
SENSITIVE = re.compile(
    r"\b(?:shooting|murder\w*|victims?|suspects?|corpse|dead bod\w+|killed|assassinat\w+|nude|naked|porn\w*|gore|execution|"
    r"terroris\w+|massacre|autops\w+|suicide|rape|cctv|mugshot|wanted)\b", re.I)
PUBLIC_LICENCES = re.compile(r"^(?:cc0|public domain|pd\b|pdm|unsplash|pixabay|pexels)", re.I)
COMMERCIAL_OK = re.compile(r"^(?:cc0|public domain|pd\b|pdm|cc[- ]by(?:[- ]sa)?\b(?![- ](?:nc|nd))|unsplash|pixabay|pexels)", re.I)


class AssetError(ValueError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args):
        return None


http = build_opener(ProxyHandler({}), NoRedirect())


@dataclass(frozen=True)
class StockHit:
    provider: str
    id: str
    title: str
    author: str
    page_url: str
    preview_url: str
    download_urls: tuple[str, ...]
    width: int
    height: int
    licence: str
    licence_url: str
    commercial_ok: bool
    attribution: str
    query: str = ""
    score: float = 0.0
    notes: tuple[str, ...] = field(default_factory=tuple)
    rank: int = 0

    def public(self) -> dict:
        return {**asdict(self), "download_urls": list(self.download_urls), "notes": list(self.notes)}


def fetch(url: str, *, headers: dict | None = None, timeout: int = SEARCH_TIMEOUT, limit: int = 2_000_000,
          allowed_hosts: set[str] | None = None) -> bytes:
    """GET with a size cap. Redirects are followed (at most 3) only to HTTPS hosts in `allowed_hosts`."""
    for _hop in range(4):
        request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*", **(headers or {})})
        try:
            with http.open(request, timeout=timeout) as response:
                content = response.read(limit + 1)
            break
        except HTTPError as exc:
            with exc:
                target = exc.headers.get("Location", "") if exc.code in {301, 302, 303, 307, 308} else ""
                code = exc.code
            parts = urlsplit(target)
            if target and allowed_hosts and parts.scheme == "https" and parts.hostname in allowed_hosts:
                url = target
                continue
            raise AssetError(f"HTTP {code}") from None
        except (URLError, TimeoutError, OSError):
            raise AssetError("unreachable") from None
    else:
        raise AssetError("too many redirects")
    if len(content) > limit:
        raise AssetError("response too large")
    return content


def get_json(url: str, **options) -> dict:
    try:
        value = json.loads(fetch(url, headers={"Accept": "application/json", **options.pop("headers", {})}, **options))
    except ValueError:
        raise AssetError("invalid response") from None
    if not isinstance(value, dict):
        raise AssetError("invalid response")
    return value


def clean_text(value: str | None, limit: int = 200) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", value or ""))).strip()[:limit]


class Quota:
    """Small in-process hourly counter for providers with strict demo limits."""

    def __init__(self, clock=time.time):
        self.clock, self.lock, self.stamps = clock, Lock(), {}

    def allow(self, name: str) -> bool:
        limit = HOURLY_LIMITS.get(name)
        if limit is None:
            return True
        with self.lock:
            now = self.clock()
            recent = [stamp for stamp in self.stamps.get(name, []) if now - stamp < 3600]
            if len(recent) >= limit:
                self.stamps[name] = recent
                return False
            self.stamps[name] = [*recent, now]
            return True


quota = Quota()


def classify(licence: str) -> tuple[bool, bool]:
    """(commercial use allowed, attribution required) from a licence name."""
    text = licence.strip()
    return bool(COMMERCIAL_OK.match(text)), not bool(re.match(r"^(?:cc0|public domain|pd\b|pdm)", text, re.I))


def orientation_name(aspect: str) -> str:
    return "portrait" if aspect == "9:16" else "landscape"


def wikimedia(query: str, aspect: str, count: int) -> list[StockHit]:
    url = "https://commons.wikimedia.org/w/api.php?" + urlencode({
        "action": "query", "generator": "search", "gsrnamespace": "6", "gsrsearch": f"{query} filetype:bitmap",
        "gsrlimit": str(count * 2), "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": "2560", "format": "json",
    })
    pages = get_json(url).get("query", {}).get("pages", {})
    hits = []
    for page in sorted(pages.values(), key=lambda item: item.get("index", 0)):
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        licence = clean_text(meta.get("LicenseShortName", {}).get("value"), 60)
        if info.get("mime") not in {"image/jpeg", "image/png"} or not licence:
            continue
        commercial, attribution = classify(licence)
        author = clean_text(meta.get("Artist", {}).get("value"), 120) or "Unknown"
        notes = ("Check for identifiable people before use.",)
        title = re.sub(r"^File:|\.\w+$", "", page.get("title", ""))
        hits.append(StockHit(
            "wikimedia", str(page.get("pageid")), title, author, info.get("descriptionurl", ""),
            info.get("thumburl") or info.get("url", ""), tuple(filter(None, (info.get("thumburl"), info.get("url")))),
            info.get("width", 0), info.get("height", 0), licence, clean_text(meta.get("LicenseUrl", {}).get("value"), 300),
            commercial, f"{title} by {author}, {licence}, via Wikimedia Commons", query, notes=notes,
        ))
    return hits[:count]


def nasa(query: str, aspect: str, count: int) -> list[StockHit]:
    data = get_json("https://images-api.nasa.gov/search?" + urlencode({"q": query, "media_type": "image", "page_size": str(count * 2)}))
    hits = []
    for item in data.get("collection", {}).get("items", []):
        info, links = (item.get("data") or [{}])[0], item.get("links") or []
        preview = links[0].get("href", "") if links else ""
        if not preview or not info.get("nasa_id"):
            continue
        base = re.sub(r"~(?:thumb|small|medium|large|orig)(\.\w+)$", "", preview)
        ext = re.search(r"(\.\w+)$", preview)
        suffix = ext.group(1) if ext else ".jpg"
        title = clean_text(info.get("title"), 120)
        credit = clean_text(info.get("secondary_creator") or info.get("center") or "NASA", 80)
        hits.append(StockHit(
            "nasa", info["nasa_id"], title, credit, f"https://images.nasa.gov/details/{quote(info['nasa_id'])}", preview,
            (f"{base}~large{suffix}", f"{base}~medium{suffix}"), 0, 0, "NASA media (generally public domain)",
            "https://www.nasa.gov/nasa-brand-center/images-and-media/", True, f"{title}, {credit}, NASA", query,
            notes=("NASA says its media is generally not copyrighted; images may carry other credits.",),
        ))
    return hits[:count]


def unsplash(query: str, aspect: str, count: int) -> list[StockHit]:
    key = secret("UNSPLASH_ACCESS_KEY")
    if not key or not quota.allow("unsplash"):
        return []
    data = get_json("https://api.unsplash.com/search/photos?" + urlencode({
        "query": query, "per_page": str(count), "orientation": orientation_name(aspect), "content_filter": "high"}),
        headers={"Authorization": f"Client-ID {key}", "Accept-Version": "v1"})
    hits = []
    for item in data.get("results", []):
        urls, user = item.get("urls", {}), item.get("user", {})
        raw = urls.get("raw")
        if not raw or not item.get("id"):
            continue
        sized = raw + ("&" if "?" in raw else "?") + "w=2560&q=80&fm=jpg&fit=max"
        author = clean_text(user.get("name"), 80) or "Unsplash photographer"
        hits.append(StockHit(
            "unsplash", item["id"], clean_text(item.get("alt_description") or item.get("description") or "Unsplash photo", 120), author,
            item.get("links", {}).get("html", ""), urls.get("small", ""), (sized,), item.get("width", 0), item.get("height", 0),
            "Unsplash License", "https://unsplash.com/license", True, f"Photo by {author} on Unsplash", query,
            notes=(f"download-ping:{item.get('links', {}).get('download_location', '')}",),
        ))
    return hits


def pixabay(query: str, aspect: str, count: int) -> list[StockHit]:
    key = secret("PIXABAY_API_KEY")
    if not key:
        return []
    data = get_json("https://pixabay.com/api/?" + urlencode({
        "key": key, "q": query, "image_type": "photo", "safesearch": "true", "per_page": str(max(3, count)),
        "orientation": "vertical" if aspect == "9:16" else "horizontal", "order": "popular"}))
    hits = []
    for item in data.get("hits", []):
        author = clean_text(item.get("user"), 80) or "Pixabay contributor"
        hits.append(StockHit(
            "pixabay", str(item.get("id")), clean_text(item.get("tags"), 120), author, item.get("pageURL", ""),
            item.get("webformatURL", ""), tuple(filter(None, (item.get("fullHDURL"), item.get("largeImageURL")))),
            item.get("imageWidth", 0), item.get("imageHeight", 0), "Pixabay Content License",
            "https://pixabay.com/service/license-summary/", True, f"Image by {author} from Pixabay", query,
        ))
    return hits[:count]


def pexels(query: str, aspect: str, count: int) -> list[StockHit]:
    key = secret("PEXELS_API_KEY")
    if not key:
        return []
    data = get_json("https://api.pexels.com/v1/search?" + urlencode({
        "query": query, "per_page": str(count), "orientation": orientation_name(aspect)}), headers={"Authorization": key})
    hits = []
    for item in data.get("photos", []):
        src = item.get("src", {})
        author = clean_text(item.get("photographer"), 80) or "Pexels photographer"
        hits.append(StockHit(
            "pexels", str(item.get("id")), clean_text(item.get("alt") or "Pexels photo", 120), author, item.get("url", ""),
            src.get("medium", ""), tuple(filter(None, (src.get("large2x"), src.get("large")))), item.get("width", 0), item.get("height", 0),
            "Pexels License", "https://www.pexels.com/license/", True, f"Photo by {author} on Pexels", query,
        ))
    return hits[:count]


OPENVERSE_LICENCES = {"cc0": "CC0", "pdm": "Public domain", "by": "CC BY", "by-sa": "CC BY-SA"}


def openverse(query: str, aspect: str, count: int) -> list[StockHit]:
    """Creative Commons search across Flickr, Wikimedia and museums. Keyless; only licences that allow commercial use and edits."""
    data = get_json("https://api.openverse.org/v1/images/?" + urlencode({
        "q": query, "license_type": "commercial,modification", "page_size": str(count * 2), "mature": "false",
        "aspect_ratio": "tall" if aspect == "9:16" else "wide", "size": "large"}), timeout=30)
    hits = []
    for item in data.get("results", []):
        code = str(item.get("license", "")).lower()
        url = item.get("url", "")
        if code not in OPENVERSE_LICENCES or urlsplit(url).hostname not in HOSTS["openverse"]:
            continue
        licence = f"{OPENVERSE_LICENCES[code]} {item.get('license_version') or ''}".strip()
        commercial, attribution = classify(licence)
        author = clean_text(item.get("creator"), 80) or "Unknown"
        title = clean_text(item.get("title"), 120) or "Openverse image"
        hits.append(StockHit(
            "openverse", str(item.get("id")), title, author, item.get("foreign_landing_url", ""), item.get("thumbnail", ""), (url,),
            item.get("width") or 0, item.get("height") or 0, licence, item.get("license_url", ""), commercial,
            item.get("attribution") or f"{title} by {author}, {licence}", query,
            notes=(f"via {item.get('source') or item.get('provider')}", "Check for identifiable people before use."),
        ))
    return hits[:count]


def smithsonian(query: str, aspect: str, count: int) -> list[StockHit]:
    """Smithsonian Open Access: CC0 museum and archive images (free api.data.gov key)."""
    key = secret("SMITHSONIAN_API_KEY")
    if not key:
        return []
    data = get_json("https://api.si.edu/openaccess/api/v1.0/search?" + urlencode({
        "q": f'{query} AND online_media_type:"Images" AND media_usage:"CC0"', "rows": str(count * 2), "api_key": key}), timeout=30)
    hits = []
    for row in data.get("response", {}).get("rows", []):
        content = row.get("content", {})
        media = ((content.get("descriptiveNonRepeating", {}).get("online_media") or {}).get("media") or [])
        image = next((item for item in media if item.get("usage", {}).get("access") == "CC0" and item.get("type") == "Images"), None)
        if not image:
            continue
        resources = {resource.get("label"): resource for resource in image.get("resources", [])}
        best = resources.get("High-resolution JPEG") or {}
        base = best.get("url") or image.get("content", "")
        if not base:
            continue
        sized = base.replace("/ids/download?", "/ids/deliveryService?") + ("&" if "?" in base else "?") + "max=2560"
        title = clean_text(row.get("title"), 120) or "Smithsonian image"
        unit = clean_text(row.get("unitCode"), 20)
        record = content.get("descriptiveNonRepeating", {}).get("record_link") or f"https://www.si.edu/object/{row.get('id', '')}"
        hits.append(StockHit(
            "smithsonian", str(row.get("id")), title, f"Smithsonian {unit}".strip(), record, image.get("thumbnail", ""), (sized, base),
            best.get("width") or 0, best.get("height") or 0, "CC0", "https://creativecommons.org/publicdomain/zero/1.0/", True,
            f"{title}, Smithsonian Institution (CC0)", query,
        ))
    return hits[:count]


PROVIDERS = {"unsplash": unsplash, "pixabay": pixabay, "pexels": pexels, "nasa": nasa, "openverse": openverse,
             "smithsonian": smithsonian, "wikimedia": wikimedia}
HOSTS = {
    "wikimedia": {"upload.wikimedia.org"}, "nasa": {"images-assets.nasa.gov"}, "unsplash": {"images.unsplash.com"},
    "pixabay": {"pixabay.com", "cdn.pixabay.com"}, "pexels": {"images.pexels.com"},
    "openverse": {"live.staticflickr.com", "farm1.staticflickr.com", "farm2.staticflickr.com", "farm3.staticflickr.com",
                  "farm4.staticflickr.com", "farm5.staticflickr.com", "farm6.staticflickr.com", "farm8.staticflickr.com",
                  "farm9.staticflickr.com", "farm66.staticflickr.com", "upload.wikimedia.org"},
    "smithsonian": {"ids.si.edu", "smithsonian-open-access.s3-us-west-2.amazonaws.com"},
}
# Auto-fill prefers curated stock. Openverse and Wikimedia are opt-in ("documentary sources") because community
# uploads can show real people or sensitive news photos.
# Smithsonian is opt-in too: its titles describe museum objects, so "steam locomotive" can return a decorated hatbox.
AUTO_PROVIDERS = ("unsplash", "pixabay", "pexels", "nasa")
DOCUMENTARY_PROVIDERS = ("smithsonian", "openverse", "wikimedia")
PRIORITY = {"unsplash": 0, "pexels": 1, "pixabay": 2, "nasa": 3, "smithsonian": 3, "openverse": 4, "wikimedia": 5}


def available_providers() -> dict[str, bool]:
    keyed = {"unsplash": "UNSPLASH_ACCESS_KEY", "pixabay": "PIXABAY_API_KEY", "pexels": "PEXELS_API_KEY",
             "smithsonian": "SMITHSONIAN_API_KEY"}
    return {name: bool(secret(keyed[name])) if name in keyed else True for name in PROVIDERS}


def cached_search(provider: str, query: str, aspect: str, count: int) -> list[StockHit]:
    key = hashlib.sha256(json.dumps([provider, query.lower(), aspect, count]).encode()).hexdigest()
    path = CACHE_DIR / f"{key}.json"
    try:
        if time.time() - path.stat().st_mtime < CACHE_SECONDS:
            return [StockHit(**{**row, "download_urls": tuple(row["download_urls"]), "notes": tuple(row["notes"])})
                    for row in json.loads(path.read_text(encoding="utf-8"))]
    except (OSError, ValueError, TypeError):
        pass
    hits = PROVIDERS[provider](query, aspect, count)
    if hits:
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps([hit.public() for hit in hits]), encoding="utf-8")
        except OSError:
            pass
    return hits


def words(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z]{3,}", text.lower())}


def score(hit: StockHit, intent: str, aspect: str, query_index: int = 0) -> float:
    """Provider quality, the provider's own relevance order and the specificity of the phrase that found the hit come
    first. Title overlap is measured against the scene's main phrase (`intent`), so a vague fallback word such as "steam"
    cannot beat the scene's real subject ("steam train crossing a bridge")."""
    overlap = len(words(intent) & words(hit.title)) / max(1, len(words(intent)))
    value = (1.2 * overlap - 0.8 * PRIORITY.get(hit.provider, 5) + max(0.0, 1.5 - 0.25 * hit.rank)
             - 0.9 * query_index - (0.8 if len(hit.query.split()) == 1 and len(words(intent)) > 1 else 0))
    if hit.width and hit.height:
        if (hit.height > hit.width) == (aspect == "9:16"):
            value += 1.0
        value += 0.5 if max(hit.width, hit.height) >= 1920 else -1.5 if max(hit.width, hit.height) < MIN_LONG_SIDE else 0
    return round(value, 3)


def search_stock(queries: list[str], aspect: str = "16:9", *, providers: tuple[str, ...] | None = None, commercial_only: bool = True,
                 count: int = 6) -> tuple[list[StockHit], dict[str, str]]:
    """Search several providers in parallel. Failures are reported per provider, never raised."""
    chosen = [name for name in (providers or AUTO_PROVIDERS) if name in PROVIDERS and available_providers()[name]]
    errors: dict[str, str] = {}
    hits: dict[tuple[str, str], StockHit] = {}

    def run(job):
        name, query = job
        try:
            return cached_search(name, query, aspect, count)
        except AssetError as exc:
            errors[f"{name}"] = str(exc)
            return []

    jobs = [(name, query) for query in queries[:3] for name in chosen]
    with ThreadPoolExecutor(max_workers=min(6, max(1, len(jobs)))) as pool:
        for found in pool.map(run, jobs):
            for rank, hit in enumerate(found):
                hit = replace(hit, rank=rank)
                if commercial_only and not hit.commercial_ok:
                    continue
                if SENSITIVE.search(f"{hit.title} {hit.notes}"):
                    continue
                if 0 < max(hit.width, hit.height) < MIN_LONG_SIDE:
                    continue
                hits.setdefault((hit.provider, hit.id), hit)
    order = {query: index for index, query in enumerate(queries[:3])}
    ranked = sorted((replace(hit, score=score(hit, queries[0], aspect, order.get(hit.query, 3))) for hit in hits.values()),
                    key=lambda hit: hit.score, reverse=True)
    return ranked, errors


def image_size(content: bytes) -> tuple[int, int] | None:
    if content.startswith(b"\x89PNG\r\n\x1a\n") and len(content) > 24:
        return int.from_bytes(content[16:20], "big"), int.from_bytes(content[20:24], "big")
    if content.startswith(b"\xff\xd8"):
        offset = 2
        while offset + 9 < len(content):
            if content[offset] != 0xFF:
                offset += 1
                continue
            marker = content[offset + 1]
            if marker in range(0xC0, 0xD0) and marker not in {0xC4, 0xC8, 0xCC}:
                return int.from_bytes(content[offset + 7:offset + 9], "big"), int.from_bytes(content[offset + 5:offset + 7], "big")
            offset += 2 + int.from_bytes(content[offset + 2:offset + 4], "big")
    return None


def download_hit(hit: StockHit, video: Path) -> SceneImage:
    """Download the best allowed rendition, verify it, and save it with its licence record."""
    allowed = HOSTS.get(hit.provider, set())
    last = "no downloadable rendition"
    for url in hit.download_urls:
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.hostname not in allowed:
            last = "download host is not allowed"
            continue
        try:
            content = fetch(url, timeout=DOWNLOAD_TIMEOUT, limit=MAX_IMAGE_BYTES, allowed_hosts=allowed)
        except AssetError as exc:
            last = str(exc)
            continue
        size = image_size(content)
        if not size or max(size) < MIN_LONG_SIDE:
            last = "image is too small"
            continue
        meta = {
            "provider": hit.provider, "source_url": hit.page_url, "author": hit.author, "licence": hit.licence,
            "licence_url": hit.licence_url, "commercial_ok": hit.commercial_ok, "attribution": hit.attribution,
            "query": hit.query, "width": size[0], "height": size[1], "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        if hit.provider == "unsplash":
            ping = next((note.removeprefix("download-ping:") for note in hit.notes if note.startswith("download-ping:")), "")
            if ping.startswith("https://api.unsplash.com/") and secret("UNSPLASH_ACCESS_KEY"):
                try:
                    fetch(ping, headers={"Authorization": f"Client-ID {secret('UNSPLASH_ACCESS_KEY')}"}, limit=50_000)
                except AssetError:
                    log.info("Unsplash download ping failed")
        try:
            return save_image(video, f"{hit.title[:80] or hit.provider}.jpg", BytesIO(content), provenance=meta)
        except OSError as exc:
            raise AssetError("The video folder is no longer available.") from exc
    raise AssetError(f"Could not download this image ({last}).")


def fill_scenes(scenes: list[dict], video: Path, aspect: str, *, providers: tuple[str, ...] | None = None,
                commercial_only: bool = True) -> tuple[list[dict], dict[str, str]]:
    """Pick and download one still for each scene that has search queries. Returns assignments and provider errors."""
    used: set[tuple[str, str]] = set()
    assignments, problems = [], {}
    for scene in scenes:
        queries = [query for query in scene.get("queries", []) if isinstance(query, str) and query.strip()]
        if not queries:
            continue
        hits, errors = search_stock(queries, aspect, providers=providers, commercial_only=commercial_only)
        problems.update(errors)
        deadline = time.monotonic() + SCENE_BUDGET_SECONDS
        tries = 0
        for hit in hits:
            if (hit.provider, hit.id) in used:
                continue
            if tries >= MAX_DOWNLOADS_PER_SCENE or time.monotonic() > deadline:
                log.info("Stock fill gave up on %s after %d downloads", scene.get("id"), tries)
                break
            tries += 1
            try:
                image = download_hit(hit, video)
            except AssetError as exc:
                problems[f"{hit.provider} download"] = str(exc).removeprefix("Could not download this image (").rstrip(").")
                continue
            used.add((hit.provider, hit.id))
            assignments.append({"scene_id": scene["id"], "image": image.metadata(), "query": hit.query})
            break
    return assignments, problems
