"""Regression tests for D2: atomic publishing engine.

Covered scenarios:
- Successful publishing replaces the old version.
- Previous published version remains intact on rendering failure.
- Staging/backup directories are cleaned up after publish.
- Concurrent publishing is serialized (lock).
"""
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from app.models import Plan, Site, User, utcnow
from app.services.publish import _acquire_publish_lock, _release_publish_lock, write_published


def _make_user_and_site(db, subdomain, status="draft"):
    free = db.query(Plan).filter(Plan.name == "Free").first()
    user = User(name="Test User", email=f"{subdomain}@example.com",
                hashed_password="x", role="user", plan_id=free.id,
                email_verified_at=utcnow())
    db.add(user)
    db.flush()
    site = Site(owner_id=user.id, name="Test Site", subdomain=subdomain,
                template="business", title="Test Site", hero_text="Hello", status=status)
    db.add(site)
    db.commit()
    return user, site


def _publish_directly(application, site_id):
    """Call write_published directly against the app's DB session."""
    db = application.state.session_factory()
    try:
        site = db.get(Site, site_id)
        write_published(site, db)
    finally:
        db.close()


def _read_index(application_or_settings, subdomain):
    """Read index.html from the publish dir."""
    if hasattr(application_or_settings, "state"):
        settings = application_or_settings.state.settings
    else:
        settings = application_or_settings
    out_dir = Path(settings.publish_dir) / subdomain
    return (out_dir / "index.html").read_text(encoding="utf-8")


def test_successful_publishing_creates_index_known_subdomain(isolated_settings):
    """Publishing produces index.html containing the site title."""
    from app.main import create_app, init_db_for

    application = create_app(isolated_settings)
    init_db_for(isolated_settings, application.state.engine, application.state.session_factory)

    sub = f"pub-known-{uuid.uuid4().hex[:8]}"
    db = application.state.session_factory()
    try:
        user, site = _make_user_and_site(db, sub)
        site_id = site.id
    finally:
        db.close()

    _publish_directly(application, site_id)

    content = _read_index(isolated_settings, sub)
    assert "Test Site" in content
    assert "Hello" in content


def test_republishing_replaces_old_version(isolated_settings):
    """Re-publishing replaces old output rather than accumulating stale files."""
    from app.main import create_app, init_db_for

    application = create_app(isolated_settings)
    init_db_for(isolated_settings, application.state.engine, application.state.session_factory)

    sub = f"pub-replace-{uuid.uuid4().hex[:8]}"
    db = application.state.session_factory()
    try:
        user, site = _make_user_and_site(db, sub)
        site_id = site.id
    finally:
        db.close()

    _publish_directly(application, site_id)
    out_dir = Path(isolated_settings.publish_dir) / sub
    first_mtime = (out_dir / "index.html").stat().st_mtime

    # Small delay to ensure mtime differs
    import time as _time
    _time.sleep(0.01)

    _publish_directly(application, site_id)
    second_mtime = (out_dir / "index.html").stat().st_mtime

    assert second_mtime >= first_mtime
    # No staging or backup leftovers
    staging = [p for p in Path(isolated_settings.publish_dir).iterdir()
               if p.is_dir() and p.name.startswith(f".staging-{sub}")]
    backup = [p for p in Path(isolated_settings.publish_dir).iterdir()
              if p.is_dir() and p.name.startswith(f".backup-{sub}")]
    assert len(staging) == 0, f"staging leftovers: {staging}"
    assert len(backup) == 0, f"backup leftovers: {backup}"


def test_publish_preserves_previous_on_render_failure(isolated_settings):
    """If rendering fails, the previous published version is preserved."""
    from app.main import create_app, init_db_for

    application = create_app(isolated_settings)
    init_db_for(isolated_settings, application.state.engine, application.state.session_factory)

    sub = f"pub-fail-{uuid.uuid4().hex[:8]}"
    db = application.state.session_factory()
    try:
        user, site = _make_user_and_site(db, sub)
        site_id = site.id
        # First successful publish
        from app.services.publish import write_published
        write_published(site, db)
    finally:
        db.close()

    # Verify initial content
    content_before = _read_index(isolated_settings, sub)
    assert "Test Site" in content_before

    # Now make render_site raise
    import app.services.publish as publish_mod
    original_render = publish_mod.render_site

    def failing_render(site, lang=None, db=None, page_slug=None):
        raise RuntimeError("render failure")

    publish_mod.render_site = failing_render
    try:
        db = application.state.session_factory()
        try:
            site = db.get(Site, site_id)
            with pytest.raises(RuntimeError, match="render failure"):
                write_published(site, db)
        finally:
            db.close()
    finally:
        publish_mod.render_site = original_render

    # Previous version must still be intact
    content_after = _read_index(isolated_settings, sub)
    assert "Test Site" in content_after
    assert content_after == content_before


def test_publish_lock_serializes(isolated_settings):
    """Concurrent publish attempts are serialized via the lock."""
    from app.main import create_app, init_db_for

    application = create_app(isolated_settings)
    init_db_for(isolated_settings, application.state.engine, application.state.session_factory)

    db = application.state.session_factory()
    try:
        user, site = _make_user_and_site(db, f"pub-lock-{uuid.uuid4().hex[:8]}")
        subdomain = site.subdomain
    finally:
        db.close()

    # Re-fetch a bound site instance
    db = application.state.session_factory()
    from app.models import Site as _Site
    site = db.query(_Site).filter(_Site.subdomain == subdomain).first()
    try:
        assert _acquire_publish_lock(site) is True
        assert _acquire_publish_lock(site) is False  # second attempt fails
        _release_publish_lock(site)
        assert _acquire_publish_lock(site) is True  # acquirable after release
        _release_publish_lock(site)
    finally:
        db.close()
