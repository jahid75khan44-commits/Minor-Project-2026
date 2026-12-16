from typing import Any, Dict, List

from app.schemas.weather import WarningItem

LEVELS = ("GREEN", "YELLOW", "ORANGE", "RED")


class WarningParser:
    """Parses official warning records (IMD colour codes). Records are marked kind='official'."""

    @staticmethod
    def parse_warnings(items: List[Dict[str, Any]]) -> List[WarningItem]:
        out = []
        for item in items:
            level = str(item.get("level", "")).upper()
            if level not in LEVELS:
                continue  # never guess a severity for an unparseable record
            out.append(WarningItem(
                level=level,
                category=str(item.get("category", "Weather Warning")),
                headline=str(item.get("headline", "")),
                description=str(item.get("description", "")),
                issued_at=item.get("issued_at"),
                source=str(item.get("source", "IMD")),
                kind="official",
            ))
        return out

    @staticmethod
    def get_highest_severity(warnings: List[WarningItem]) -> str:
        levels = {w.level.upper() for w in warnings}
        for lvl in ("RED", "ORANGE", "YELLOW"):
            if lvl in levels:
                return lvl
        return "GREEN"
