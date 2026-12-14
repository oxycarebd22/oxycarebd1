from fastapi import APIRouter

router = APIRouter()

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import db_ok  # noqa: F401
from ..deps import get_current_user, get_db
from ..models import Media, Plan, Site, User
from ..schemas import LoginIn, RegisterIn
from ..security import create_token, hash_password, needs_rehash, verify_password
from ..services.out import user_out


@router.post("/api/auth/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == body.email.lower()).first():
        raise HTTPException(409, "Email already registered")
    free = db.query(Plan).filter(Plan.name == "Free").first()
    u = User(name=body.name, email=body.email.lower(),
             hashed_password=hash_password(body.password), role="user",
             plan_id=free.id if free else None)
    db.add(u); db.commit(); db.refresh(u)
    return {"token": create_token(u), "user": user_out(u)}


@router.post("/api/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.query(User).filter(User.email == body.email.lower()).first()
    if not u or not verify_password(body.password, u.hashed_password):
        raise HTTPException(401, "Invalid email or password")
    if needs_rehash(u.hashed_password):
        u.hashed_password = hash_password(body.password)
        db.commit()
    return {"token": create_token(u), "user": user_out(u)}


@router.get("/api/auth/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    out = user_out(user)
    plan = db.get(Plan, user.plan_id) if user.plan_id else None
    out["plan_name"] = plan.name if plan else None
    out["max_sites"] = plan.max_sites if plan else None
    out["storage_mb"] = plan.storage_mb if plan else None
    out["sites_used"] = db.query(Site).filter(Site.owner_id == user.id).count()
    used = db.query(Media).filter(Media.owner_id == user.id).all()
    out["storage_used_mb"] = round(sum(m.size_bytes or 0 for m in used) / (1024 * 1024), 2)
    out["media_count"] = len(used)
    return out
