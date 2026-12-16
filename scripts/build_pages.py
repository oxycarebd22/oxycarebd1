#!/usr/bin/env python3
"""Build the static GitHub Pages site from frontend/ into _site/.

GitHub Pages cannot run the FastAPI backend, so this exporter produces a
fully-linked static preview of the public site (landing, templates, about,
contact, legal pages, panel shell) that works under the project subpath
https://oxycarebd22.github.io/oxycarebd1/ :

- root-absolute links (/assets/..., /app, /contact, ...) are rewritten to
  relative links that resolve at any mount point;
- {{BASE_URL}} / company placeholders are filled (no invented contacts);
- the Banglish dictionary is inlined exactly like the server does;
- backend-dependent routes remain clearly identified by the full app shell,
  without injecting a banner into the shared static layout;
- a self-check fails the build if any emitted link/asset is dead.

Stdlib only. Usage: python scripts/build_pages.py [--out _site]
    [--base-url https://oxycarebd22.github.io/oxycarebd1]
"""
import argparse
import json
import os
import posixpath
import re
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
DEFAULT_BASE = "https://oxycarebd22.github.io/oxycarebd1"
TEMPLATE_PREVIEWS = (
    "business", "business-clinic", "portfolio", "portfolio-bold",
    "shop", "shop-fashion", "landing", "landing-waitlist",
)

ROUTE_MAP = {
    "": "index.html",
    "/": "index.html",
    "/landing": "index.html",
    "/app": "app/index.html",
    "/templates": "templates.html",
    "/about": "about.html",
    "/contact": "contact.html",
    "/terms": "terms.html",
    "/privacy": "privacy.html",
    "/refund": "refund.html",
    "/cookies": "cookies.html",
    "/styleguide": "styleguide.html",
}

ATTR_RE = re.compile(r'\b(href|src|action|poster)="(/(?!/)[^"]*)"')
SRCSET_RE = re.compile(r'\bsrcset="([^"]*)"')
CSS_URL_RE = re.compile(r"url\((['\"]?)(/(?!/)[^'\")]+)\1\)")
CSS_ASSET_RE = re.compile(r"url\(\s*(['\"]?)([^'\"\)]+)\1\s*\)")
JS_MODULE_RE = re.compile(
    r"""(?:\bimport\s+(?:[^;'"]*?\s+from\s+)?|\bexport\s+[^;'"]*?\s+from\s*)["']([^"']+)["']"""
    r"""|\bimport\s*\(\s*["']([^"']+)["']\s*\)"""
)


def rel_url(target_posix: str, page_dir: str) -> str:
    """Relative URL from a page directory (posix, '' = site root) to a site path."""
    rel = posixpath.relpath(target_posix, page_dir or ".")
    return rel


def map_route(url: str) -> tuple[str, str]:
    """Map a root-absolute URL to a _site posix path + preserved ?query/#frag."""
    frag = ""
    if "#" in url:
        url, frag = url.split("#", 1)
        frag = "#" + frag
    query = ""
    if "?" in url:
        url, query = url.split("?", 1)
        query = "?" + query
    if url in ROUTE_MAP:
        return ROUTE_MAP[url], query + frag
    path = url.lstrip("/")
    return path, query + frag


def rewrite_html(text: str, page_dir: str) -> str:
    def sub(m: re.Match[str]) -> str:
        target, suffix = map_route(m.group(2))
        return f'{m.group(1)}="{rel_url(target, page_dir)}{suffix}"'

    text = ATTR_RE.sub(sub, text)

    def sub_srcset(m: re.Match[str]) -> str:
        parts: list[str] = []
        for entry in m.group(1).split(","):
            entry = entry.strip()
            if entry.startswith("/") and not entry.startswith("//"):
                bits = entry.split(None, 1)
                target, suffix = map_route(bits[0])
                entry = rel_url(target, page_dir) + suffix
                if len(bits) > 1:
                    entry += " " + bits[1]
            parts.append(entry)
        return 'srcset="' + ", ".join(parts) + '"'

    return SRCSET_RE.sub(sub_srcset, text)


def rewrite_asset_text(text: str, file_dir: str) -> str:
    """Rewrite root-absolute asset URLs inside copied CSS relative to that file."""
    def sub(m: re.Match[str]) -> str:
        target = m.group(2).strip()
        if target.startswith(("http://", "https://", "//", "data:")):
            return m.group(0)
        target = target.lstrip("/")
        return f"url({m.group(1)}{rel_url(target, file_dir)}{m.group(1)})"

    text = CSS_ASSET_RE.sub(sub, text)
    return text


