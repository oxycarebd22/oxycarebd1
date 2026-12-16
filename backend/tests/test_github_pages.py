import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("build_pages", ROOT / "scripts" / "build_pages.py")
if SPEC is None or SPEC.loader is None:
    raise ImportError("Could not load scripts/build_pages.py")
build_pages = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build_pages)


def test_github_pages_build_resolves_subpath_links_and_static_previews(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "pages"
    monkeypatch.setattr(sys, "argv", [
        "build_pages.py", "--out", str(output),
        "--base-url", "https://oxycarebd22.github.io/oxycarebd1",
    ])

    assert build_pages.main() == 0

    home = (output / "index.html").read_text(encoding="utf-8")
    app = (output / "app" / "index.html").read_text(encoding="utf-8")
    assert 'href="assets/css/landing.css"' in home
    assert 'href="app/index.html#/admin/system"' in home
    assert 'id="i18n-data-en"' in home
    assert "window.OXY_STATIC_PREVIEW = true" in app
    assert "pages.github_pages_static_notice" in app
    assert (output / "templates" / "business" / "preview" / "index.html").is_file()
    assert (output / "templates" / "landing-waitlist" / "preview" / "index.html").is_file()


def test_github_pages_build_detects_missing_javascript_import(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "pages"
    monkeypatch.setattr(sys, "argv", ["build_pages.py", "--out", str(output)])

    assert build_pages.main() == 0

    (output / "assets" / "js" / "panel" / "store.js").unlink()
    dead, _ = build_pages.self_check(output)

    assert any("router.js -> ./store.js" in failure for failure in dead)
