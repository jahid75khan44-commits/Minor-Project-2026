from app.alerts.risk_engine import risk_engine
from app.schemas.weather import LocationInfo, WarningItem, WeatherSnapshot

LOC = LocationInfo(name="T", latitude=1, longitude=1)


def snap(**kw):
    return WeatherSnapshot(location=LOC, **kw)


def test_thunderstorm_and_rain():
    ev, act = risk_engine.evaluate_risk(snap(rain_probability=85, rain=12, weather_code=95))
    assert "HIGH_RAIN_PROBABILITY" in ev and "THUNDERSTORM_LIGHTNING_RISK" in ev and act


def test_heavy_rain():
    ev, _ = risk_engine.evaluate_risk(snap(rain=16))
    assert "HEAVY_RAINFALL" in ev


def test_heat_wind_uv_fog():
    ev, _ = risk_engine.evaluate_risk(snap(temperature=40, wind_gust=50, uv_index=9, visibility=500))
    assert {"HEATWAVE_EXPOSURE_RISK", "HIGH_WIND_GUSTS", "HIGH_UV_RADIATION", "FOG_LOW_VISIBILITY"} <= set(ev)


def test_missing_data_triggers_nothing():
    ev, act = risk_engine.evaluate_risk(snap())
    assert ev == [] and act == []


def test_calm_conditions():
    ev, _ = risk_engine.evaluate_risk(snap(temperature=25, rain_probability=5, rain=0, uv_index=2))
    assert ev == ["NO_SIGNIFICANT_RISK_DETECTED"]


def test_only_official_warnings_raise_imd_events():
    est = WarningItem(level="RED", category="Heat", kind="estimate")
    ev, _ = risk_engine.evaluate_risk(snap(temperature=25, warnings=[est]))
    assert not any(e.startswith("IMD_") for e in ev)
    off = WarningItem(level="RED", category="Heavy Rain", kind="official")
    ev, _ = risk_engine.evaluate_risk(snap(temperature=25, warnings=[off]))
    assert "IMD_RED_WARNING_HEAVY_RAIN" in ev
