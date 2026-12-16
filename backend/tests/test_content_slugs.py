"""Regression tests for D3: content validation and routing integrity.

Covered scenarios:
- Home page remains index.html (slug "home" writes to index.html).
- A second page cannot overwrite the homepage (slug "index" rejected).
- Blog routes remain valid (page slugs starting with "post-" rejected).
- Duplicate slugs are rejected.
- Existing valid pages remain publishable.
"""
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from app.models import Plan, Site, User, utcnow
from app.services.content import validate_content
from app.services.publish import write_published
from fastapi import HTTPException


def _make_site(db, owner_id, subdomain, content=None):
    site = Site(owner_id=owner_id, name="Test", subdomain=subdomain,
                template="business", title="Test", hero_text="Hi", status="draft",
                content=content or "{}")
    db.add(site)
    db.commit()
    return site


def _create_user_and_site(db, sub, content_json):
    free = db.query(Plan).filter(Plan.name == "Free").first()
    user = User(name="U", email=f"{sub}@example.com", hashed_password="x",
                role="user", plan_id=free.id, email_verified_at=utcnow())
    db.add(user)
    db.flush()
    site = _make_site(db, user.id, sub, content_json)
    db.commit()
    return user, site


def test_home_page_remains_index_known_subdomain(isolated_settings):
    """A page with slug "home" produces index.html."""
    from app.main import create_app, init_db_for

    application = create_app(isolated_settings)
    init_db_for(isolated_settings, application.state.engine, application.state.session_factory)

    sub = f"d3-home-{uuid.uuid4().hex[:8]}"
    db = application.state.session_factory()
    try:
        user, site = _create_user_and_site(db, sub,
            '{"v":1,"theme":{},"pages":[{"slug":"home","title":"Home","sections":[]}]}')
        site_id = site.id
    finally:
        db.close()

    db = application.state.session_factory()
    try:
        site = db.get(Site, site_id)
        write_published(site, db)
    finally:
        db.close()

    out_dir = Path(isolated_settings.publish_dir) / sub
    assert (out_dir / "index.html").exists(), "home page must render as index.html"


def test_index_slug_rejected(isolated_settings):
    """A page slug "index" is rejected by validate_content."""
    from app.main import create_app, init_db_for

    application = create_app(isolated_settings)
    init_db_for(isolated_settings, application.state.engine, application.state.session_factory)

    sub = f"d3-idx-{uuid.uuid4().hex[:8]}"
    db = application.state.session_factory()
    try:
        user, _ = _create_user_and_site(db, sub, "{}")
    finally:
        db.close()

    content = {"v": 1, "theme": {},
               "pages": [
                   {"slug": "home", "title": "Home", "sections": []},
                   {"slug": "index", "title": "Index", "sections": []}]}
    db = application.state.session_factory()
    try:
        user = db.query(User).filter(User.email.like("%d3-idx%")).first()
        with pytest.raises(HTTPException) as exc_info:
            validate_content(content, db=db, user=user)
        assert exc_info.value.status_code == 422
        assert "index" in str(exc_info.value.detail).lower()
    finally:
        db.close()


def test_post_prefix_slug_rejected(isolated_settings):
    """Page slugs starting with "post-" are rejected (blog namespace collision)."""
    from app.main import create_app, init_db_for

    application = create_app(isolated_settings)
    init_db_for(isolated_settings, application.state.engine, application.state.session_factory)

    sub = f"d3-post-{uuid.uuid4().hex[:8]}"
    db = application.state.session_factory()
    try:
        user, _ = _create_user_and_site(db, sub, "{}")
    finally:
        db.close()

    content = {"v": 1, "theme": {},
               "pages": [
                   {"slug": "home", "title": "Home", "sections": []},
                   {"slug": "post-about", "title": "About", "sections": []}]}
    db = application.state.session_factory()
    try:
        user = db.query(User).filter(User.email.like("%d3-post%")).first()
        with pytest.raises(HTTPException) as exc_info:
            validate_content(content, db=db, user=user)
        assert exc_info.value.status_code == 422
        assert "post" in str(exc_info.value.detail).lower()
    finally:
        db.close()


def test_duplicate_slug_rejected(isolated_settings):
    """Duplicate page slugs are rejected."""
    from app.main import create_app, init_db_for

    application = create_app(isolated_settings)
    init_db_for(isolated_settings, application.state.engine, application.state.session_factory)

    sub = f"d3-dup-{uuid.uuid4().hex[:8]}"
    db = application.state.session_factory()
    try:
        user, _ = _create_user_and_site(db, sub, "{}")
    finally:
        db.close()

    content = {"v": 1, "theme": {},
               "pages": [
                   {"slug": "home", "title": "Home", "sections": []},
                   {"slug": "about", "title": "About", "sections": []},
                   {"slug": "about", "title": "About 2", "sections": []}]}
    db = application.state.session_factory()
    try:
        user = db.query(User).filter(User.email.like("%d3-dup%")).first()
        with pytest.raises(HTTPException) as exc_info:
            validate_content(content, db=db, user=user)
        assert exc_info.value.status_code == 422
    finally:
        db.close()


def test_valid_pages_still_publishable(isolated_settings):
    """Existing valid pages (non-reserved slugs) remain publishable."""
    from app.main import create_app, init_db_for

    application = create_app(isolated_settings)
    init_db_for(isolated_settings, application.state.engine, application.state.session_factory)

    sub = f"d3-valid-{uuid.uuid4().hex[:8]}"
    db = application.state.session_factory()
    try:
        user, site = _create_user_and_site(db, sub,
            '{"v":1,"theme":{},"pages":['
            '{"slug":"home","title":"Home","sections":[]},'
            '{"slug":"about","title":"About","sections":[]},'
            '{"slug":"contact","title":"Contact","sections":[]}]}')
        site_id = site.id
    finally:
        db.close()

    db = application.state.session_factory()
    try:
        site = db.get(Site, site_id)
        write_published(site, db)
    finally:
        db.close()

    out_dir = Path(isolated_settings.publish_dir) / sub
    assert (out_dir / "index.html").exists()
    assert (out_dir / "about.html").exists()
    assert (out_dir / "contact.html").exists()
