"""Generated customer-site renderer: four distinct, self-contained templates."""
import html
import json
import re

TEMPLATES = {"business", "portfolio", "shop", "landing"}

_LABELS = {
    "en": {
        "about": "About",
        "services": "Services",
        "projects": "Projects",
        "features": "Features",
        "contact": "Get in touch",
        "cta": "Get started today",
        "powered": "Powered by OxyCare BD",
        "welcome": "Welcome to our website.",
    },
    "bn-mix": {
        "about": "আমাদের সম্পর্কে",
        "services": "আমাদের সেবা",
        "projects": "আমার কাজগুলো",
        "features": "Features",
        "contact": "যোগাযোগ করুন",
        "cta": "আজই শুরু করুন",
        "powered": "OxyCare BD দিয়ে তৈরি",
        "welcome": "আমাদের Website-এ স্বাগতম।",
    },
}


def parse_translations(site) -> dict:
    raw = getattr(site, "translations", None) or "{}"
    if isinstance(raw, dict):
        return raw
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _norm_lang(lang) -> str:
    v = (lang or "").strip().lower()
    if v in ("bn", "bn-mix", "bn-bd", "bn-in"):
        return "bn-mix"
    return "en" if v == "en" else v


def source_lang_of(site) -> str:
    lang = _norm_lang(getattr(site, "source_lang", None) or "en")
    return lang if lang in ("en", "bn-mix") else "en"


def available_langs(site) -> list:
    """Source language first, then any translated version with real content."""
    src = source_lang_of(site)
    langs = [src]
    trans = parse_translations(site)
    for raw_lang, entry in trans.items():
        lang = _norm_lang(raw_lang)
        if lang in ("en", "bn-mix") and lang != src and lang not in langs and isinstance(entry, dict):
            if (entry.get("title") or "").strip() or (entry.get("hero_text") or "").strip():
                langs.append(lang)
    return langs


def resolve_content(site, lang: str | None = None):
    src = source_lang_of(site)
    lang = _norm_lang(lang) if lang else src
    if lang not in ("en", "bn-mix"):
        lang = src
    labels = _LABELS[lang]
    if lang != src:
        trans = parse_translations(site)
        entry = trans.get(lang) or trans.get("bn") or trans.get("en") or {}
        title = (entry.get("title") or "").strip() or (site.title or site.name or "")
        hero = (entry.get("hero_text") or "").strip() or (site.hero_text or labels["welcome"])
        return title, hero, lang
    title = site.title or site.name or ""
    hero = site.hero_text or labels["welcome"]
    return title, hero, src


def _valid_color(color) -> str:
    return color if re.fullmatch(r"#[0-9a-fA-F]{6}", color or "") else "#2563eb"


def _img(site) -> str:
    pub = getattr(site, "hero_public_id", None) or getattr(site, "hero_image_id", None)
    if pub:
        return f'<img class="hero-img" src="/media/{pub}" alt="">'
    return ""


def _head(title_e, desc_e, color, lang, alts, og_image):
    alt_links = "\n".join(
        f'<link rel="alternate" hreflang="{l}" href="?lang={l}">' for l in alts
    )
    og = f'<meta property="og:image" content="{og_image}">' if og_image else ""
    return f"""<meta charset="utf-8">
<title>{title_e}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{desc_e}">
<meta property="og:title" content="{title_e}">
<meta property="og:description" content="{desc_e}">
<meta property="og:type" content="website">
{og}
{alt_links}
<style>
:root{{color-scheme:light dark}}
*{{box-sizing:border-box}}body{{margin:0;font-family:"Inter","Noto Sans Bengali","Hind Siliguri","Nirmala UI",system-ui,sans-serif;line-height:1.6;color:#111827;background:#fff}}
html[data-style="mix"] body{{line-height:1.7}}
@media (prefers-color-scheme: dark){{body{{background:#0b1220;color:#e5e7eb}}main section{{background:#111827}} .card{{background:#1f2937!important}}}}
header.hero{{background:{color};color:#fff;padding:64px 24px;text-align:center}}
header.hero h1{{margin:0 0 12px;font-size:2.2rem}}header.hero p{{max-width:640px;margin:0 auto;font-size:1.1rem}}
.hero-img{{max-width:100%;height:auto;border-radius:12px;margin-top:24px}}
main{{max-width:920px;margin:0 auto;padding:32px 24px}}
section.card{{background:#f8fafc;border-radius:16px;padding:28px;margin:24px 0}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}}
.item{{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:20px}}
.cta-band{{background:{color};color:#fff;border-radius:16px;padding:32px;text-align:center;margin:24px 0}}
footer{{text-align:center;color:#6b7280;padding:28px 16px;font-size:.9rem}}
footer a{{color:inherit}}
@media (max-width:600px){{header.hero{{padding:40px 16px}}header.hero h1{{font-size:1.6rem}}}}
</style>"""


