from typing import Any, Dict, List, Optional

from app.schemas.weather import (
    ForecastDailyItem,
    ForecastHourlyItem,
    LocationInfo,
    WarningItem,
    WeatherSnapshot,
)

# Full WMO weather interpretation codes used by Open-Meteo
WMO_CODE_MAP = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog",
    51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
    56: "Light freezing drizzle", 57: "Dense freezing drizzle",
    61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
    66: "Light freezing rain", 67: "Heavy freezing rain",
    71: "Slight snow fall", 73: "Moderate snow fall", 75: "Heavy snow fall", 77: "Snow grains",
    80: "Slight rain showers", 81: "Moderate rain showers", 82: "Violent rain showers",
    85: "Slight snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with slight hail", 99: "Thunderstorm with heavy hail",
}


def describe_code(code: Optional[int]) -> Optional[str]:
    return None if code is None else WMO_CODE_MAP.get(int(code), f"Unknown condition (WMO {code})")


def _num(block: Dict[str, Any], key: str, ndigits: int = 1) -> Optional[float]:
    v = block.get(key)
    return None if v is None else round(float(v), ndigits)


def _at(seq: List, i: int):
    return seq[i] if seq and 0 <= i < len(seq) else None


def _int(v) -> Optional[int]:
    return None if v is None else int(v)


def _hour_index(times: List[str], current_time: Optional[str]) -> int:
    """Index of the hourly slot matching the current hour (API times are local, ISO)."""
    if not times:
        return 0
    if current_time:
        target = current_time[:13]
        for i, t in enumerate(times):
            if t[:13] == target:
                return i
    return 0


class WeatherNormalizer:
    @staticmethod
    def normalize_current(
        data: Dict[str, Any],
        location: LocationInfo,
        warnings: Optional[List[WarningItem]] = None,
        warnings_status: str = "not_configured",
    ) -> WeatherSnapshot:
        current = data.get("current") or {}
        hourly = data.get("hourly") or {}
        daily = data.get("daily") or {}
        idx = _hour_index(hourly.get("time", []), current.get("time"))
        code = _int(current.get("weather_code"))

        def day0(key):
            v = _at(daily.get(key, []), 0)
            return v.split("T")[-1] if isinstance(v, str) and "T" in v else v

        return WeatherSnapshot(
            location=location,
            observed_at=current.get("time"),
            timezone=data.get("timezone"),
            temperature=_num(current, "temperature_2m"),
            feels_like=_num(current, "apparent_temperature"),
            humidity=_num(current, "relative_humidity_2m"),
            pressure=_num(current, "surface_pressure"),
            wind_speed=_num(current, "wind_speed_10m"),
            wind_direction=_num(current, "wind_direction_10m"),
            wind_gust=_num(current, "wind_gusts_10m"),
            visibility=_at(hourly.get("visibility", []), idx),
            cloud_cover=_num(current, "cloud_cover"),
            rain=_num(current, "rain", 2) if current.get("rain") is not None else _num(current, "precipitation", 2),
            rain_probability=_at(hourly.get("precipitation_probability", []), idx),
            weather_code=code,
            weather_desc=describe_code(code),
            uv_index=_at(hourly.get("uv_index", []), idx),
            sunrise=day0("sunrise"),
            sunset=day0("sunset"),
            warnings=warnings or [],
            warnings_status=warnings_status,
        )

    @staticmethod
    def normalize_hourly(data: Dict[str, Any], hours: int = 48) -> List[ForecastHourlyItem]:
        hourly = data.get("hourly") or {}
        times = hourly.get("time", [])
        start = _hour_index(times, (data.get("current") or {}).get("time"))
        items = []
        for i in range(start, min(start + hours, len(times))):
            code = _int(_at(hourly.get("weather_code", []), i))
            items.append(ForecastHourlyItem(
                time=times[i],
                temperature=_at(hourly.get("temperature_2m", []), i),
                rain_probability=_at(hourly.get("precipitation_probability", []), i),
                rain_mm=_at(hourly.get("precipitation", []), i),
                wind_speed=_at(hourly.get("wind_speed_10m", []), i),
                weather_code=code,
                weather_desc=describe_code(code),
                uv_index=_at(hourly.get("uv_index", []), i),
            ))
        return items

    @staticmethod
    def normalize_daily(data: Dict[str, Any], days: int = 7) -> List[ForecastDailyItem]:
        daily = data.get("daily") or {}
        dates = daily.get("time", [])
        items = []
        for i in range(min(days, len(dates))):
            code = _int(_at(daily.get("weather_code", []), i))
            items.append(ForecastDailyItem(
                date=dates[i],
                temp_max=_at(daily.get("temperature_2m_max", []), i),
                temp_min=_at(daily.get("temperature_2m_min", []), i),
                rain_probability=_at(daily.get("precipitation_probability_max", []), i),
                precipitation_sum=_at(daily.get("precipitation_sum", []), i),
                weather_code=code,
                weather_desc=describe_code(code),
                uv_index_max=_at(daily.get("uv_index_max", []), i),
                sunrise=(_at(daily.get("sunrise", []), i) or "").split("T")[-1] or None,
                sunset=(_at(daily.get("sunset", []), i) or "").split("T")[-1] or None,
            ))
        return items
