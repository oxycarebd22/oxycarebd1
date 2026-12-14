from fastapi import APIRouter

router = APIRouter()

import uuid
from pathlib import Path

from fastapi import Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from .. import config
from ..deps import get_current_user, get_db
from ..models import Media, Site, User
from ..services.out import media_out
from ..services.publish import write_published

ALLOWED_MEDIA = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                 ".webp": "image/webp", ".gif": "image/gif"}


@router.post("/api/media")
async def upload_media(file: UploadFile = File(...), db: Session = Depends(get_db),
                       user: User = Depends(get_current_user)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_MEDIA:
        raise HTTPException(422, f"Only images allowed: {sorted(ALLOWED_MEDIA)}")
    content = await file.read()
    if len(content) > config.MAX_MEDIA_BYTES:
        raise HTTPException(413, "File too large")
    if not content:
        raise HTTPException(422, "Empty file")
    stored = f"{user.id}_{uuid.uuid4().hex}{ext}"
    dest_dir = config.MEDIA_DIR / str(user.id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    (dest_dir / stored).write_bytes(content)
    m = Media(owner_id=user.id, stored_name=stored, original_name=file.filename or stored,
              content_type=ALLOWED_MEDIA[ext], size_bytes=len(content))
    db.add(m); db.commit(); db.refresh(m)
    return media_out(m)


@router.get("/api/media")
def list_media(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Media)
    if user.role == "user":
        q = q.filter(Media.owner_id == user.id)
    return [media_out(m) for m in q.order_by(Media.id.desc()).all()]


@router.get("/media/{media_id}")
def serve_media(media_id: int, db: Session = Depends(get_db)):
    m = db.get(Media, media_id)
    if not m:
        raise HTTPException(404, "Media not found")
    f = config.MEDIA_DIR / str(m.owner_id) / m.stored_name
    if not f.exists():
        raise HTTPException(404, "Media file missing")
    return FileResponse(f, media_type=m.content_type)


@router.delete("/api/media/{media_id}")
def delete_media(media_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    m = db.get(Media, media_id)
    if not m or (user.role == "user" and m.owner_id != user.id):
        raise HTTPException(404, "Media not found")
    f = config.MEDIA_DIR / str(m.owner_id) / m.stored_name
    if f.exists():
        f.unlink()
    # clear hero references so published pages don't break
    for s in db.query(Site).filter(Site.hero_image_id == m.id).all():
        s.hero_image_id = None
        if s.status == "published":
            write_published(s)
    db.delete(m); db.commit()
    return {"deleted": media_id}
