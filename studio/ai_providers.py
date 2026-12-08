import base64
import ctypes
import ipaddress
import json
import re
import sys
from ctypes import wintypes
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock
from typing import Literal
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import uuid4

from pydantic import Field, SecretStr, model_validator

from .storyboard import ProviderId, StrictModel

BASE = "http://127.0.0.1:11434"
LOCAL_ID = "local-ollama"
FAST_MODEL = "qwen3.5:2b-q4_K_M"
QUALITY_MODEL = "qwen3.5:4b-q4_K_M"


class ProviderError(ValueError):
    def __init__(self, message: str, *, status: int | None = None):
        super().__init__(message)
        self.status = status


def ollama_local_model(name: str) -> bool:
    return re.search(r"(?:^|[:-])cloud(?:$|[:-])", name.rsplit("/", 1)[-1], re.IGNORECASE) is None


class ProviderConfig(StrictModel):
    name: str = Field(min_length=1, max_length=100, pattern=r"\S")
    scope: Literal["local", "hosted"] = "local"
    adapter: Literal["ollama", "openai"] = "ollama"
    base_url: str = Field(min_length=1, max_length=500)
    model: str = Field(default="", max_length=200)
    enabled: bool = True

    @model_validator(mode="after")
    def normalize(self):
        self.name = self.name.strip()
        self.model = self.model.strip()
        value = self.base_url.strip()
        if any(character.isspace() or character == "\\" for character in value):
            raise ValueError("Enter a valid server base URL.")
        try:
            url = urlsplit(value)
            host, port = url.hostname, url.port
        except ValueError as exc:
            raise ValueError("Enter a valid server base URL and port.") from exc
        if (url.scheme not in {"http", "https"} or not host or port == 0 or url.username is not None
                or url.password is not None or url.query or url.fragment):
            raise ValueError("Enter an HTTP or HTTPS base URL without credentials, a query, or a fragment.")
        direct_host = "127.0.0.1" if host == "localhost" else host
        if self.scope == "local":
            try:
                loopback = ipaddress.ip_address(direct_host).is_loopback
            except ValueError:
                loopback = False
            if not loopback:
                raise ValueError("Enter a loopback address for a local server, such as http://127.0.0.1:11434.")
        elif url.scheme != "https" or self.adapter != "openai":
            raise ValueError("Hosted providers use an HTTPS OpenAI-compatible API base URL.")
        netloc = f"[{direct_host}]" if ":" in direct_host else direct_host
        if port is not None:
            netloc += f":{port}"
        self.base_url = urlunsplit((url.scheme, netloc, url.path.rstrip("/"), "", ""))
        return self

    def endpoint_key(self) -> tuple[str, str, str]:
        return self.scope, self.adapter, self.base_url


class ProviderEdit(ProviderConfig):
    api_key: SecretStr | None = None
    clear_key: bool = False


class ProviderTest(ProviderEdit):
    id: ProviderId | None = None


class ProviderSave(ProviderEdit):
    make_default: bool = False


class StoredProvider(ProviderConfig):
    id: ProviderId
    protected_key: str | None = None

    def public(self) -> dict:
        return {**self.model_dump(exclude={"protected_key"}), "has_key": bool(self.protected_key)}


DefaultChoice = ProviderId | Literal["rules"]


class AISettings(StrictModel):
    version: Literal[1] = 1
    default: DefaultChoice = LOCAL_ID
    providers: list[StoredProvider] = Field(default_factory=lambda: [StoredProvider(id=LOCAL_ID, name="Local Ollama", base_url=BASE)])

    def reset_default(self) -> None:
        local_enabled = any(item.id == LOCAL_ID and item.enabled for item in self.providers)
        self.default = LOCAL_ID if local_enabled else "rules"


class DefaultProvider(StrictModel):
    id: DefaultChoice


class DataBlob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]


