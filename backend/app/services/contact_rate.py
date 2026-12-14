import time

_contact_hits: dict = {}
_CONTACT_LIMIT = 5
_CONTACT_WINDOW = 600


def _contact_rate_ok(ip: str) -> bool:
    now = time.time()
    hits = [t for t in _contact_hits.get(ip, []) if now - t < _CONTACT_WINDOW]
    _contact_hits[ip] = hits
    if len(hits) >= _CONTACT_LIMIT:
        return False
    hits.append(now)
    return True
