"""Server-side language negotiation (Banglish correction).

Locales: "bn-mix" (Banglish — Bengali script + English technical terms,
the default for everyone) and "en" (plain English fallback).
Priority: ?lang= → cookie oxy_lang → default bn-mix.
Accept-Language is deliberately NOT used for the UI language any more.
"""
import json
import re
from pathlib import Path

SUPPORTED = ("en", "bn-mix")
COOKIE_NAME = "oxy_lang"
_MARKER = "<!--I18N_DATA-->"

_cache: dict = {}


def _normalize(value) -> str | None:
    v = (value or "").strip().lower()
    if v == "en":
        return "en"
    if v in ("bn", "bn-mix", "bn-bd", "bn-in"):
        return "bn-mix"
    return None


def pick_lang(request) -> str:
    q = _normalize(request.query_params.get("lang", ""))
    if q:
        return q
    c = _normalize(request.cookies.get(COOKIE_NAME, ""))
    if c:
        return c
    return "bn-mix"


def html_lang_of(lang: str) -> str:
    return "bn" if lang == "bn-mix" else lang


def load_dictionary(frontend_dir: Path, lang: str) -> dict:
    if lang in _cache:
        return _cache[lang]
    path = Path(frontend_dir) / "assets" / "i18n" / f"{lang}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    _cache[lang] = data
    return data


def flatten(data: dict, prefix: str = "") -> dict:
    out = {}
    for key, value in data.items():
        full = f"{prefix}{key}"
        if isinstance(value, dict):
            out.update(flatten(value, full + "."))
        else:
            out[full] = value
    return out


_HTML_TAG_RE = re.compile(r"<html[^>]*>", re.IGNORECASE)


def _set_html_tag(html_text: str, lang: str) -> str:
    m = _HTML_TAG_RE.search(html_text)
    if not m:
        return html_text.replace("<html", f'<html lang="{html_lang_of(lang)}"', 1)
    tag = m.group(0)
    if re.search(r'\blang="[^"]*"', tag):
        tag = re.sub(r'\blang="[^"]*"', f'lang="{html_lang_of(lang)}"', tag, count=1)
    else:
        tag = tag.replace("<html", f'<html lang="{html_lang_of(lang)}"', 1)
    if lang == "bn-mix":
        if re.search(r'\bdata-style="[^"]*"', tag):
            tag = re.sub(r'\bdata-style="[^"]*"', 'data-style="mix"', tag, count=1)
        else:
            tag = tag.replace("<html", '<html data-style="mix"', 1)
    else:
        tag = re.sub(r'\s*data-style="[^"]*"', "", tag, count=1)
    return html_text[: m.start()] + tag + html_text[m.end():]


def inject_i18n(html_text: str, lang: str, dictionary: dict) -> str:
    """Set <html lang>/data-style and inline the dictionary (no wrong-language flash)."""
    html_text = _set_html_tag(html_text, lang)
    payload = json.dumps(dictionary, ensure_ascii=False).replace("</", "<\\/")
    script = f'<script id="i18n-data" type="application/json">{payload}</script>'
    if _MARKER in html_text:
        html_text = html_text.replace(_MARKER, script, 1)
    elif "</head>" in html_text:
        html_text = html_text.replace("</head>", script + "</head>", 1)
    return html_text


def lang_headers() -> dict:
    return {"Vary": "Cookie"}


def wants_cookie(request, lang: str) -> bool:
    return _normalize(request.query_params.get("lang", "")) is not None
