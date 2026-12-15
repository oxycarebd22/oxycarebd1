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
        "products_soon": "Products coming soon.",
        "out_of_stock": "Out of stock",
        "order": "Order",
        "checkout": "Checkout",
        "blog": "Blog",
        "latest_posts": "Latest posts",
        "read_more": "Read more",
        "appointment": "Book an appointment",
        "waitlist": "Join the waitlist",
        "join_waitlist": "Join waitlist",
        "name": "Name",
        "email": "Email",
        "phone": "Phone",
        "preferred_at": "Preferred time",
        "message": "Message",
        "send_request": "Send request",
        "lead_thanks": "Thank you — we received your request.",
        "lead_error": "Could not send. Please check your details and try again.",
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
        "products_soon": "পণ্য শীঘ্রই আসছে।",
        "out_of_stock": "স্টক শেষ",
        "order": "Order করুন",
        "checkout": "Checkout করুন",
        "blog": "Blog",
        "latest_posts": "সর্বশেষ পোস্ট",
        "read_more": "আরও পড়ুন",
        "appointment": "Appointment বুক করুন",
        "waitlist": "Waitlist-এ যোগ দিন",
        "join_waitlist": "Waitlist-এ যোগ দিন",
        "name": "আপনার নাম",
        "email": "Email",
        "phone": "Phone নম্বর",
        "preferred_at": "পছন্দের সময়",
        "message": "বার্তা",
        "send_request": "Request পাঠান",
        "lead_thanks": "ধন্যবাদ — আপনার Request আমরা পেয়েছি।",
        "lead_error": "পাঠানো যায়নি। আপনার তথ্য দেখে আবার চেষ্টা করুন।",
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


def _logo_html(site, db=None, cache=None, theme=None):
    """Phase 4.6 customer-site logo: theme logo (content model) wins over the
    legacy `sites.logo_image_id`; alt text is always the site title/name."""
    e = html.escape
    url = ""
    logo_id = (theme or {}).get("logo_image_id") or getattr(site, "logo_image_id", None)
    if logo_id:
        url = _media_src(logo_id, db, cache if cache is not None else {})
    if not url:
        pub = getattr(site, "logo_public_id", None)
        if pub:
            url = f"/media/{pub}"
    if not url:
        return ""
    alt = (getattr(site, "title", None) or getattr(site, "name", None) or "")
    return (f'<div class="site-logo-wrap"><img class="site-logo" src="{e(url, quote=True)}" '
            f'alt="{e(alt, quote=True)}"></div>')


