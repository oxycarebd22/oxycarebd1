"""Content Model v2 (M1): pages + sections + theme stored as JSON.

The canonical shape (validated + normalized by `validate_content`):

    {
      "v": 1,
      "theme": {"brand": "#rrggbb", "heading_font": "inter|noto",
                "body_font": "inter|noto", "radius": "sm|md|lg"},
      "pages": [
        {"slug": "home", "title": "Home", "sections": [
          {"id": "sec1", "type": "hero", "visible": true, "props": {...}}
        ]}
      ]
    }

Design rules (docs/implementation/ARCHITECTURE_GAP_REPORT.md §2):
- first page slug is always "home" and renders as index.html;
- every user string is length-capped here and HTML-escaped in render.py;
- images are referenced by media id; ownership is checked at save time;
- legacy sites without content keep the fixed-template render path.
"""
import json
import re

from fastapi import HTTPException

# --- shared chrome copy (moved from render.py; render.py imports these) ---
LABELS = {
    "en": {
        "about": "About", "services": "Services", "projects": "Projects",
        "features": "Features", "contact": "Get in touch", "cta": "Get started today",
        "powered": "Powered by OxyCare BD", "welcome": "Welcome to our website.",
        "why_us": "Why choose us", "featured": "Featured", "skills": "Skills",
        "categories": "Categories", "products_soon": "Products coming soon.",
        "out_of_stock": "Out of stock", "order": "Order", "checkout": "Checkout",
        "blog": "Blog", "latest_posts": "Latest posts", "read_more": "Read more",
        "appointment": "Book an appointment", "waitlist": "Join the waitlist",
        "join_waitlist": "Join waitlist", "name": "Name", "email": "Email",
        "phone": "Phone", "preferred_at": "Preferred time", "message": "Message",
        "send_request": "Send request",
        "lead_thanks": "Thank you — we received your request.",
        "lead_error": "Could not send. Please check your details and try again.",
    },
    "bn-mix": {
        "about": "আমাদের সম্পর্কে", "services": "আমাদের সেবা", "projects": "আমার কাজগুলো",
        "features": "Features", "contact": "যোগাযোগ করুন", "cta": "আজই শুরু করুন",
        "powered": "OxyCare BD দিয়ে তৈরি", "welcome": "আমাদের Website-এ স্বাগতম।",
        "why_us": "কেন আমাদের বেছে নেবেন", "featured": "বাছাই করা সংগ্রহ", "skills": "দক্ষতা",
        "categories": "বিভাগসমূহ", "products_soon": "পণ্য শীঘ্রই আসছে।",
        "out_of_stock": "স্টক শেষ", "order": "Order করুন", "checkout": "Checkout করুন",
        "blog": "Blog", "latest_posts": "সর্বশেষ পোস্ট", "read_more": "আরও পড়ুন",
        "appointment": "Appointment বুক করুন", "waitlist": "Waitlist-এ যোগ দিন",
        "join_waitlist": "Waitlist-এ যোগ দিন", "name": "আপনার নাম", "email": "Email",
        "phone": "Phone নম্বর", "preferred_at": "পছন্দের সময়", "message": "বার্তা",
        "send_request": "Request পাঠান",
        "lead_thanks": "ধন্যবাদ — আপনার Request আমরা পেয়েছি।",
        "lead_error": "পাঠানো যায়নি। আপনার তথ্য দেখে আবার চেষ্টা করুন।",
    },
}

