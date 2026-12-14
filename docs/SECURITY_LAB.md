# Security Lab — OxyCare BD (Wave 2)

> **Ethical testing rule for every lab below:** you may only run these
> attacks against a system you own or are explicitly authorised to test —
> in practice, your own local test instance (`TestClient` / local server
> with a throwaway database). Never test against third-party systems.

Explanations are in Banglish (বাংলা script + English technical terms);
all code and commands are in English. Each item has a matching regression
test in `backend/tests/test_security_lab.py`.

---

## 1. Default-secret JWTForgery

**(1) How it works**
আগে `JWT_SECRET`-এর একটা built-in default ছিল — `"dev-only-change-me-in-production"`। কোনো server সেই default secret নিয়ে চললে, যে কেউ নিজের machine থেকে valid-looking JWT বানিয়ে ফেলতে পারে: শুধু `sub` (user id), `email` আর `role` বসিয়ে sign করলেই server ভাববে আপনি সেই user, এমনকি `super_admin`ও হতে পারেন। Password জানার দরকারই নেই।

**(2) Vulnerable code** (pre-fix, from Git history baseline `config.py`/`security.py`)
```python
DEFAULT_JWT_SECRET = "dev-only-change-me-in-production"
JWT_SECRET = os.getenv("JWT_SECRET", DEFAULT_JWT_SECRET)

# security.py — 7-day token, secret taken straight from config
payload = {"sub": str(user.id), "email": user.email, "role": user.role,
           "exp": datetime.now(timezone.utc) + timedelta(days=7)}
return jwt.encode(payload, config.JWT_SECRET, algorithm=config.JWT_ALG)
```

**(3) Ethical testing** (local test instance only)
```python
# backend/tests/test_security_lab.py::test_lab1_default_secret_forgery_rejected
forged = pyjwt.encode({"sub": str(uid), "email": email, "role": "super_admin"},
                      DEFAULT_JWT_SECRET, algorithm="HS256")
assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
```

**(4) Secure fix**
Launcher এখন random 48-char secret generate করে (Wave 0-এ verify করা), production-এ `config.validate_config()` default secret থাকলে startup-ই refuse করে, আর test instance-এর secret আলাদা হলে forged token 401 পায়। Fix: Wave 2 (`backend/app/config.py`, `backend/app/security.py`, `backend/app/deps.py`); regression test উপরে দেওয়া হলো।

---

## 2. IDOR via sequential media ids

**(1) How it works**
আগে media URL ছিল `/media/1`, `/media/2`, `/media/3`… মানে sequential id। Login ছাড়াই যেকোনো সংখ্যা বসিয়ে অন্যের uploaded image দেখা যেত — এটাই Insecure Direct Object Reference (IDOR)। সংখ্যা অনুমান করা সহজ, তাই পুরো media library enumerate করা যেত।

**(2) Vulnerable code**
```python
@app.get("/media/{media_id}")
def serve_media(media_id: int, db: Session = Depends(get_db)):  # no auth at all
    m = db.get(Media, media_id)
    ...
    return FileResponse(f, media_type=m.content_type)
```

**(3) Ethical testing**
```python
# test_lab2_media_idor_numeric_ids_not_served
assert client.get(f"/media/{body['id']}").status_code == 404   # numeric id dead
assert client.get(body["url"]).status_code == 200              # random public id works
assert client.delete(f"/api/media/{body['id']}", headers=other_user).status_code == 404
```

**(4) Secure fix**
প্রতিটি media-র জন্য random 12-char `public_id` (`/media/<public_id>`), numeric route 404, thumbnail `/media/<public_id>?variant=thumb`। Fix: Wave 2 (`backend/app/routers/media.py`, Alembic `0002_security` backfill + republish)।

---

## 3. Upload validation bypass (extension-only)

**(1) How it works**
আগে শুধু file extension দেখা হতো (`.png` হলেই চলবে), content যাচাই করা হতো না। তাই `.png` নামে যেকোনো harmful file upload করা যেত, আর EXIF/GPS metadata-সহ original file-ই store হতো — privacy leak।

