from __future__ import annotations
from typing import Dict, List, Optional
from dataclasses import dataclass

@dataclass
class LocationInfo:
    name: str
    location_type: str  # "state", "city", "industrial_area"
    state: str = "Tamil Nadu"

SEO_LOCATIONS: Dict[str, LocationInfo] = {
    "tamil nadu": LocationInfo("Tamil Nadu", "state", "Tamil Nadu"),
    "chennai": LocationInfo("Chennai", "city", "Tamil Nadu"),
    "coimbatore": LocationInfo("Coimbatore", "city", "Tamil Nadu"),
    "madurai": LocationInfo("Madurai", "city", "Tamil Nadu"),
    "salem": LocationInfo("Salem", "city", "Tamil Nadu"),
    "tiruppur": LocationInfo("Tiruppur", "city", "Tamil Nadu"),
    "erode": LocationInfo("Erode", "city", "Tamil Nadu"),
    "hosur": LocationInfo("Hosur", "city", "Tamil Nadu"),
    "trichy": LocationInfo("Trichy", "city", "Tamil Nadu"),
    "vellore": LocationInfo("Vellore", "city", "Tamil Nadu"),
    "tirunelveli": LocationInfo("Tirunelveli", "city", "Tamil Nadu"),
    "thoothukudi": LocationInfo("Thoothukudi", "city", "Tamil Nadu"),
    "thanjavur": LocationInfo("Thanjavur", "city", "Tamil Nadu"),
    "dindigul": LocationInfo("Dindigul", "city", "Tamil Nadu"),
    "karur": LocationInfo("Karur", "city", "Tamil Nadu"),
    "namakkal": LocationInfo("Namakkal", "city", "Tamil Nadu"),
    "sivakasi": LocationInfo("Sivakasi", "city", "Tamil Nadu"),
    "kanchipuram": LocationInfo("Kanchipuram", "city", "Tamil Nadu"),
    "sriperumbudur": LocationInfo("Sriperumbudur", "industrial_area", "Tamil Nadu"),
    "ambattur": LocationInfo("Ambattur", "industrial_area", "Tamil Nadu"),
    "guindy": LocationInfo("Guindy", "industrial_area", "Tamil Nadu"),
    "oragadam": LocationInfo("Oragadam", "industrial_area", "Tamil Nadu"),
}

def get_location_info(location_name: str) -> Optional[LocationInfo]:
    if not location_name:
        return None
    key = location_name.strip().lower()
    return SEO_LOCATIONS.get(key)

def list_supported_locations(location_type: Optional[str] = None) -> List[LocationInfo]:
    if not location_type:
        return list(SEO_LOCATIONS.values())
    target_type = location_type.lower()
    return [info for info in SEO_LOCATIONS.values() if info.location_type == target_type]
