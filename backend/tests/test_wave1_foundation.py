import hashlib
import os
import shutil
import sys
import tempfile
import uuid
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.money import Money  # noqa: E402
from app.security import hash_password, needs_rehash, verify_password  # noqa: E402


class _Plan:
    price_bdt = 499
    price_usd = 900


def test_money_all_gateway_currency_pairs():
    plan = _Plan()
    bdt = Money.from_plan(plan, "BDT")
    usd = Money.from_plan(plan, "USD")
    assert (bdt.amount_minor, bdt.currency) == (49900, "BDT")
    assert (usd.amount_minor, usd.currency) == (900, "USD")
    assert bdt.to_gateway_amount("sslcommerz") == 499
    assert usd.to_gateway_amount("stripe") == 900
    assert usd.to_gateway_amount("paddle") == 900
    assert bdt.format() == "৳499"
    assert usd.format() == "$9.00"
    for bad in (("stripe", bdt), ("sslcommerz", usd)):
        try:
            bad[1].to_gateway_amount(bad[0])
            raise AssertionError("mismatch must raise")
        except ValueError:
            pass


def test_password_new_and_legacy_formats_and_rehash():
    h = hash_password("Password123!")
    assert h.startswith("pbkdf2_sha256$600000$")
    assert verify_password("Password123!", h)
    assert not needs_rehash(h)
    salt = b"\x01" * 16
    dk = hashlib.pbkdf2_hmac("sha256", b"Password123!", salt, 200_000)
    legacy = f"pbkdf2${salt.hex()}${dk.hex()}"
    assert verify_password("Password123!", legacy)
    assert not verify_password("wrong-password", legacy)
    assert needs_rehash(legacy)