def fill_placeholders(text: str, base_url: str) -> str:
    from datetime import date

    text = (
        text.replace("{{BASE_URL}}", base_url)
        .replace("{{COMPANY_NAME}}", "OxyCare BD")
        .replace("{{COMPANY_ADDRESS}}", "")
        .replace("{{SUPPORT_EMAIL}}", "")
        .replace("{{SUPPORT_PHONE}}", "")
        .replace("{{YEAR}}", str(date.today().year))
    )
    # Mirror the server: hide anchors/rows whose env value is not configured.
    for token in ("SOCIAL_FACEBOOK", "SOCIAL_X", "SOCIAL_LINKEDIN", "SOCIAL_YOUTUBE", "SOCIAL_INSTAGRAM"):
        text = re.sub(r'<a[^>]*href="\{\{' + token + r'\}\}"[^>]*>.*?</a>', "", text, flags=re.DOTALL)
    for field in ("email", "phone", "address"):
        text = re.sub(
            r'<p[^>]*class="[^"]*company-field[^"]*"[^>]*data-field="' + field + r'"[^>]*>.*?</p>',
            "", text, flags=re.DOTALL)
    text = re.sub(r'<(span|p)[^>]*class="[^"]*lang-switch[^"]*"[^>]*>.*?</\1>', "", text, flags=re.DOTALL)
    return text


def inline_i18n(text: str, dictionary: dict[str, Any], english_dictionary: dict[str, Any]) -> str:
    payload = json.dumps(dictionary, ensure_ascii=False).replace("</", "<\\/")
    english_payload = json.dumps(english_dictionary, ensure_ascii=False).replace("</", "<\\/")
    script = (
        f'<script id="i18n-data" type="application/json">{payload}</script>'
        f'<script id="i18n-data-en" type="application/json">{english_payload}</script>'
    )
    if "<!--I18N_DATA-->" in text:
        return text.replace("<!--I18N_DATA-->", script, 1)
    if "</head>" in text:
        return text.replace("</head>", script + "</head>", 1)
    return text


def inject_static_preview(text: str, page_dir: str, panel_page: bool = False) -> str:
    asset_base = rel_url("assets", page_dir) + "/"
    flag = (
        '<script>window.OXY_STATIC_PREVIEW = true; '
        f'window.OXY_ASSET_BASE = {json.dumps(asset_base)};</script>'
    )
    text = text.replace("<body>", "<body>\n" + flag, 1)
    if panel_page:
        notice = (
            '<div class="alert alert-warning static-preview-notice" role="status" '
            'data-i18n="pages.github_pages_static_notice">This is a static preview. '
            'Sign-in, publishing, payments and contact submissions require the live backend. '
            'Do not enter credentials on this preview.</div>'
        )
        text = text.replace('<div id="auth-screen">', notice + '<div id="auth-screen">', 1)
    return text


def build_template_previews(out: Path) -> None:
    for template in TEMPLATE_PREVIEWS:
        image_dir = "../../../assets/img/templates/"
        page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
