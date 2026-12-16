"""Official IMD CAP/RSS warning source."""
import logging
from typing import Any, Dict, List, Tuple
from xml.etree import ElementTree

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class IMDProvider:
    def __init__(self):
        self.rss_url = settings.IMD_CAP_RSS_URL

    @staticmethod
    def _tag(local_name: str) -> str:
        return f"{{*}}{local_name}"

    @classmethod
    def _parse_cap(cls, xml_text: str) -> Dict[str, Any]:
        root = ElementTree.fromstring(xml_text)
        info = root.find(cls._tag("info"))
        if info is None:
            return {}

        area = info.find(cls._tag("area"))
        severity = info.findtext(cls._tag("severity"), default="")
        event = info.findtext(cls._tag("event"), default="Weather warning")
        headline = info.findtext(cls._tag("headline"), default="")
        description = info.findtext(cls._tag("description"), default="")
        effective = info.findtext(cls._tag("effective"), default=None)
        expires = info.findtext(cls._tag("expires"), default=None)
        area_desc = area.findtext(cls._tag("areaDesc"), default="") if area is not None else ""

        level = {
            "Extreme": "RED",
            "Severe": "ORANGE",
            "Moderate": "YELLOW",
            "Minor": "GREEN",
        }.get(severity, "")
        if not level:
            return {}
        return {
            "level": level,
            "category": event,
            "headline": headline,
            "description": description,
            "issued_at": effective or expires,
            "source": "India Meteorological Department",
            "area": area_desc,
        }

    async def get_district_warnings(self, state: str | None, district: str | None) -> Tuple[List[Dict[str, Any]], str]:
        if not self.rss_url:
            return [], "not_configured"
        try:
            async with httpx.AsyncClient(
                timeout=settings.HTTP_TIMEOUT_SECONDS,
                follow_redirects=True,
            ) as client:
                res = await client.get(self.rss_url)
                res.raise_for_status()
                root = ElementTree.fromstring(res.text)
                links = [
                    item.findtext(self._tag("link"), default="")
                    for item in root.findall(f".//{self._tag('item')}")
                ]
                warnings: List[Dict[str, Any]] = []
                for link in links:
                    if not link:
                        continue
                    cap = await client.get(link)
                    cap.raise_for_status()
                    parsed = self._parse_cap(cap.text)
                    area = parsed.pop("area", "")
                    if (
                        parsed
                        and (not district or district.lower() in area.lower())
                        and (not state or state.lower() in area.lower())
                    ):
                        warnings.append(parsed)
                return warnings, "ok"
        except (
            httpx.HTTPError,
            ElementTree.ParseError,
            ValueError,
            TypeError,
            AttributeError,
            OSError,
        ) as exc:
            logger.warning("IMD warning source failed: %s", exc)
            return [], "unavailable"
