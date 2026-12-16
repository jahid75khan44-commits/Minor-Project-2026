import logging
import re
from typing import Optional

import httpx

from app.core.config import settings
from app.core.errors import InvalidLocationQuery, LocationNotFound, ProviderUnavailable
from app.location.pincode_service import pincode_service
from app.schemas.weather import LocationInfo

logger = logging.getLogger(__name__)
PIN_RE = re.compile(r"^\s*(\d{6})\s*$")
PIN_IN_TEXT_RE = re.compile(r"(?<!\d)(\d{6})(?!\d)")


class LocationEngine:
    """Resolve user input to a LocationInfo. Never silently falls back to another city."""

    async def resolve_location(
        self,
        query: Optional[str] = None,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
    ) -> LocationInfo:
        # 1. GPS coordinates
        if lat is not None and lon is not None:
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise InvalidLocationQuery("Latitude/longitude out of range.")
            near = pincode_service.nearest(lat, lon)
            if near:
                p, km = near
                return LocationInfo(
                    name=f"Near {p.office_name}, {p.district}",
                    pincode=p.pincode, district=p.district, state=p.state,
                    latitude=lat, longitude=lon, approximate=False,
                )
            return LocationInfo(name=f"{lat:.3f}, {lon:.3f}", latitude=lat, longitude=lon)

        if not query or not query.strip():
            raise InvalidLocationQuery("Provide a PIN code, place name, or latitude/longitude.")
        q = query.strip()
        if len(q) > 100:
            raise InvalidLocationQuery("Location text is too long.")

        # 2. PIN code
        m = PIN_RE.match(q) or PIN_IN_TEXT_RE.search(q)
        if m:
            pin = m.group(1)
            p = pincode_service.get_by_pincode(pin)
            if not p or p.latitude is None or p.longitude is None:
                raise LocationNotFound(f"PIN code {pin} was not found (or has no known coordinates).")
            return LocationInfo(
                name=f"{p.office_name}, {p.district}",
                pincode=p.pincode, district=p.district, state=p.state,
                latitude=p.latitude, longitude=p.longitude, approximate=p.coordinates_approximate,
            )

        # 3. Exact district / post-office name from the India Post directory (offline)
        d = pincode_service.get_district(q)
        if d:
            return LocationInfo(
                name=f"{d.district}, {d.state}", district=d.district, state=d.state,
                latitude=d.latitude, longitude=d.longitude, approximate=True,
            )

        # 4. Open-Meteo geocoder restricted to India
        geo = await self._geocode(q)
        if geo:
            return geo

        # 5. Last resort: ranked name search in the PIN directory
        hits = pincode_service.search_by_name(q, limit=1)
        if hits and hits[0].latitude is not None:
            h = hits[0]
            return LocationInfo(
                name=f"{h.office_name}, {h.district}", pincode=h.pincode, district=h.district,
                state=h.state, latitude=h.latitude, longitude=h.longitude,
                approximate=h.coordinates_approximate,
            )
        raise LocationNotFound(f"Could not find a location matching '{q}' in India.")

    async def _geocode(self, name: str) -> Optional[LocationInfo]:
        params = {"name": name, "count": 1, "language": "en", "format": "json", "countryCode": "IN"}
        try:
            async with httpx.AsyncClient(timeout=settings.HTTP_TIMEOUT_SECONDS) as client:
                res = await client.get(settings.OPEN_METEO_GEOCODING_URL, params=params)
                res.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("Geocoder failed for %r: %s", name, exc)
            return None
        results = res.json().get("results") or []
        if not results:
            return None
        r = results[0]
        near = pincode_service.nearest(r["latitude"], r["longitude"], max_km=15)
        return LocationInfo(
            name=", ".join(x for x in (r.get("name"), r.get("admin1")) if x),
            pincode=near[0].pincode if near else None,
            district=r.get("admin2") or (near[0].district if near else None),
            state=r.get("admin1"),
            latitude=float(r["latitude"]),
            longitude=float(r["longitude"]),
        )


location_engine = LocationEngine()
