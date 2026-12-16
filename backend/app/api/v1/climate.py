from typing import Optional

from fastapi import APIRouter, Query

from app.location.location_engine import location_engine
from app.services.climate_service import climate_service

router = APIRouter(prefix="/climate", tags=["Climate Analytics"])


@router.get("/trend")
async def get_climate_trend(
    location: Optional[str] = Query(None, max_length=100, description="PIN code or place name"),
    lat: Optional[float] = Query(None, ge=-90, le=90),
    lon: Optional[float] = Query(None, ge=-180, le=180),
):
    loc = await location_engine.resolve_location(location, lat, lon)
    return await climate_service.get_historical_trends(loc.latitude, loc.longitude, loc.name)
