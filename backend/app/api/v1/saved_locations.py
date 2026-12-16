from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from app.api.dependencies import get_current_user
from app.db.models import User
from app.db.repository import repo


router = APIRouter(prefix="/locations", tags=["Saved Locations"])


class SavedLocationPayload(BaseModel):
    label: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=180)
    pincode: Optional[str] = Field(default=None, max_length=10)
    district: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


@router.get("")
def list_locations(user: User = Depends(get_current_user)):
    return repo.list_saved_locations(user.id)


@router.post("")
def add_location(payload: SavedLocationPayload, user: User = Depends(get_current_user)):
    return repo.add_saved_location(user.id, payload.model_dump())


@router.delete("/{location_id}")
def delete_location(location_id: str, user: User = Depends(get_current_user)):
    if not repo.delete_saved_location(user.id, location_id):
        raise HTTPException(status_code=404, detail="Saved location not found.")
    return {"status": "deleted", "id": location_id}
