"""Media library (Wave 2.9): magic-byte validation, Pillow re-encode
(strips EXIF/GPS), 320px thumbnails, random public ids, storage quota."""
import io
import secrets
import string
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import config
from ..deps import get_current_user, get_db
from ..errors import ApiError
from ..models import Media, Site, User
from ..services.out import media_out
from ..services.plans import check_storage_limit
from ..services.publish import write_published

router = APIRouter()

ALLOWED_MEDIA = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                 ".webp": "image/webp", ".gif": "image/gif"}
MAX_PIXELS = 25_000_000


def _new_public_id() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(12))


def _sniff(content: bytes) -> tuple[str, str] | None:
    """Return (mime, pillow_format) from magic bytes, else None."""
    if content[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png", "PNG"
    if content[:3] == b"\xff\xd8\xff":
        return "image/jpeg", "JPEG"
    if content[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif", "GIF"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp", "WEBP"
    return None


def _reencode(content: bytes, pil_format: str):
    """Re-encode with Pillow (strips EXIF/GPS/metadata); cap pixel count.
    Returns (image_bytes, thumb_bytes, width, height)."""
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    img = Image.open(io.BytesIO(content))
    img.load()
    if (img.width or 0) * (img.height or 0) > MAX_PIXELS:
        raise ApiError(422, "Image dimensions too large", code="image_too_large")
    if img.mode not in ("RGB", "L", "RGBA", "P"):
        img = img.convert("RGB")
    elif img.mode == "P":
        img = img.convert("RGBA" if "transparency" in img.info else "RGB")
    buf = io.BytesIO()
    save_kwargs = {"format": pil_format}
    if pil_format == "JPEG":
        if img.mode == "RGBA":
            img = img.convert("RGB")
        save_kwargs.update(optimize=True, quality=88)
    elif pil_format == "PNG":
        save_kwargs.update(optimize=True)
    img.save(buf, **save_kwargs)
    thumb = img.copy()
    thumb.thumbnail((320, 320))
    tbuf = io.BytesIO()
    tfmt = "JPEG" if thumb.mode in ("RGB", "L") else "PNG"
    thumb.save(tbuf, format=tfmt, optimize=True)
    return buf.getvalue(), tbuf.getvalue(), img.width, img.height


@router.post("/api/media")
async def upload_media(request: Request, file: UploadFile = File(...), alt_text: str = Form(""),
                       db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    lim = getattr(request.app.state, "rate_limiter", None)
    if lim is not None and not lim.hit(f"upload:{user.id}", 60, 60):
        raise ApiError(429, "Too many uploads. Please try again later.", code="rate_limited")
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_MEDIA:
        raise HTTPException(422, f"Only images allowed: {sorted(ALLOWED_MEDIA)}")
    # Stream with the size cap (never trust Content-Length alone).
    chunks, total = [], 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > config.MAX_MEDIA_BYTES:
            raise HTTPException(413, "File too large")
        chunks.append(chunk)
    content = b"".join(chunks)
    if not content:
        raise HTTPException(422, "Empty file")
    sniffed = _sniff(content)
    if sniffed is None:
        raise ApiError(422, "Invalid image file", code="invalid_image")
    mime, pil_format = sniffed
    if ALLOWED_MEDIA[ext] != mime:
        raise ApiError(422, "Image content does not match its file type", code="invalid_image")
    check_storage_limit(db, user, len(content))
    try:
        clean, thumb_bytes, _w, _h = _reencode(content, pil_format)
    except ApiError:
        raise
    except Exception:
        raise ApiError(422, "Invalid image file", code="invalid_image")
    if len(clean) > config.MAX_MEDIA_BYTES:
        raise HTTPException(413, "File too large")
    stored = f"{user.id}_{uuid.uuid4().hex}{ext}"
    thumb_name = stored + ".thumb.jpg"
    dest_dir = Path(config.MEDIA_DIR) / str(user.id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    (dest_dir / stored).write_bytes(clean)
    (dest_dir / thumb_name).write_bytes(thumb_bytes)
    pub = _new_public_id()
    while db.query(Media).filter(Media.public_id == pub).first():
        pub = _new_public_id()
    m = Media(owner_id=user.id, stored_name=stored, original_name=file.filename or stored,
              content_type=mime, size_bytes=len(clean), public_id=pub,
              alt_text=(alt_text or "")[:500], thumb_name=thumb_name)
    db.add(m)
    db.commit()
    db.refresh(m)
    return media_out(m)


@router.get("/api/media")
def list_media(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Media)
    if user.role == "user":
        q = q.filter(Media.owner_id == user.id)
    return [media_out(m) for m in q.order_by(Media.id.desc()).all()]


@router.get("/media/{public_id}")
def serve_media(public_id: str, variant: str | None = None, db: Session = Depends(get_db)):
    # Numeric ids are enumerable and no longer served (Wave 2.9).
    if public_id.isdigit():
        raise HTTPException(404, "Media not found")
    m = db.query(Media).filter(Media.public_id == public_id).first()
    if not m:
        raise HTTPException(404, "Media not found")
    if variant == "thumb" and getattr(m, "thumb_name", None):
        f = Path(config.MEDIA_DIR) / str(m.owner_id) / m.thumb_name
        mime = "image/jpeg"
        if not f.exists():
            f = Path(config.MEDIA_DIR) / str(m.owner_id) / m.stored_name
            mime = m.content_type
    else:
        f = Path(config.MEDIA_DIR) / str(m.owner_id) / m.stored_name
        mime = m.content_type
    if not f.exists():
        raise HTTPException(404, "Media file missing")
    return FileResponse(f, media_type=mime, headers={"X-Content-Type-Options": "nosniff"})


class AltIn(BaseModel):
    alt_text: str


@router.put("/api/media/{media_id}")
def update_media(media_id: int, body: AltIn, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    m = db.get(Media, media_id)
    if not m or (user.role == "user" and m.owner_id != user.id):
        raise HTTPException(404, "Media not found")
    m.alt_text = (body.alt_text or "")[:500]
    db.commit(); db.refresh(m)
    return media_out(m)


@router.delete("/api/media/{media_id}")
def delete_media(media_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    m = db.get(Media, media_id)
    if not m or (user.role == "user" and m.owner_id != user.id):
        raise HTTPException(404, "Media not found")
    for name in (m.stored_name, getattr(m, "thumb_name", "") or ""):
        if name:
            f = Path(config.MEDIA_DIR) / str(m.owner_id) / name
            if f.exists():
                f.unlink()
    for s in db.query(Site).filter(Site.hero_image_id == m.id).all():
        s.hero_image_id = None
        s.hero_public_id = None
        if s.status == "published":
            write_published(s, db)
    db.delete(m)
    db.commit()
    return {"deleted": media_id}
