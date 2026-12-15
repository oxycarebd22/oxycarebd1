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
        "why_us": "Why choose us",
        "featured": "Featured",
        "skills": "Skills",
        "categories": "Categories",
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
        "why_us": "কেন আমাদের বেছে নেবেন",
        "featured": "বাছাই করা সংগ্রহ",
        "skills": "দক্ষতা",
        "categories": "বিভাগসমূহ",
    },
}

# Starter card copy per template (structural template content in the visitor's
# language; the owner's own title/hero text always leads each section).
_STARTER = {
    "en": {
        "biz_services": [
            ("Personal consultation", "Tell us your goal and we will plan the next step together."),
            ("Reliable support", "Friendly help, quickly, when you need it."),
            ("Local expertise", "Service shaped around our local customers and community."),
        ],
        "biz_why": ["A clear, simple process", "Honest, local service", "Support you can reach"],
        "skills": ["Design", "Development", "Communication"],
        "shop_cards": [
            ("New arrivals", "Fresh picks, added with care for our customers."),
            ("Best sellers", "The favourites our customers come back for."),
            ("Special picks", "Hand-picked offers, while they last."),
        ],
        "landing_features": [
            ("Fast setup", "Ready to go in minutes — no complicated steps."),
            ("Works on every device", "Looks great on phone, tablet, and desktop."),
            ("Easy to manage", "Update your words anytime and publish again."),
        ],
    },
    "bn-mix": {
        "biz_services": [
            ("ব্যক্তিগত পরামর্শ", "আপনার লক্ষ্য বলুন, আমরা একসাথে পরের ধাপের পরিকল্পনা করব।"),
            ("নির্ভরযোগ্য সাপোর্ট", "দরকার হলে দ্রুত আর আন্তরিক সাহায্য পাবেন।"),
            ("স্থানীয় দক্ষতা", "আমাদের এলাকার গ্রাহকদের কথা ভেবে সাজানো সেবা।"),
        ],
        "biz_why": ["পরিষ্কার আর সহজ Process", "সৎ আর স্থানীয় সেবা", "সহজে পৌঁছানো যায় এমন Support"],
        "skills": ["Design", "Development", "যোগাযোগ"],
        "shop_cards": [
            ("নতুন সংগ্রহ", "গ্রাহকদের কথা ভেবে যত্নে বাছাই করা নতুন পণ্য।"),
            ("সবচেয়ে জনপ্রিয়", "গ্রাহকরা বারবার ফিরে আসে এমন পণ্য।"),
            ("বিশেষ বাছাই", "যতদিন আছে, বাছাই করা বিশেষ অফার।"),
        ],
        "landing_features": [
            ("দ্রুত শুরু", "কয়েক মিনিটেই তৈরি — জটিল ধাপ নেই।"),
            ("সব Device-এ চলে", "Phone, Tablet আর Desktop-এ সুন্দর দেখায়।"),
            ("সহজে পরিচালনা", "যেকোনো সময় লেখা বদলে আবার Publish করুন।"),
        ],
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
    favicon_color = color.replace("#", "%23")
    return f"""<meta charset="utf-8">
<title>{title_e}</title>
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><rect width='100' height='100' rx='20' fill='{favicon_color}'/></svg>">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{desc_e}">
<meta property="og:title" content="{title_e}">
<meta property="og:description" content="{desc_e}">
<meta property="og:type" content="website">
{og}
{alt_links}
<style>
:root{{color-scheme:light dark}}
*{{box-sizing:border-box}}body{{margin:0;font-family:"Inter","Noto Sans Bengali","Hind Siliguri","Nirmala UI",system-ui,sans-serif;line-height:1.6;font-size:15px;color:#111827;background:#fff}}
html[data-style="mix"] body{{line-height:1.7}}
@media (prefers-color-scheme: dark){{body{{background:#0b1220;color:#e5e7eb}}main section{{background:#111827}} .card{{background:#1f2937!important}}}}
header.hero{{background:{color};color:#fff;padding:44px 20px;text-align:center}}
header.hero h1{{margin:0 0 10px;font-size:1.9rem}}header.hero p{{max-width:560px;margin:0 auto;font-size:1rem}}
.hero-img{{max-width:100%;width:100%;max-height:280px;object-fit:cover;border-radius:10px;margin-top:18px}}
main{{max-width:860px;margin:0 auto;padding:24px 18px}}
section.card{{background:#f8fafc;border-radius:14px;padding:20px;margin:18px 0}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px}}
.item{{background:#fff;border:1px solid #e5e7eb;border-radius:10px;padding:16px}}
.cta-band{{background:{color};color:#fff;border-radius:14px;padding:24px;text-align:center;margin:18px 0}}
footer{{text-align:center;color:#6b7280;padding:20px 16px;font-size:.85rem}}
footer a{{color:inherit}}
.cat-badge{{display:inline-block;background:rgba(255,255,255,.22);border:1px solid rgba(255,255,255,.5);padding:4px 12px;border-radius:999px;font-size:.82rem;font-weight:700;margin-bottom:12px;text-transform:uppercase;letter-spacing:.06em}}
.hero-btn{{display:inline-block;background:#fff;color:#111827;font-weight:700;text-decoration:none;padding:10px 18px;border-radius:8px;margin-top:14px}}
.hero--portfolio{{text-align:left}}
.hero--portfolio .hero-img{{width:124px;height:124px;object-fit:cover;border-radius:50%;border:4px solid rgba(255,255,255,.6);margin:0 0 14px}}
.hero--landing{{padding:56px 20px}}
.chip-row{{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;margin:18px 0 0;padding:0;list-style:none}}
.hero--portfolio .chip-row{{justify-content:flex-start}}
.chip{{border:1px solid rgba(255,255,255,.55);background:rgba(255,255,255,.16);color:#fff;border-radius:999px;padding:5px 13px;font-size:.88rem;font-weight:600}}
.why-row{{display:flex;flex-wrap:wrap;gap:10px}}
.why-pill{{flex:1 1 160px;background:#fff;border:1px solid #e5e7eb;border-radius:999px;padding:9px 13px;font-weight:700;text-align:center}}
body.tpl-business .item{{border-top:4px solid #2563eb}}
body.tpl-portfolio .item{{border-top:4px solid #7c3aed}}
body.tpl-shop .item{{border-top:4px solid #059669}}
body.tpl-landing .item{{border-top:4px solid #ea580c}}
.chip--soft{{background:#ecfdf5;color:#065f46;border-color:#a7f3d0}}
.cat-badge--soft{{background:rgba(17,24,39,.13);border-color:rgba(17,24,39,.2);text-transform:none;letter-spacing:0}}
.hero-btn--accent{{background:#2563eb;color:#fff}}
@media (prefers-color-scheme: dark){{.why-pill{{background:#1f2937;border-color:#374151}}}}
@media (max-width:600px){{header.hero{{padding:32px 16px}}header.hero h1{{font-size:1.45rem}}main{{padding:18px 14px}}section.card{{padding:16px}}}}
@media (max-width:400px){{.grid{{grid-template-columns:1fr}}}}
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

    starter = _STARTER.get(lang, _STARTER["en"])

    def _grid(cards, with_badge=None):
        items = []
        for title_c, body_c in cards:
            badge = f'<p><span class="cat-badge cat-badge--soft">{html.escape(with_badge)}</span></p>' if with_badge else ""
            items.append(f'<article class="item">{badge}<h3>{html.escape(title_c)}</h3><p>{html.escape(body_c)}</p></article>')
        return '<div class="grid">' + "".join(items) + "</div>"

    if template == "business":
        svc_cards = "".join(
            f'<article class="item"><h3>{html.escape(t)}</h3><p>{html.escape(b)}</p></article>'
            for t, b in starter["biz_services"]
        )
        why_pills = "".join(f'<span class="why-pill">{html.escape(w)}</span>' for w in starter["biz_why"])
        body = f"""
<header class="hero" id="top" data-template="business"><h1>{title_e}</h1><p>{hero_e}</p>{img}
<p><a class="hero-btn" href="#contact">{html.escape(labels['cta'])}</a></p></header>
<main>
<section class="card" id="services"><h2>{html.escape(labels['services'])}</h2><p>{hero_e}</p>
<div class="grid">{svc_cards}</div></section>
<section class="card" id="why"><h2>{html.escape(labels['why_us'])}</h2><div class="why-row">{why_pills}</div></section>
<section class="card" id="about"><h2>{html.escape(labels['about'])}</h2><p>{desc_e}</p></section>
<section class="cta-band" id="contact"><h2>{html.escape(labels['contact'])}</h2><p>{hero_e}</p>
<p><a class="hero-btn" href="#top">{html.escape(labels['cta'])}</a></p></section>
</main>"""
    elif template == "portfolio":
        skill_chips = "".join(f'<li class="chip">{html.escape(s)}</li>' for s in starter["skills"])
        body = f"""
<header class="hero hero--portfolio" data-template="portfolio">{img}<h1>{title_e}</h1><p>{hero_e}</p>
<ul class="chip-row">{skill_chips}</ul>
<p><a class="hero-btn" href="#projects">{html.escape(labels['projects'])}</a></p></header>
<main>
<section class="card" id="about"><h2>{html.escape(labels['about'])}</h2><p>{desc_e}</p></section>
<section id="projects"><h2>{html.escape(labels['projects'])}</h2>
<div class="grid"><article class="item"><h3>{title_e}</h3><p>{hero_e}</p></article>
<article class="item"><h3>{html.escape(labels['about'])}</h3><p>{hero_e}</p></article>
<article class="item"><h3>{html.escape(labels['skills'])}</h3><p>{desc_e}</p></article></div></section>
<section class="card" id="contact"><h2>{html.escape(labels['contact'])}</h2><p>{desc_e}</p>
<p><a class="hero-btn hero-btn--accent" href="#projects">{html.escape(labels['projects'])}</a></p></section>
</main>"""
    elif template == "shop":
        # NOTE: no product/order backend exists for published shops — this layout is a
        # storefront presentation only (featured cards + contact CTA), never a checkout.
        cat_chips = "".join(
            f'<li class="chip chip--soft">{html.escape(t)}</li>'
            for t, _b in starter["shop_cards"]
        )
        body = f"""
<header class="hero" data-template="shop"><span class="cat-badge">{html.escape(labels['featured'])}</span><h1>{title_e}</h1><p>{hero_e}</p>{img}
<p><a class="hero-btn" href="#featured">{html.escape(labels['cta'])}</a></p></header>
<main>
<section class="card" id="categories"><h2>{html.escape(labels['categories'])}</h2><p>{hero_e}</p>
<ul class="chip-row" style="justify-content:flex-start">{cat_chips}</ul></section>
<section id="featured"><h2>{html.escape(labels['featured'])}</h2>
{_grid(starter["shop_cards"], with_badge=labels["featured"])}</section>
<section class="cta-band" id="cta"><h2>{html.escape(labels['cta'])}</h2><p>{hero_e}</p>
<p><a class="hero-btn" href="#contact">{html.escape(labels['contact'])}</a></p></section>
<section class="card" id="contact"><h2>{html.escape(labels['contact'])}</h2><p>{desc_e}</p></section>
</main>"""
    else:  # landing
        body = f"""
<header class="hero hero--landing" data-template="landing"><h1>{title_e}</h1><p>{hero_e}</p>{img}
<p><a class="hero-btn" href="#start">{html.escape(labels['cta'])}</a></p></header>
<main>
<section class="card" id="features"><h2>{html.escape(labels['features'])}</h2><p>{hero_e}</p>
{_grid(starter["landing_features"])}</section>
<section class="card" id="about"><h2>{html.escape(labels['about'])}</h2><p>{desc_e}</p></section>
<section class="cta-band" id="start"><h2>{html.escape(labels['cta'])}</h2><p>{hero_e}</p>
<p><a class="hero-btn" href="#features">{html.escape(labels['features'])}</a></p></section>
</main>"""

    html_lang = "bn" if lang == "bn-mix" else lang
    style_attr = ' data-style="mix"' if lang == "bn-mix" else ""
    return f"""<!doctype html><html lang="{html_lang}"{style_attr}><head>{head}</head><body class="tpl-{template}">{body}{_footer(site, lang, labels)}</body></html>"""
