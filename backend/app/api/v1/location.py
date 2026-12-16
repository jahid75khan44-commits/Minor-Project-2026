from fastapi import APIRouter, HTTPException, Path, Query
from typing import List, Optional
from app.schemas.location import PincodeDetails, LocationResolveResponse
from app.location.pincode_service import pincode_service
from app.location.location_engine import location_engine

router = APIRouter(prefix="/location", tags=["Location & Geospatial"])

@router.get("/pincode/{pin}", response_model=PincodeDetails)
async def get_pincode_details(pin: str = Path(..., pattern=r"^\d{6}$")):
    res = pincode_service.get_by_pincode(pin)
    if not res:
        raise HTTPException(status_code=404, detail=f"Pincode {pin} not found in India Post directory.")
    return res

@router.get("/search", response_model=List[PincodeDetails])
async def search_locations(q: str = Query(..., min_length=3, max_length=100, description="Post office or district name")):
    return pincode_service.search_by_name(q)

@router.get("/resolve", response_model=LocationResolveResponse)
async def resolve_location(
    q: Optional[str] = Query(None, description="PIN code or city name"),
    lat: Optional[float] = Query(None, ge=-90, le=90, description="Latitude"),
    lon: Optional[float] = Query(None, ge=-180, le=180, description="Longitude")
):
    loc = await location_engine.resolve_location(q, lat, lon)
    return LocationResolveResponse(
        query=q or "coords",
        resolved_name=loc.name,
        pincode=loc.pincode,
        district=loc.district,
        state=loc.state,
        latitude=loc.latitude,
        longitude=loc.longitude,
        approximate=loc.approximate,
    )
