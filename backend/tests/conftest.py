import pytest
import respx
from httpx import Response

from app.main import app
from app.services.weather_service import weather_service
from app.ai.llm_adapter import llm_adapter
from app.core.config import settings

OM_FORECAST = "https://api.open-meteo.com/v1/forecast"
GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"


def make_forecast_payload(temp=31.5, code=61, rain_prob_at_now=78, hours=72):
    """Synthetic Open-Meteo payload (test fixture only). 'now' is 2026-12-14T10:00."""
    times = [f"2026-12-{14 + h // 24:02d}T{h % 24:02d}:00" for h in range(hours)]
    return {
        "timezone": "Asia/Kolkata",
        "current": {
            "time": "2026-12-14T10:15", "temperature_2m": temp, "apparent_temperature": temp + 3,
            "relative_humidity_2m": 70, "precipitation": 1.2, "rain": 1.2, "weather_code": code,
            "surface_pressure": 1008.2, "wind_speed_10m": 12.4, "wind_direction_10m": 200,
            "wind_gusts_10m": 25.0, "cloud_cover": 80,
        },
        "hourly": {
            "time": times,
            "temperature_2m": [20 + (h % 24) * 0.5 for h in range(hours)],
            "precipitation_probability": [rain_prob_at_now if h == 10 else 5 for h in range(hours)],
            "precipitation": [0.0] * hours,
            "weather_code": [code] * hours,
            "wind_speed_10m": [10.0] * hours,
            "wind_gusts_10m": [20.0] * hours,
            "uv_index": [6.5 if h == 10 else 0.0 for h in range(hours)],
            "visibility": [9000.0 if h == 10 else 20000.0 for h in range(hours)],
        },
        "daily": {
            "time": [f"2026-12-{14 + d}" for d in range(7)],
            "weather_code": [code] * 7,
            "temperature_2m_max": [30 + d for d in range(7)],
            "temperature_2m_min": [20 + d for d in range(7)],
            "precipitation_sum": [2.0 * d for d in range(7)],
            "precipitation_probability_max": [10 * d for d in range(7)],
            "uv_index_max": [5.0 + d * 0.1 for d in range(7)],
            "sunrise": [f"2026-12-{14 + d}T06:55" for d in range(7)],
            "sunset": [f"2026-12-{14 + d}T17:35" for d in range(7)],
        },
    }


@pytest.fixture(autouse=True)
def _clear_cache():
    weather_service.provider.cache.clear()
    llm_adapter.provider = "local"
    yield


@pytest.fixture
def mock_om():
    with respx.mock(assert_all_called=False) as m:
        m.get(OM_FORECAST).mock(return_value=Response(200, json=make_forecast_payload()))
        m.get(settings.IMD_CAP_RSS_URL).mock(
            return_value=Response(200, text="<rss><channel></channel></rss>")
        )
        yield m


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        yield c
