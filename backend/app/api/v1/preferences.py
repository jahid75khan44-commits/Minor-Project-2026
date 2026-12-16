from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional

from app.api.dependencies import get_current_user
from app.db.models import User
from app.db.repository import repo


router = APIRouter(prefix="/preferences", tags=["User Preferences"])


class PreferencesPayload(BaseModel):
    temperature_unit: Optional[str] = None
    language: Optional[str] = None
    occupation: Optional[str] = None
    theme: Optional[str] = None
    voice_speed: Optional[float] = None
    notifications_enabled: Optional[bool] = None


@router.get("")
def get_preferences(user: User = Depends(get_current_user)):
    return repo.get_preferences(user.id)


@router.put("")
def update_preferences(payload: PreferencesPayload, user: User = Depends(get_current_user)):
    return repo.update_preferences(user.id, payload.model_dump(exclude_none=True))
