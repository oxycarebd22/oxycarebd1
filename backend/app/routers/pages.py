from fastapi import APIRouter

router = APIRouter()

import html as _html
import re
from datetime import date as _date
from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse

from .. import config
from ..i18n import COOKIE_NAME, inject_i18n, lang_headers, load_dictionary, pick_lang, wants_cookie


def frontend_dir() -> Path:
    local = Path(__file__).resolve().parents[3] / "frontend"
    if local.exists():
        return local
    docker = Path(__file__).resolve().parents[2] / "frontend"
    if docker.exists():
        return docker
    return Path.cwd() / "frontend"


_frontend = frontend_dir()


def _landing_jsonld(dictionary: dict) -> str:
    """FAQPage (from the visible FAQ dict, picked language) + SoftwareApplication.

    Built server-side from the same landing2.faq_* strings the page renders,
    so structured data can never drift from the visible FAQ. The Organization
    block stays static in landing.html (single block, not duplicated here).
    """
    import json

    faq = dictionary.get("landing2") or {}
    entities = []
    for i in range(1, 7):
        q, a = faq.get(f"faq_q{i}"), faq.get(f"faq_a{i}")
        if q and a:
            entities.append({"@type": "Question", "name": q,
                             "acceptedAnswer": {"@type": "Answer", "text": a}})
    blocks = []
    if entities:
        blocks.append({"@context": "https://schema.org", "@type": "FAQPage",
                       "mainEntity": entities})
    blocks.append({"@context": "https://schema.org", "@type": "SoftwareApplication",
                   "name": "OxyCare BD", "applicationCategory": "WebApplication",
                   "operatingSystem": "Web",
                   "offers": {"@type": "Offer", "price": "0", "priceCurrency": "BDT"}})
    return "".join(
        '<script type="application/ld+json">'
        + json.dumps(b, ensure_ascii=False).replace("</", "<\\/")
        + "</script>"
        for b in blocks)


def _html_page(request: Request, relpath: str, status_code: int = 200) -> HTMLResponse:
    """Serve an HTML file with server-side language negotiation + injection."""
    path = _frontend / relpath
    if not path.exists():
        return HTMLResponse("Not found", status_code=404)
    lang = pick_lang(request)
    text = path.read_text(encoding="utf-8")
    # Company identity from config (never invented): {{COMPANY_NAME}} etc.

    text = (
        text.replace("{{BASE_URL}}", f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}")
        .replace("{{COMPANY_NAME}}", _html.escape(config.COMPANY_NAME))
        .replace("{{COMPANY_ADDRESS}}", _html.escape(config.COMPANY_ADDRESS))
        .replace("{{SUPPORT_EMAIL}}", _html.escape(config.SUPPORT_EMAIL))
        .replace("{{SUPPORT_PHONE}}", _html.escape(config.SUPPORT_PHONE))
        .replace("{{YEAR}}", str(_date.today().year))
    )
    # Social icons render only when the env URL is set; never invented.
    for _token, _url in (
        ("SOCIAL_FACEBOOK", config.SOCIAL_FACEBOOK),
        ("SOCIAL_X", config.SOCIAL_X),
        ("SOCIAL_LINKEDIN", config.SOCIAL_LINKEDIN),
        ("SOCIAL_YOUTUBE", config.SOCIAL_YOUTUBE),
        ("SOCIAL_INSTAGRAM", config.SOCIAL_INSTAGRAM),
    ):
        _pat = r'<a[^>]*href="\{\{' + _token + r'\}\}"[^>]*>.*?</a>'
        if _url:
            text = text.replace("{{" + _token + "}}", _html.escape(_url, quote=True))
        else:
            text = re.sub(_pat, "", text, flags=re.DOTALL)
    # Hide company contact rows whose env value is not configured.
    for _field, _val in (("email", config.SUPPORT_EMAIL), ("phone", config.SUPPORT_PHONE),
                         ("address", config.COMPANY_ADDRESS)):
        if not (_val or "").strip():
            text = re.sub(
                r'<p[^>]*class="[^"]*company-field[^"]*"[^>]*data-field="' + _field + r'"[^>]*>.*?</p>',
                "", text, flags=re.DOTALL,
            )
    if not config.SHOW_LANG_SWITCH:
        text = re.sub(
            r'<(span|p)[^>]*class="[^"]*lang-switch[^"]*"[^>]*>.*?</\1>',
            "", text, flags=re.DOTALL,
        )
    dictionary = load_dictionary(_frontend, lang)
    text = inject_i18n(text, lang, dictionary)
    if relpath == "landing.html" and "</head>" in text:
        text = text.replace("</head>", _landing_jsonld(dictionary) + "</head>", 1)
    resp = HTMLResponse(text, status_code=status_code, headers=lang_headers())
    if wants_cookie(request, lang):
        resp.set_cookie(COOKIE_NAME, lang, max_age=365 * 24 * 3600, samesite="lax")
    return resp


@router.get("/")
def landing_page(request: Request):
    landing = _frontend / "landing.html"
    if landing.exists():
        return _html_page(request, "landing.html")
    return _html_page(request, "index.html")


@router.get("/landing")
def landing_page_alias(request: Request):
    return landing_page(request)


@router.get("/templates")
def templates_page(request: Request):
    return _html_page(request, "templates.html")


@router.get("/app")
def app_page(request: Request):
    return _html_page(request, "index.html")


@router.get("/sitemap.xml")
def sitemap_xml(request: Request):
    from fastapi.responses import PlainTextResponse

    base = f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}"
    paths = ["/", "/landing", "/templates", "/about", "/contact", "/terms", "/privacy", "/refund", "/cookies"]
    body = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"<url><loc>{base}{p}</loc></url>\n" for p in paths)
            + "</urlset>\n")
    return PlainTextResponse(body, media_type="application/xml")


@router.get("/robots.txt")
def robots_txt():
    from fastapi.responses import PlainTextResponse

    base = f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}"
    return PlainTextResponse(
        f"User-agent: *\nAllow: /\nDisallow: /app\nDisallow: /api/\nSitemap: {base}/sitemap.xml\n",
        media_type="text/plain")


@router.get("/_styleguide")
def styleguide(request: Request):
    settings = getattr(request.app.state, "settings", None)
    if settings is not None and getattr(settings, "app_env", "development") == "production":
        return _html_page(request, "pages/404.html", status_code=404)
    return _html_page(request, "styleguide.html")


for _page in ("about", "contact", "terms", "privacy", "refund", "cookies"):
    def _make_page(name=_page):
        def _page_route(request: Request):
            return _html_page(request, f"pages/{name}.html")
        return _page_route

    router.get(f"/{_page}")(_make_page())
