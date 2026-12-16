import os
import shutil
import time
import uuid
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import config
from ..models import Media, Site, User, utcnow
from ..render import available_langs, render_post_page, render_site, source_lang_of
from .out import site_out  # noqa: F401  (convenience re-export)


def get_owned_site(site_id: int, db: Session, user: User) -> Site:
    s = db.get(Site, site_id)
    if not s or getattr(s, "deleted_at", None) is not None or (user.role == "user" and s.owner_id != user.id):
        raise HTTPException(404, "Site not found")
    return s


def _resolve_hero_public_id(s: Site, db: Session | None) -> None:
    pub = getattr(s, "hero_public_id", None)
    if not pub and db is not None and getattr(s, "hero_image_id", None):
        m = db.get(Media, s.hero_image_id)
        if m is not None:
            s.hero_public_id = getattr(m, "public_id", None) or str(m.id)
    # Phase 4.6: same transient resolution for the legacy-path site logo.
    if not getattr(s, "logo_public_id", None) and db is not None and getattr(s, "logo_image_id", None):
        m = db.get(Media, s.logo_image_id)
        if m is not None:
            s.logo_public_id = getattr(m, "public_id", None) or str(m.id)


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{uuid.uuid4().hex}.tmp"
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _site_base(s: Site) -> str:
    """Absolute base URL of a published site (mirrors services/out.site_out)."""
    if getattr(config, "SITE_ROUTING", "path") == "subdomain":
        return f"{config.PUBLIC_SCHEME}://{s.subdomain}.{config.BASE_DOMAIN}/"
    return f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/site/{s.subdomain}/"


def _write_seo_files(s: Site, out_dir: Path, content, post_slugs=()) -> None:
    """M2: per-site sitemap.xml + robots.txt (served by routers/public.py)."""
    import html as _html

    slugs = [p.get("slug") for p in (content or {}).get("pages") or []] or ["home"]
    base = _site_base(s)
    today = utcnow().strftime("%Y-%m-%d")
    entries = []
    for slug in slugs:
        loc = base if slug == "home" else f"{base}{slug}"
        entries.append(f"<url><loc>{_html.escape(loc)}</loc><lastmod>{today}</lastmod></url>")
    for pslug in post_slugs:
        entries.append(f"<url><loc>{_html.escape(base + 'post-' + str(pslug))}</loc><lastmod>{today}</lastmod></url>")
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "\n".join(entries) + "\n</urlset>\n")
    _atomic_write(out_dir / "sitemap.xml", sitemap)
    _atomic_write(out_dir / "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {base}sitemap.xml\n")


# --- publish locking -------------------------------------------------------

def _lock_path(s: Site) -> Path:
    base = Path(config.PUBLISH_DIR).parent
    return base / f".publish-lock-{s.subdomain}"


def _acquire_publish_lock(s: Site, timeout_seconds: int = 30) -> bool:
    """File-based lock to prevent concurrent publishing for the same site.

    Uses O_CREAT | O_EXCL so only one publisher holds the lock at a time.
    Stale locks (older than 5 minutes) are treated as abandoned.
    """
    lock_path = _lock_path(s)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            return True
        except OSError:
            # Check for stale lock (older than 5 minutes)
            try:
                mtime = lock_path.stat().st_mtime
                if time.time() - mtime > 300:
                    lock_path.unlink()
            except OSError:
                pass
            time.sleep(0.1)
    return False


def _release_publish_lock(s: Site) -> None:
    try:
        _lock_path(s).unlink()
    except OSError:
        pass


# --- atomic publishing -----------------------------------------------------