**(2) Vulnerable code**
```python
ext = Path(file.filename or "").suffix.lower()   # extension only!
if ext not in ALLOWED_MEDIA:
    raise HTTPException(422, ...)
content = await file.read()
(dest_dir / stored).write_bytes(content)          # raw bytes saved as-is
```

**(3) Ethical testing**
```python
# test_lab3_upload_validation_bypass_blocked
fake = client.post("/api/media", files={"file": ("pic.png", b"not an image", "image/png")})
assert fake.status_code == 422  # magic bytes check
assert client.post("/api/media", files={"file": ("pic.jpg", PNG_BYTES, "image/jpeg")}).status_code == 422
```

**(4) Secure fix**
Magic bytes (PNG/JPEG/GIF/WebP signature) + Pillow দিয়ে re-encode (EXIF strip), 25MP pixel cap (decompression-bomb guard), streamed size cap, 320px thumbnail। Fix: Wave 2 (`backend/app/routers/media.py::_sniff`, `_reencode`)।

---

## 4. Login brute force / credential stuffing

**(1) How it works**
আগে login-এ কোনো rate limit বা lockout ছিল না। Attacker একটার পর একটা password try করে যেতে পারত — credential stuffing (অন্য site থেকে leak হওয়া password list দিয়ে ঢোকার চেষ্টা) এখানে থামানোর কিছুই ছিল না।

**(2) Vulnerable code**
```python
@app.post("/api/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.query(User).filter(User.email == body.email.lower()).first()
    if not u or not verify_password(body.password, u.hashed_password):
        raise HTTPException(401, "Invalid email or password")   # unlimited retries
```

**(3) Ethical testing**
```python
# test_lab4_lockout_after_five_failures — local throwaway account only
for _ in range(5):
    client.post("/api/auth/login", json={"email": email, "password": "WrongPass123!"})
# correct password still refused while locked (generic message, no hint)
assert client.post("/api/auth/login", json={"email": email, "password": "Password123!"}).status_code == 401
```

**(4) Secure fix**
Per-IP+email rate limit (`RateLimiter`, in-memory — single-process limitation documented in code), DB-তে lockout counter: 5 failure → 15 minute `locked_until`, generic error, `security.account_locked` audit event। Fix: Wave 2 (`backend/app/routers/auth.py`, `backend/app/services/security_ops.py`)।

---

## 5. Refresh-token theft and replay

**(1) How it works**
আগে 7 দিনের JWT `localStorage`-তে থাকত। কোনো XSS হলে attacker সেই token চুরি করে নিজের machine থেকে ব্যবহার করতে পারত, আর logout করলেও token valid থাকত — আসল revoke ছিল না। Refresh token চুরি হলে replay করেও ধরা পড়ত না।

**(2) Vulnerable code**
```javascript
// panel.js (pre-fix)
function token() { return localStorage.getItem(TOKEN_KEY) || ""; }
localStorage.setItem(TOKEN_KEY, r.token);
```
```python
"exp": datetime.now(timezone.utc) + timedelta(days=7)  # long-lived, irrevocable
```

**(3) Ethical testing**
```python
# test_lab5_refresh_reuse_revokes_family
old_raw = client.cookies.get("oxy_rt")
client.post("/api/auth/refresh")            # rotates: old token now revoked
client.cookies.set("oxy_rt", old_raw)       # replay the rotated-out token
assert client.post("/api/auth/refresh").status_code == 401
# ...and the whole family (including the newest token) is revoked
```

**(4) Secure fix**
15-minute access token (panel memory-তে), HttpOnly `oxy_rt` refresh cookie (`SameSite=Strict`, path `/api/auth`), rotation + reuse detection → পুরো family revoke + security event, server-side session list/revoke, `Origin` check। Fix: Wave 2 (D4; `backend/app/routers/auth.py`, `backend/app/services/security_ops.py`, `frontend/assets/js/panel.js`)।

---

## 6. Stored XSS through site content + CSV injection in exports

