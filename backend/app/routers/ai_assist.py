"""M8b AI assist endpoint: suggestions into the draft (never auto-publish)."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db
from ..models import User
from ..services import ai_assist
from ..services.members import get_accessible_site, require_site_role
from ..services.notify import log_activity

router = APIRouter()


class SuggestIn(BaseModel):
    kind: str  # hero_text|section_text|seo_meta
    section_type: str = ""
    heading: str = Field(default="", max_length=300)
    current: str = Field(default="", max_length=2000)


@router.post("/api/sites/{site_id}/ai/suggest")
def suggest_copy(site_id: int, body: SuggestIn, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    site = get_accessible_site(site_id, db, user)
    require_site_role(db, site, user, "content")
    out = ai_assist.suggest(site, body.kind, body.section_type, body.heading, body.current)
    log_activity(db, user.id, "ai_suggest", {"site_id": site.id, "kind": body.kind})
    db.commit()
    return out