def write_published(s: Site, db: Session | None = None):
    """Atomically publish a site via isolated staging + activation.

    Workflow:
      1. Acquire publish lock for the site (prevents concurrent races).
      2. Create isolated temp staging directory under PUBLISH_DIR parent.
      3. Render all pages + SEO files into staging.
      4. Validate required output (index.html exists).
      5. Activate: rename old out_dir to backup, move staging to out_dir.
      6. Remove backup.
      7. On any failure: restore backup, clean staging, raise.

    Never exposes partially rendered output. The previous published version
    is preserved on failure. Directory replacement is not atomic on every
    OS/filesystem, so the backup/restore pattern provides crash safety.
    """
    _resolve_hero_public_id(s, db)

    publish_root = Path(config.PUBLISH_DIR)
    publish_root.mkdir(parents=True, exist_ok=True)
    out_dir = publish_root / s.subdomain

    if not _acquire_publish_lock(s):
        raise HTTPException(423, "Publish in progress for this site, try again shortly",
                            code="publish_locked")

    staging: Path | None = None
    backup: Path | None = None
    try:
        # 1. Isolated staging directory (same parent as out_dir for same-filesystem rename)
        staging = publish_root / f".staging-{s.subdomain}-{uuid.uuid4().hex}"
        staging.mkdir(parents=True, exist_ok=True)

        src = source_lang_of(s)
        from .content import parse_content

        posts = []
        if db is not None:
            try:
                from .blog import published_posts as _published_posts

                posts = _published_posts(db, s.id)
            except Exception:
                posts = []

        def _write_posts(staging_dir: Path) -> list:
            slugs = []
            for post in posts:
                slugs.append(post.slug)
                _atomic_write(staging_dir / f"post-{post.slug}.html",
                              render_post_page(s, post, lang=src, db=db))
                for lang in available_langs(s):
                    if lang != src:
                        _atomic_write(staging_dir / f"post-{post.slug}.{lang}.html",
                                      render_post_page(s, post, lang=lang, db=db))
            return slugs

        content = parse_content(s)
        if content:
            for page in content.get("pages") or []:
                base = "index" if page.get("slug") == "home" else page.get("slug")
                _atomic_write(staging / f"{base}.html",
                              render_site(s, lang=src, db=db, page_slug=page.get("slug")))
                for lang in available_langs(s):
                    if lang != src:
                        _atomic_write(staging / f"{base}.{lang}.html",
                                      render_site(s, lang=lang, db=db, page_slug=page.get("slug")))
            _write_seo_files(s, staging, content, _write_posts(staging))
        else:
            _atomic_write(staging / "index.html", render_site(s, lang=src, db=db))
            for lang in available_langs(s):
                if lang != src:
                    _atomic_write(staging / f"index.{lang}.html",
                                  render_site(s, lang=lang, db=db))
            _write_seo_files(s, staging, None, _write_posts(staging))

        # 4. Validate required output
        if not (staging / "index.html").exists():
            raise RuntimeError("rendering did not produce index.html")

        # 5. ATOMIC ACTIVATION
        if out_dir.exists():
            backup = publish_root / f".backup-{s.subdomain}-{uuid.uuid4().hex}"
            os.replace(out_dir, backup)
        os.replace(staging, out_dir)
        staging = None  # ownership transferred

        # 6. Remove backup
        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)
            backup = None

    except Exception:
        # 7. Restore previous version if activation failed
        if backup is not None and backup.exists() and not out_dir.exists():
            try:
                os.replace(backup, out_dir)
            except OSError:
                pass
        # Clean staging
        if staging is not None and staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        # Remove leftover backup
        if backup is not None and backup.exists():
            shutil.rmtree(backup, ignore_errors=True)
        raise
    finally:
        _release_publish_lock(s)


def remove_published(s: Site) -> None:
    """Remove generated files (unpublish/suspend, Wave 2.12)."""
    out_dir = Path(config.PUBLISH_DIR) / s.subdomain
    if not out_dir.exists():
        return
    for f in out_dir.glob("*.html"):
        try:
            f.unlink()
        except OSError:
            pass
    for name in ("sitemap.xml", "robots.txt"):
        try:
            (out_dir / name).unlink()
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
