#!/usr/bin/env python
"""Zero-dead-controls audit.

Core `audit(fetch)` is shared by backend/tests/test_frontend_links.py
(TestClient) and this script's standalone mode (live server via BASE_URL).

fetch(path) -> (status:int, text:str)
Checks:
 1. every HTML route returns 200 in both languages (default bn-mix + ?lang=en)
 2. no href="#", empty href, or javascript: links
 3. every internal href target returns 200
 4. every #anchor target id exists (including /app#signup)
 5. every <button>/onclick is wired (submit-in-form, id/data-* listener in
    the page's scripts, or a defined onclick function)
 6. no unimplemented feature claims (AI-powered, 10+ templates, 99.9%, 500+)
"""
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ROUTES = ["/", "/landing", "/templates", "/app", "/app?mode=register",
          "/about", "/contact", "/terms", "/privacy", "/refund", "/cookies"]
FORBIDDEN_CLAIMS = ["ai-powered", "10+ templates", "99.9%", "500+", "50+ users"]


class DocParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.anchors = []
        self.ids = set()
        self.buttons = []
        self.script_srcs = []
        self.onclicks = []
        self._form_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "form":
            self._form_depth += 1
        if tag == "a" and "href" in attrs:
            self.anchors.append(attrs["href"] or "")
        if tag == "button":
            self.buttons.append({"attrs": attrs, "in_form": self._form_depth > 0})
        if tag == "script" and attrs.get("src"):
            self.script_srcs.append(attrs["src"])
        if "onclick" in attrs:
            self.onclicks.append(attrs["onclick"] or "")

    def handle_endtag(self, tag):
        if tag == "form" and self._form_depth > 0:
            self._form_depth -= 1


def _parse(text):
    p = DocParser()
    p.feed(text or "")
    return p


def _path_of(href, current_path):
    """Resolve an href to (path, fragment) for internal links, else None."""
    href = href.strip()
    if href.startswith(("mailto:", "tel:", "javascript:")) or href.startswith("//"):
        return None
    if re.match(r"^https?://", href):
        return None  # external: not audited offline
    path, _, frag = href.partition("#")
    path = path.split("?")[0]
    if not path:
        path = current_path
    elif not path.startswith("/"):
        base = current_path.rsplit("/", 1)[0]
        path = (base + "/" + path) if base else "/" + path
    return path, frag


def audit(fetch, routes=ROUTES):
    failures = []
    cache = {}

    def get(path):
        if path not in cache:
            cache[path] = fetch(path)
        return cache[path]

    docs = {}
    for route in routes:
        for variant in (route, route + ("&" if "?" in route else "?") + "lang=en"):
            status, text = get(variant)
            if status != 200:
                failures.append(f"route {variant} -> HTTP {status}")
            base_path = variant.split("?")[0]
            if base_path not in docs and status == 200:
                docs[base_path] = _parse(text)
                docs[base_path].text = text

    for base_path, doc in docs.items():
        for claim in FORBIDDEN_CLAIMS:
            if claim in doc.text.lower():
                failures.append(f"forbidden claim {claim!r} on {base_path}")

        scripts_text = ""
        _queue = list(doc.script_srcs)
        _seen = set()
        while _queue:
            src = _queue.pop(0)
            resolved = _path_of(src, base_path)
            if not resolved:
                continue
            import posixpath as _posixpath

            norm = _posixpath.normpath(resolved[0])
            if norm in _seen:
                continue
            _seen.add(norm)
            st, txt = get(norm)
            resolved = (norm, resolved[1])
            if st == 200:
                scripts_text += "\n" + txt
                # Follow native ES-module imports recursively (Wave 4.2).
                for ref in re.findall(r'(?:from|import)\s*\(?\s*["\']([^"\']+)["\']', txt):
                    if ref.startswith("."):
                        nxt, _ = _path_of(ref, resolved[0])
                        if nxt.endswith(".js") and nxt not in _seen:
                            _queue.append(nxt)

        for href in doc.anchors:
            raw = href.strip()
            if raw in ("#", "") or raw.lower().startswith("javascript:"):
                failures.append(f"dead link href={href!r} on {base_path}")
                continue
            resolved = _path_of(raw, base_path)
            if resolved is None:
                continue
            target_path, frag = resolved
            status, text = get(target_path)
            if status != 200:
                failures.append(f"link {raw!r} on {base_path} -> {target_path} HTTP {status}")
                continue
            if frag and not frag.startswith("/"):
                # Hash-router routes (#/... client-side panel routes) are
                # validated via routes.json below, not as in-page anchors.
                target_doc = docs.get(target_path) or _parse(text)
                if frag not in target_doc.ids:
                    failures.append(f"missing anchor #{frag} for link {raw!r} on {base_path}")

        for btn in doc.buttons:
            attrs = btn["attrs"]
            wired = False
            if btn["in_form"] and (attrs.get("type") or "").lower() == "submit":
                wired = True
            if attrs.get("id") and attrs["id"] in scripts_text:
                wired = True
            for attr in attrs:
                if attr.startswith("data-") and attr in scripts_text:
                    wired = True
            if (attrs.get("type") or "").lower() == "submit" and btn["in_form"]:
                wired = True
            if not wired:
                failures.append(f"unwired <button> on {base_path}: {attrs}")

        for onclick in doc.onclicks:
            m = re.match(r"\s*([A-Za-z_$][\w$]*)\s*\(", onclick)
            fn = m.group(1) if m else ""
            if not fn or not re.search(rf"function\s+{re.escape(fn)}\b|{re.escape(fn)}\s*=", scripts_text):
                failures.append(f"onclick {onclick!r} on {base_path} has no defined function")

    # routes.json is the panel route source of truth (Wave 4.2): every
    # entry's view module must exist and carry roles + a title key.
    try:
        import json as _json

        routes_path = ROOT / "frontend/assets/js/panel/routes.json"
        panel_routes = _json.loads(routes_path.read_text(encoding="utf-8"))
        exported_views = set()
        for view_file in (ROOT / "frontend/assets/js/panel/views").glob("*.js"):
            exported_views.update(re.findall(r"export\s+(?:async\s+)?function\s+(\w+)", view_file.read_text(encoding="utf-8")))
        for route in panel_routes:
            if route.get("view") not in exported_views:
                failures.append(f"routes.json {route.get('path')} view {route.get('view')} is not exported by any views/*.js")
            if not route.get("roles") or not route.get("title"):
                failures.append(f"routes.json {route.get('path')} missing roles/title")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"routes.json unreadable: {exc}")

    return failures


def main():
    import httpx

    base = os.environ.get("BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    client = httpx.Client(base_url=base, timeout=15, follow_redirects=True)

    def fetch(path):
        r = client.get(path)
        return r.status_code, r.text

    failures = audit(fetch)
    if failures:
        print(f"LINK AUDIT FAILED ({len(failures)}):")
        for f in failures:
            print(" -", f)
        return 1
    print("Link audit passed: routes in both languages, no dead links/anchors/buttons, no forbidden claims.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
