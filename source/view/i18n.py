"""Public UI catalogs and exact public display phrase lookup; answers remain untouched."""
from __future__ import annotations

import base64
from contextvars import ContextVar, Token
import hashlib
import json
from pathlib import Path
from string import Formatter
import time
from typing import Final
from source.Control.localization_controller import content_catalog, translate

SUPPORTED_LANGUAGES: Final = ("vi", "en")
DEFAULT_LANGUAGE: Final = "vi"
LANG_COOKIE_NAME: Final = "interviewus.lang"
_current_lang: ContextVar[str] = ContextVar("interviewus_lang", default=DEFAULT_LANGUAGE)


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate translation key: {key}")
        result[key] = value
    return result


def load_catalogs(directory: Path | None = None) -> dict[str, dict[str, str]]:
    directory = directory or Path(__file__).with_name("locales")
    catalogs = {}
    for locale in SUPPORTED_LANGUAGES:
        data = json.loads((directory / f"{locale}.json").read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
        if not isinstance(data, dict) or not all(isinstance(k, str) and isinstance(v, str) and v.strip() for k, v in data.items()):
            raise ValueError(f"Invalid UI catalog: {locale}")
        catalogs[locale] = data
    if catalogs["vi"].keys() != catalogs["en"].keys():
        raise ValueError("VI and EN translation keys must match")
    formatter = Formatter()
    for key in catalogs["vi"]:
        params = []
        for locale in SUPPORTED_LANGUAGES:
            fields = {name for _, name, spec, conversion in formatter.parse(catalogs[locale][key]) if name is not None}
            if any(not name.isidentifier() for name in fields):
                raise ValueError(f"Invalid translation placeholder: {key}")
            params.append(fields)
        if params[0] != params[1]:
            raise ValueError(f"Translation placeholders must match: {key}")
    return catalogs


_TRANSLATIONS: Final = load_catalogs()
_PHRASE_KEYS: Final = {value: key for locale in ("en", "vi") for key, value in _TRANSLATIONS[locale].items()}


def normalize_lang(value: str | None) -> str:
    cleaned = value.strip().casefold() if value else ""
    return cleaned if cleaned in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE


def set_current_lang(lang: str) -> Token[str]:
    return _current_lang.set(normalize_lang(lang))


def reset_current_lang(token: Token[str]) -> None:
    _current_lang.reset(token)


def get_current_lang() -> str:
    return _current_lang.get()


def t(key: str, *, lang: str | None = None, **kwargs: object) -> str:
    locale = normalize_lang(lang) if lang is not None else get_current_lang()
    template = _TRANSLATIONS[locale].get(key) or _TRANSLATIONS["vi"].get(key) or key
    # Invalid placeholders are developer errors, caught by catalog/render tests.
    return template.format(**kwargs) if kwargs else template


def tr(text: str, *, lang: str | None = None) -> str:
    """Resolve an exact UI phrase, then a public content display translation."""
    key = _PHRASE_KEYS.get(text)
    return t(key, lang=lang) if key else translate(text, lang or get_current_lang())


def ui_error(text: str) -> str:
    """Known system errors are translated; free-form errors use a safe EN fallback."""
    if text in _PHRASE_KEYS or get_current_lang() == "vi":
        return tr(text)
    return t("errors.invalid_input")


def _compute_asset_version() -> str:
    """Compute a startup + content digest token (base32 a-z2-7) to bust stale browser caches."""
    static_dir = Path(__file__).with_name("static")
    digest = hashlib.sha256(str(time.time_ns()).encode("ascii"))
    try:
        for folder in ("css", "js", "fonts"):
            folder_path = static_dir / folder
            if folder_path.is_dir():
                for asset in sorted(folder_path.glob("*.*")):
                    stat = asset.stat()
                    digest.update(f"{asset.name}:{stat.st_mtime_ns}:{stat.st_size};".encode("utf-8"))
    except OSError:
        pass
    token = base64.b32encode(digest.digest()).decode("ascii").lower().rstrip("=")[:12]
    return f"v3-{token}"


asset_v: Final[str] = _compute_asset_version()


def ui_catalogs() -> dict[str, object]:
    """Only public labels. Serialize with Jinja tojson, never raw script HTML."""
    return {
        "catalogs": _TRANSLATIONS,
        "phrases": _PHRASE_KEYS,
        "content": content_catalog("public"),
        "asset_v": asset_v,
    }
