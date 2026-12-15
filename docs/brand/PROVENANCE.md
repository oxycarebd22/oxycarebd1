# Brand & Imagery Provenance

Every published image in `frontend/assets/` traces to a source below. Companion to
`docs/professional-upgrade/IMPLEMENTATION_PLAN.md` Phase 0.

## Source masters (immutable, kept on disk, not served)

`docs/img Resource/` — 10 owner-supplied AI-generated JPEGs (2 logo attempts +
8 template banners, ~0.3–0.7 MB each). These are reference only: never copied into
`frontend/` and never published as template previews (baked headline text, garbled
small print, inconsistent logo marks — see PROFESSIONAL_ANALYSIS_REPORT F-01/F-04).

## Published derivatives (generated, regenerable)

| Published asset | Generator | Source |
|---|---|---|
| `frontend/assets/brand/logo-icon.svg`, `logo-light.svg`, `logo-dark.svg` | hand-redrawn vector (single mark: browser window + "OX" growth arrow) | icon geometry in `logo-icon.svg`; gradient `#2563eb → #0ea5e9 → #14b8a6` = `--brand-grad` token in `theme.css` |
| `frontend/assets/favicon.svg` | same icon geometry | `logo-icon.svg` |
| `favicon-32.png`, `android-chrome-192x192.png`, `android-chrome-512x512.png`, `apple-touch-icon.png` | `scripts/build_brand_assets.py` (Pillow, 4x supersampled) | icon geometry mirrored in the script |
| `frontend/assets/img/og-default.jpg` (1200×630) | `scripts/build_brand_assets.py` (`og_image()`) | drawn with the same icon + wordmark + "Create. Customize. Publish." tagline |
| `frontend/assets/img/templates/{8 presets}-{desktop,mobile}.webp` (16 files) | `scripts/gen_template_previews.py` (Playwright against a running dev server) | **real screenshots** of `/templates/{id}/preview` renderer output — honest gallery posters, not the AI banners |
| `frontend/manifest.webmanifest` icons | `scripts/build_brand_assets.py` outputs above | 192/512 PNGs |

Regenerate: `python scripts/build_brand_assets.py` and (dev server on
`SHOT_BASE_URL`, default `http://127.0.0.1:8011`) `python scripts/gen_template_previews.py`.

## Removed

The old committed copies in `frontend/assets/img/` (`logo*.jpeg`,
`template-*.jpeg`, ~5.6 MB) were deleted in the Phase 0–2 working tree and replaced
by the generated derivatives above; no HTML/CSS/JS references them any more
(link gate passes).

## Licence note

Owner-supplied AI-generated reference art in `docs/img Resource/` is retained
locally for brand direction only and is not redistributed. All served imagery is
either redrawn vector geometry, Pillow-generated from that geometry, or screenshots
of this codebase's own renderer output.