def _footer(site, lang, labels):
    switch = ""
    if len(available_langs(site)) > 1:
        switch = ' · <a href="?lang=en">English</a> · <a href="?lang=bn-mix">বাংলা</a>'
    return f"<footer>{html.escape(labels['powered'])}{switch}</footer>"


def render_site(site, lang: str | None = None) -> str:
    template = site.template if site.template in TEMPLATES else "business"
    title, hero, lang = resolve_content(site, lang)
    labels = _LABELS[lang]
    color = _valid_color(site.color)
    title_e = html.escape(title)
    hero_e = html.escape(hero)
    desc_e = html.escape(hero[:160])
    _pub = getattr(site, "hero_public_id", None) or getattr(site, "hero_image_id", None)
    og_image = f"/media/{_pub}" if _pub else ""
    head = _head(title_e, desc_e, color, lang, available_langs(site), og_image)
    img = _img(site)

    if template == "business":
        body = f"""
<header class="hero" data-template="business"><h1>{title_e}</h1><p>{hero_e}</p>{img}</header>
<main>
<section class="card" id="services"><h2>{html.escape(labels['services'])}</h2><p>{hero_e}</p></section>
<section class="card" id="about"><h2>{html.escape(labels['about'])}</h2><p>{desc_e}</p></section>
<section class="card" id="contact"><h2>{html.escape(labels['contact'])}</h2><p>{desc_e}</p></section>
</main>"""
    elif template == "portfolio":
        body = f"""
<header class="hero" data-template="portfolio"><h1>{title_e}</h1><p>{hero_e}</p></header>
<main>
<section id="projects"><h2>{html.escape(labels['projects'])}</h2>
<div class="grid"><article class="item">{img}<h3>{title_e}</h3><p>{hero_e}</p></article>
<article class="item"><h3>{html.escape(labels['about'])}</h3><p>{hero_e}</p></article></div></section>
<section class="card" id="about"><h2>{html.escape(labels['about'])}</h2><p>{desc_e}</p></section>
</main>"""
    elif template == "shop":
        body = f"""
<header class="hero" data-template="shop"><h1>{title_e}</h1><p>{hero_e}</p>{img}</header>
<main>
<section id="features"><h2>{html.escape(labels['features'])}</h2>
<div class="grid">
<article class="item"><h3>{html.escape(labels['features'])} 1</h3><p>{hero_e}</p></article>
<article class="item"><h3>{html.escape(labels['features'])} 2</h3><p>{hero_e}</p></article>
<article class="item"><h3>{html.escape(labels['features'])} 3</h3><p>{desc_e}</p></article>
</div></section>
<section class="cta-band" id="cta"><h2>{html.escape(labels['cta'])}</h2><p>{hero_e}</p></section>
</main>"""
    else:  # landing
        body = f"""
<header class="hero" data-template="landing"><h1>{title_e}</h1><p>{hero_e}</p>{img}
<p><strong>{html.escape(labels['cta'])}</strong></p></header>
<main><section class="card" id="about"><h2>{html.escape(labels['about'])}</h2><p>{desc_e}</p></section></main>"""

    html_lang = "bn" if lang == "bn-mix" else lang
    style_attr = ' data-style="mix"' if lang == "bn-mix" else ""
    return f"""<!doctype html><html lang="{html_lang}"{style_attr}><head>{head}</head><body>{body}{_footer(site, lang, labels)}</body></html>"""