html, body {{ margin: 0; min-height: 100%; background: #fff; }}
picture, img {{ display: block; width: 100%; height: 100%; }}
img {{ object-fit: cover; object-position: top; }}
</style>
</head>
<body>
<picture>
<source media="(max-width: 560px)" srcset="{image_dir}{template}-mobile.webp">
<img src="{image_dir}{template}-desktop.webp" alt="{template.replace('-', ' ').title()} website template preview">
</picture>
</body>
</html>
"""
        target = out / "templates" / template / "preview" / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page, encoding="utf-8")


def self_check(out: Path) -> tuple[list[str], int]:
    dead: list[str] = []
    checked = 0
    for html in sorted(out.rglob("*.html")):
        text = html.read_text(encoding="utf-8", errors="ignore")
        urls = [m.group(1) for m in re.finditer(r'\b(?:href|src|action|poster)="([^"]*)"', text)]
        urls += [e.strip().split()[0] for m in SRCSET_RE.finditer(text)
                 for e in m.group(1).split(",") if e.strip()]
        page_dir = html.parent
        for url in urls:
            if url.startswith(("http://", "https://", "mailto:", "tel:", "#", "//", "data:")):
                continue
            checked += 1
            target = url.split("#", 1)[0].split("?", 1)[0]
            if not target:
                continue
            resolved = (page_dir / target)
            if resolved.is_dir():
                resolved = resolved / "index.html"
            if not resolved.exists():
                dead.append(f"{html.relative_to(out)} -> {url}")

    # Validate assets referenced from emitted CSS and JavaScript, not just HTML.
    for asset in sorted(out.rglob("*")):
        if not asset.is_file() or asset.suffix.lower() not in {".css", ".js", ".webmanifest"}:
            continue
        text = asset.read_text(encoding="utf-8", errors="ignore")
        urls: list[str] = []
        if asset.suffix.lower() == ".css":
            urls += [m.group(2).strip() for m in CSS_ASSET_RE.finditer(text)]
        if asset.suffix.lower() == ".webmanifest":
            manifest = json.loads(text)
            if manifest.get("start_url"):
                urls.append(manifest["start_url"])
            urls += [icon["src"] for icon in manifest.get("icons", []) if icon.get("src")]
        if asset.suffix.lower() == ".js":
            module_paths = [
                match.group(1) or match.group(2)
                for match in JS_MODULE_RE.finditer(text)
            ]
            for module_path in module_paths:
                if not module_path.startswith(("./", "../")):
                    continue
                checked += 1
                module_path = module_path.split("#", 1)[0].split("?", 1)[0]
                resolved = (asset.parent / module_path).resolve()
                try:
                    resolved.relative_to(out.resolve())
                except ValueError:
                    dead.append(f"{asset.relative_to(out)} -> {module_path} (outside build)")
                    continue
                if not resolved.is_file():
                    dead.append(f"{asset.relative_to(out)} -> {module_path}")
        for url in urls:
            if url.startswith(("http://", "https://", "//", "data:")):
                continue
            checked += 1
            target = url.split("#", 1)[0].split("?", 1)[0]
            resolved = (asset.parent / target)
            if not resolved.exists():
                dead.append(f"{asset.relative_to(out)} -> {url}")
    return dead, checked


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "_site"))
    ap.add_argument("--base-url", default=os.environ.get("PAGES_BASE_URL", DEFAULT_BASE))
    args = ap.parse_args()
    out = Path(args.out)
    base = args.base_url.rstrip("/")

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    # Assets (with /assets/ references rewritten per-file).
    src_assets = FRONTEND / "assets"
    for src in src_assets.rglob("*"):
        if src.is_dir():
            continue
        dst = out / "assets" / src.relative_to(src_assets)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix.lower() in {".css", ".js", ".webmanifest"}:
            text = src.read_text(encoding="utf-8", errors="ignore")
            file_dir = dst.parent.relative_to(out).as_posix()
            if src.suffix.lower() == ".webmanifest":
                manifest = json.loads(text)
                manifest["start_url"] = rel_url("app/index.html", file_dir)
                manifest["scope"] = "../"
                manifest["icons"] = [
                    dict(icon, src=rel_url(f"assets/{icon['src'].removeprefix('/assets/')}", file_dir))
                    for icon in manifest.get("icons", [])
                ]
                dst.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            else:
                dst.write_text(rewrite_asset_text(text, file_dir), encoding="utf-8")
        else:
            shutil.copy2(src, dst)

    dictionary = json.loads((src_assets / "i18n" / "bn-mix.json").read_text(encoding="utf-8"))
    english_dictionary = json.loads((src_assets / "i18n" / "en.json").read_text(encoding="utf-8"))

    pages = [
        (FRONTEND / "landing.html", out / "index.html"),
        (FRONTEND / "templates.html", out / "templates.html"),
        (FRONTEND / "index.html", out / "app" / "index.html"),
        (FRONTEND / "index.html", out / "app.html"),
    ]
    for name in ("about", "contact", "terms", "privacy", "refund", "cookies"):
        pages.append((FRONTEND / "pages" / f"{name}.html", out / f"{name}.html"))
    pages.append((FRONTEND / "pages" / "404.html", out / "404.html"))

    for src, dst in pages:
        text = src.read_text(encoding="utf-8")
        text = fill_placeholders(text, base)
        page_dir = dst.parent.relative_to(out).as_posix()
        if page_dir == ".":
            page_dir = ""
        text = inline_i18n(text, dictionary, english_dictionary)
        text = inject_static_preview(text, page_dir, panel_page=src == FRONTEND / "index.html")
        text = rewrite_html(text, page_dir)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(text, encoding="utf-8")

    build_template_previews(out)

    (out / ".nojekyll").write_text("", encoding="utf-8")
    (out / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nDisallow: /app/\nSitemap: {base}/sitemap.xml\n", encoding="utf-8")
    paths = ["/", "/templates.html", "/about.html", "/contact.html",
             "/terms.html", "/privacy.html", "/refund.html", "/cookies.html"]
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{base}{p}</loc></url>\n" for p in paths) + "</urlset>\n",
        encoding="utf-8")

    dead, checked = self_check(out)
    if dead:
        print(f"PAGES BUILD FAILED: {len(dead)} dead link(s)/asset(s):")
        for d in dead:
            print("  DEAD:", d)
        return 1
    total = sum(1 for _ in out.rglob("*") if _.is_file())
    print(f"Pages build OK: {total} files in {out} "
          f"(base {base}, {checked} local links checked, 0 dead)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
