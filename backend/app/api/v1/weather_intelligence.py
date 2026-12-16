from fastapi import APIRouter, Query
from typing import Optional

from app.services.weather_intelligence_service import weather_intelligence


router = APIRouter(prefix="/intelligence", tags=["Weather Intelligence"])


@router.get("/aqi")
async def get_air_quality(
    location: Optional[str] = Query(None, max_length=100),
    lat: Optional[float] = Query(None, ge=-90, le=90),
    lon: Optional[float] = Query(None, ge=-180, le=180),
):
    return await weather_intelligence.get_air_quality(location, lat, lon)


@router.get("/risks")
async def get_risk_summary(
    location: Optional[str] = Query(None, max_length=100),
    lat: Optional[float] = Query(None, ge=-90, le=90),
    lon: Optional[float] = Query(None, ge=-180, le=180),
):
    return await weather_intelligence.get_risk_summary(location, lat, lon)
