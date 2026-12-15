"""Generate PNG brand derivatives + the default OG image from one icon geometry.

The icon (browser window + OX growth arrow) mirrors frontend/assets/brand/logo-icon.svg.
PNGs are drawn at 4x supersampling with Pillow and downscaled for antialiasing.
Run: python scripts/build_brand_assets.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "frontend" / "assets"
IMG = ASSETS / "img"
SS = 4  # supersample factor

BLUE = (37, 99, 235)      # #2563eb
SKY = (14, 165, 233)      # #0ea5e9
TEAL = (20, 184, 166)     # #14b8a6
NAVY = (11, 18, 32)       # #0b1220


def _lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _gradient(size):
    """Diagonal blue->sky->teal gradient RGB image of the given size."""
    img = Image.new("RGB", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2 * size)
            c = _lerp(BLUE, SKY, t * 2) if t < 0.5 else _lerp(SKY, TEAL, (t - 0.5) * 2)
            px[x, y] = c
    return img


def icon_mask(size):
    """White-on-black mask of the 64x64 icon geometry rendered at `size` px."""
    s = size / 64.0
    m = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(m)
    w_bar = max(1, round(3.5 * s))
    d.rounded_rectangle([7 * s, 7 * s, 57 * s, 21 * s], radius=4 * s, outline=255, width=w_bar)
    for cx in (14.5, 21, 27.5):
        d.ellipse([(cx - 1.7) * s, (14 - 1.7) * s, (cx + 1.7) * s, (14 + 1.7) * s], fill=255)
    d.line([(7 * s, 21 * s), (7 * s, 33 * s)], fill=255, width=w_bar)
    w_ring = max(1, round(4.5 * s))
    d.ellipse([(23 - 10.5) * s, (43 - 10.5) * s, (23 + 10.5) * s, (43 + 10.5) * s],
              outline=255, width=w_ring)
    d.line([(37 * s, 32 * s), (55 * s, 54 * s)], fill=255, width=w_ring)
    d.line([(55 * s, 32 * s), (37 * s, 54 * s)], fill=255, width=w_ring)
    d.line([(46 * s, 32 * s), (55 * s, 32 * s), (55 * s, 41 * s)], fill=255, width=w_ring, joint="curve")
    d.ellipse([(46 - 2.4) * s, (43 - 2.4) * s, (46 + 2.4) * s, (43 + 2.4) * s], fill=255)
    return m


def icon_rgba(size):
    """Gradient icon on transparency at the requested (final) size."""
    big = size * SS
    grad = _gradient(big)
    out = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    out.paste(grad, (0, 0), icon_mask(big))
    return out.resize((size, size), Image.LANCZOS)


def _font(size, bold=True):
    names = ["arialbd.ttf", "arial.ttf"] if bold else ["arial.ttf"]
    for name in names:
        p = Path("C:/Windows/Fonts") / name
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def og_image():
    """1200x630 social card: dark navy gradient, icon, wordmark, tagline."""
    W, H = 1200, 630
    img = Image.new("RGB", (W, H))
    px = img.load()
    top, bottom = (8, 15, 30), (18, 52, 92)
    for y in range(H):
        c = _lerp(top, bottom, y / H)
        for x in range(W):
            px[x, y] = c
    d = ImageDraw.Draw(img)
    # subtle teal glow top-right
    for r, a in [(340, 22), (240, 34), (150, 48)]:
        d.ellipse([W + 140 - r, -160 - r, W + 140 + r, -160 + r], outline=_lerp(bottom, TEAL, a / 90))
    icon = icon_rgba(300)
    img.paste(icon, (70, (H - 300) // 2 - 10), icon)
    d = ImageDraw.Draw(img)
    d.text((420, 210), "OXYCARE BD", font=_font(88), fill=(255, 255, 255))
    d.text((424, 330), "Create. Customize. Publish.", font=_font(44, bold=False), fill=(125, 211, 252))
    d.text((424, 398), "Make your website in minutes —", font=_font(32, bold=False), fill=(203, 213, 225))
    d.text((424, 442), "no coding needed.", font=_font(32, bold=False), fill=(203, 213, 225))
    return img


def main():
    IMG.mkdir(parents=True, exist_ok=True)
    (ASSETS / "favicon-32.png").parent.mkdir(parents=True, exist_ok=True)
    icon_rgba(32).save(ASSETS / "favicon-32.png")
    icon_rgba(192).save(ASSETS / "android-chrome-192x192.png")
    icon_rgba(512).save(ASSETS / "android-chrome-512x512.png")
    # Apple touch icons are composited on opaque background by iOS.
    apple = Image.new("RGBA", (180, 180), NAVY + (255,))
    ic = icon_rgba(150)
    apple.alpha_composite(ic, ((180 - 150) // 2, (180 - 150) // 2))
    apple.convert("RGB").save(ASSETS / "apple-touch-icon.png")
    og_image().save(IMG / "og-default.jpg", quality=88)
    print("brand PNGs + og-default.jpg written to frontend/assets/")


if __name__ == "__main__":
    main()
