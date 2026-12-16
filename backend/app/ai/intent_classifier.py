import re
from typing import Dict, Any

INTENT_PATTERNS = {
    "RAIN_QUERY": r"\b(rain|raining|rainfall|precipitation|drizzle|shower|thunderstorm|downpour|umbrella|raincoat|barsat|baaris|bristi|barish|baarish|barsaat|varsha)\b",
    "TEMPERATURE_QUERY": r"\b(temp(?:erature)?|hot|cold|warm(?:er)?|cool(?:er)?|heat|degree|celsius|jacket|sweater|garmi|thand|taapman|tapman)\b",
    "HUMIDITY_QUERY": r"\b(humidity|humid|muggy|moisture level)\b",
    "WIND_QUERY": r"\b(wind|windy|breeze|breezy|gusts?)\b",
    "PRESSURE_QUERY": r"\b(atmospheric pressure|air pressure|pressure)\b",
    "WARNING_QUERY": r"\b(warning|alert|cyclone|flood|danger|storm|red alert|orange alert|imd alert)\b",
    "AGRICULTURE_ADVISORY": r"\b(crop|farm|farmer|kisan|irrigation|harvest|field|sowing|paddy|wheat|fertilizer)\b",
    "TRAVEL_ADVISORY": r"\b(travel|drive|flight|commute|road|train|college|office|leaving|trip|journey)\b",
    "HEALTH_WEATHER": r"\b(health|uv|sunburn|dehydration|asthma|allergy|air quality|aqi|skin)\b",
    "MARINE_QUERY": r"\b(sea|ocean|fisherman|fishing|wave|coastal|tide|port)\b",
    "AVIATION_QUERY": r"\b(flight|pilot|visibility|wind gust|aviation|landing)\b",
    "CLIMATE_QUERY": r"\b(climate|historical|trend|anomaly|last year|past 10 years|global warming)\b",
    "FORECAST": r"\b(tomorrow|forecast|next week|next few days|next \d+ days|evening|tonight|later|weekend|upcoming|future|kal|parson|hafta|saat din)\b",
    "WEATHER_CONDITIONS": r"\b(weather conditions?|weather (?:be )?like|conditions outside|conditions outdoors|what(?:'s| is) it like outside|how(?:'s| is) (?:it )?(?:outside|outdoors)|sunny|cloudy|overcast|clear sky|foggy|snowing|stormy)\b",
    "CURRENT_WEATHER": r"\b(now|current|today|right now|present|weather|aaj|mausam)\b"
}

class IntentClassifier:
    WEATHER_INTENTS = {
        "RAIN_QUERY",
        "TEMPERATURE_QUERY",
        "HUMIDITY_QUERY",
        "WIND_QUERY",
        "PRESSURE_QUERY",
        "WEATHER_CONDITIONS",
        "WARNING_QUERY",
        "AGRICULTURE_ADVISORY",
        "TRAVEL_ADVISORY",
        "HEALTH_WEATHER",
        "MARINE_QUERY",
        "AVIATION_QUERY",
        "CLIMATE_QUERY",
        "FORECAST",
        "CURRENT_WEATHER",
    }

    @staticmethod
    def classify(query: str) -> str:
        q_lower = query.lower().strip()

        for intent, pattern in INTENT_PATTERNS.items():
            if re.search(pattern, q_lower):
                return intent

        return "GENERAL_QUERY"

    @classmethod
    def is_weather_intent(cls, intent: str) -> bool:
        return intent in cls.WEATHER_INTENTS

intent_classifier = IntentClassifier()
