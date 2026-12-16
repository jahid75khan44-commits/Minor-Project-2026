from abc import ABC, abstractmethod
from typing import Any, Dict


class BaseWeatherProvider(ABC):
    """Swap providers by implementing this and passing it to WeatherService."""

    name: str = "base"

    @abstractmethod
    async def get_forecast(self, lat: float, lon: float) -> Dict[str, Any]:
        """Return a provider-native payload containing current, hourly and daily blocks."""
