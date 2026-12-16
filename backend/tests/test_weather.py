import pytest
import respx
from httpx import Response
from httpx import ConnectTimeout, Response

from app.core.errors import ProviderUnavailable
from app.providers.weather_normalizer import WeatherNormalizer, describe_code
from app.schemas.weather import LocationInfo
from app.services.weather_service import weather_service
from tests.conftest import OM_FORECAST, make_forecast_payload
from app.core.config import settings

LOC = LocationInfo(name="Test", latitude=22.7, longitude=75.8)


def test_current_uses_current_hour_not_midnight():
    snap = WeatherNormalizer.normalize_current(make_forecast_payload(), LOC)
    assert snap.rain_probability == 78  # hour 10 slot, not hour 0 (=5)
    assert snap.uv_index == 6.5
    assert snap.visibility == 9000.0
    assert snap.temperature == 31.5 and snap.wind_gust == 25.0
    assert snap.sunrise == "06:55" and snap.observed_at == "2026-12-14T10:15"


def test_missing_fields_stay_none_not_invented():
    snap = WeatherNormalizer.normalize_current({"current": {"temperature_2m": 20}}, LOC)
    assert snap.temperature == 20
    for f in ("humidity", "pressure", "wind_speed", "wind_gust", "uv_index", "rain_probability", "cloud_cover"):
        assert getattr(snap, f) is None, f


def test_wmo_codes_complete_and_unknown_not_masked():
    assert describe_code(66) == "Light freezing rain"
    assert describe_code(95) == "Thunderstorm"
    assert "Unknown" in describe_code(123)
    assert describe_code(None) is None


def test_hourly_starts_at_current_hour_and_has_real_descriptions():
    hours = WeatherNormalizer.normalize_hourly(make_forecast_payload(), hours=24)
    assert hours[0].time == "2026-12-14T10:00" and len(hours) == 24
    assert hours[0].weather_desc == "Slight rain"


def test_daily_uv_comes_from_api_not_constant():
    days = WeatherNormalizer.normalize_daily(make_forecast_payload())
    assert len(days) == 7
    assert days[0].uv_index_max == 5.0 and days[6].uv_index_max == pytest.approx(5.6)
    assert days[2].precipitation_sum == 4.0


async def test_service_forecast_single_provider_call(mock_om):
    fc = await weather_service.get_forecast("452001")
    assert len(fc.daily) == 7 and fc.current.location.pincode == "452001"
    om_calls = [call for call in mock_om.calls if call.request.url.host == "api.open-meteo.com"]
    assert len(om_calls) == 1


async def test_service_caches(mock_om):
    await weather_service.get_current_weather("452001")
    await weather_service.get_current_weather("452001")
    om_calls = [call for call in mock_om.calls if call.request.url.host == "api.open-meteo.com"]
    assert len(om_calls) == 1


async def test_official_warnings_status_is_not_configured_not_green(mock_om):
    rss = """<rss><channel><item><link>https://example.test/cap.xml</link></item></channel></rss>"""
    cap = """<alert><info><event>Heavy rain</event><severity>Severe</severity>
    <headline>Heavy rain warning</headline><description>Stay indoors</description>
    <effective>2026-12-14T10:00:00Z</effective>
    <area><areaDesc>Indore, Madhya Pradesh</areaDesc></area></info></alert>"""
    mock_om.get(settings.IMD_CAP_RSS_URL).mock(return_value=Response(200, text=rss))
    mock_om.get("https://example.test/cap.xml").mock(return_value=Response(200, text=cap))
    snap = await weather_service.get_current_weather("452001")
    assert snap.warnings_status == "ok"
    assert snap.warnings[0].level == "ORANGE"
    assert snap.warnings[0].source == "India Meteorological Department"


async def test_imd_failure_does_not_block_open_meteo(mock_om):
    mock_om.get(settings.IMD_CAP_RSS_URL).mock(
        side_effect=ConnectTimeout("IMD unavailable")
    )
    snap = await weather_service.get_current_weather("452001")
    assert snap.temperature == 31.5
    assert snap.warnings == []
    assert snap.warnings_status == "unavailable"


async def test_provider_timeout_is_clean_error():
    with respx.mock() as m:
        m.get(OM_FORECAST).mock(side_effect=ConnectTimeout("t"))
        with pytest.raises(ProviderUnavailable):
            await weather_service.get_current_weather("452001")
