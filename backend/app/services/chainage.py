"""Chainage parsing, formatting, and corridor geometry utilities."""

import re
from typing import Optional

# Matches patterns like 116+670, 120+620, 172.900, Km 124+000, Ch. 127+000
CHAINAGE_PLUS_RE = re.compile(r"\b(\d{2,3})\+(\d{3}(?:\.\d+)?)\b")
CHAINAGE_KM_RE = re.compile(r"(?:Ch\.?|Km\.?|Chainage)\s*[:\-]?\s*(\d{2,3})\.(\d{3})\b", re.IGNORECASE)


def parse_chainage_to_meters(value: str) -> Optional[float]:
    """Convert a chainage string like '120+620' or '120.620' to meters."""
    if not value:
        return None
    s = str(value).strip()
    m = CHAINAGE_PLUS_RE.search(s)
    if m:
        km = int(m.group(1))
        meters = float(m.group(2))
        return km * 1000.0 + meters
    m2 = re.match(r"^(\d{2,3})\.(\d{3})$", s)
    if m2:
        return int(m2.group(1)) * 1000.0 + float(m2.group(2))
    m3 = re.match(r"^(\d{5,6}(?:\.\d+)?)$", s)
    if m3:
        return float(m3.group(1))
    return None


def format_meters_to_chainage(meters: float) -> str:
    """Format meters (e.g., 120620.0) into '120+620'."""
    km = int(meters // 1000)
    rem = meters - (km * 1000)
    if abs(rem - round(rem)) < 1e-6:
        return f"{km}+{int(round(rem)):03d}"
    return f"{km}+{rem:06.2f}"


def extract_chainages_from_text(text: str) -> list[str]:
    """Extract unique normalized chainage strings (e.g. '120+620') from text."""
    if not text:
        return []
    found: list[str] = []
    seen: set[str] = set()
    for m in CHAINAGE_PLUS_RE.finditer(text):
        norm = f"{int(m.group(1))}+{m.group(2)}"
        if norm not in seen:
            seen.add(norm)
            found.append(norm)
    for m in CHAINAGE_KM_RE.finditer(text):
        norm = f"{int(m.group(1))}+{m.group(2)}"
        if norm not in seen:
            seen.add(norm)
            found.append(norm)
    return found
