class WeatherGPTError(Exception):
    status_code = 500
    code = "internal_error"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class LocationNotFound(WeatherGPTError):
    status_code = 404
    code = "location_not_found"


class InvalidLocationQuery(WeatherGPTError):
    status_code = 400
    code = "invalid_location_query"


class ProviderUnavailable(WeatherGPTError):
    """An upstream data provider (weather, geocoder, archive) failed."""
    status_code = 502
    code = "provider_unavailable"
