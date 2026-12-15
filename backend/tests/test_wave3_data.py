"""Wave 3 regression tests: invoices, manual payments, scheduler jobs,
notifications, analytics, drafts/versions, soft-delete/export, tickets v2."""
import os
import re
import sys
import uuid
from datetime import timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.models import utcnow  # noqa: E402
from app.services.jobs import run_job  # noqa: E402


def _register(client, application, email=None):
    email = email or f"w3-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "W3 User", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                assert client.post("/api/auth/verify-email", json={"token": m.group(1)}).status_code == 200
                break
    return {"Authorization": f"Bearer {r.json()['token']}"}, email


def _admin(client):
    r = client.post("/api/auth/login", json={"email": "admin@oxycarebd.local", "password": "AdminPass123!"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _pro_id(client):
    return [p for p in client.get("/api/plans").json() if p["name"] == "Pro"][0]["id"]


def _make_site(client, h, sub=None):
    sub = sub or f"w3-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "W3 Shop", "subdomain": sub, "title": "W3 Shop", "hero_text": "Best products"})
    assert r.status_code == 200, r.text
    return r.json(), sub


def test_manual_payment_reject_duplicate_and_timeline(make_client):
    client, application = make_client()
    h, _email = _register(client, application)
    admin = _admin(client)
    plans = client.get("/api/plans").json()
    free = [p for p in plans if p["name"] == "Free"][0]
    # Free plan order rejected; empty txn rejected.
    assert client.post("/api/payments/manual-orders", headers=h,
                       json={"plan_id": free["id"], "txn_id": "TXN1"}).status_code == 400
    assert client.post("/api/payments/manual-orders", headers=h,
                       json={"plan_id": _pro_id(client), "txn_id": ""}).status_code == 422
    o = client.post("/api/payments/manual-orders", headers=h,
                    json={"plan_id": _pro_id(client), "txn_id": "BKASHW3A"})
    assert o.status_code == 200, o.text
    assert o.json()["timeline"][0]["status"] == "submitted"
    dup = client.post("/api/payments/manual-orders", headers=h,
                      json={"plan_id": _pro_id(client), "txn_id": "BKASHW3A"})
    assert dup.status_code == 409 and dup.json()["code"] == "duplicate_txn"
    # Reject requires a reason, then user sees the timeline + notification.
    assert client.post(f"/api/admin/payments/{o.json()['id']}/reject", headers=admin, json={"reason": ""}).status_code == 422
    rej = client.post(f"/api/admin/payments/{o.json()['id']}/reject", headers=admin, json={"reason": "Wrong amount"})
    assert rej.status_code == 200, rej.text
    assert rej.json()["status"] == "rejected" and rej.json()["timeline"][-1]["reason"] == "Wrong amount"
    notes = client.get("/api/notifications", headers=h).json()["items"]
    assert any(n["type"] == "payment_rejected" for n in notes)


def test_manual_verify_creates_subscription_invoice_notification(make_client):
    client, application = make_client()
    h, _email = _register(client, application)
    admin = _admin(client)
    o = client.post("/api/payments/manual-orders", headers=h,
                    json={"plan_id": _pro_id(client), "txn_id": "BKASHW3B"})
    v = client.post(f"/api/admin/payments/{o.json()['id']}/verify", headers=admin)
    assert v.status_code == 200, v.text
    assert v.json()["invoice_number"].startswith("OXY-")
    me = client.get("/api/auth/me", headers=h).json()
    assert me["plan_id"] == _pro_id(client)
    invs = client.get("/api/invoices", headers=h).json()
    assert len(invs) == 1 and invs[0]["amount"] == 499 and invs[0]["currency"] == "BDT"
    assert invs[0]["amount_minor"] == 49900 and invs[0]["amount_display"] == "৳499"
    detail = client.get(f"/api/invoices/{invs[0]['id']}", headers=h)
    assert detail.status_code == 200 and detail.json()["printable"]["number"] == invs[0]["number"]
    notes = client.get("/api/notifications", headers=h).json()["items"]
    assert any(n["type"] == "payment_verified" for n in notes)
    assert client.get("/api/notifications/unread-count", headers=h).json()["count"] >= 1
    nid = [n for n in notes if n["type"] == "payment_verified"][0]["id"]
    assert client.post(f"/api/notifications/{nid}/read", headers=h).status_code == 200
    activity = client.get("/api/me/activity", headers=h).json()["items"]
    assert any(a["type"] == "payment_verified" for a in activity)


def test_invoice_backfill_idempotent(make_client):
    from app.services.invoices import backfill_invoices

    client, application = make_client()
    h, _email = _register(client, application)
    admin = _admin(client)
    client.post("/api/payments/manual-orders", headers=h,
                json={"plan_id": _pro_id(client), "txn_id": "BKASHW3C"})
    orders = client.get("/api/admin/payments", headers=admin).json()
    client.post(f"/api/admin/payments/{orders[0]['id']}/verify", headers=admin)
    db = application.state.session_factory()
    try:
        assert backfill_invoices(db) == 0  # already created by verify
        assert backfill_invoices(db) == 0
    finally:
        db.close()


def test_draft_preview_publish_versions_rollback(make_client):
    client, application = make_client()
    h, _email = _register(client, application)
    site, sub = _make_site(client, h)
    sid = site["id"]
    # Draft autosave does not touch the live page.
    d = client.put(f"/api/sites/{sid}/draft", headers=h, json={"title": "Draft Title"})
    assert d.status_code == 200 and d.json()["has_unpublished_changes"] is True
    pub = client.post(f"/api/sites/{sid}/publish", headers=h)
    assert pub.status_code == 200 and pub.json()["title"] == "Draft Title"
    assert pub.json()["has_unpublished_changes"] is False
    assert "Draft Title" in client.get(f"/site/{sub}/").text
    # Preview renders unsaved values without persisting.
    prev = client.post(f"/api/sites/{sid}/preview", headers=h, json={"title": "Preview Only"})
    assert prev.status_code == 200 and "Preview Only" in prev.json()["html"]
    assert "Preview Only" not in client.get(f"/site/{sub}/").text
    # Edit + publish again creates version 2; rollback restores version 1.
    client.put(f"/api/sites/{sid}/draft", headers=h, json={"title": "Second Title"})
    client.post(f"/api/sites/{sid}/publish", headers=h)
    versions = client.get(f"/api/sites/{sid}/versions", headers=h).json()
    assert [v["version"] for v in versions] == [2, 1]
    rb = client.post(f"/api/sites/{sid}/rollback/1", headers=h)
    assert rb.status_code == 200 and rb.json()["title"] == "Draft Title"
    assert "Draft Title" in client.get(f"/site/{sub}/").text
    assert rb.json()["has_unpublished_changes"] is False


def test_soft_delete_restore_and_export(make_client):
    client, application = make_client()
    h, _email = _register(client, application)
    site, sub = _make_site(client, h)
    sid = site["id"]
    client.put(f"/api/sites/{sid}/draft", headers=h, json={"title": "Kept In Draft"})
    client.post(f"/api/sites/{sid}/publish", headers=h)
    assert client.delete(f"/api/sites/{sid}", headers=h).status_code == 200
    assert client.get(f"/site/{sub}/").status_code == 404
    assert all(s["id"] != sid for s in client.get("/api/sites", headers=h).json())
    # Subdomain stays reserved while trashed.
    again = client.post("/api/sites", headers=h, json={
        "name": "Squatter", "subdomain": sub, "title": "X", "hero_text": "x"})
    assert again.status_code == 409 and again.json()["code"] == "subdomain_taken"
    restored = client.post(f"/api/sites/{sid}/restore", headers=h)
    assert restored.status_code == 200, restored.text
    assert restored.json()["deleted_at"] is None
    assert client.get(f"/site/{sub}/").status_code == 200
    export = client.get("/api/me/export", headers=h)
    assert export.status_code == 200
    body = export.json()
    assert body["profile"]["email"] and "hashed_password" not in body["profile"]
    assert any(s["id"] == sid for s in body["sites"])


def test_tickets_v2_flow(make_client):
    client, application = make_client()
    h, _email = _register(client, application)
    admin = _admin(client)
    emp = client.post("/api/admin/employees", headers=admin,
                      json={"name": "Emp", "email": "empw3@example.com", "password": "Employee123!"})
    assert emp.status_code == 200, emp.text
    emp_login = client.post("/api/auth/login", json={"email": "empw3@example.com", "password": "Employee123!"})
    eh = {"Authorization": f"Bearer {emp_login.json()['token']}"}
    t = client.post("/api/tickets", headers=h, json={
        "subject": "Billing question", "message": "Please help", "category": "billing", "priority": "high"})
    assert t.status_code == 200, t.text
    tid = t.json()["id"]
    assert t.json()["category"] == "billing" and t.json()["priority"] == "high"
    # Assign to employee.
    assert client.post(f"/api/tickets/{tid}/assign", headers=eh, json={"assignee_id": emp.json()["id"]}).status_code == 200
    # Internal note hidden from user.
    note = client.post(f"/api/tickets/{tid}/replies", headers=eh, json={"message": "internal check", "is_internal": True})
    assert note.status_code == 200 and note.json()["is_internal"] is True
    user_replies = client.get(f"/api/tickets/{tid}/replies", headers=h).json()
    assert all(not r["is_internal"] for r in user_replies)
    # Staff public reply -> pending + first_response; user reply -> open.
    client.post(f"/api/tickets/{tid}/replies", headers=eh, json={"message": "We are looking into it"})
    after = [x for x in client.get("/api/tickets", headers=eh).json() if x["id"] == tid][0] \
        if isinstance(client.get("/api/tickets", headers=eh).json(), list) else client.get("/api/tickets", headers=eh).json()["items"][0]
    assert after["status"] == "pending" and after["first_response_at"]
    client.post(f"/api/tickets/{tid}/replies", headers=h, json={"message": "Thanks, more details added"})
    # Resolve + reopen within window.
    assert client.post(f"/api/tickets/{tid}/resolve", headers=eh).json()["status"] == "resolved"
    assert client.post(f"/api/tickets/{tid}/replies", headers=h, json={"message": "still broken"}).status_code == 409
    assert client.post(f"/api/tickets/{tid}/reopen", headers=h).json()["status"] == "open"
    # Canned replies (admin-managed, staff-readable).
    c = client.post("/api/admin/canned-replies", headers=admin, json={"title": "Hello", "body": "Thanks for writing"})
    assert c.status_code == 200
    assert any(x["id"] == c.json()["id"] for x in client.get("/api/canned-replies", headers=eh).json())


def test_announcements_and_contact_workflow(make_client):
    client, application = make_client()
    admin = _admin(client)
    a = client.post("/api/admin/announcements", headers=admin,
                    json={"text": "Scheduled maintenance Sunday", "severity": "warning",
                          "start_at": "2026-01-01T00:00:00Z", "end_at": "2999-01-01T00:00:00Z"})
    assert a.status_code == 200, a.text
    active = client.get("/api/announcements/active").json()
    assert any(x["id"] == a.json()["id"] for x in active)
    msg = client.post("/api/contact", json={"name": "Visitor One", "email": "vis@example.com",
                                            "subject": "Hi", "message": "Hello there, I need help please."})
    assert msg.status_code == 200, msg.text
    msgs = client.get("/api/admin/contact-messages", headers=admin).json()
    mid = msgs[0]["id"]
    upd = client.post(f"/api/admin/contact-messages/{mid}/status", headers=admin, json={"status": "replied"})
    assert upd.status_code == 200 and upd.json()["status"] == "replied"
    notes = client.get("/api/notifications", headers=admin).json()["items"]
    assert any(n["type"] == "contact_message" for n in notes)


def test_analytics_record_flush_and_stats(make_client):
    client, application = make_client()
    h, _email = _register(client, application)
    site, sub = _make_site(client, h)
    client.post(f"/api/sites/{site['id']}/publish", headers=h)
    for _ in range(3):
        assert client.get(f"/site/{sub}/", headers={"User-Agent": "Mozilla/5.0 Chrome"}).status_code == 200
    assert client.get(f"/site/{sub}/", headers={"User-Agent": "SomeBot/1.0"}).status_code == 200
    counts = run_job("flush_analytics", application.state.session_factory,
                     settings=application.state.settings, application=application)
    assert counts["flushed"] == 4
    stats = client.get(f"/api/sites/{site['id']}/stats?range=7d", headers=h)
    assert stats.status_code == 200, stats.text
    body = stats.json()
    assert body["totals"]["views"] == 3 and body["totals"]["bots"] == 1
    assert body["totals"]["uniques"] == 1  # same visitor hash (same ip/ua/day)
    assert body["devices"].get("desktop") == 3
    # Other users cannot read stats.
    h2, _ = _register(client, application)
    assert client.get(f"/api/sites/{site['id']}/stats", headers=h2).status_code == 404


def test_scheduler_jobs_expire_warn_purge(make_client):
    from app.models import Plan, Subscription, User

    client, application = make_client()
    h, email = _register(client, application)
    factory = application.state.session_factory
    db = factory()
    user = db.query(User).filter(User.email == email).first()
    pro = db.query(Plan).filter(Plan.name == "Pro").first()
    # Expired subscription (past end) and one expiring in 7 days.
    db.add(Subscription(user_id=user.id, plan_id=pro.id, gateway="manual", status="active",
                        current_period_start=utcnow() - timedelta(days=40),
                        current_period_end=utcnow() - timedelta(days=1)))
    db.commit(); db.close()
    out1 = run_job("expire_subscriptions", factory, application=application)
    assert out1["expired"] >= 1
    out2 = run_job("expire_subscriptions", factory, application=application)
    assert out2["expired"] == 0  # idempotent second run
    # Warning job: subscription ending in exactly 7 days warns once (dedupe).
    db = factory()
    user = db.query(User).filter(User.email == email).first()
    sub = db.query(Subscription).filter(Subscription.user_id == user.id).first()
    sub.status = "active"
    sub.current_period_end = utcnow() + timedelta(days=7)
    db.commit(); db.close()
    w1 = run_job("expiry_warnings", factory, application=application)
    w2 = run_job("expiry_warnings", factory, application=application)
    assert w1["warned"] >= 1 and w2["warned"] == 0
    from app.models import JobRun

    db = factory()
    runs = db.query(JobRun).filter(JobRun.job_name == "expiry_warnings").all()
    assert runs and all(r.status == "ok" for r in runs)
    db.close()
    # Session expiry + webhook processed marking + hash purge run cleanly.
    assert "expired_sessions" in run_job("expire_payment_sessions", factory, application=application)
    assert "marked" in run_job("mark_webhook_processed", factory, application=application)
    assert "purged_hashes" in run_job("purge_visitor_hashes", factory, application=application)


def test_scheduler_reschedule_cadence_and_due_filter():
    """Batch jobs are rescheduled per cadence, not all hammered every tick."""
    from app.services.jobs import JOB_INTERVALS, JOBS, _due_jobs

    assert set(JOB_INTERVALS) == set(JOBS)
    assert JOB_INTERVALS["flush_analytics"] == 30
    assert JOB_INTERVALS["purge_trash"] >= 3600 and JOB_INTERVALS["purge_visitor_hashes"] >= 3600
    assert JOB_INTERVALS["expire_subscriptions"] >= 300
    # First tick: everything is due; immediately after a run only nothing is.
    assert set(_due_jobs({}, 1000.0)) == set(JOBS)
    ran = {name: 1000.0 for name in JOBS}
    assert _due_jobs(ran, 1000.0 + 29) == []
    assert _due_jobs(ran, 1000.0 + 30) == ["flush_analytics"]
    assert "purge_trash" not in _due_jobs(ran, 1000.0 + 3600)


def test_run_job_failure_releases_lock(make_client):
    """A failed job records 'failed' and frees its lock for the next run."""
    import pytest
    from app.models import JobRun
    from app.services import jobs as jobs_mod

    client, application = make_client()
    factory = application.state.session_factory

    def boom(db, settings=None, application=None):
        raise RuntimeError("boom")

    original = jobs_mod.JOBS["purge_visitor_hashes"]
    jobs_mod.JOBS["purge_visitor_hashes"] = boom
    try:
        with pytest.raises(RuntimeError):
            run_job("purge_visitor_hashes", factory, application=application)
    finally:
        jobs_mod.JOBS["purge_visitor_hashes"] = original
    db = factory()
    run = db.query(JobRun).filter(JobRun.job_name == "purge_visitor_hashes").order_by(JobRun.id.desc()).first()
    assert run.status == "failed" and "boom" in run.error
    db.close()
    # Lock was released: the very next run executes instead of skipped_locked.
    assert "purged_hashes" in run_job("purge_visitor_hashes", factory, application=application)


def test_purge_trash_removes_stale_site_and_trash_dir(make_client):
    from app.models import Site

    client, application = make_client()
    h, _email = _register(client, application)
    site, _sub = _make_site(client, h)
    factory = application.state.session_factory
    trash_dir = application.state.settings.publish_dir / "_trash" / f"{site['subdomain']}-old"
    trash_dir.mkdir(parents=True)
    (trash_dir / "index.html").write_text("stale", encoding="utf-8")
    db = factory()
    row = db.query(Site).filter(Site.id == site["id"]).first()
    row.deleted_at = utcnow() - timedelta(days=31)
    db.commit()
    db.close()
    out = run_job("purge_trash", factory, application=application)
    assert out["purged_sites"] == 1
    assert not trash_dir.exists()
    db = factory()
    assert db.query(Site).filter(Site.id == site["id"]).first() is None
    db.close()


def test_preferences_toggle(make_client):
    client, application = make_client()
    h, _email = _register(client, application)
    r = client.put("/api/me/preferences", headers=h, json={"email_notifications": False})
    assert r.status_code == 200 and r.json()["email_notifications"] is False
