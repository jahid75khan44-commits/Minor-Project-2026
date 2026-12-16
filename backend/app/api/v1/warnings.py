from fastapi import APIRouter, Query
from typing import Optional
from app.schemas.weather import WarningResponse
from app.services.weather_service import weather_service

router = APIRouter(prefix="/warnings", tags=["Warnings & Alerts"])

@router.get("", response_model=WarningResponse)
async def get_warnings(
    location: Optional[str] = Query(None, max_length=100, description="PIN code or district"),
    lat: Optional[float] = Query(None, ge=-90, le=90, description="Latitude"),
    lon: Optional[float] = Query(None, ge=-180, le=180, description="Longitude")
):
    snapshot = await weather_service.get_current_weather(location, lat, lon)
    order = ["GREEN", "YELLOW", "ORANGE", "RED"]
    levels = [w.level for w in snapshot.warnings]
    if snapshot.warnings_status == "ok":
        highest = max(levels, key=order.index) if levels else "GREEN"
        note = "Official warnings from the configured source."
    else:
        highest = None
        note = ("No official warning source is connected, so absence of warnings here does NOT mean "
                "conditions are safe. Check mausam.imd.gov.in.")
    return WarningResponse(
        location=snapshot.location,
        active_warnings=snapshot.warnings,
        highest_severity=highest,
        total_warnings=len(snapshot.warnings),
        warnings_status=snapshot.warnings_status,
        note=note,
    )
