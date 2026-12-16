"""Historical climate trends computed from the Open-Meteo Historical Weather API (ERA5 reanalysis).

Nothing here is hard-coded: monthly normals, yearly means, anomalies and the warming trend are
calculated from daily data for the requested coordinates. ERA5 is a reanalysis (gridded model
output at ~25 km), not station observations, and is labelled that way.
"""
import logging
from collections import defaultdict
from datetime import date
from typing import Any, Dict, List, Optional

import httpx

from app.core.cache import TTLCache
from app.core.config import settings
from app.core.errors import ProviderUnavailable

logger = logging.getLogger(__name__)
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
BASELINE_START, BASELINE_END = 1991, 2020


def _linear_slope(xs: List[float], ys: List[float]) -> Optional[float]:
    n = len(xs)
    if n < 5:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    return None if den == 0 else sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def compute_climate(daily: Dict[str, List], last_year: int, recent_years: int = 10) -> Dict[str, Any]:
    times, tmean, precip = daily.get("time", []), daily.get("temperature_2m_mean", []), daily.get("precipitation_sum", [])
    ym_temp: Dict[tuple, List[float]] = defaultdict(list)
    ym_rain: Dict[tuple, float] = defaultdict(float)
    y_temp: Dict[int, List[float]] = defaultdict(list)
    for i, t in enumerate(times):
        y, m = int(t[:4]), int(t[5:7])
        if i < len(tmean) and tmean[i] is not None:
            ym_temp[(y, m)].append(tmean[i])
            y_temp[y].append(tmean[i])
        if i < len(precip) and precip[i] is not None:
            ym_rain[(y, m)] += precip[i]

    def mean(v):
        return sum(v) / len(v) if v else None

    normals = []
    for m in range(1, 13):
        temps = [mean(ym_temp[(y, m)]) for y in range(BASELINE_START, BASELINE_END + 1) if ym_temp.get((y, m))]
        rains = [ym_rain[(y, m)] for y in range(BASELINE_START, BASELINE_END + 1) if (y, m) in ym_rain]
        latest_t = mean(ym_temp.get((last_year, m), []))
        latest_r = ym_rain.get((last_year, m))
        n_t, n_r = mean(temps), mean(rains)
        normals.append({
            "month": MONTHS[m - 1],
            "normal_temp_c": None if n_t is None else round(n_t, 1),
            "normal_rainfall_mm": None if n_r is None else round(n_r, 1),
            "latest_year_temp_c": None if latest_t is None else round(latest_t, 1),
            "latest_year_rainfall_mm": None if latest_r is None else round(latest_r, 1),
            "temp_anomaly_c": None if (latest_t is None or n_t is None) else round(latest_t - n_t, 2),
        })

    base_means = [mean(y_temp[y]) for y in range(BASELINE_START, BASELINE_END + 1) if y_temp.get(y)]
    base = mean(base_means)
    yearly = []
    for y in range(last_year - recent_years + 1, last_year + 1):
        v = mean(y_temp.get(y, []))
        yearly.append({
            "year": y,
            "mean_temp_c": None if v is None else round(v, 2),
            "anomaly_c": None if (v is None or base is None) else round(v - base, 2),
        })

    all_years = sorted(y for y in y_temp if len(y_temp[y]) > 300)
    slope = _linear_slope(all_years, [mean(y_temp[y]) for y in all_years])
    return {
        "baseline_period": f"{BASELINE_START}-{BASELINE_END}",
        "baseline_mean_temp_c": None if base is None else round(base, 2),
        "latest_complete_year": last_year,
        "trend_c_per_decade": None if slope is None else round(slope * 10, 2),
        "trend_period": f"{all_years[0]}-{all_years[-1]}" if all_years else None,
        "monthly": normals,
        "yearly": yearly,
    }


class ClimateService:
    def __init__(self):
        self.cache = TTLCache(settings.CLIMATE_CACHE_TTL_SECONDS)

    async def get_historical_trends(self, lat: float, lon: float, label: str) -> Dict[str, Any]:
        last_year = date.today().year - 1
        key = f"{round(lat, 1)}:{round(lon, 1)}:{last_year}"
        result = self.cache.get(key)
        if result is None:
            params = {
                "latitude": lat, "longitude": lon,
                "start_date": f"{BASELINE_START}-01-01", "end_date": f"{last_year}-12-31",
                "daily": "temperature_2m_mean,precipitation_sum", "models": "era5", "timezone": "auto",
            }
            try:
                async with httpx.AsyncClient(timeout=60.0) as client:
                    res = await client.get(settings.OPEN_METEO_ARCHIVE_URL, params=params)
                    res.raise_for_status()
                    daily = res.json().get("daily") or {}
            except (httpx.HTTPError, ValueError) as exc:
                logger.error("Climate archive request failed: %s", exc)
                raise ProviderUnavailable("Historical climate data provider is unavailable. Try again shortly.") from exc
            if not daily.get("time"):
                raise ProviderUnavailable("Historical climate provider returned no data for this location.")
            result = compute_climate(daily, last_year)
            self.cache.set(key, result)
        return {
            "location": label, "latitude": lat, "longitude": lon, **result,
            "source": "Open-Meteo Historical Weather API (ERA5 reanalysis, ~25 km grid). "
                      "Reanalysis model data - not IMD station observations.",
        }


climate_service = ClimateService()