def _head(title_e, desc_e, color, lang, alts, og_image, extra_css=""):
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
.site-logo-wrap{{padding:14px 18px 0;max-width:860px;margin:0 auto}}
.site-logo{{max-height:56px;width:auto;max-width:240px;object-fit:contain;display:block}}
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
{extra_css}</style>"""


def _footer(site, lang, labels):
    switch = ""
    if len(available_langs(site)) > 1:
        switch = ' · <a href="?lang=en">English</a> · <a href="?lang=bn-mix">বাংলা</a>'
    return f"<footer>{html.escape(labels['powered'])}{switch}</footer>"


def _media_src(image_id, db, cache):
    if not image_id:
        return ""
    if image_id in cache:
        return cache[image_id]
    url = ""
    if db is not None:
        try:
            from .models import Media

            m = db.get(Media, image_id)
            if m is not None:
                url = f"/media/{getattr(m, 'public_id', None) or m.id}"
        except Exception:
            url = ""
    cache[image_id] = url
    return url


def _font_stack(key):
    if key == "noto":
        return '"Noto Sans Bengali","Inter","Hind Siliguri","Nirmala UI",system-ui,sans-serif'
    return '"Inter","Noto Sans Bengali","Hind Siliguri","Nirmala UI",system-ui,sans-serif'


def _hero_style_css(theme, brand):
    """Phase 4.5 hero treatments: presets differ beyond colour/radius/font."""
    style = theme.get("hero_style")
    if style == "dark":
        return ("header.hero{background:#0f172a}"
                "header.hero h1{text-transform:uppercase;letter-spacing:.02em}")
    if style == "minimal":
        return ("header.hero{background:#fff;color:#111827;"
                f"border-bottom:4px solid {brand}}}"
                "header.hero p{color:#374151}"
                f"header.hero .hero-btn{{background:{brand};color:#fff}}"
                "@media (prefers-color-scheme: dark){header.hero{background:#0b1220;color:#e5e7eb}"
                "header.hero p{color:#d1d5db}}")
    if style == "left":
        return ("header.hero{text-align:left}"
                "header.hero p{margin-left:0;margin-right:0}")
    return ""


def _theme_css(theme, brand):
    radius = {"sm": "8px", "md": "12px", "lg": "18px"}.get(theme.get("radius"), "12px")
    hf = _font_stack(theme.get("heading_font"))
    bf = _font_stack(theme.get("body_font"))
    return (
        "body{font-family:" + bf + "}"
        "h1,h2,h3{font-family:" + hf + "}"
        f".card,.item,.cta-band,section.card{{border-radius:{radius}}}"
        f"header.hero{{background:{brand}}}"
        + _hero_style_css(theme, brand)
        + ".site-logo-wrap{padding:14px 18px 0;max-width:860px;margin:0 auto}"
        ".site-logo{max-height:56px;width:auto;max-width:240px;object-fit:contain;display:block}"
        ".gal-open{border:0;background:none;padding:0;cursor:zoom-in;width:100%;font:inherit}"
        ".gal-open img{pointer-events:none}"
        ".gal-dialog{border:0;padding:0;background:transparent;max-width:min(92vw,1000px);position:relative}"
        ".gal-dialog img{max-width:100%;height:auto;display:block;border-radius:10px}"
        ".gal-dialog::backdrop{background:rgba(0,0,0,.82)}"
        ".gal-close{position:absolute;top:8px;right:8px;border:0;border-radius:999px;"
        "width:36px;height:36px;font-size:1.1rem;cursor:pointer;background:#fff;color:#111827}"
        ".hero--left{text-align:left}.hero--left p{margin:0}"
        ".sec-nav{display:flex;flex-wrap:wrap;gap:6px;margin:14px 0 0}"
        ".sec-nav a{display:inline-block;padding:6px 12px;border:1px solid #e5e7eb;border-radius:999px;"
        "background:#fff;color:#111827;text-decoration:none;font-weight:600;font-size:.9rem}"
        ".sec-nav a[aria-current='page']{background:#111827;color:#fff}"
        ".price{font-weight:700}"
        ".shop-add{border:0;cursor:pointer;font:inherit}"
        ".shop-variant{margin:6px 0;max-width:100%}"
        ".cart-bar{margin:16px 0}"
        ".shop-form label{display:block;margin:10px 0;font-weight:600}"
        ".shop-form input,.shop-form textarea,.shop-form select{width:100%;padding:8px;border:1px solid #cbd5e1;border-radius:8px;font:inherit;margin-top:4px}"
        "@media (prefers-color-scheme: dark){.shop-form input,.shop-form textarea,.shop-form select{background:#1f2937;color:#e5e7eb;border-color:#374151}}"
        ".lead-form label{display:block;margin:10px 0;font-weight:600}"
        ".lead-form input,.lead-form textarea{width:100%;padding:8px;border:1px solid #cbd5e1;border-radius:8px;font:inherit;margin-top:4px}"
        ".lead-hp{position:absolute;left:-9999px;width:1px;height:1px;opacity:0}"
        "@media (prefers-color-scheme: dark){.lead-form input,.lead-form textarea{background:#1f2937;color:#e5e7eb;border-color:#374151}}"
        ".oos{display:inline-block;background:#fee2e2;color:#991b1b;border-radius:999px;padding:2px 10px;font-size:.8rem;font-weight:700}"
        "@media (prefers-color-scheme: dark){.sec-nav a{background:#1f2937;color:#e5e7eb}}"
    )


def _products_html(ctx):
    db, site, labels, cache = ctx["db"], ctx["site"], ctx["labels"], ctx["cache"]
    if db is None:
        return ""
    from .models import Product, ProductVariant

    try:
        rows = (db.query(Product).filter(Product.site_id == site.id, Product.status == "active")
                .order_by(Product.sort_order, Product.id).all())
        by_product: dict = {}
        if rows:
            for v in (db.query(ProductVariant)
                      .filter(ProductVariant.product_id.in_([p.id for p in rows]))
                      .order_by(ProductVariant.sort_order, ProductVariant.id).all()):
                by_product.setdefault(v.product_id, []).append(v)
    except Exception:
        return ""
    e = html.escape
    out = []
    for pr in rows:
        vs = by_product.get(pr.id, [])
        im = _media_src(pr.image_media_id, db, cache)
        img_tag = f'<img class="hero-img" src="{e(im, quote=True)}" alt="">' if im else ""
        if vs:
            prices = [v.price_bdt if v.price_bdt is not None else pr.price_bdt for v in vs]
            lo, hi = min(prices), max(prices)
            price_txt = f"৳{lo:,}" if lo == hi else f"৳{lo:,} – ৳{hi:,}"
            in_stock = any(v.stock_qty is None or v.stock_qty > 0 for v in vs)
            opts = "".join(
                f'<option value="{v.id}" data-price="{v.price_bdt if v.price_bdt is not None else pr.price_bdt}">'
                f'{e(v.name)}</option>' for v in vs)
            select = f'<select class="shop-variant" data-product-id="{pr.id}" aria-label="Variant">{opts}</select>'
        else:
            price_txt = f"৳{pr.price_bdt:,}"
            in_stock = pr.stock_qty is None or pr.stock_qty > 0
            select = ""
        oos = ""
        if not in_stock:
            oos = f'<p><span class="oos">{e(labels.get("out_of_stock", "Out of stock"))}</span></p>'
        out.append(f'<article class="item" data-product-id="{pr.id}">{img_tag}<h3>{e(pr.name)}</h3>'
                   f'<p class="price">{price_txt}</p>{select}{oos}'
                   f'<p><button type="button" class="shop-add hero-btn hero-btn--accent" '
                   f'data-product-id="{pr.id}">{e(labels.get("order", "Order"))}</button></p></article>')
    return "".join(out)


def _ld_script(obj) -> str:
    import json as _json

    def one(o):
        payload = _json.dumps(o, ensure_ascii=False)
        payload = payload.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
        return '<script type="application/ld+json">' + payload + "</script>"

    if isinstance(obj, list):
        return "".join(one(o) for o in obj if o)
    return one(obj) if obj else ""


def _site_base_url(site) -> str:
    try:
        from . import config

        if getattr(config, "SITE_ROUTING", "path") == "subdomain":
            return f"{config.PUBLIC_SCHEME}://{site.subdomain}.{config.BASE_DOMAIN}/"
        return f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/site/{site.subdomain}/"
    except Exception:
        return ""


def _products_ld(db, site):
    if db is None:
        return None
    try:
        from .models import Product

        rows = (db.query(Product).filter(Product.site_id == site.id, Product.status == "active")
                .order_by(Product.sort_order, Product.id).all())
    except Exception:
        return None
    if not rows:
        return None
    items = []
    for i, pr in enumerate(rows, start=1):
        items.append({
            "@type": "Product", "position": i, "name": pr.name,
            "offers": {"@type": "Offer", "priceCurrency": "BDT", "price": pr.price_bdt,
                       "availability": ("https://schema.org/InStock" if (pr.stock_qty is None or pr.stock_qty > 0)
                                        else "https://schema.org/OutOfStock")},
        })
    return {"@context": "https://schema.org", "@type": "ItemList", "itemListElement": items}


def _blog_index_html(ctx, heading="") -> str:
    db, site, labels, cache = ctx["db"], ctx["site"], ctx["labels"], ctx["cache"]
    if db is None:
        return ""
    try:
        from .services.blog import excerpt as _excerpt
        from .services.blog import published_posts

        posts = published_posts(db, site.id)
    except Exception:
        return ""
    if not posts:
        return ""
    e = html.escape
    cards = []
    for p in posts:
        im = _media_src(p.cover_media_id, db, cache)
        img_tag = f'<img class="hero-img" src="{e(im, quote=True)}" alt="">' if im else ""
        cards.append(f'<article class="item">{img_tag}<h3><a href="post-{e(p.slug, quote=True)}.html">'
                     f'{e(p.title)}</a></h3><p>{e(_excerpt(p.body or ""))}</p>'
                     f'<p><a href="post-{e(p.slug, quote=True)}.html">{e(labels.get("read_more", "Read more"))}</a></p></article>')
    head_text = heading or labels.get("latest_posts", "Latest posts")
    return (f'<section class="card" id="blog" data-section="blog_list">'
            f'<h2>{e(head_text)}</h2><div class="grid">{"".join(cards)}</div></section>')


def _content_ld(site, content, page, db, ctx) -> list:
    base = _site_base_url(site)
    objs = [{"@context": "https://schema.org", "@type": "WebSite",
             "name": site.title or site.name or "", "url": base}]
    if site.template == "business" and page.get("slug") == "home":
        objs.append({"@context": "https://schema.org", "@type": "LocalBusiness",
                     "name": site.title or site.name or "",
                     "description": (site.hero_text or "")[:300], "url": base})
    if any(s.get("type") == "shop_grid" and s.get("visible", True) for s in (page.get("sections") or [])):
        pl = _products_ld(db, site)
        if pl:
            objs.append(pl)
    return objs


def _legacy_ld(site, lang, db, labels) -> list:
    base = _site_base_url(site)
    objs = [{"@context": "https://schema.org", "@type": "WebSite",
             "name": site.title or site.name or "", "url": base}]
    if site.template == "business":
        objs.append({"@context": "https://schema.org", "@type": "LocalBusiness",
                     "name": site.title or site.name or "",
                     "description": (site.hero_text or "")[:300], "url": base})
    if site.template == "shop" and db is not None:
        pl = _products_ld(db, site)
        if pl:
            objs.append(pl)
    return objs


def render_post_page(site, post, lang: str | None = None, db=None) -> str:
    template = site.template if site.template in TEMPLATES else "business"
    _t, _h, lang = resolve_content(site, lang)
    labels = _LABELS[lang]
    from .services.blog import excerpt as _excerpt
    from .services.content import parse_content as _pc

    content = _pc(site)
    theme = (content or {}).get("theme") or {}
    brand = _valid_color(theme.get("brand") or site.color)
    e = html.escape
    title_e = e(post.title or "")
    desc_e = e(_excerpt(post.body or "")[:160])
    og_image = _media_src(post.cover_media_id, db, {})
    head = _head(title_e, desc_e, brand, lang, available_langs(site), og_image,
                 extra_css=_theme_css(theme, brand) if theme else "")
    paras = "".join(f"<p>{e(part.strip())}</p>"
                    for part in re.split(r"\n\s*\n", post.body or "") if part.strip())
    cover = ""
    if og_image:
        cover = f'<img class="hero-img" src="{e(og_image, quote=True)}" alt="">'
    ld = _ld_script({
        "@context": "https://schema.org", "@type": "Article",
        "headline": post.title or "", "description": _excerpt(post.body or "")[:300],
        "datePublished": post.published_at.isoformat() if post.published_at else "",
        "author": {"@type": "Organization", "name": site.name or site.title or ""},
    })
    html_lang = "bn" if lang == "bn-mix" else lang
    style_attr = ' data-style="mix"' if lang == "bn-mix" else ""
    return (f'<!doctype html><html lang="{html_lang}"{style_attr}><head>{head}{ld}</head>'
            f'<body class="tpl-{template}" data-post="1"><main>'
            f'<p><a href="./">← {e(labels.get("blog", "Blog"))}</a></p>'
            f'<article><h1>{title_e}</h1>{cover}{paras}</article></main>'
            f'{_footer(site, lang, labels)}</body></html>')


def _lead_form_html(ctx, kind, p, sid):
    """Appointment/waitlist form (Phase 4.1/4.2). Posts via site-lead.js to
    /api/public/sites/<sub>/leads; the lead script tag is emitted once per page."""
    labels = ctx["labels"]
    e = html.escape
    sub = e(str(getattr(ctx["site"], "subdomain", "")), quote=True)
    heading_fallback = labels.get(kind, "")
    btn_fallback = labels.get("send_request" if kind == "appointment" else "join_waitlist", "")
    head = f"<h2>{e(p.get('heading') or heading_fallback)}</h2>" if (p.get("heading") or heading_fallback) else ""
    text = f"<p>{e(p.get('text') or '')}</p>" if p.get("text") else ""

    def field(label_key, input_name, input_type="text", required=False, rows=None, autocomplete=""):
        req = " required" if required else ""
        ac = f' autocomplete="{autocomplete}"' if autocomplete else ""
        if rows:
            control = f'<textarea name="{input_name}" rows="{rows}" maxlength="5000"{req}></textarea>'
        else:
            control = f'<input type="{input_type}" name="{input_name}" maxlength="120"{ac}{req}>'
        return f'<label>{e(labels.get(label_key, ""))}{control}</label>'

    fields = ""
    if kind == "appointment":
        fields += field("name", "name", required=True, autocomplete="name")
        fields += field("email", "email", "email", required=True, autocomplete="email")
        fields += field("phone", "phone", "tel", autocomplete="tel")
        fields += field("preferred_at", "preferred_at")
        fields += field("message", "message", rows=4)
    else:
        fields += field("name", "name", autocomplete="name")
        fields += field("email", "email", "email", required=True, autocomplete="email")
    button = e(p.get("button_label") or btn_fallback)
    script = ""
    if not ctx.get("lead_script"):
        ctx["lead_script"] = True
        script = '<script src="/assets/js/site-lead.js" defer></script>'
    return (
        f'<section class="card" id="{sid}" data-section="{kind}">{head}{text}'
        f'<form class="lead-form" data-lead-form data-kind="{kind}" data-subdomain="{sub}" '
        f'data-success="{e(labels.get("lead_thanks", ""), quote=True)}" '
        f'data-error="{e(labels.get("lead_error", ""), quote=True)}" method="post">'
        f'{fields}'
        '<input type="text" name="website" class="lead-hp" tabindex="-1" autocomplete="off" aria-hidden="true">'
        f'<button type="submit" class="hero-btn">{button}</button>'
        f'<p class="lead-status" role="status" aria-live="polite"></p></form>{script}</section>')


def _section_html(sec, ctx):
    stype = sec.get("type", "")
    p = sec.get("props") or {}
    labels, db, cache = ctx["labels"], ctx["db"], ctx["cache"]
    e = html.escape
    sid = e(str(sec.get("id") or ""), quote=True)

    def img(mid, alt=""):
        u = _media_src(mid, db, cache)
        return f'<img class="hero-img" src="{e(u, quote=True)}" alt="{e(alt, quote=True)}">' if u else ""

    if stype == "hero":
        cls = "hero hero--left" if p.get("align") == "left" else "hero"
        btn = ""
        if p.get("cta_label") and p.get("cta_href"):
            btn = f'<p><a class="hero-btn" href="{e(p["cta_href"], quote=True)}">{e(p["cta_label"])}</a></p>'
        return (f'<header class="{cls}" id="{sid}" data-section="hero">{img(p.get("image_id"))}'
                f'<h1>{e(p.get("title") or "")}</h1><p>{e(p.get("text") or "")}</p>{btn}</header>')
    if stype == "text":
        inner = f"<h2>{e(p.get('heading') or '')}</h2>" if p.get("heading") else ""
        return f'<section class="card" id="{sid}" data-section="text">{inner}<p>{e(p.get("body") or "")}</p></section>'
    if stype in ("cards", "gallery"):
        items_html = ""
        for it in p.get("items") or []:
            im = ""
            if stype == "gallery":
                _u = _media_src(it.get("image_id"), db, cache)
                if _u:
                    # Phase 4.3 remainder: click opens the native-dialog
                    # lightbox (emitted once per page by _render_content_site).
                    ctx["gallery_lightbox"] = True
                    _alt = it.get("title") or ""
                    im = (f'<button type="button" class="gal-open" data-full="{e(_u, quote=True)}" '
                          f'data-alt="{e(_alt, quote=True)}" aria-label="{e(_alt, quote=True)}">'
                          f'<img class="hero-img" src="{e(_u, quote=True)}" alt="{e(_alt, quote=True)}"></button>')
            items_html += (f'<article class="item">{im}<h3>{e(it.get("title") or "")}</h3>'
                           f'<p>{e(it.get("text") or "")}</p></article>')
        head = f"<h2>{e(p.get('heading') or '')}</h2>" if p.get("heading") else ""
        return f'<section id="{sid}" data-section="{stype}">{head}<div class="grid">{items_html}</div></section>'
    if stype == "chips":
        chips = "".join(f'<li class="chip chip--soft">{e(c)}</li>' for c in (p.get("items") or []))
        head = f"<h2>{e(p.get('heading') or '')}</h2>" if p.get("heading") else ""
        return (f'<section class="card" id="{sid}" data-section="chips">{head}'
                f'<ul class="chip-row" style="justify-content:flex-start">{chips}</ul></section>')
    if stype == "cta":
        btn = ""
        if p.get("button_label") and p.get("button_href"):
            btn = f'<p><a class="hero-btn" href="{e(p["button_href"], quote=True)}">{e(p["button_label"])}</a></p>'
        return (f'<section class="cta-band" id="{sid}" data-section="cta">'
                f'<h2>{e(p.get("heading") or "")}</h2><p>{e(p.get("text") or "")}</p>{btn}</section>')
    if stype == "contact":
        lines = "".join(f"<li>{e(x)}</li>" for x in (p.get("lines") or []))
        ul = f'<ul class="chip-row" style="justify-content:flex-start">{lines}</ul>' if lines else ""
        return (f'<section class="card" id="{sid}" data-section="contact">'
                f'<h2>{e(p.get("heading") or "")}</h2><p>{e(p.get("text") or "")}</p>{ul}</section>')
    if stype in ("appointment", "waitlist"):
        return _lead_form_html(ctx, stype, p, sid)
    if stype == "blog_list":
        return _blog_index_html(ctx, heading=p.get("heading") or "")
    if stype == "shop_grid":
        head = f"<h2>{e(p.get('heading') or '')}</h2>" if p.get("heading") else ""
        cards = _products_html(ctx)
        if not cards:
            soon = e(labels.get("products_soon", "Products coming soon."))
            return f'<section id="{sid}" data-section="shop_grid">{head}<p>{soon}</p></section>'
        sub = e(str(getattr(ctx["site"], "subdomain", "")), quote=True)
        cart = (f'<p class="cart-bar"><button type="button" class="shop-checkout hero-btn hero-btn--accent">'
                f'{e(labels.get("checkout", "Checkout"))}</button> <span class="shop-count" aria-live="polite"></span></p>'
                f'<script src="/assets/js/shop-cart.js" data-subdomain="{sub}" defer></script>')
        return f'<section id="{sid}" data-section="shop_grid">{head}<div class="grid">{cards}</div>{cart}</section>'
    return ""


def _render_content_site(site, content, lang, db=None, page_slug=None):
    template = site.template if site.template in TEMPLATES else "business"
    _t, _h, lang = resolve_content(site, lang)
    labels = _LABELS[lang]
    pages = content.get("pages") or []
    page = pages[0]
    for pg in pages:
        if pg.get("slug") == (page_slug or "home"):
            page = pg
            break
    theme = content.get("theme") or {}
    brand = _valid_color(theme.get("brand"))
    ctx = {"labels": labels, "db": db, "cache": {}, "site": site}
    nav = ""
    if len(pages) > 1:
        links = []
        for pg in pages:
            href = "./" if pg.get("slug") == "home" else f"{pg.get('slug')}.html"
            cur = ' aria-current="page"' if pg.get("slug") == page.get("slug") else ""
            links.append(f'<a href="{href}"{cur}>{html.escape(pg.get("title") or pg.get("slug") or "")}</a>')
        nav = '<nav class="sec-nav">' + "".join(links) + "</nav>"
    secs = "".join(_section_html(s, ctx) for s in (page.get("sections") or []) if s.get("visible", True))
    title_e = html.escape(page.get("meta_title") or page.get("title") or site.title or site.name or "")
    desc = page.get("meta_desc") or ""
    if not desc:
        for s in page.get("sections") or []:
            pp = s.get("props") or {}
            desc = pp.get("text") or pp.get("body") or ""
            if desc:
                break
    if not desc:
        desc = site.hero_text or labels["welcome"]
    desc_e = html.escape(desc[:160])
    og_image = _media_src(page.get("og_image_id"), db, ctx["cache"])
    if not og_image:
        for s in page.get("sections") or []:
            if s.get("type") == "hero" and (s.get("props") or {}).get("image_id"):
                og_image = _media_src(s["props"]["image_id"], db, ctx["cache"])
                if og_image:
                    break
    head = _head(title_e, desc_e, brand, lang, available_langs(site), og_image,
                 extra_css=_theme_css(theme, brand))
    ld = _ld_script(_content_ld(site, content, page, db, ctx))
    html_lang = "bn" if lang == "bn-mix" else lang
    style_attr = ' data-style="mix"' if lang == "bn-mix" else ""
    logo = _logo_html(site, db=db, cache=ctx["cache"], theme=theme)
    lightbox = ""
    if ctx.get("gallery_lightbox"):
        lightbox = ('<dialog class="gal-dialog" aria-label="Image preview">'
                    '<form method="dialog"><button class="gal-close" aria-label="Close">×</button></form>'
                    '<img alt=""></dialog>'
                    '<script src="/assets/js/gallery-lightbox.js" defer></script>')
    # The logo sits above the hero band: render it inside <main> top.
    return (f'<!doctype html><html lang="{html_lang}"{style_attr}><head>{head}{ld}</head>'
            f'<body class="tpl-{template}" data-content-model="v1">'
            f'{logo}<main>{nav}{secs}</main>{lightbox}{_footer(site, lang, labels)}</body></html>')


def render_site(site, lang: str | None = None, db=None, page_slug=None) -> str:
    """Content-model sites render pages/sections; legacy sites keep templates."""
    from .services.content import parse_content

    content = parse_content(site)
    if content:
        return _render_content_site(site, content, lang, db=db, page_slug=page_slug)
    return _render_legacy(site, lang, db=db)


def _render_legacy(site, lang: str | None = None, db=None) -> str:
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

    if db is not None:
        _blog = _blog_index_html({"db": db, "site": site, "labels": labels, "cache": {}}, heading="")
        if _blog:
            body = body.replace("</main>", _blog + "</main>", 1)
    ld = _ld_script(_legacy_ld(site, lang, db, labels))
    html_lang = "bn" if lang == "bn-mix" else lang
    style_attr = ' data-style="mix"' if lang == "bn-mix" else ""
    logo = _logo_html(site, db=db)
    return f"""<!doctype html><html lang="{html_lang}"{style_attr}><head>{head}{ld}</head><body class="tpl-{template}">{logo}{body}{_footer(site, lang, labels)}</body></html>"""