**(1) How it works**
User তার site-এর title/hero-তে `<script>` বসাতে পারে। Published page-এ সেটা raw HTML হয়ে গেলে visitor-এর browser-এ script চলবে (stored XSS)। অন্যদিকে admin CSV export-এ cell `=cmd` দিয়ে শুরু হলে spreadsheet সেটাকে formula হিসেবে চালাতে পারে — এটা CSV injection।

**(2) Vulnerable code** (pattern to avoid; baseline renderer already escaped, exports did not exist)
```python
# unsafe pattern — never interpolate user text into HTML/CSV raw:
page_html = f"<h1>{site.title}</h1>"        # XSS if title is unescaped
writer.writerow([user_input])               # "=cmd" becomes a spreadsheet formula
```

**(3) Ethical testing**
```python
# test_lab6_stored_xss_escaped_and_csv_guard
page = client.get(f"/site/{sub}/").text
assert "<script>alert(1)</script>" not in page
assert "&lt;script&gt;" in page
assert csv_safe("=cmd") == "'=cmd"          # leading = + - @ prefixed with '
```

**(4) Secure fix**
Renderer সব user text `html.escape()` করে (baseline থেকে ছিল, regression test যোগ হলো), generated pages-এ CSP `default-src 'none'`, panel-এ `textContent`-only rendering, CSV cells-এর জন্য `csv_safe()` prefix guard। Fix: Wave 2 (`backend/app/render.py`, `backend/app/routers/admin.py::csv_safe`, `backend/app/security_headers.py`)।

---

## 7. Account enumeration via password reset

**(1) How it works**
Reset endpoint যদি "user পাওয়া গেছে" আর "user নেই" — দুটো আলাদা message দেয়, তাহলে attacker বুঝতে পারে কোন email দিয়ে account খোলা আছে। এই তথ্য দিয়ে targeted phishing/brute force সহজ হয়।

**(2) Vulnerable code** (anti-pattern)
```python
if not user:
    raise HTTPException(404, "No account with that email")  # leaks existence
send_reset_email(user)
return {"ok": True}
```

**(3) Ethical testing**
```python
# test_lab7_forgot_password_no_enumeration — local test accounts only
a = client.post("/api/auth/forgot-password", json={"email": existing_email})
b = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
assert a.status_code == b.status_code == 200 and a.json() == b.json()
```

**(4) Secure fix**
সবসময় identical response (`"If an account exists, a reset link has been sent."`), rate limit per IP+email, single-use hashed token (1h), reset-এ সব session revoke। Fix: Wave 2 (`backend/app/routers/auth.py::forgot_password`, `reset_password`)।

---

## 8. Missing security headers (clickjacking, MIME sniffing)

**(1) How it works**
Security header না থাকলে browser অনেক unsafe আচরণ করে: panel অন্য site-এর `<iframe>`-এ বসিয়ে clickjacking করা যায়, server একটা content-type পাঠালেও browser আন্দাজে অন্য MIME ধরে নিতে পারে (MIME sniffing), আর sensitive page HTTPS ছাড়া load হলেও HSTS সতর্ক করে না।

**(2) Vulnerable code** (baseline: no middleware at all)
```python
# baseline responses had only vary/content-length/content-type:
# GET /  -> {'vary': 'Cookie', 'content-type': 'text/html; charset=utf-8'}  (no CSP!)
```

**(3) Ethical testing**
```bash
curl -si http://127.0.0.1:8000/app | grep -i "content-security-policy"
curl -si http://127.0.0.1:8000/api/health | grep -i "x-content-type-options"
```
```python
# test_lab8_security_headers asserts CSP/nosniff/Referrer-Policy on /, /app,
# /api/health, /site/<sub>/ and a 404.
```

**(4) Secure fix**
Panel CSP (`script-src 'self'`, `frame-ancestors 'none'`), generated-site CSP (`default-src 'none'`), `nosniff`, `Referrer-Policy`, `Permissions-Policy` (camera/mic/location deny), HSTS শুধু HTTPS-এ, request-body limit। Panel/public page থেকে inline `style=`/handler সরানো হয়েছে। Fix: Wave 2 (`backend/app/security_headers.py`)।
