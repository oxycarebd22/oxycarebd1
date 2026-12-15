"""Capture real template-preview screenshots (WebP posters for the gallery facade).

Prerequisite: dev server running (default http://127.0.0.1:8011, override with
SHOT_BASE_URL). Run: python scripts/gen_template_previews.py
"""
import io
import os
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "frontend" / "assets" / "img" / "templates"
BASE = os.environ.get("SHOT_BASE_URL", "http://127.0.0.1:8011").rstrip("/")
IDS = ["business", "portfolio", "shop", "landing",
       "business-clinic", "portfolio-bold", "shop-fashion", "landing-waitlist"]


def shot(page, url, width, height):
    page.goto(url, wait_until="networkidle", timeout=30000)
    page.wait_for_timeout(700)
    return page.screenshot(clip={"x": 0, "y": 0, "width": width, "height": height})


def save_webp(png_bytes, path, max_w):
    im = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    if im.width > max_w:
        im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
    im.save(path, "WEBP", quality=80)
    print(f"{path.name}: {im.width}x{im.height} {path.stat().st_size // 1024}KB")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        desktop = browser.new_page(viewport={"width": 1280, "height": 800})
        mobile = browser.new_context(viewport={"width": 390, "height": 844},
                                     is_mobile=True, has_touch=True).new_page()
        for tid in IDS:
            url = f"{BASE}/templates/{tid}/preview"
            save_webp(shot(desktop, url, 1280, 800), OUT / f"{tid}-desktop.webp", 800)
            save_webp(shot(mobile, url, 390, 844), OUT / f"{tid}-mobile.webp", 480)
        browser.close()
    print("done:", OUT)


if __name__ == "__main__":
    main()
