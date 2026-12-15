import os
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


def write_published(s: Site, db: Session | None = None):
    """Atomically write every page file (source) + index.<lang>.html (Wave 2.12).

    Content-model sites (M1) write one file per page (`index.html` for the
    home page, `<slug>.html` for the rest); legacy sites write just index.
    Stale generated `*.html` files are cleared first so renamed/removed
    pages never linger.
    """
    _resolve_hero_public_id(s, db)
    out_dir = Path(config.PUBLISH_DIR) / s.subdomain
    out_dir.mkdir(parents=True, exist_ok=True)
    for stale in list(out_dir.glob("*.html")):
        try:
            stale.unlink()
        except OSError:
            pass
    for stale in (out_dir / "sitemap.xml", out_dir / "robots.txt"):
        try:
            stale.unlink()
        except OSError:
            pass
    src = source_lang_of(s)
    from .content import parse_content

    posts = []
    if db is not None:
        try:
            from .blog import published_posts as _published_posts

            posts = _published_posts(db, s.id)
        except Exception:
            posts = []

    def _write_posts() -> list:
        slugs = []
        for post in posts:
            slugs.append(post.slug)
            _atomic_write(out_dir / f"post-{post.slug}.html",
                          render_post_page(s, post, lang=src, db=db))
            for lang in available_langs(s):
                if lang != src:
                    _atomic_write(out_dir / f"post-{post.slug}.{lang}.html",
                                  render_post_page(s, post, lang=lang, db=db))
        return slugs

    content = parse_content(s)
    if content:
        for page in content.get("pages") or []:
            base = "index" if page.get("slug") == "home" else page.get("slug")
            _atomic_write(out_dir / f"{base}.html",
                          render_site(s, lang=src, db=db, page_slug=page.get("slug")))
            for lang in available_langs(s):
                if lang != src:
                    _atomic_write(out_dir / f"{base}.{lang}.html",
                                  render_site(s, lang=lang, db=db, page_slug=page.get("slug")))
        _write_seo_files(s, out_dir, content, _write_posts())
        return
    _atomic_write(out_dir / "index.html", render_site(s, lang=src, db=db))
    for lang in available_langs(s):
        if lang != src:
            _atomic_write(out_dir / f"index.{lang}.html", render_site(s, lang=lang, db=db))
    _write_seo_files(s, out_dir, None, _write_posts())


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
