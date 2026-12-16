import pytest
from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_root_endpoint():
    res = client.get("/")
    assert res.status_code == 200
    assert res.json()["status"] == "online"


def test_current_weather_endpoint(mock_om):
    res = client.get("/api/v1/weather/current?location=700001")
    assert res.status_code == 200
    data = res.json()
    assert "temperature" in data
    assert data["location"]["pincode"] == "700001"
    assert data["warnings_status"] == "ok"


def test_missing_location_returns_400():
    res = client.get("/api/v1/weather/current")
    assert res.status_code == 400


def test_invalid_pincode_returns_404():
    res = client.get("/api/v1/location/pincode/999999")
    assert res.status_code == 404


def test_gps_coords_do_not_fallback_to_kolkata(mock_om):
    res = client.get("/api/v1/location/resolve?lat=22.7196&lon=75.8577")
    assert res.status_code == 200
    data = res.json()
    assert data["pincode"] != "700001"
    assert abs(data["latitude"] - 22.7196) < 0.01


def test_forecast_endpoint_real_fields(mock_om):
    res = client.get("/api/v1/weather/forecast?location=Indore")
    assert res.status_code == 200
    data = res.json()
    assert "Indore" in data["location"]["name"]
    assert len(data["hourly"]) > 0
    assert len(data["daily"]) == 7
    assert data["hourly"][0]["weather_desc"] != "Hourly forecast"
    assert data["daily"][0]["weather_desc"] != "Daily forecast"


def test_warnings_distinguishes_official_and_estimated(mock_om):
    res = client.get("/api/v1/warnings?location=Indore")
    assert res.status_code == 200
    data = res.json()
    assert "active_warnings" in data
    assert "highest_severity" in data
    assert data["warnings_status"] == "ok"


def test_chat_endpoint(mock_om):
    payload = {
        "query": "Will it rain when I leave college?",
        "location": "452001",
        "occupation": "student",
        "language": "en",
    }
    email = f"chat-{uuid4().hex}@example.com"
    signup = client.post("/api/v1/auth/signup", json={
        "name": "Chat User", "email": email, "password": "weather123",
        "confirm_password": "weather123",
    })
    token = signup.json()["access_token"]
    res = client.post("/api/v1/chat", json=payload,
                      headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    data = res.json()
    assert "answer" in data
    assert "why_explainability" in data


def test_pincode_endpoint():
    res = client.get("/api/v1/location/pincode/700001")
    assert res.status_code == 200
    assert res.json()["pincode"] == "700001"
