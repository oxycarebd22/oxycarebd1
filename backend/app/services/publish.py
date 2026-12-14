import os
import uuid
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import config
from ..models import Media, Site, User
from ..render import available_langs, render_site, source_lang_of
from .out import site_out  # noqa: F401  (convenience re-export)


def get_owned_site(site_id: int, db: Session, user: User) -> Site:
    s = db.get(Site, site_id)
    if not s or getattr(s, "deleted_at", None) is not None or (user.role == "user" and s.owner_id != user.id):
        raise HTTPException(404, "Site not found")
    return s


def _resolve_hero_public_id(s: Site, db: Session | None) -> None:
    pub = getattr(s, "hero_public_id", None)
    if pub or db is None or not getattr(s, "hero_image_id", None):
        return
    m = db.get(Media, s.hero_image_id)
    if m is not None:
        s.hero_public_id = getattr(m, "public_id", None) or str(m.id)


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{uuid.uuid4().hex}.tmp"
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def write_published(s: Site, db: Session | None = None):
    """Atomically write index.html (source) + index.<lang>.html (Wave 2.12)."""
    _resolve_hero_public_id(s, db)
    out_dir = Path(config.PUBLISH_DIR) / s.subdomain
    out_dir.mkdir(parents=True, exist_ok=True)
    src = source_lang_of(s)
    _atomic_write(out_dir / "index.html", render_site(s, lang=src))
    for lang in available_langs(s):
        if lang != src:
            _atomic_write(out_dir / f"index.{lang}.html", render_site(s, lang=lang))


def remove_published(s: Site) -> None:
    """Remove generated files (unpublish/suspend, Wave 2.12)."""
    out_dir = Path(config.PUBLISH_DIR) / s.subdomain
    if not out_dir.exists():
        return
    for f in out_dir.glob("index*.html"):
        try:
            f.unlink()
        except OSError:
            pass


def os_writable(p: Path) -> bool:
    try:
        t = p / ".write_test"
        t.write_text("ok")
        t.unlink()
        return True
    except Exception:
        return False