STARTER = {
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

# --- limits ---
MAX_PAGES = 5
MAX_SECTIONS = 12
MAX_ITEMS = 6
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
FONTS = {"inter", "noto"}
RADII = {"sm", "md", "lg"}
# Phase 4.5 hero treatments (rendered as CSS in render._theme_css):
# classic = brand band; left = brand band, left aligned; dark = near-black
# band with uppercase title; minimal = white band with brand rule.
HERO_STYLES = {"classic", "left", "dark", "minimal"}
_HREF_RE = re.compile(r"^(#.{0,39}|https?://\S{1,290}|mailto:\S{1,290}|tel:\S{1,290}|/[a-z0-9-]{1,40})$")


def _bad(detail: str):
    raise HTTPException(422, f"Invalid content: {detail}")


def _s(value, field: str, cap: int) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        _bad(f"{field} must be text")
    return value[:cap]


def _href(value, field: str) -> str:
    v = (value or "").strip()
    if v and not _HREF_RE.match(v):
        _bad(f"{field} must be an anchor (#…), a page path (/…), or http(s)/mailto/tel link")
    return v[:300]


def _image_id(value, field: str, seen: set) -> int | None:
    if value in (None, "", 0):
        return None
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        _bad(f"{field} must be a media id")
    seen.add(value)
    return value


# --- section registry: type -> prop normalizer (single source for API + UI) ---
def _p_hero(p: dict, seen: set) -> dict:
    align = p.get("align") or "center"
    if align not in ("center", "left"):
        _bad("hero align must be center or left")
    return {"title": _s(p.get("title"), "hero title", 200),
            "text": _s(p.get("text"), "hero text", 400),
            "image_id": _image_id(p.get("image_id"), "hero image", seen),
            "align": align,
            "cta_label": _s(p.get("cta_label"), "hero button label", 60),
            "cta_href": _href(p.get("cta_href"), "hero button link")}


def _p_text(p: dict, seen: set) -> dict:
    return {"heading": _s(p.get("heading"), "heading", 200),
            "body": _s(p.get("body"), "body", 5000)}


def _p_cards(p: dict, seen: set) -> dict:
    items = []
    for it in (p.get("items") or [])[:MAX_ITEMS]:
        if not isinstance(it, dict):
            _bad("card items must be objects")
        items.append({"title": _s(it.get("title"), "card title", 200),
                      "text": _s(it.get("text"), "card text", 300)})
    return {"heading": _s(p.get("heading"), "cards heading", 200), "items": items}


def _p_chips(p: dict, seen: set) -> dict:
    items = []
    for it in (p.get("items") or [])[:MAX_ITEMS + 2]:
        items.append(_s(it, "chip", 60))
    return {"heading": _s(p.get("heading"), "chips heading", 200), "items": items}


def _p_gallery(p: dict, seen: set) -> dict:
    items = []
    for it in (p.get("items") or [])[:MAX_ITEMS]:
        if not isinstance(it, dict):
            _bad("gallery items must be objects")
        items.append({"title": _s(it.get("title"), "gallery title", 200),
                      "text": _s(it.get("text"), "gallery text", 300),
                      "image_id": _image_id(it.get("image_id"), "gallery image", seen)})
    return {"heading": _s(p.get("heading"), "gallery heading", 200), "items": items}


def _p_cta(p: dict, seen: set) -> dict:
    return {"heading": _s(p.get("heading"), "cta heading", 200),
            "text": _s(p.get("text"), "cta text", 400),
            "button_label": _s(p.get("button_label"), "cta button label", 60),
            "button_href": _href(p.get("button_href"), "cta button link")}


def _p_contact(p: dict, seen: set) -> dict:
    lines = []
    for it in (p.get("lines") or [])[:4]:
        lines.append(_s(it, "contact line", 120))
    return {"heading": _s(p.get("heading"), "contact heading", 200),
            "text": _s(p.get("text"), "contact text", 1000), "lines": lines}


def _p_shop_grid(p: dict, seen: set) -> dict:
    return {"heading": _s(p.get("heading"), "products heading", 200)}


def _p_blog_list(p: dict, seen: set) -> dict:
    return {"heading": _s(p.get("heading"), "blog heading", 200)}


def _p_lead_form(p: dict, seen: set) -> dict:
    """Appointment/waitlist forms: display copy only; fields are fixed in render."""
    return {"heading": _s(p.get("heading"), "form heading", 200),
            "text": _s(p.get("text"), "form text", 400),
            "button_label": _s(p.get("button_label"), "form button label", 60)}


SECTION_TYPES = {
    "hero": _p_hero,
    "text": _p_text,
    "cards": _p_cards,
    "chips": _p_chips,
    "gallery": _p_gallery,
    "cta": _p_cta,
    "contact": _p_contact,
    "shop_grid": _p_shop_grid,
    "blog_list": _p_blog_list,
    "appointment": _p_lead_form,
    "waitlist": _p_lead_form,
}

# Editor-facing schema (mirrors the normalizers; served via API for the UI).
SECTION_SCHEMA = {
    "hero": [
        {"key": "title", "kind": "text", "cap": 200},
        {"key": "text", "kind": "textarea", "cap": 400},
        {"key": "image_id", "kind": "media"},
        {"key": "align", "kind": "select", "options": ["center", "left"]},
        {"key": "cta_label", "kind": "text", "cap": 60},
        {"key": "cta_href", "kind": "text", "cap": 300},
    ],
    "text": [
        {"key": "heading", "kind": "text", "cap": 200},
        {"key": "body", "kind": "textarea", "cap": 5000},
    ],
    "cards": [
        {"key": "heading", "kind": "text", "cap": 200},
        {"key": "items", "kind": "items", "item": {"title": "text", "text": "textarea"}, "max": 6},
    ],
    "chips": [
        {"key": "heading", "kind": "text", "cap": 200},
        {"key": "items", "kind": "strings", "max": 8},
    ],
    "gallery": [
        {"key": "heading", "kind": "text", "cap": 200},
        {"key": "items", "kind": "items", "item": {"title": "text", "text": "textarea", "image_id": "media"}, "max": 6},
    ],
    "cta": [
        {"key": "heading", "kind": "text", "cap": 200},
        {"key": "text", "kind": "textarea", "cap": 400},
        {"key": "button_label", "kind": "text", "cap": 60},
        {"key": "button_href", "kind": "text", "cap": 300},
    ],
    "contact": [
        {"key": "heading", "kind": "text", "cap": 200},
        {"key": "text", "kind": "textarea", "cap": 1000},
        {"key": "lines", "kind": "strings", "max": 4},
    ],
    "shop_grid": [
        {"key": "heading", "kind": "text", "cap": 200},
    ],
    "blog_list": [
        {"key": "heading", "kind": "text", "cap": 200},
    ],
    "appointment": [
        {"key": "heading", "kind": "text", "cap": 200},
        {"key": "text", "kind": "textarea", "cap": 400},
        {"key": "button_label", "kind": "text", "cap": 60},
    ],
    "waitlist": [
        {"key": "heading", "kind": "text", "cap": 200},
        {"key": "text", "kind": "textarea", "cap": 400},
        {"key": "button_label", "kind": "text", "cap": 60},
    ],
}


def parse_content(site) -> dict | None:
    """Live content column -> normalized dict, or None for legacy sites."""
    raw = getattr(site, "content", None) or "{}"
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
    except Exception:
        return None
    if not isinstance(data, dict) or not data.get("pages"):
        return None
    return data


def validate_content(data, db=None, user=None) -> dict:
    """Structural validation + image ownership. Returns the normalized dict."""
    if data is None:
        _bad("expected an object")
    if not isinstance(data, dict):
        _bad("expected an object")

    theme_in = data.get("theme") or {}
    if not isinstance(theme_in, dict):
        _bad("theme must be an object")
    brand = theme_in.get("brand") or "#2563eb"
    if not COLOR_RE.match(brand):
        _bad("theme.brand must be like #2563eb")
    heading_font = theme_in.get("heading_font") or "inter"
    body_font = theme_in.get("body_font") or "inter"
    radius = theme_in.get("radius") or "md"
    hero_style = theme_in.get("hero_style") or "classic"
    if heading_font not in FONTS or body_font not in FONTS:
        _bad("theme fonts must be inter or noto")
    if radius not in RADII:
        _bad("theme.radius must be sm, md or lg")
    if hero_style not in HERO_STYLES:
        _bad("theme.hero_style must be classic, left, dark or minimal")
    theme = {"brand": brand, "heading_font": heading_font,
             "body_font": body_font, "radius": radius, "hero_style": hero_style,
             "logo_image_id": None}  # filled below (needs the seen-images set)

    pages_in = data.get("pages")
    if not isinstance(pages_in, list) or not pages_in:
        _bad("pages must be a non-empty list")
    if len(pages_in) > MAX_PAGES:
        _bad(f"max {MAX_PAGES} pages")
    seen_images: set = set()
    # Phase 4.6: site logo rides the theme; ownership is checked with the
    # other section images below.
    theme["logo_image_id"] = _image_id(theme_in.get("logo_image_id"), "site logo", seen_images)
    pages, slugs = [], set()
    for i, page in enumerate(pages_in):
        if not isinstance(page, dict):
            _bad("each page must be an object")
        slug = (page.get("slug") or "").strip()
        if not SLUG_RE.match(slug):
            _bad(f"page slug '{slug}' must be lowercase letters, digits, dashes")
        if i == 0 and slug != "home":
            _bad("first page slug must be home")
        if slug in slugs:
            _bad(f"duplicate page slug '{slug}'")
        # Reserved slugs that would conflict with system output files:
        # "index" overwrites the homepage (index.html); "post-*" collides
        # with blog post output (post-<slug>.html).
        if slug == "index":
            _bad("page slug 'index' is reserved (homepage filename)")
        if slug.startswith("post-"):
            _bad(f"page slug '{slug}' is reserved (blog post namespace)")
        slugs.add(slug)
        secs_in = page.get("sections") or []
        if not isinstance(secs_in, list) or len(secs_in) > MAX_SECTIONS:
            _bad(f"page '{slug}' needs 0-{MAX_SECTIONS} sections")
        sections = []
        for j, sec in enumerate(secs_in, start=1):
            if not isinstance(sec, dict) or sec.get("type") not in SECTION_TYPES:
                _bad(f"unknown section type on page '{slug}'")
            props = SECTION_TYPES[sec["type"]](sec.get("props") or {}, seen_images)
            sections.append({"id": f"sec{j}", "type": sec["type"],
                             "visible": bool(sec.get("visible", True)), "props": props})
        pages.append({"slug": slug, "title": _s(page.get("title"), "page title", 120),
                      "meta_title": _s(page.get("meta_title"), "page meta title", 160),
                      "meta_desc": _s(page.get("meta_desc"), "page meta description", 320),
                      "og_image_id": _image_id(page.get("og_image_id"), "page og image", seen_images),
                      "sections": sections})

    if seen_images and db is not None and user is not None:
        from ..models import Media  # local import: models -> content cycle safety

        for mid in seen_images:
            m = db.get(Media, mid)
            if not m or (user.role == "user" and m.owner_id != user.id):
                raise HTTPException(404, "Section image not found")

    return {"v": 1, "theme": theme, "pages": pages}


# --- template variant presets (2 per category) ---
# preset id -> category + theme overrides + optional section tweak.
# "classic" presets reproduce the original single-template behaviour exactly.
PRESETS = {
    "business-classic": {"category": "business", "theme": {}, "tweak": None},
    "business-clinic": {"category": "business",
                        "theme": {"brand": "#0284c7", "radius": "sm", "hero_style": "left"},
                        "tweak": "clinic"},
    "portfolio-classic": {"category": "portfolio", "theme": {}, "tweak": None},
    "portfolio-bold": {"category": "portfolio",
                       "theme": {"brand": "#7c3aed", "radius": "lg", "heading_font": "noto",
                                 "hero_style": "dark"},
                       "tweak": "bold"},
    "shop-classic": {"category": "shop", "theme": {}, "tweak": None},
    "shop-fashion": {"category": "shop",
                     "theme": {"brand": "#be185d", "radius": "lg", "heading_font": "noto",
                               "body_font": "noto", "hero_style": "minimal"},
                     "tweak": "fashion"},
    "landing-classic": {"category": "landing", "theme": {}, "tweak": None},
    "landing-waitlist": {"category": "landing",
                         "theme": {"brand": "#0f766e", "radius": "sm", "hero_style": "dark"},
                         "tweak": "waitlist"},
}


def _renumber(sections):
    for i, s in enumerate(sections, start=1):
        s["id"] = f"sec{i}"
    return sections


def _apply_tweak(sections, tweak):
    if tweak is None:
        return sections
    types = [s["type"] for s in sections]

    def move(stype, to_idx):
        i = types.index(stype)
        sections.insert(to_idx, sections.pop(i))
        types[:] = [s["type"] for s in sections]

    if tweak == "clinic":
        sections[0]["props"]["align"] = "left"
        move("chips", 1)
        # Phase 4.1: the clinic banner promises booking — a real form section.
        sections.insert(len(sections) - 1, {
            "id": "tmp", "type": "appointment", "visible": True,
            "props": {"heading": "", "text": "", "button_label": ""}})
    elif tweak == "bold":
        sections[0]["props"]["align"] = "center"
        move("gallery", 1)
    elif tweak == "fashion":
        move("shop_grid", 1)
    elif tweak == "waitlist":
        move("cta", 1)
        # Phase 4.2: the waitlist banner promises a signup form — convert the
        # CTA band into a real waitlist section (button label falls back to
        # the localized join label in render).
        for s in sections:
            if s["type"] == "cta":
                s["type"] = "waitlist"
                s["props"]["button_label"] = ""
                break
    _renumber(sections)
    for s in sections[1:]:
        if s["type"] in ("contact", "cta", "shop_grid", "gallery", "cards", "appointment", "waitlist"):
            sections[0]["props"]["cta_href"] = "#" + s["id"]
            break
    return sections


def default_content(site, lang: str, preset: str | None = None) -> dict:
    """Synthesize a starter section model from the legacy template + fields,
    so an initialized site looks like its legacy twin until edited."""
    labels = LABELS[lang if lang in LABELS else "en"]
    starter = STARTER[lang if lang in STARTER else "en"]
    template = site.template if site.template in ("business", "portfolio", "shop", "landing") else "business"
    preset_id = preset if preset in PRESETS else f"{template}-classic"
    preset_info = PRESETS[preset_id]
    title = site.title or site.name or ""
    hero = site.hero_text or labels["welcome"]
    image_id = getattr(site, "hero_image_id", None)

    def sec(n, stype, props):
        return {"id": f"sec{n}", "type": stype, "visible": True, "props": props}

    def cta(n, heading, href):
        return sec(n, "cta", {"heading": heading, "text": hero,
                              "button_label": labels["cta"], "button_href": href})

    if template == "business":
        sections = [
            sec(1, "hero", {"title": title, "text": hero, "image_id": image_id,
                            "align": "center", "cta_label": labels["cta"], "cta_href": "#sec5"}),
            sec(2, "cards", {"heading": labels["services"],
                             "items": [{"title": t, "text": b} for t, b in starter["biz_services"]]}),
            sec(3, "chips", {"heading": labels["why_us"], "items": starter["biz_why"]}),
            sec(4, "text", {"heading": labels["about"], "body": hero}),
            cta(5, labels["contact"], "#sec1"),
        ]
    elif template == "portfolio":
        sections = [
            sec(1, "hero", {"title": title, "text": hero, "image_id": image_id,
                            "align": "left", "cta_label": labels["projects"], "cta_href": "#sec4"}),
            sec(2, "text", {"heading": labels["about"], "body": hero}),
            sec(3, "chips", {"heading": labels["skills"], "items": starter["skills"]}),
            sec(4, "gallery", {"heading": labels["projects"], "items": [
                {"title": title, "text": hero, "image_id": None},
                {"title": labels["about"], "text": hero, "image_id": None},
                {"title": labels["skills"], "text": hero, "image_id": None}]}),
            cta(5, labels["contact"], "#sec1"),
        ]
    elif template == "shop":
        sections = [
            sec(1, "hero", {"title": title, "text": hero, "image_id": image_id,
                            "align": "center", "cta_label": labels["cta"], "cta_href": "#sec3"}),
            sec(2, "chips", {"heading": labels["categories"],
                             "items": [t for t, _b in starter["shop_cards"]]}),
            sec(3, "shop_grid", {"heading": labels["featured"]}),
            cta(4, labels["cta"], "#sec5"),
            sec(5, "contact", {"heading": labels["contact"], "text": hero, "lines": []}),
        ]
    else:  # landing
        sections = [
            sec(1, "hero", {"title": title, "text": hero, "image_id": image_id,
                            "align": "center", "cta_label": labels["cta"], "cta_href": "#sec4"}),
            sec(2, "cards", {"heading": labels["features"],
                             "items": [{"title": t, "text": b} for t, b in starter["landing_features"]]}),
            sec(3, "text", {"heading": labels["about"], "body": hero}),
            cta(4, labels["cta"], "#sec1"),
        ]
    sections = _apply_tweak(sections, preset_info.get("tweak"))
    theme = {"brand": (site.color if COLOR_RE.match(site.color or "") else "#2563eb"),
             "heading_font": "inter", "body_font": "inter", "radius": "md",
             "hero_style": "classic",
             "logo_image_id": getattr(site, "logo_image_id", None)}  # Phase 4.6
    theme.update(preset_info.get("theme") or {})
    return {"v": 1, "theme": theme,
            "pages": [{"slug": "home", "title": title or "Home",
                       "meta_title": title, "meta_desc": hero[:160], "og_image_id": image_id,
                       "sections": sections}]}
