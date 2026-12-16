from fastapi import APIRouter, Path, Query
from typing import Optional
from app.schemas.weather import WeatherSnapshot, ForecastResponse
from app.services.weather_service import weather_service
from app.location.pincode_service import pincode_service

router = APIRouter(prefix="/weather", tags=["Weather"])

@router.get("/current", response_model=WeatherSnapshot)
async def get_current_weather(
    location: Optional[str] = Query(None, max_length=100, description="PIN code or city name"),
    lat: Optional[float] = Query(None, ge=-90, le=90, description="Latitude"),
    lon: Optional[float] = Query(None, ge=-180, le=180, description="Longitude")
):
    return await weather_service.get_current_weather(location, lat, lon)

@router.get("/forecast", response_model=ForecastResponse)
async def get_weather_forecast(
    location: Optional[str] = Query(None, max_length=100, description="PIN code or city name"),
    lat: Optional[float] = Query(None, ge=-90, le=90, description="Latitude"),
    lon: Optional[float] = Query(None, ge=-180, le=180, description="Longitude")
):
    return await weather_service.get_forecast(location, lat, lon)

@router.get("/pincode/{pin}", response_model=WeatherSnapshot)
async def get_weather_by_pincode(pin: str = Path(..., pattern=r"^\d{6}$")):
    return await weather_service.get_current_weather(location_query=pin)
