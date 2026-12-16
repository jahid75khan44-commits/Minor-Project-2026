import respx
from uuid import uuid4
from httpx import ConnectTimeout, Response
from app.core.config import settings
from app.db.repository import repo
from app.services.weathergpt_service import weathergpt_service

from app.ai.intent_classifier import intent_classifier
from tests.conftest import GEOCODE, OM_FORECAST, make_forecast_payload


def auth_headers(client):
    email = f"chat-{uuid4().hex}@example.com"
    r = client.post("/api/v1/auth/signup", json={
        "name": "Chat User",
        "email": email,
        "password": "weather123",
        "confirm_password": "weather123",
    })
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_intent_basic():
    assert intent_classifier.classify("Will it rain this evening?") == "RAIN_QUERY"
    assert intent_classifier.classify("Is there a cyclone warning?") == "WARNING_QUERY"
    assert intent_classifier.classify("What is the crop advisory for paddy?") == "AGRICULTURE_ADVISORY"


def test_root_and_health(client):
    assert client.get("/").json()["status"] == "online"
    assert client.get("/health").json()["pincodes"] > 19000


def test_current_weather_endpoint(client, mock_om):
    r = client.get("/api/v1/weather/current?location=452001")
    assert r.status_code == 200
    d = r.json()
    assert d["temperature"] == 31.5 and d["location"]["pincode"] == "452001"
    assert "confidence" not in d
    assert d["warnings_status"] == "ok"


def test_forecast_endpoint(client, mock_om):
    d = client.get("/api/v1/weather/forecast?location=Indore").json()
    assert len(d["daily"]) == 7 and d["hourly"][0]["time"] == "2026-12-14T10:00"


def test_gps_endpoint(client, mock_om):
    d = client.get("/api/v1/weather/current?lat=22.7196&lon=75.8577").json()
    assert d["location"]["district"] == "Indore"


def test_validation_errors(client):
    assert client.get("/api/v1/weather/current?lat=999&lon=1").status_code == 422
    assert client.get("/api/v1/weather/current").status_code == 400
    assert client.get("/api/v1/location/pincode/12345").status_code == 422
    assert client.get("/api/v1/location/pincode/999999").status_code == 404


def test_unknown_location_404_not_kolkata(client):
    with respx.mock() as m:
        m.get(GEOCODE).mock(return_value=Response(200, json={}))
        r = client.get("/api/v1/weather/current?location=Qzxwvutsr")
    assert r.status_code == 404 and r.json()["error"] == "location_not_found"


def test_upstream_failure_is_502_not_500(client):
    with respx.mock() as m:
        m.get(OM_FORECAST).mock(side_effect=ConnectTimeout("t"))
        r = client.get("/api/v1/weather/current?location=452001")
    assert r.status_code == 502 and r.json()["error"] == "provider_unavailable"


def test_warnings_not_configured_is_not_all_clear(client, mock_om):
    rss = "<rss><channel></channel></rss>"
    mock_om.get(settings.IMD_CAP_RSS_URL).mock(return_value=Response(200, text=rss))
    d = client.get("/api/v1/warnings?location=452001").json()
    assert d["highest_severity"] == "GREEN"
    assert d["warnings_status"] == "ok"
    assert d["total_warnings"] == 0


def test_chat_uses_given_location_and_real_numbers(client, mock_om):
    r = client.post("/api/v1/chat", json={"query": "Will it rain today?", "location": "452001",
                                           "occupation": "student", "language": "en"},
                     headers=auth_headers(client))
    assert r.status_code == 200
    d = r.json()
    assert d["intent"] == "RAIN_QUERY" and "31.5" in d["answer"] and "78" in d["answer"]
    assert d["why_explainability"]["temperature"] == 31.5
    assert d["llm_used"] is False and "confidence" not in d
    om_calls = [
        call for call in mock_om.calls
        if call.request.url.host == "api.open-meteo.com"
    ]
    assert len(om_calls) == 1


