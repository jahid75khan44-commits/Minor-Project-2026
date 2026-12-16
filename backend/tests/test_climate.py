import pytest
import respx
from httpx import Response

from app.core.errors import ProviderUnavailable
from app.services.climate_service import ClimateService, compute_climate
from tests.conftest import ARCHIVE


def synthetic_daily(first=1991, last=2025, warming_per_year=0.03):
    times, temps, rain = [], [], []
    from datetime import date, timedelta
    d = date(first, 1, 1)
    while d <= date(last, 12, 31):
        times.append(d.isoformat())
        temps.append(25 + (d.year - first) * warming_per_year)
        rain.append(2.0 if d.month in (6, 7, 8, 9) else 0.5)
        d += timedelta(days=1)
    return {"time": times, "temperature_2m_mean": temps, "precipitation_sum": rain}


def test_compute_trend_matches_known_slope():
    out = compute_climate(synthetic_daily(), last_year=2025)
    assert out["trend_c_per_decade"] == pytest.approx(0.30, abs=0.02)
    assert out["yearly"][-1]["year"] == 2025 and len(out["yearly"]) == 10
    assert out["yearly"][-1]["anomaly_c"] > out["yearly"][0]["anomaly_c"] > 0
    jul = out["monthly"][6]
    assert jul["normal_rainfall_mm"] == pytest.approx(62.0, abs=0.5)  # 31 days x 2.0 mm


def test_empty_data_gives_none_not_made_up():
    out = compute_climate({"time": [], "temperature_2m_mean": [], "precipitation_sum": []}, last_year=2025)
    assert out["trend_c_per_decade"] is None and out["baseline_mean_temp_c"] is None


async def test_service_error_when_provider_down():
    svc = ClimateService()
    with respx.mock() as m:
        m.get(ARCHIVE).mock(return_value=Response(500))
        with pytest.raises(ProviderUnavailable):
            await svc.get_historical_trends(22.7, 75.8, "Indore")


async def test_service_labels_source_as_reanalysis():
    svc = ClimateService()
    with respx.mock() as m:
        m.get(ARCHIVE).mock(return_value=Response(200, json={"daily": synthetic_daily(last=2025)}))
        from datetime import date
        import app.services.climate_service as cs
        out = await svc.get_historical_trends(22.7, 75.8, "Indore")
    assert "reanalysis" in out["source"].lower() and "IMD" in out["source"]  # states it is NOT IMD data
