import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

ROOT = Path(__file__).resolve().parent.parent
MAX_IMAGE_BYTES = 8 * 1024 * 1024
EXTENSIONS = {".jpg": "image/jpeg", ".png": "image/png"}
STOCK_SOURCE = "https://svs.gsfc.nasa.gov/30613"


@dataclass(frozen=True)
class SceneImage:
    id: str
    name: str
    path: Path
    source: str
    provenance: dict | None = None

    @property
    def media_type(self) -> str:
        return EXTENSIONS[self.path.suffix]

    def metadata(self) -> dict:
        return {"id": self.id, "name": self.name, "source": self.source,
                **({"provenance": self.provenance} if self.provenance else {})}


LONG_PREFIX = "\\\\?\\"
FILE_NAME_ROOM = 75  # "\\" + 64-character image id + ".part"/".json"


def long_path(directory: Path) -> Path:
    """Windows refuses paths over 260 characters unless they use the extended-length prefix.
    Project and video folder names plus 64-character image ids can exceed that, so long image folders get the prefix."""
    text = str(directory)
    if sys.platform != "win32" or text.startswith(LONG_PREFIX):
        return directory
    absolute = str(directory.resolve())
    return Path(LONG_PREFIX + absolute) if len(absolute) + FILE_NAME_ROOM >= 255 else directory


def image_directory(video: Path) -> Path:
    return long_path(video / "source" / "images")


def scene_images(video: Path | None = None) -> dict[str, SceneImage]:
    images = {}
    marble = ROOT / "assets" / "stills" / "blue-marble.jpg"
    if marble.is_file():
        images["blue-marble"] = SceneImage("blue-marble", "Blue Marble · NASA", marble, STOCK_SOURCE)
    if video is not None:
        directory = image_directory(video)
        for path in directory.iterdir() if directory.is_dir() else ():
            if path.suffix not in EXTENSIONS or len(path.stem) != 64:
                continue
            record = {}
            try:
                record = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
                name = record["name"]
            except (OSError, ValueError, KeyError, TypeError):
                name = f"Image {path.stem[:8]}"
            provenance = record.get("provenance") if isinstance(record, dict) and isinstance(record.get("provenance"), dict) else None
            source = provenance.get("source_url") or "Stock image" if provenance else "Uploaded image"
            images[path.stem] = SceneImage(path.stem, name, path, source, provenance)
    return images


def save_image(video: Path, filename: str, source: BinaryIO, provenance: dict | None = None) -> SceneImage:
    content = source.read(MAX_IMAGE_BYTES + 1)
    if len(content) > MAX_IMAGE_BYTES:
        raise ValueError("Choose a still image under 8 MB.")
    if content.startswith(b"\x89PNG\r\n\x1a\n") and content[12:16] == b"IHDR" and len(content) > 33:
        width = int.from_bytes(content[16:20], "big")
        height = int.from_bytes(content[20:24], "big")
        if not 1 <= width <= 8192 or not 1 <= height <= 8192:
            raise ValueError("Choose an image at most 8192 pixels wide and high.")
        extension = ".png"
    elif content.startswith(b"\xff\xd8\xff") and content.endswith(b"\xff\xd9"):
        extension = ".jpg"
    else:
        raise ValueError("Choose a PNG or JPEG still image.")
    image_id = hashlib.sha256(content).hexdigest()
    directory = image_directory(video)
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / f"{image_id}{extension}"
    name = filename.replace("\\", "/").split("/")[-1][:120].strip() or "Uploaded image"
    if not destination.exists():
        temporary = destination.with_suffix(".part")
        temporary.write_bytes(content)
        temporary.replace(destination)
    record = {"name": name, **({"provenance": provenance} if provenance else {})}
    destination.with_suffix(".json").write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    return SceneImage(image_id, name, destination, (provenance or {}).get("source_url") or "Uploaded image" if provenance else "Uploaded image", provenance)
