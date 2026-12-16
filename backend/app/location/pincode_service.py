import csv
import logging
import math
import os
import statistics
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

from app.core.config import settings
from app.schemas.location import PincodeDetails

logger = logging.getLogger(__name__)

# Rough bounding box of India incl. islands; rejects obviously wrong CSV coordinates.
LAT_RANGE = (6.0, 37.5)
LON_RANGE = (68.0, 97.5)


def _valid(lat: Optional[float], lon: Optional[float]) -> bool:
    return (
        lat is not None
        and lon is not None
        and LAT_RANGE[0] <= lat <= LAT_RANGE[1]
        and LON_RANGE[0] <= lon <= LON_RANGE[1]
    )


def _parse_float(raw) -> Optional[float]:
    raw = str(raw or "").strip()
    if not raw or raw.upper() == "NA":
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


class PincodeService:
    """In-memory index of the India Post PIN directory.

    * PIN coordinates = median of the valid post-office coordinates of that PIN.
    * PINs without any valid coordinate get their district's median and are flagged approximate.
    """

    def __init__(self, csv_path: Optional[str] = None):
        self.csv_path = csv_path or settings.PINCODE_DATA_PATH
        self.loaded = False
        self.offices: Dict[str, List[PincodeDetails]] = defaultdict(list)
        self.pin_coords: Dict[str, Tuple[float, float]] = {}
        self.district_coords: Dict[Tuple[str, str], Tuple[float, float]] = {}
        self.districts: Dict[str, List[Tuple[str, str]]] = defaultdict(list)  # NAME -> [(district, state)]
        self._office_index: List[Tuple[str, PincodeDetails]] = []

    # ------------------------------------------------------------------ load
    def load_data(self, force: bool = False) -> None:
        if self.loaded and not force:
            return
        self.offices = defaultdict(list)
        self.pin_coords, self.district_coords = {}, {}
        self.districts = defaultdict(list)
        self._office_index = []

        if not os.path.exists(self.csv_path):
            logger.warning("PIN code file not found at %s", self.csv_path)
            self.loaded = True
            return

        pin_points: Dict[str, List[Tuple[float, float]]] = defaultdict(list)
        district_points: Dict[Tuple[str, str], List[Tuple[float, float]]] = defaultdict(list)
        pin_district: Dict[str, Tuple[str, str]] = {}
        rows = 0
        with open(self.csv_path, "r", encoding="utf-8", errors="ignore", newline="") as f:
            for row in csv.DictReader(f):
                pin = str(row.get("pincode", "")).strip()
                if len(pin) != 6 or not pin.isdigit():
                    continue
                lat, lon = _parse_float(row.get("latitude")), _parse_float(row.get("longitude"))
                if not _valid(lat, lon):
                    lat = lon = None
                district = str(row.get("district", "")).strip().title()
                state = str(row.get("statename", "")).strip().title()
                item = PincodeDetails(
                    pincode=pin,
                    office_name=str(row.get("officename", "")).strip(),
                    district=district,
                    state=state,
                    latitude=lat,
                    longitude=lon,
                    circle=str(row.get("circlename", "")).strip(),
                    region=str(row.get("regionname", "")).strip(),
                )
                self.offices[pin].append(item)
                pin_district.setdefault(pin, (district, state))
                if lat is not None:
                    pin_points[pin].append((lat, lon))
                    district_points[(district, state)].append((lat, lon))
                rows += 1

        def _median(points):
            return (
                statistics.median(p[0] for p in points),
                statistics.median(p[1] for p in points),
            )

        self.district_coords = {k: _median(v) for k, v in district_points.items()}
        for pin in self.offices:
            if pin in pin_points:
                self.pin_coords[pin] = _median(pin_points[pin])
        for (district, state) in self.district_coords:
            if (district, state) not in self.districts[district.upper()]:
                self.districts[district.upper()].append((district, state))
        self._office_index = [(it.office_name.upper(), it) for items in self.offices.values() for it in items]
        self._pin_district = pin_district
        self.loaded = True
        logger.info("Indexed %d PINs from %d post offices", len(self.offices), rows)

    # ---------------------------------------------------------------- lookup
    def get_by_pincode(self, pin: str) -> Optional[PincodeDetails]:
        self.load_data()
        pin = str(pin).strip()
        items = self.offices.get(pin)
        if not items:
            return None
        rep = next((i for i in items if i.office_name.upper().endswith("H.O")), items[0])
        out = rep.model_copy()
        if pin in self.pin_coords:
            out.latitude, out.longitude = self.pin_coords[pin]
            out.coordinates_approximate = False
        else:
            dist = self._pin_district.get(pin)
            if dist and dist in self.district_coords:
                out.latitude, out.longitude = self.district_coords[dist]
                out.coordinates_approximate = True
            else:
                out.latitude = out.longitude = None
        return out

    def get_district(self, name: str) -> Optional[PincodeDetails]:
        """Exact (case-insensitive) district-name match -> district centroid."""
        self.load_data()
        matches = self.districts.get(name.strip().upper())
        if not matches:
            return None
        district, state = matches[0]
        lat, lon = self.district_coords[(district, state)]
        return PincodeDetails(
            pincode="", office_name=district, district=district, state=state,
            latitude=lat, longitude=lon, coordinates_approximate=True,
        )

    def search_by_name(self, query: str, limit: int = 10) -> List[PincodeDetails]:
        """Ranked: exact office/district > prefix > substring. Min length 3."""
        self.load_data()
        q = query.strip().upper()
        if len(q) < 3:
            return []
        scored: List[Tuple[int, PincodeDetails]] = []
        seen = set()
        for name_u, it in self._office_index:
            base = name_u.replace(" B.O", "").replace(" S.O", "").replace(" H.O", "").strip()
            d_u = it.district.upper()
            if base == q or d_u == q:
                score = 0
            elif base.startswith(q) or d_u.startswith(q):
                score = 1
            elif q in base or q in d_u:
                score = 2
            else:
                continue
            key = (it.pincode, it.office_name)
            if key in seen:
                continue
            seen.add(key)
            scored.append((score, it))
        scored.sort(key=lambda s: (s[0], s[1].office_name))
        out: List[PincodeDetails] = []
        for _, it in scored[:limit]:
            full = self.get_by_pincode(it.pincode)
            if full:
                out.append(full)
        return out

    def nearest(self, lat: float, lon: float, max_km: float = 25.0) -> Optional[Tuple[PincodeDetails, float]]:
        """Nearest PIN centroid within max_km (used for GPS -> PIN/district)."""
        self.load_data()
        best_pin, best_d = None, float("inf")
        for pin, (plat, plon) in self.pin_coords.items():
            # cheap bounding filter before haversine
            if abs(plat - lat) > 1.0 or abs(plon - lon) > 1.0:
                continue
            d = haversine_km(lat, lon, plat, plon)
            if d < best_d:
                best_pin, best_d = pin, d
        if best_pin is None or best_d > max_km:
            return None
        return self.get_by_pincode(best_pin), best_d


pincode_service = PincodeService()
