from pathlib import Path

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import config
from ..models import Site, User
from ..render import available_langs, render_site, source_lang_of
from .out import site_out  # noqa: F401  (convenience re-export)


def get_owned_site(site_id: int, db: Session, user: User) -> Site:
    s = db.get(Site, site_id)
    if not s or (user.role == "user" and s.owner_id != user.id):
        raise HTTPException(404, "Site not found")
    return s


def write_published(s: Site):
    """Write index.html (source language) + index.<lang>.html per version."""
    out_dir = config.PUBLISH_DIR / s.subdomain
    out_dir.mkdir(parents=True, exist_ok=True)
    src = source_lang_of(s)
    (out_dir / "index.html").write_text(render_site(s, lang=src), encoding="utf-8")
    for lang in available_langs(s):
        if lang != src:
            (out_dir / f"index.{lang}.html").write_text(render_site(s, lang=lang), encoding="utf-8")


def os_writable(p: Path) -> bool:
    try:
        t = p / ".write_test"
        t.write_text("ok")
        t.unlink()
        return True
    except Exception:
        return False
