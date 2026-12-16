from typing import Any, Dict, List, Optional
from fastapi import HTTPException
from app.core.config import settings
from app.core.http_client import fetch_json_with_retry, UpstreamAPIError
from app.core.logging import logger
from app.db.repository import repo
from app.location.location_engine import location_engine
from app.providers.open_meteo_provider import OpenMeteoProvider
from app.providers.weather_normalizer import WMO_CODE_MAP
from app.services.weather_service import weather_service
from app.alerts.risk_engine import risk_engine

MAP_STATION_POINTS = [
    ("New Delhi", 28.6139, 77.2090),
    ("Mumbai", 19.0760, 72.8777),
    ("Kolkata", 22.5726, 88.3639),
    ("Bengaluru", 12.9716, 77.5946),
    ("Chennai", 13.0827, 80.2707),
    ("Hyderabad", 17.3850, 78.4867),
    ("Indore", 22.7196, 75.8577),
    ("Ahmedabad", 23.0225, 72.5714),
    ("Jaipur", 26.9124, 75.7873),
    ("Lucknow", 26.8467, 80.9462),
    ("Guwahati", 26.1445, 91.7362),
    ("Kochi", 9.9312, 76.2673),
    ("Bhubaneswar", 20.2961, 85.8245),
    ("Srinagar", 34.0837, 74.7973),
]


def classify_us_aqi(aqi: Optional[float]) -> Dict[str, str]:
    if aqi is None:
        return {"category": "Unavailable", "guidance": "AQI data is currently unavailable for this location."}
    if aqi <= 50:
        return {"category": "Good", "guidance": "Air quality is clean; normal outdoor activity is safe."}
    if aqi <= 100:
        return {"category": "Moderate", "guidance": "Acceptable air quality; unusually sensitive people should monitor symptoms."}
    if aqi <= 150:
        return {"category": "Unhealthy for Sensitive Groups", "guidance": "Children, elderly, and asthma/heart patients should limit prolonged outdoor exertion."}
    if aqi <= 200:
        return {"category": "Unhealthy", "guidance": "Wear an N95 mask outdoors and avoid intense outdoor workouts."}
    if aqi <= 300:
        return {"category": "Very Unhealthy", "guidance": "Stay indoors when possible, keep windows closed, and use N95 protection outdoors."}
    return {"category": "Hazardous", "guidance": "Serious health risk — avoid all outdoor exertion and stay in filtered indoor air."}