def test_two_apps_do_not_share_state(isolated_settings, make_client):
    c1, _ = make_client()
    from app.config import Settings

    s2 = Settings(
        database_url=str(isolated_settings.database_url).replace("iso.db", "iso2.db"),
        jwt_secret="second-app-secret-key-that-is-long-enough-98765",
        publish_dir=Path(isolated_settings.publish_dir) / "two",
        bootstrap_admin_password="AdminPass123!",
        app_env="development",
    )
    c2, _ = make_client(s2)
    email = f"iso-{uuid.uuid4().hex[:8]}@example.com"
    r = c1.post("/api/auth/register", json={"name": "Iso User", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    # Same credentials must not exist in app 2 (fresh DB + engine).
    assert c2.post("/api/auth/login", json={"email": email, "password": "Password123!"}).status_code == 401
    assert c1.post("/api/auth/login", json={"email": email, "password": "Password123!"}).status_code == 200


def test_error_envelope_and_request_id(isolated_client):
    r = isolated_client.get("/api/does-not-exist")
    assert r.status_code == 404
    body = r.json()
    assert body["code"] == "not_found" and body["request_id"]
    assert r.headers.get("X-Request-ID")
    h = isolated_client.get("/api/health")
    assert h.headers.get("X-Request-ID")


def test_main_py_is_thin():
    main = Path(__file__).resolve().parent.parent / "app" / "main.py"
    assert len(main.read_text(encoding="utf-8").splitlines()) < 160


def test_sqlite_engine_enforces_foreign_keys(tmp_path):
    import pytest
    from app.database import make_engine
    from sqlalchemy import Column, ForeignKey, Integer, MetaData, Table, text
    from sqlalchemy.exc import IntegrityError

    database_url = f"sqlite:///{(tmp_path / 'foreign-keys.db').as_posix()}"
    engine = make_engine(database_url)
    metadata = MetaData()
    parents = Table("parents", metadata, Column("id", Integer, primary_key=True))
    children = Table(
        "children",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("parent_id", Integer, ForeignKey("parents.id"), nullable=False),
    )
    metadata.create_all(engine)

    try:
        with engine.connect() as connection1, engine.connect() as connection2:
            assert connection1.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
            assert connection2.execute(text("PRAGMA foreign_keys")).scalar_one() == 1

        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(children.insert().values(parent_id=999))

        with engine.begin() as connection:
            connection.execute(parents.insert().values(id=1))
            connection.execute(children.insert().values(parent_id=1))
    finally:
        engine.dispose()


def test_alembic_upgrade_empty_and_downgrade_one(tmp_path):
    from app.migrate import downgrade_to, run_migrations
    from sqlalchemy import create_engine, inspect

    url = f"sqlite:///{(tmp_path / 'empty.db').as_posix()}"
    engine = create_engine(url)
    run_migrations(engine, database_url=url)
    assert {"users", "plans", "sites", "products", "product_variants", "collections",
            "shop_orders", "shop_order_items", "site_members", "api_keys", "webhook_endpoints",
            "custom_domains", "blog_posts", "discount_codes", "alembic_version"} <= set(inspect(engine).get_table_names())
    assert "content" in {c["name"] for c in inspect(engine).get_columns("sites")}
    assert "logo_image_id" in {c["name"] for c in inspect(engine).get_columns("sites")}
    assert "period" in {c["name"] for c in inspect(engine).get_columns("subscriptions")}
    ticket_fks = inspect(engine).get_foreign_keys("tickets")
    assert any(
        fk["constrained_columns"] == ["assignee_id"]
        and fk["referred_table"] == "users"
        and fk["referred_columns"] == ["id"]
        for fk in ticket_fks
    )
    downgrade_to(engine, "-1", database_url=url)
    names_after_down = set(inspect(engine).get_table_names())
    # Head is now 0014_yearly_billing_site_logo: the first step down removes
    # only the ticket-assignee foreign key.
    assert not any(
        fk["constrained_columns"] == ["assignee_id"]
        for fk in inspect(engine).get_foreign_keys("tickets")
    )
    assert "logo_image_id" in {c["name"] for c in inspect(engine).get_columns("sites")}
    assert "period" in {c["name"] for c in inspect(engine).get_columns("subscriptions")}
    downgrade_to(engine, "-1", database_url=url)
    names_after_down = set(inspect(engine).get_table_names())
    # Head is now 0013_lead_messages: this step removes the period and logo columns.
    assert "logo_image_id" not in {c["name"] for c in inspect(engine).get_columns("sites")}
    assert "period" not in {c["name"] for c in inspect(engine).get_columns("subscriptions")}
    assert "period" not in {c["name"] for c in inspect(engine).get_columns("payment_orders")}
    assert "period" not in {c["name"] for c in inspect(engine).get_columns("payment_sessions")}
    assert "period" not in {c["name"] for c in inspect(engine).get_columns("invoices")}
    assert "site_id" in {c["name"] for c in inspect(engine).get_columns("contact_messages")}
    downgrade_to(engine, "-1", database_url=url)
    names_after_down = set(inspect(engine).get_table_names())
    # Head is now 0013_lead_messages: step down drops the lead columns only.
    assert "site_id" not in {c["name"] for c in inspect(engine).get_columns("contact_messages")}
    assert "discount_codes" in names_after_down
    downgrade_to(engine, "-1", database_url=url)
    names_after_down = set(inspect(engine).get_table_names())
    # Head is now 0012_discounts: step down through 0011/0010/0009/0008/0007/0006/0005/0004/0003.
    assert "discount_codes" not in names_after_down
    assert "discount_bdt" not in {c["name"] for c in inspect(engine).get_columns("shop_orders")}
    assert "blog_posts" in names_after_down and "custom_domains" in names_after_down
    downgrade_to(engine, "-1", database_url=url)
    names_after_down = set(inspect(engine).get_table_names())
    assert "blog_posts" not in names_after_down
    assert "custom_domains" in names_after_down
    downgrade_to(engine, "-1", database_url=url)
    names_after_down = set(inspect(engine).get_table_names())
    # Head is now 0010_domains: step down through 0009/0008/0007/0006/0005/0004/0003.
    assert "custom_domains" not in names_after_down
    assert "shop_orders" in names_after_down and "invoices" in names_after_down
    downgrade_to(engine, "-1", database_url=url)
    names_after_down = set(inspect(engine).get_table_names())
    assert "api_keys" not in names_after_down and "webhook_endpoints" not in names_after_down
    assert "site_members" in names_after_down
    downgrade_to(engine, "-1", database_url=url)
    names_after_down = set(inspect(engine).get_table_names())
    assert "site_members" not in names_after_down
    assert "shop_orders" in names_after_down
    downgrade_to(engine, "-1", database_url=url)
    names_after_down = set(inspect(engine).get_table_names())
    assert "shop_orders" not in names_after_down and "shop_order_items" not in names_after_down
    assert "product_variants" in names_after_down and "collections" in names_after_down
    downgrade_to(engine, "-1", database_url=url)
    names_after_down = set(inspect(engine).get_table_names())
    assert "product_variants" not in names_after_down and "collections" not in names_after_down
    assert "content" in {c["name"] for c in inspect(engine).get_columns("sites")}
    downgrade_to(engine, "-1", database_url=url)
    names_after_down = set(inspect(engine).get_table_names())
    assert "content" not in {c["name"] for c in inspect(engine).get_columns("sites")}
    assert "products" in names_after_down and "invoices" in names_after_down
    downgrade_to(engine, "-1", database_url=url)
    names_after_down = set(inspect(engine).get_table_names())
    assert "products" not in names_after_down
    assert "invoices" in names_after_down
    assert "plans" in names_after_down and "refresh_sessions" in names_after_down
    downgrade_to(engine, "-1", database_url=url)
    assert "invoices" not in set(inspect(engine).get_table_names())
    run_migrations(engine, database_url=url)
    final_names = set(inspect(engine).get_table_names())
    assert "invoices" in final_names and "products" in final_names
    assert "product_variants" in final_names and "shop_orders" in final_names
    assert "site_members" in final_names and "api_keys" in final_names and "custom_domains" in final_names
    assert "blog_posts" in final_names and "discount_codes" in final_names
    assert "discount_bdt" in {c["name"] for c in inspect(engine).get_columns("shop_orders")}
    assert "content" in {c["name"] for c in inspect(engine).get_columns("sites")}


def test_alembic_upgrade_legacy_archive_db(tmp_path):
    from app.migrate import run_migrations
    from sqlalchemy import create_engine, inspect, text

    root = Path(__file__).resolve().parents[2]
    legacy = root / "_archive" / "oxycarebd-root-legacy.db"
    if not legacy.exists():
        return
    dest = tmp_path / "legacy.db"
    shutil.copy2(legacy, dest)
    url = f"sqlite:///{dest.as_posix()}"
    engine = create_engine(url)
    run_migrations(engine, database_url=url)
    cols = {c["name"] for c in inspect(engine).get_columns("plans")}
    assert "price_usd" in cols
    with engine.connect() as conn:
        rows = {r[0]: r[1] for r in conn.execute(text("SELECT name, price_usd FROM plans"))}
    if rows.get("Pro"):
        assert rows["Pro"] == 900


def test_alembic_upgrade_current_backend_db(tmp_path):
    from app.migrate import run_migrations
    from sqlalchemy import create_engine, inspect

    root = Path(__file__).resolve().parents[2]
    current = root / "backend" / "oxycarebd.db"
    if not current.exists():
        return
    dest = tmp_path / "current.db"
    shutil.copy2(current, dest)
    url = f"sqlite:///{dest.as_posix()}"
    engine = create_engine(url)
    run_migrations(engine, database_url=url)
    assert "alembic_version" in set(inspect(engine).get_table_names())