def dpapi(data: bytes, *, decrypt: bool) -> bytes:
    if sys.platform != "win32":
        raise ProviderError("Saving API keys requires Windows user credential protection.")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    local_free = ctypes.WinDLL("kernel32").LocalFree
    local_free.argtypes = [ctypes.c_void_p]
    local_free.restype = ctypes.c_void_p
    buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    source = DataBlob(len(data), buffer)
    result = DataBlob()
    operation = crypt32.CryptUnprotectData if decrypt else crypt32.CryptProtectData
    operation.argtypes = [ctypes.POINTER(DataBlob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                          ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(DataBlob)]
    operation.restype = wintypes.BOOL
    no_prompt = 0x01
    if not operation(ctypes.byref(source), None, None, None, None, no_prompt, ctypes.byref(result)):
        cause = ctypes.WinError(ctypes.get_last_error())
        if decrypt:
            raise ProviderError("Windows could not unlock this API key. Enter it again on this computer.") from cause
        raise ProviderError("Windows could not protect this API key.") from cause
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.memset(result.data, 0, result.size)
        local_free(result.data)


def entered_key(edit: ProviderEdit) -> str | None:
    value = edit.api_key.get_secret_value().strip() if edit.api_key else ""
    if len(value) > 8192 or any(not 33 <= ord(character) <= 126 for character in value):
        raise ProviderError("Enter a valid API key without spaces or line breaks.")
    return value or None


class ProviderStore:
    def __init__(self, path: Path):
        self.path = path
        self.lock = Lock()

    def read(self) -> AISettings:
        try:
            return AISettings.model_validate_json(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return AISettings()
        except (OSError, ValueError) as exc:
            raise ProviderError("The AI settings file could not be read.") from exc

    def write(self, settings: AISettings) -> dict:
        from .render import write_json

        self.path.parent.mkdir(parents=True, exist_ok=True)
        write_json(self.path, settings.model_dump(mode="json"))
        return self.public(settings)

    @staticmethod
    def public(settings: AISettings) -> dict:
        return {"default": settings.default, "providers": [item.public() for item in settings.providers]}

    @staticmethod
    def find(settings: AISettings, provider_id: str) -> StoredProvider:
        for item in settings.providers:
            if item.id == provider_id:
                return item
        raise ProviderError("This AI provider is no longer available in Settings.")

    def save(self, provider_id: str | None, edit: ProviderSave) -> dict:
        with self.lock:
            settings = self.read()
            old = self.find(settings, provider_id) if provider_id else None
            value = entered_key(edit)
            protected = None
            if value:
                protected = base64.b64encode(dpapi(value.encode(), decrypt=False)).decode("ascii")
            elif old and not edit.clear_key and old.endpoint_key() == edit.endpoint_key():
                protected = old.protected_key
            if edit.enabled and edit.scope == "hosted" and not protected:
                raise ProviderError("Enter an API key to enable this hosted provider.")
            if edit.enabled and edit.adapter != "ollama" and not edit.model:
                raise ProviderError("Choose or enter a model before enabling this provider.")
            if edit.make_default and not edit.enabled:
                raise ProviderError("Enable this provider before setting it as the default.")
            item = StoredProvider(id=provider_id or uuid4().hex, protected_key=protected,
                                  **edit.model_dump(exclude={"api_key", "clear_key", "make_default"}))
            if old:
                settings.providers[settings.providers.index(old)] = item
            else:
                if len(settings.providers) >= 40:
                    raise ProviderError("The studio supports up to 40 AI provider profiles.")
                settings.providers.append(item)
            if edit.make_default:
                settings.default = item.id
            elif not item.enabled and settings.default == item.id:
                settings.reset_default()
            return self.write(settings)

    def remove(self, provider_id: str) -> dict:
        with self.lock:
            settings = self.read()
            settings.providers.remove(self.find(settings, provider_id))
            if settings.default == provider_id:
                settings.reset_default()
            return self.write(settings)

    def set_default(self, provider_id: str) -> dict:
        with self.lock:
            settings = self.read()
            if provider_id != "rules" and not self.find(settings, provider_id).enabled:
                raise ProviderError("Enable this provider before setting it as the default.")
            settings.default = provider_id
            return self.write(settings)

    def candidate(self, edit: ProviderTest) -> "Connection":
        old = self.find(self.read(), edit.id) if edit.id else None
        protected = old.protected_key if old and not edit.clear_key and old.endpoint_key() == edit.endpoint_key() else None
        connection = Connection(edit.name, edit.adapter, edit.base_url, edit.model, protected, entered_key(edit))
        if edit.scope == "hosted" and not (connection.protected_key or connection.entered_key):
            raise ProviderError("Enter an API key for this hosted provider.")
        return connection

    def connection(self, provider_id: str) -> "Connection":
        if not provider_id:
            raise ProviderError("Select a configured AI provider.")
        item = self.find(self.read(), provider_id)
        if not item.enabled:
            raise ProviderError("Enable the selected AI provider in Settings.")
        return Connection(item.name, item.adapter, item.base_url, item.model, item.protected_key)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args):
        return None


http = build_opener(ProxyHandler({}), NoRedirect())


def request_json(url: str, timeout: int, payload: dict | None = None, key: str | None = None) -> dict:
    body = json.dumps(payload).encode() if payload is not None else None
    headers = {"Accept": "application/json", "Content-Type": "application/json", "User-Agent": "LocalAIVideoStudio/1.0"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    try:
        with http.open(Request(url, data=body, headers=headers), timeout=timeout) as response:
            content = response.read(1_000_001)
        result = json.loads(content) if len(content) <= 1_000_000 else None
        if not isinstance(result, dict):
            raise ProviderError("The provider returned an incompatible response.")
        return result
    except HTTPError as exc:
        with exc:
            if exc.code in {401, 403}:
                message = "Authentication failed. Check the API key and model access."
            elif exc.code == 404:
                message = "The selected model or API endpoint was not found. Check the model ID and URL."
            elif exc.code == 429:
                message = "The provider is rate-limited or out of quota."
            elif 300 <= exc.code < 400:
                message = "The provider redirected the request. Use its final API base URL."
            elif exc.code in {400, 422}:
                message = "The provider rejected the request. Check the model and its JSON chat support."
            else:
                message = f"The provider returned HTTP {exc.code}."
        raise ProviderError(message, status=exc.code) from None
    except URLError as exc:
        message = "The provider timed out." if isinstance(exc.reason, TimeoutError) else "The service could not be reached. Check the URL and whether the service is running."
        raise ProviderError(message) from None
    except TimeoutError:
        raise ProviderError("The provider timed out.") from None
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise ProviderError("The provider returned an incomplete or incompatible response.") from None


def strict_schema(value):
    if isinstance(value, list):
        return [strict_schema(item) for item in value]
    if not isinstance(value, dict):
        return value
    supported = {key: strict_schema(item) for key, item in value.items() if key not in {"default", "minItems", "maxItems"}}
    if supported.get("type") == "object" and "properties" in supported:
        supported["required"] = list(supported["properties"])
        supported["additionalProperties"] = False
    return supported


@dataclass(frozen=True)
class Connection:
    name: str
    adapter: str
    base_url: str
    model: str
    protected_key: str | None = field(default=None, repr=False)
    entered_key: str | None = field(default=None, repr=False)

    def request(self, path: str, timeout: int, payload: dict | None = None) -> dict:
        key = self.entered_key
        if not key and self.protected_key:
            try:
                key = dpapi(base64.b64decode(self.protected_key, validate=True), decrypt=True).decode("utf-8")
            except (UnicodeError, ValueError) as exc:
                raise ProviderError("The saved API key could not be opened. Enter it again on this computer.") from exc
        return request_json(self.base_url + path, timeout, payload, key)

    def models(self) -> list[str]:
        try:
            if self.adapter == "ollama":
                result = self.request("/api/tags", 6)
                return sorted({item["name"] for item in result["models"] if isinstance(item.get("name"), str)
                               and item["name"] and ollama_local_model(item["name"])})
            result = self.request("/models", 8)
            return sorted({str(item["id"]) for item in result["data"] if item.get("id")})
        except (KeyError, TypeError, AttributeError) as exc:
            raise ProviderError("The model list was unavailable. Enter the model ID manually.") from exc

    def resolve_model(self) -> str:
        if self.model:
            if self.adapter == "ollama" and not ollama_local_model(self.model):
                raise ProviderError("Choose a locally installed model for Local Ollama.")
            return self.model
        if self.adapter != "ollama":
            raise ProviderError("Choose or enter a model ID.")
        installed = self.models()
        for name in (FAST_MODEL, QUALITY_MODEL, *installed):
            if name in installed:
                return name
        raise ProviderError("The Ollama server has no local models. Pull a local model and try again.")

    def chat(self, model: str, messages: list[dict], schema: dict, keep_alive: str | int = 0) -> tuple[str, str]:
        if self.adapter == "ollama":
            result = self.request("/api/chat", 130, {
                "model": model, "stream": False, "think": False, "keep_alive": keep_alive,
                "options": {"temperature": 0, "num_ctx": 3072, "num_predict": 720, "num_thread": 4},
                "format": schema, "messages": messages,
            })
            content = result.get("message", {})
        else:
            system = {**messages[0], "content": f"{messages[0]['content']} Return a JSON object using this schema: {json.dumps(schema)}"}
            chat = {
                "model": model, "messages": [system, *messages[1:]], "stream": False,
                "response_format": {"type": "json_schema", "json_schema": {
                    "name": "visual_plan", "strict": True, "schema": strict_schema(schema),
                }},
            }
            try:
                result = self.request("/chat/completions", 40, chat)
            except ProviderError as exc:
                if exc.status not in {400, 422}:
                    raise
                result = self.request("/chat/completions", 40, {**chat, "response_format": {"type": "json_object"}})
            try:
                content = result["choices"][0]["message"]
            except (KeyError, IndexError, TypeError):
                content = None
        if not isinstance(content, dict) or not isinstance(content.get("content"), str) or not content["content"].strip():
            raise ProviderError("The model returned no compatible JSON chat message.")
        reported = result.get("model")
        return content["content"], reported[:200] if isinstance(reported, str) and reported else model