def test_natural_humidity_and_wind_query_uses_live_weather_service(client, mock_om):
    response = client.post(
        "/api/v1/chat",
        json={
            "query": "Is it humid and windy outside in Indore?",
            "location": "452001",
            "language": "en",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "HUMIDITY_QUERY"
    assert data["answer_basis"] == "current_conditions"
    assert data["weather_snapshot"]["humidity"] == 70
    assert data["weather_snapshot"]["wind_speed"] == 12.4
    assert "Humidity: 70%" in data["answer"]
    assert "12.4 km/h" in data["answer"]
    assert any(
        call.request.url.host == "api.open-meteo.com"
        for call in mock_om.calls
    )


def test_guest_chat_without_auth_supports_mobile(client, mock_om):
    r = client.post(
        "/api/v1/chat",
        json={
            "query": "Will it rain?",
            "location": "452001",
            "user_id": "guest_mobile_test",
        },
    )
    assert r.status_code == 200
    assert r.json()["session_id"]


def test_chat_treats_invalid_stale_auth_token_as_guest(client, mock_om):
    r = client.post(
        "/api/v1/chat",
        json={
            "query": "Will it rain?",
            "location": "452001",
            "user_id": "guest_stale_token",
        },
        headers={"Authorization": "Bearer invalid-or-expired-token"},
    )
    assert r.status_code == 200
    assert r.json()["intent"] == "RAIN_QUERY"
    assert r.json()["session_id"]


def test_chat_reuses_database_location_after_in_memory_context_is_cleared(client, mock_om):
    headers = auth_headers(client)
    session_id = f"session-{uuid4().hex}"
    created = client.post(
        "/api/v1/conversations",
        json={"session_id": session_id, "language": "en"},
        headers=headers,
    )
    assert created.status_code == 200

    first = client.post(
        "/api/v1/chat",
        json={"query": "Will it rain?", "location": "452001", "session_id": session_id},
        headers=headers,
    )
    assert first.status_code == 200

    weathergpt_service._session_locations.clear()
    second = client.post(
        "/api/v1/chat",
        json={"query": "What about tomorrow?", "session_id": session_id},
        headers=headers,
    )
    assert second.status_code == 200
    assert second.json()["weather_snapshot"]["location"]["pincode"] == "452001"


def test_weather_provider_failure_returns_honest_chat_fallback(client):
    with respx.mock() as m:
        m.get(OM_FORECAST).mock(side_effect=ConnectTimeout("Open-Meteo unavailable"))
        r = client.post(
            "/api/v1/chat",
            json={
                "query": "What is the weather in Indore?",
                "location": "Indore",
                "user_id": "weather-fallback-test",
            },
        )
    assert r.status_code == 200
    data = r.json()
    assert data["answer_basis"] == "weather_unavailable"
    assert data["weather_snapshot"] is None
    assert data["llm_used"] is False
    assert "temporarily unavailable" in data["answer"]


def test_chat_without_location_is_400_not_guess(client):
    r = client.post("/api/v1/chat", json={"query": "Will it rain tomorrow?"},
                     headers=auth_headers(client))
    assert r.status_code == 400


def test_chat_input_limits(client):
    headers = auth_headers(client)
    assert client.post("/api/v1/chat", json={"query": "x" * 1001, "location": "452001"}, headers=headers).status_code == 422
    assert client.post("/api/v1/chat", json={"query": "", "location": "452001"}, headers=headers).status_code == 422


def test_climate_endpoint(client):
    from tests.test_climate import synthetic_daily
    from tests.conftest import ARCHIVE
    from app.services.climate_service import climate_service
    climate_service.cache.clear()
    with respx.mock() as m:
        m.get(ARCHIVE).mock(return_value=Response(200, json={"daily": synthetic_daily(last=2025)}))
        r = client.get("/api/v1/climate/trend?location=452001")
    assert r.status_code == 200 and r.json()["trend_c_per_decade"] is not None


def test_risk_summary_endpoint(client, mock_om):
    r = client.get("/api/v1/intelligence/risks?location=452001")
    assert r.status_code == 200
    data = r.json()
    assert data["basis"].startswith("Estimated")
    assert data["risks"]["rain"]["level"] in ("GREEN", "YELLOW", "RED", "UNAVAILABLE")


def test_aqi_endpoint(client):
    payload = {
        "current": {
            "time": "2026-12-14T10:00",
            "us_aqi": 92,
            "european_aqi": 43,
            "pm2_5": 31.2,
            "pm10": 48.5,
        }
    }
    with respx.mock() as m:
        m.get(settings.OPEN_METEO_AQI_URL).mock(return_value=Response(200, json=payload))
        lat = 20 + (uuid4().int % 100000) / 1000000
        repo.set_cache(
            f"aqi:{lat:.2f},80.12",
            "test",
            {},
            ttl_seconds=-1,
        )
        r = client.get(f"/api/v1/intelligence/aqi?lat={lat}&lon=80.123456")
    assert r.status_code == 200
    data = r.json()
    assert data["available"] is True
    assert data["us_aqi"] == 92
    assert data["pollutants"]["pm2_5_ugm3"] == 31.2