class WeatherIntelligenceService:
    def __init__(self):
        self.open_meteo = OpenMeteoProvider()

    async def get_air_quality(
        self, location_query: Optional[str] = None, lat: Optional[float] = None, lon: Optional[float] = None
    ) -> Dict[str, Any]:
        loc = await location_engine.resolve_location(location_query, lat, lon)
        cache_key = f"aqi:{loc.latitude:.2f},{loc.longitude:.2f}"
        cached = repo.get_cache(cache_key)
        if cached:
            cached["location"] = loc.model_dump()
            cached["cached"] = True
            return cached

        try:
            raw = await self.open_meteo.get_air_quality(loc.latitude, loc.longitude)
        except UpstreamAPIError as exc:
            return {
                "location": loc.model_dump(),
                "available": False,
                "message": f"Air quality service temporarily unavailable ({exc}).",
                "source": "Open-Meteo Air Quality (CAMS)",
            }

        cur = (raw or {}).get("current", {})
        us_aqi = cur.get("us_aqi")
        eu_aqi = cur.get("european_aqi")
        band = classify_us_aqi(us_aqi)

        payload = {
            "location": loc.model_dump(),
            "available": us_aqi is not None or eu_aqi is not None,
            "observation_time": cur.get("time"),
            "us_aqi": us_aqi,
            "european_aqi": eu_aqi,
            "category": band["category"],
            "health_guidance": band["guidance"],
            "pollutants": {
                "pm2_5_ugm3": cur.get("pm2_5"),
                "pm10_ugm3": cur.get("pm10"),
                "nitrogen_dioxide_ugm3": cur.get("nitrogen_dioxide"),
                "sulphur_dioxide_ugm3": cur.get("sulphur_dioxide"),
                "ozone_ugm3": cur.get("ozone"),
                "carbon_monoxide_ugm3": cur.get("carbon_monoxide"),
            },
            "data_type": "air_quality_model",
            "source": "Open-Meteo Air Quality API (Copernicus CAMS)",
            "cached": False,
        }
        repo.set_cache(cache_key, "open_meteo_aqi", payload, ttl_seconds=settings.WEATHER_CACHE_TTL_SECONDS)
        return payload

    async def get_risk_summary(
        self,
        location_query: Optional[str] = None,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
    ) -> Dict[str, Any]:
        snapshot = await weather_service.get_current_weather(location_query, lat, lon)
        events, actions = risk_engine.evaluate_risk(snapshot)

        def level_for(value: Optional[float], yellow: float, red: float) -> str:
            if value is None:
                return "UNAVAILABLE"
            if value >= red:
                return "RED"
            if value >= yellow:
                return "YELLOW"
            return "GREEN"

        rain_prob = level_for(snapshot.rain_probability, 40, 70)
        heavy_rain = level_for(snapshot.rain, 5, 15)
        heat = level_for(
            snapshot.feels_like if snapshot.feels_like is not None else snapshot.temperature,
            40,
            42,
        )
        cold = "UNAVAILABLE"
        if snapshot.temperature is not None:
            cold = "RED" if snapshot.temperature <= 10 else "YELLOW" if snapshot.temperature <= 15 else "GREEN"
        wind = level_for(snapshot.wind_speed, 20, 30)
        visibility = "UNAVAILABLE"
        if snapshot.visibility is not None:
            visibility = "RED" if snapshot.visibility <= 1000 else "YELLOW" if snapshot.visibility <= 3000 else "GREEN"
        thunderstorm = "RED" if snapshot.weather_code in (95, 96, 99) else "GREEN"

        risks = {
            "rain": {"level": rain_prob, "reason": "Rain probability from the current hourly forecast."},
            "heavy_rain": {"level": heavy_rain, "reason": "Current rain/precipitation amount."},
            "heat": {"level": heat, "reason": "Feels-like temperature where available."},
            "cold": {"level": cold, "reason": "Current air temperature."},
            "thunderstorm": {"level": thunderstorm, "reason": "WMO weather code."},
            "wind": {"level": wind, "reason": "Current wind speed."},
            "visibility": {"level": visibility, "reason": "Current visibility."},
        }
        return {
            "location": snapshot.location.model_dump(),
            "risks": risks,
            "detected_events": events,
            "recommended_actions": actions,
            "source": snapshot.source,
            "observed_at": snapshot.observed_at,
            "basis": "Estimated from available current weather data; not an official warning.",
        }

    async def get_historical_comparison(
        self, location_query: Optional[str] = None, lat: Optional[float] = None, lon: Optional[float] = None
    ) -> Dict[str, Any]:
        loc = await location_engine.resolve_location(location_query, lat, lon)
        url = f"{settings.OPEN_METEO_BASE_URL}/forecast"
        params = {
            "latitude": loc.latitude,
            "longitude": loc.longitude,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max,weather_code",
            "past_days": 2,
            "forecast_days": 2,
            "timezone": "auto",
        }
        try:
            raw = await fetch_json_with_retry(url, provider="Open-Meteo Comparison", params=params)
        except UpstreamAPIError as exc:
            raise HTTPException(status_code=503, detail=str(exc))

        daily = raw.get("daily", {})
        dates = daily.get("time", [])
        tmax = daily.get("temperature_2m_max", [])
        tmin = daily.get("temperature_2m_min", [])
        precip = daily.get("precipitation_sum", [])
        codes = daily.get("weather_code", [])

        # past_days=2 => index 0 is 2 days ago, index 1 is yesterday, index 2 is today, index 3 is tomorrow
        if len(dates) < 3:
            raise HTTPException(status_code=503, detail="Insufficient daily records returned for comparison.")

        def day_entry(i: int) -> Dict[str, Any]:
            code = int(codes[i]) if i < len(codes) and codes[i] is not None else 0
            return {
                "date": dates[i],
                "temp_max_c": tmax[i] if i < len(tmax) else None,
                "temp_min_c": tmin[i] if i < len(tmin) else None,
                "precipitation_mm": precip[i] if i < len(precip) else None,
                "weather_code": code,
                "weather_desc": WMO_CODE_MAP.get(code, "Unknown"),
            }

        yesterday = day_entry(1)
        today = day_entry(2)
        tomorrow = day_entry(3) if len(dates) > 3 else None

        temp_max_diff = (
            round(today["temp_max_c"] - yesterday["temp_max_c"], 1)
            if today["temp_max_c"] is not None and yesterday["temp_max_c"] is not None
            else None
        )
        temp_min_diff = (
            round(today["temp_min_c"] - yesterday["temp_min_c"], 1)
            if today["temp_min_c"] is not None and yesterday["temp_min_c"] is not None
            else None
        )
        rain_diff = (
            round(today["precipitation_mm"] - yesterday["precipitation_mm"], 2)
            if today["precipitation_mm"] is not None and yesterday["precipitation_mm"] is not None
            else None
        )

        return {
            "location": loc.model_dump(),
            "yesterday": yesterday,
            "today": today,
            "tomorrow": tomorrow,
            "deltas": {
                "temp_max_diff_c": temp_max_diff,
                "temp_min_diff_c": temp_min_diff,
                "precipitation_diff_mm": rain_diff,
            },
            "source": "Open-Meteo NWP + Recent Observations",
        }

    async def get_nwp_model_comparison(
        self, location_query: Optional[str] = None, lat: Optional[float] = None, lon: Optional[float] = None
    ) -> Dict[str, Any]:
        loc = await location_engine.resolve_location(location_query, lat, lon)
        url = f"{settings.OPEN_METEO_BASE_URL}/forecast"
        models = [
            ("ecmwf_ifs025", "ECMWF IFS (0.25°)", "European Centre for Medium-Range Weather Forecasts"),
            ("gfs_seamless", "NOAA GFS Seamless", "US National Oceanic and Atmospheric Administration"),
            ("icon_seamless", "DWD ICON Seamless", "Deutscher Wetterdienst (Germany)"),
        ]

        results = []
        for model_id, display_name, provider_org in models:
            try:
                data = await fetch_json_with_retry(
                    url,
                    provider=f"Open-Meteo:{model_id}",
                    params={
                        "latitude": loc.latitude,
                        "longitude": loc.longitude,
                        "current": "temperature_2m,precipitation,wind_speed_10m,weather_code",
                        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max",
                        "forecast_days": 1,
                        "timezone": "auto",
                        "models": model_id,
                    },
                    timeout=8.0,
                    retries=1,
                )
                cur = data.get("current", {})
                daily = data.get("daily", {})
                probs = daily.get("precipitation_probability_max", [None])
                psums = daily.get("precipitation_sum", [None])
                results.append(
                    {
                        "model_id": model_id,
                        "name": display_name,
                        "provider": provider_org,
                        "available": True,
                        "temperature_c": cur.get("temperature_2m"),
                        "wind_kmh": cur.get("wind_speed_10m"),
                        "precipitation_mm": psums[0] if psums else cur.get("precipitation"),
                        "rain_probability_pct": probs[0] if probs else None,
                    }
                )
            except Exception as exc:
                logger.warning("Model fetch failed for %s: %s", model_id, exc)
                results.append(
                    {
                        "model_id": model_id,
                        "name": display_name,
                        "provider": provider_org,
                        "available": False,
                        "error": str(exc),
                    }
                )

        return {
            "location": loc.model_dump(),
            "models": results,
            "source": "Open-Meteo Multi-Model NWP API",
        }

    async def get_live_map_stations(self) -> Dict[str, Any]:
        cache_key = "map_stations:india_grid_v1"
        cached = repo.get_cache(cache_key)
        if cached:
            return cached

        lats = ",".join(str(p[1]) for p in MAP_STATION_POINTS)
        lons = ",".join(str(p[2]) for p in MAP_STATION_POINTS)
        url = f"{settings.OPEN_METEO_BASE_URL}/forecast"
        try:
            raw = await fetch_json_with_retry(
                url,
                provider="Open-Meteo Batch Grid",
                params={
                    "latitude": lats,
                    "longitude": lons,
                    "current": "temperature_2m,precipitation,wind_speed_10m,weather_code,relative_humidity_2m",
                    "timezone": "Asia/Kolkata",
                },
                timeout=12.0,
                retries=1,
            )
        except UpstreamAPIError as exc:
            raise HTTPException(status_code=503, detail=str(exc))

        entries = raw if isinstance(raw, list) else [raw]
        stations = []
        for idx, (city_name, lat, lon) in enumerate(MAP_STATION_POINTS):
            item = entries[idx] if idx < len(entries) else {}
            cur = item.get("current", {})
            temp = cur.get("temperature_2m")
            precip = cur.get("precipitation")
            wind = cur.get("wind_speed_10m")
            code = int(cur.get("weather_code", 0)) if cur.get("weather_code") is not None else 0
            risk_level = "NORMAL"
            if code in (95, 96, 99) or (precip is not None and precip >= 15.0):
                risk_level = "ORANGE"
            elif (temp is not None and temp >= 40.0) or (wind is not None and wind >= 35.0) or (precip is not None and precip >= 2.5):
                risk_level = "YELLOW"

            stations.append(
                {
                    "name": city_name,
                    "latitude": lat,
                    "longitude": lon,
                    "temperature_c": temp,
                    "precipitation_mm": precip,
                    "wind_kmh": wind,
                    "humidity_pct": cur.get("relative_humidity_2m"),
                    "weather_code": code,
                    "weather_desc": WMO_CODE_MAP.get(code, "Unknown"),
                    "risk_level": risk_level,
                    "observation_time": cur.get("time"),
                }
            )

        payload = {
            "stations": stations,
            "source": "Open-Meteo Live NWP Grid",
        }
        repo.set_cache(cache_key, "open_meteo_grid", payload, ttl_seconds=settings.WEATHER_CACHE_TTL_SECONDS)
        return payload


weather_intelligence = WeatherIntelligenceService()
