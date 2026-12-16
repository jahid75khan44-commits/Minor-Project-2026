from typing import List, Tuple

from app.schemas.weather import WeatherSnapshot


def _ge(value, threshold) -> bool:
    return value is not None and value >= threshold


class RiskEngine:
    """Rule-based risk estimates from CURRENT conditions.

    These are WeatherGPT estimates, NOT official warnings. (Phase 6 moves this to forecast windows
    with sourced thresholds.) Missing data never triggers a rule.
    """

    @staticmethod
    def evaluate_risk(snapshot: WeatherSnapshot) -> Tuple[List[str], List[str]]:
        events: List[str] = []
        actions: List[str] = []

        if _ge(snapshot.rain_probability, 70) or _ge(snapshot.rain, 5.0):
            events.append("HIGH_RAIN_PROBABILITY")
            actions += ["carry_umbrella_or_raincoat", "check_travel_and_road_conditions"]

        if _ge(snapshot.rain, 15.0):
            events.append("HEAVY_RAINFALL")
            actions += ["avoid_waterlogged_low_lying_areas", "keep_electronic_devices_waterproofed"]

        if snapshot.weather_code in (95, 96, 99):
            events.append("THUNDERSTORM_LIGHTNING_RISK")
            actions += ["avoid_open_grounds_and_tall_trees", "stay_indoors_during_peak_thunderstorm"]

        if _ge(snapshot.temperature, 38.0) or _ge(snapshot.feels_like, 42.0):
            events.append("HEATWAVE_EXPOSURE_RISK")
            actions += ["stay_hydrated_and_drink_water", "limit_direct_sun_exposure_in_afternoon"]

        if _ge(snapshot.wind_speed, 30.0) or _ge(snapshot.wind_gust, 45.0):
            events.append("HIGH_WIND_GUSTS")
            actions += ["secure_loose_outdoor_items", "exercise_caution_on_elevated_highways"]

        if _ge(snapshot.uv_index, 7.0):
            events.append("HIGH_UV_RADIATION")
            actions.append("apply_sunscreen_and_wear_sunglasses")

        if (snapshot.visibility is not None and snapshot.visibility <= 1000) or snapshot.weather_code in (45, 48):
            events.append("FOG_LOW_VISIBILITY")
            actions.append("use_fog_lights_and_drive_at_reduced_speed")

        for w in snapshot.warnings:
            if w.kind == "official" and w.level in ("ORANGE", "RED"):
                events.append(f"IMD_{w.level}_WARNING_{w.category.upper().replace(' ', '_')}")
                actions.append("follow_official_imd_and_local_authority_advisories")

        if not events and snapshot.temperature is not None:
            events.append("NO_SIGNIFICANT_RISK_DETECTED")

        return events, sorted(set(actions))


risk_engine = RiskEngine()
