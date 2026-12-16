from typing import List, Optional

from pydantic import BaseModel


class LocationInfo(BaseModel):
    name: str
    latitude: float
    longitude: float
    pincode: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    # True when coordinates are a district/area estimate, not the exact place.
    approximate: bool = False


class WarningItem(BaseModel):
    level: str = "GREEN"  # GREEN, YELLOW, ORANGE, RED
    category: str = "General"
    headline: str = ""
    description: str = ""
    issued_at: Optional[str] = None
    source: str = "IMD"
    # "official" = issued by a government agency; "estimate" = computed by WeatherGPT from forecast data
    kind: str = "official"


class ForecastHourlyItem(BaseModel):
    time: str
    temperature: Optional[float] = None
    rain_probability: Optional[float] = None
    rain_mm: Optional[float] = None
    wind_speed: Optional[float] = None
    weather_code: Optional[int] = None
    weather_desc: Optional[str] = None
    uv_index: Optional[float] = None


class ForecastDailyItem(BaseModel):
    date: str
    temp_max: Optional[float] = None
    temp_min: Optional[float] = None
    rain_probability: Optional[float] = None
    precipitation_sum: Optional[float] = None
    weather_code: Optional[int] = None
    weather_desc: Optional[str] = None
    uv_index_max: Optional[float] = None
    sunrise: Optional[str] = None
    sunset: Optional[str] = None


class WeatherSnapshot(BaseModel):
    """Every measurement is Optional: None means 'the provider did not supply it'."""

    location: LocationInfo
    observed_at: Optional[str] = None  # provider-local time of the 'current' block
    timezone: Optional[str] = None
    temperature: Optional[float] = None
    feels_like: Optional[float] = None
    humidity: Optional[float] = None
    pressure: Optional[float] = None
    wind_speed: Optional[float] = None
    wind_direction: Optional[float] = None
    wind_gust: Optional[float] = None
    visibility: Optional[float] = None
    cloud_cover: Optional[float] = None
    rain: Optional[float] = None
    rain_probability: Optional[float] = None
    weather_code: Optional[int] = None
    weather_desc: Optional[str] = None
    uv_index: Optional[float] = None
    sunrise: Optional[str] = None
    sunset: Optional[str] = None
    warnings: List[WarningItem] = []
    # "ok" | "not_configured" | "unavailable" - whether an official warning source answered
    warnings_status: str = "not_configured"
    source: str = "Open-Meteo"
    model: str = "best_match"


class ForecastResponse(BaseModel):
    location: LocationInfo
    current: WeatherSnapshot
    hourly: List[ForecastHourlyItem] = []
    daily: List[ForecastDailyItem] = []
    source: str = "Open-Meteo"


class WarningResponse(BaseModel):
    location: LocationInfo
    active_warnings: List[WarningItem] = []
    highest_severity: Optional[str] = None  # None when no official source answered
    total_warnings: int = 0
    warnings_status: str = "not_configured"
    note: str = ""
