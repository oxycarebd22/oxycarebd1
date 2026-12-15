import json
import re

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import config
from ..models import Site
from ..render import parse_translations, source_lang_of
from ..translate import translate_cached

_LANG_FIELDS = ("title_en", "hero_text_en", "title_bn", "hero_text_bn")


def slugify(s: str) -> str:
    s = re.sub(r"[^a-z0-9-]", "-", s.lower()).strip("-")
    s = re.sub(r"-+", "-", s)
    return s[:63] or "mysite"


def _check_source_lang(value) -> str | None:
    if value is None:
        return None
    v = str(value).lower()
    if v in ("bn", "bn-mix", "bn-bd", "bn-in"):
        return "bn-mix"
    if v != "en":
        raise HTTPException(422, "source_lang must be en or bn")
    return v


def _apply_manual_translations(site: Site, data: dict) -> None:
    """Store owner-typed other-language text; pops lang fields from data.
    API fields title_bn/hero_text_bn map to the bn-mix entry."""
    trans = parse_translations(site)
    touched = False
    for api_lang, lang in (("en", "en"), ("bn", "bn-mix")):
        tk, hk = f"title_{api_lang}", f"hero_text_{api_lang}"
        if tk in data or hk in data:
            entry = dict(trans.get(lang) or {})
            if data.get(tk) is not None:
                entry["title"] = data[tk]
            if data.get(hk) is not None:
                entry["hero_text"] = data[hk]
            entry["manual"] = True
            trans[lang] = entry
            touched = True
        data.pop(tk, None)
        data.pop(hk, None)
    if touched:
        site.translations = json.dumps(trans, ensure_ascii=False)


def _autofill_translations(db: Session, site: Site) -> None:
    """Auto-translate missing other-language title/hero; never blocks, never
    overwrites a manual entry. No-op when no provider is configured."""
    try:
        if (config.TRANSLATE_PROVIDER or "none").strip().lower() == "none":
            return
        src = source_lang_of(site)
        other = "bn-mix" if src == "en" else "en"
        trans = parse_translations(site)
        entry = dict(trans.get(other) or {})
        if entry.get("manual"):
            return
        changed = False
        for field, value in (("title", site.title or site.name), ("hero_text", site.hero_text)):
            if value and not (entry.get(field) or "").strip():
                result = translate_cached(db, value, src, other)
                if result:
                    entry[field] = result
                    changed = True
        if changed:
            entry.setdefault("manual", False)
            trans[other] = entry
            site.translations = json.dumps(trans, ensure_ascii=False)
            db.commit()
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
