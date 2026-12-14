"""Pluggable auto-translation of customer site title/hero text.

Providers (env TRANSLATE_PROVIDER): none | libretranslate | deepl |
google | custom_http. Only the site's own title/hero text is ever sent.
All failures return None so saving/publishing is never blocked.
Results are cached in the `translations` table (by tokenised-text hash).

Term protection (Banglish correction 5.6): glossary terms that must stay
in English are replaced with ⟦Tn⟧ tokens before sending and restored
afterwards. If a token is missing or duplicated in the response, the
translation is discarded and the caller falls back to the source text.
"""
import hashlib
import re

from . import config

# Glossary terms kept in English (Banglish correction Section 3.1).
PROTECTED_TERMS = [
    "Sign up", "Hero text", "SSLCommerz", "bKash", "Nagad", "Stripe", "Paddle",
    "Website", "Site", "Plan", "Free", "Pro", "Business", "Publish", "Unpublish",
    "Draft", "Live", "Subdomain", "Domain", "Template", "Dashboard", "Login",
    "Logout", "Register", "Password", "Email", "Account", "Profile", "Admin",
    "Employee", "Support", "Ticket", "Invoice", "Payment", "Order", "Checkout",
    "Gateway", "Upload", "Download", "Image", "Media", "Editor", "Preview",
    "Save", "Edit", "Delete", "Settings", "Status", "Active", "Suspended",
    "Pending", "Verified", "Title", "Color", "Storage", "MB", "GB", "Features",
    "Pricing", "FAQ", "Contact", "API", "URL", "Link", "Button", "Menu",
    "Search", "Filter", "Message", "Notification", "Error", "Success",
]
_TOKEN_RE = re.compile(r"⟦\s*T(\d+)\s*⟧")
_TERM_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(t) for t in sorted(set(PROTECTED_TERMS), key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)


def protect_terms(text: str):
    """Replace glossary terms with ⟦Tn⟧ tokens. Returns (tokenised, originals)."""
    originals: list = []

    def repl(m):
        originals.append(m.group(0))
        return f"⟦T{len(originals)}⟧"

    return _TERM_RE.sub(repl, text), originals


def restore_terms(translated: str, originals: list):
    """Restore tokens; return None if any token is missing or duplicated."""
    if translated is None:
        return None
    found = [int(n) for n in _TOKEN_RE.findall(translated)]
    if sorted(found) != list(range(1, len(originals) + 1)):
        return None

    def repl(m):
        return originals[int(m.group(1)) - 1]

    return _TOKEN_RE.sub(repl, translated)


def _timeout() -> float:
    try:
        return float(config.TRANSLATE_TIMEOUT_SECONDS)
    except Exception:
        return 10.0


def _libretranslate(text, source, target):
    import httpx

    base = (config.TRANSLATE_API_URL or "https://libretranslate.com").rstrip("/")
    payload = {"q": text, "source": source, "target": target, "format": "text"}
    headers = {}
    if config.TRANSLATE_API_KEY:
        payload["api_key"] = config.TRANSLATE_API_KEY
        headers["X-Api-Key"] = config.TRANSLATE_API_KEY
    resp = httpx.post(f"{base}/translate", json=payload, headers=headers, timeout=_timeout())
    resp.raise_for_status()
    data = resp.json()
    return data.get("translatedText") or data.get("translated_text")


def _deepl(text, source, target):
    import httpx

    # Official DeepL API: POST /v2/translate with auth_key (free endpoint
    # unless the key belongs to a pro account; TRANSLATE_API_URL overrides).
    base = (config.TRANSLATE_API_URL or "https://api-free.deepl.com").rstrip("/")
    data = {
        "auth_key": config.TRANSLATE_API_KEY,
        "text": text,
        "source_lang": source.upper() if source else None,
        "target_lang": target.upper(),
    }
    resp = httpx.post(f"{base}/v2/translate", data={k: v for k, v in data.items() if v}, timeout=_timeout())
    resp.raise_for_status()
    translations = (resp.json() or {}).get("translations") or []
    return translations[0].get("text") if translations else None


