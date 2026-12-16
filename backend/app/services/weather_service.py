from typing import Optional

from app.alerts.warning_parser import WarningParser
from app.location.location_engine import location_engine
from app.providers.base import BaseWeatherProvider
from app.providers.imd_provider import IMDProvider
from app.providers.open_meteo_provider import OpenMeteoProvider
from app.providers.weather_normalizer import WeatherNormalizer
from app.schemas.weather import ForecastResponse, WeatherSnapshot


class WeatherService:
    def __init__(self, provider: Optional[BaseWeatherProvider] = None, imd: Optional[IMDProvider] = None):
        self.provider = provider or OpenMeteoProvider()
        self.imd = imd or IMDProvider()
    async def _build(self, location_query, lat, lon):
        loc = await location_engine.resolve_location(location_query, lat, lon)
        data = await self.provider.get_forecast(loc.latitude, loc.longitude)
        raw_warnings, status = await self.imd.get_district_warnings(loc.state, loc.district)
        warnings = WarningParser.parse_warnings(raw_warnings)
        snapshot = WeatherNormalizer.normalize_current(data, loc, warnings, status)
        return loc, data, snapshot

    async def get_current_weather(self, location_query: Optional[str] = None,
                                  lat: Optional[float] = None, lon: Optional[float] = None) -> WeatherSnapshot:
        _, _, snapshot = await self._build(location_query, lat, lon)
        return snapshot

    async def get_forecast(self, location_query: Optional[str] = None,
                           lat: Optional[float] = None, lon: Optional[float] = None) -> ForecastResponse:
        loc, data, snapshot = await self._build(location_query, lat, lon)
        return ForecastResponse(
            location=loc,
            current=snapshot,
            hourly=WeatherNormalizer.normalize_hourly(data, hours=48),
            daily=WeatherNormalizer.normalize_daily(data, days=7),
        )


weather_service = WeatherService()
