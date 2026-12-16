import logging
from typing import Any, Dict

import httpx

from app.core.cache import TTLCache
from app.core.config import settings
from app.core.errors import ProviderUnavailable
from app.providers.base import BaseWeatherProvider
from app.core.http_client import fetch_json_with_retry

logger = logging.getLogger(__name__)

CURRENT_VARS = (
    "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,rain,weather_code,"
    "surface_pressure,wind_speed_10m,wind_direction_10m,wind_gusts_10m,cloud_cover"
)
HOURLY_VARS = (
    "temperature_2m,precipitation_probability,precipitation,weather_code,wind_speed_10m,"
    "wind_gusts_10m,uv_index,visibility"
)
DAILY_VARS = (
    "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,"
    "precipitation_probability_max,uv_index_max,sunrise,sunset"
)


class OpenMeteoProvider(BaseWeatherProvider):
    name = "Open-Meteo"

    def __init__(self, cache: TTLCache | None = None):
        self.base_url = settings.OPEN_METEO_BASE_URL
        self.cache = cache or TTLCache(settings.WEATHER_CACHE_TTL_SECONDS)

    async def get_forecast(self, lat: float, lon: float) -> Dict[str, Any]:
        key = f"{round(lat, 2)}:{round(lon, 2)}"
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        params = {
            "latitude": lat,
            "longitude": lon,
            "current": CURRENT_VARS,
            "hourly": HOURLY_VARS,
            "daily": DAILY_VARS,
            "timezone": "auto",
            "forecast_days": 7,
            "wind_speed_unit": "kmh",
        }
        try:
            async with httpx.AsyncClient(timeout=settings.HTTP_TIMEOUT_SECONDS) as client:
                res = await client.get(f"{self.base_url}/forecast", params=params)
                res.raise_for_status()
                data = res.json()
        except httpx.HTTPError as exc:
            logger.error("Open-Meteo request failed: %s", exc)
            raise ProviderUnavailable("The weather data provider (Open-Meteo) is unavailable. Try again shortly.") from exc
        except ValueError as exc:
            raise ProviderUnavailable("Weather provider returned an invalid response.") from exc
        self.cache.set(key, data)
        return data

    async def get_air_quality(self, lat: float, lon: float) -> Dict[str, Any]:
        params = {
            "latitude": lat,
            "longitude": lon,
            "current": (
                "us_aqi,european_aqi,pm2_5,pm10,nitrogen_dioxide,"
                "sulphur_dioxide,ozone,carbon_monoxide"
            ),
            "timezone": "auto",
        }
        return await fetch_json_with_retry(
            settings.OPEN_METEO_AQI_URL,
            provider="Open-Meteo Air Quality",
            params=params,
        )