def _google(text, source, target):
    import httpx

    # Official Cloud Translation v2: POST ?key=... {q, source, target}.
    base = (config.TRANSLATE_API_URL or "https://translation.googleapis.com").rstrip("/")
    url = f"{base}/language/translate/v2"
    if config.TRANSLATE_API_KEY:
        url = f"{url}?key={config.TRANSLATE_API_KEY}"
    resp = httpx.post(url, json={"q": text, "source": source, "target": target, "format": "text"}, timeout=_timeout())
    resp.raise_for_status()
    translations = ((resp.json() or {}).get("data") or {}).get("translations") or []
    return translations[0].get("translatedText") if translations else None


def _custom_http(text, source, target):
    import httpx

    base = (config.TRANSLATE_API_URL or "").rstrip("/")
    if not base:
        return None
    headers = {}
    if config.TRANSLATE_API_KEY:
        headers["Authorization"] = f"Bearer {config.TRANSLATE_API_KEY}"
    payload = {"text": text, "source": source, "target": target,
               "source_lang": source, "target_lang": target}
    resp = httpx.post(base, json=payload, headers=headers, timeout=_timeout())
    resp.raise_for_status()
    data = resp.json()
    if isinstance(data, str):
        return data
    for key in ("translated_text", "translatedText", "text", "result", "translation"):
        if isinstance(data, dict) and data.get(key):
            return str(data[key])
    return None


_ADAPTERS = {
    "libretranslate": _libretranslate,
    "deepl": _deepl,
    "google": _google,
    "custom_http": _custom_http,
}


def translate_text(text: str, source: str, target: str):
    """Translate via the configured provider (terms protected).
    None on any failure/no-op/corrupted token round-trip."""
    if not text or not str(text).strip():
        return None
    if source == target:
        return None
    provider = (config.TRANSLATE_PROVIDER or "none").strip().lower()
    if provider == "none":
        return None
    adapter = _ADAPTERS.get(provider)
    if adapter is None:
        raise NotImplementedError(f"Unknown translation provider: {provider!r}")
    tokenised, originals = protect_terms(str(text))
    try:
        result = adapter(tokenised, source, target)
    except NotImplementedError:
        raise
    except Exception:
        return None
    if result is None or str(result).strip() == "":
        return None
    return restore_terms(str(result), originals)


def source_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def translate_cached(db, text: str, source: str, target: str):
    """Cached translation; identical (tokenised) text is never sent twice.

    The cache stores the tokenised translation so a later change in the
    protected terms themselves cannot poison it; terms are restored
    against the current text on every read.
    """
    if not text or not str(text).strip() or source == target:
        return None
    provider = (config.TRANSLATE_PROVIDER or "none").strip().lower()
    if provider == "none":
        return None
    from .models import Translation

    tokenised, originals = protect_terms(str(text))
    h = source_hash(tokenised)
    try:
        row = (
            db.query(Translation)
            .filter(
                Translation.source_hash == h,
                Translation.source_lang == source,
                Translation.target_lang == target,
            )
            .first()
        )
    except Exception:
        row = None
    if row and row.text:
        return restore_terms(row.text, originals)
    # Build the tokenised translation through the provider, validate tokens.
    adapter = _ADAPTERS.get(provider)
    if adapter is None:
        raise NotImplementedError(f"Unknown translation provider: {provider!r}")
    try:
        token_result = adapter(tokenised, source, target)
    except NotImplementedError:
        raise
    except Exception:
        return None
    if token_result is None or str(token_result).strip() == "":
        return None
    restored = restore_terms(str(token_result), originals)
    if restored is None:
        return None
    try:
        db.add(Translation(source_hash=h, source_lang=source, target_lang=target,
                             text=str(token_result), provider=provider))
        db.commit()
    except Exception:
        db.rollback()
    return restored
