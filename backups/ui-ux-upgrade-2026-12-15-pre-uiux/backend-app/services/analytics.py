"""Privacy-preserving site analytics (D7, Wave 3.5).

Cookie-less, off the request path: hits are buffered in memory and flushed
every 30s (scheduler) and on shutdown. Uniques use a daily-rotating salted
hash `sha256(site|day|ip|ua|salt)`; raw IPs are never stored. Bot UAs are
counted separately from views.
"""
import hashlib
import json
from collections import deque
from datetime import datetime, timezone
from urllib.parse import urlparse

BOT_MARKERS = ("bot", "crawler", "spider", "curl", "wget", "python-requests",
               "httpx", "headless", "lighthouse", "pingdom", "uptimerobot")


def is_bot(ua: str) -> bool:
    low = (ua or "").lower()
    return any(m in low for m in BOT_MARKERS)


def device_of(ua: str) -> str:
    low = (ua or "").lower()
    if any(m in low for m in ("iphone", "android", "mobile", "ipad")):
        return "mobile"
    return "desktop"


def referrer_domain(referer: str) -> str:
    if not referer:
        return "direct"
    try:
        host = urlparse(referer).netloc
    except Exception:
        return "direct"
    return (host or "direct")[:120]


class AnalyticsBuffer:
    def __init__(self, settings=None):
        self.settings = settings
        self._queue: deque = deque()
        self.maxlen = 10000

    def record(self, site_id: int, ip: str, ua: str, referer: str = "") -> None:
        if len(self._queue) >= self.maxlen:
            self._queue.popleft()
        self._queue.append({"site_id": site_id, "ip": ip or "", "ua": ua or "",
                            "referer": referer or ""})

    def __len__(self):
        return len(self._queue)

    def _salt(self, day) -> str:
        secret = getattr(self.settings, "jwt_secret", "") if self.settings else ""
        return hashlib.sha256(f"{day.isoformat()}:{secret}".encode()).hexdigest()

    def flush(self, session_factory) -> int:
        from ..models import SiteStatDaily, VisitorHash

        if not self._queue:
            return 0
        items = list(self._queue)
        self._queue.clear()
        db = session_factory()
        try:
            today = datetime.now(timezone.utc).date()
            salt = self._salt(today)
            touched: dict[tuple, dict] = {}
            seen_hashes: set = set()
            for it in items:
                site_id = it["site_id"]
                key = (site_id, today)
                bucket = touched.setdefault(key, {"views": 0, "bots": 0, "uniques": 0,
                                                  "referrers": {}, "devices": {}})
                ua = it["ua"]
                if is_bot(ua):
                    bucket["bots"] += 1
                    continue
                bucket["views"] += 1
                dom = referrer_domain(it["referer"])
                bucket["referrers"][dom] = bucket["referrers"].get(dom, 0) + 1
                dev = device_of(ua)
                bucket["devices"][dev] = bucket["devices"].get(dev, 0) + 1
                hv = hashlib.sha256(
                    f"{site_id}|{today.isoformat()}|{it['ip']}|{ua}|{salt}".encode()).hexdigest()
                hkey = (site_id, today, hv)
                if hkey in seen_hashes:
                    continue
                seen_hashes.add(hkey)
                exists = db.query(VisitorHash).filter(
                    VisitorHash.site_id == site_id, VisitorHash.day == today,
                    VisitorHash.hash == hv).first()
                if not exists:
                    db.add(VisitorHash(site_id=site_id, day=today, hash=hv))
                    db.flush()
                    bucket["uniques"] += 1
            for (site_id, day), b in touched.items():
                row = db.query(SiteStatDaily).filter(
                    SiteStatDaily.site_id == site_id, SiteStatDaily.day == day).first()
                if row is None:
                    row = SiteStatDaily(site_id=site_id, day=day, views=0, uniques=0, bots=0,
                                        referrers="{}", devices="{}")
                    db.add(row)
                    db.flush()
                row.views = (row.views or 0) + b["views"]
                row.bots = (row.bots or 0) + b["bots"]
                row.uniques = (row.uniques or 0) + b["uniques"]
                for attr, inc in (("referrers", b["referrers"]), ("devices", b["devices"])):
                    try:
                        cur = json.loads(getattr(row, attr) or "{}")
                    except Exception:
                        cur = {}
                    for k, v in inc.items():
                        cur[k] = cur.get(k, 0) + v
                    if attr == "referrers":
                        cur = dict(sorted(cur.items(), key=lambda kv: -kv[1])[:10])
                    setattr(row, attr, json.dumps(cur, ensure_ascii=False))
            db.commit()
            return len(items)
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
