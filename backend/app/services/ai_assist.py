"""M8b AI assist: provider-agnostic copy suggestions into the draft.

Rules (docs/global-research/OXYCARE_COMPETITIVE_GAP_ANALYSIS.md):
- flag-gated: AI_PROVIDER unset/none -> disabled (503), UI hides buttons;
- suggestions land in the draft only — the user reviews, nothing auto-publishes;
- provider failures never block editing (502 with a clear code).
Config via env: AI_PROVIDER=openai-compatible, AI_API_URL, AI_API_KEY, AI_MODEL.
"""
import os

from ..errors import ApiError

KINDS = {"hero_text", "section_text", "seo_meta"}
_CAPS = {"hero_text": 220, "section_text": 600, "seo_meta": 400}


def enabled() -> bool:
    return (os.getenv("AI_PROVIDER") or "").strip().lower() not in ("", "none")


def _complete(prompt: str) -> str:
    """One chat completion via an OpenAI-compatible endpoint. Patchable in tests."""
    import httpx

    url = (os.getenv("AI_API_URL") or "https://api.openai.com/v1").rstrip("/")
    key = os.getenv("AI_API_KEY") or ""
    model = os.getenv("AI_MODEL") or "gpt-4o-mini"
    try:
        resp = httpx.post(
            f"{url}/chat/completions",
            json={"model": model, "messages": [{"role": "user", "content": prompt}]},
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            timeout=20.0,
        )
        resp.raise_for_status()
        data = resp.json()
        return str(data["choices"][0]["message"]["content"] or "")
    except Exception as e:
        raise ApiError(502, "AI provider request failed", code="ai_failed") from e


def _clean(text: str, kind: str) -> str:
    t = (text or "").strip().strip('"').strip("'").strip()
    if kind in ("hero_text", "section_text"):
        t = " ".join(t.split())
    return t[:_CAPS[kind]]


def suggest(site, kind: str, section_type: str = "", heading: str = "", current: str = "") -> dict:
    if kind not in KINDS:
        raise ApiError(422, f"Unknown suggestion kind '{kind}'", code="invalid_kind")
    if not enabled():
        raise ApiError(503, "AI assist is not enabled on this server", code="ai_disabled")
    site_name = site.title or site.name or ""
    if kind == "hero_text":
        prompt = (
            f"Write short website hero copy for a {site.template} website named '{site_name}'. "
            f"One headline line plus one supporting sentence, at most 180 characters total, "
            f"plain text only, no quotation marks, no markdown. "
            f"Current text to improve: '{current}'."
        )
    elif kind == "section_text":
        where = f"the '{section_type}' section" if section_type else "a website section"
        about = f" headed '{heading}'" if heading else ""
        prompt = (
            f"Write one short paragraph (at most 400 characters, plain text only, no markdown, "
            f"no quotation marks) for {where}{about} of a {site.template} website named '{site_name}'. "
            f"Current text to improve: '{current}'."
        )
    else:  # seo_meta
        prompt = (
            f"For the page '{heading or site_name}' of a {site.template} website named '{site_name}', "
            f"write a search title (at most 60 characters) on the first line and a meta description "
            f"(at most 155 characters) on the second line. Plain text only, no quotation marks."
        )
    raw = _complete(prompt)
    cleaned = _clean(raw, kind)
    if kind == "seo_meta":
        lines = [ln.strip().strip('"') for ln in cleaned.splitlines() if ln.strip()]
        title = (lines[0][:160] if lines else "")
        desc = (lines[1][:320] if len(lines) > 1 else "")
        return {"suggestion": cleaned, "title": title, "description": desc}
    return {"suggestion": cleaned}
