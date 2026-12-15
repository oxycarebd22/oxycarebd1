#!/usr/bin/env python
"""Load/concurrency smoke (Wave 6.2): 50 concurrent requests at key public
routes + the analytics path; reports p50/p95 and verifies the analytics
buffer flush loses nothing and SQLite writes do not lock-fail.
Runs in-process against an isolated temp app (no server, no network)."""
import asyncio
import re
import statistics
import sys
import tempfile
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import httpx  # noqa: E402


async def main():
    from app.config import Settings
    from app.main import create_app, init_db_for

    tmp = Path(tempfile.mkdtemp())
    settings = Settings(database_url=f"sqlite:///{(tmp / 'load.db').as_posix()}",
                        jwt_secret="load-smoke-secret-key-long-enough-123456",
                        publish_dir=tmp / "pub", bootstrap_admin_password="AdminPass123!",
                        app_env="development")
    app = create_app(settings)
    init_db_for(settings, app.state.engine, app.state.session_factory)
    transport = httpx.ASGITransport(app=app)
    limits = httpx.Limits(max_connections=50)
    async with httpx.AsyncClient(transport=transport, limits=limits, base_url="http://test") as client:
        email = f"load-{uuid.uuid4().hex[:8]}@example.com"
        r = await client.post("/api/auth/register", json={"name": "Load User", "email": email, "password": "Password123!"})
        token = r.json()["token"]
        for entry in reversed(app.state.dev_outbox):
            if entry["to"] == email:
                m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
                if m:
                    await client.post("/api/auth/verify-email", json={"token": m.group(1)})
                break
        h = {"Authorization": f"Bearer {token}"}
        sub = "load-shop"
        r = await client.post("/api/sites", headers=h, json={"name": "Load Shop", "subdomain": sub, "title": "Load Shop", "hero_text": "hello"})
        sid = r.json()["id"]
        await client.post(f"/api/sites/{sid}/publish", headers=h)

        paths = ["/", "/app", "/api/health", f"/site/{sub}/", "/api/plans"]
        total = 50
        latencies = []
        statuses = {}

        async def one(i):
            path = paths[i % len(paths)]
            t0 = time.perf_counter()
            resp = await client.get(path, headers={"User-Agent": "LoadSmoke/1.0"})
            latencies.append((time.perf_counter() - t0) * 1000)
            statuses[resp.status_code] = statuses.get(resp.status_code, 0) + 1

        await asyncio.gather(*[one(i) for i in range(total)])
        flushed = app.state.analytics_buffer.flush(app.state.session_factory)
        latencies.sort()
        p50 = statistics.median(latencies)
        p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))]
        print(f"requests={total} statuses={statuses}")
        print(f"latency_ms p50={p50:.1f} p95={p95:.1f} max={latencies[-1]:.1f}")
        print(f"analytics flushed={flushed} expected_site_hits={total // len(paths)}")
        assert statuses.get(200, 0) == total, statuses
        assert flushed == total // len(paths), (flushed, total // len(paths))
        print("load smoke OK: no lost analytics hits, no lock failures")


if __name__ == "__main__":
    asyncio.run(main())
