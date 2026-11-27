"""
Pincode to Distance Calculator for E-Way Bill Part A.

Uses a local pincode database with lat/long to compute approximate
road distances. For production, consider integrating with Google Maps
Distance Matrix API or a dedicated pincode distance service.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger("fleet.pin_distance")

_PINCODE_DATA: dict[str, dict[str, float]] | None = None


@dataclass
class PincodeLocation:
    pincode: str
    latitude: float
    longitude: float
    city: str
    state: str


def _load_pincode_data() -> dict[str, dict[str, float]]:
    """Load pincode data from JSON file."""
    global _PINCODE_DATA
    if _PINCODE_DATA is not None:
        return _PINCODE_DATA

    data_path = os.path.join(os.path.dirname(__file__), "data", "pincodes.json")
    if not os.path.exists(data_path):
        logger.warning("Pincode data file not found at %s", data_path)
        _PINCODE_DATA = {}
        return _PINCODE_DATA

    try:
        with open(data_path, "r", encoding="utf-8") as f:
            raw_data = json.load(f)
        _PINCODE_DATA = {str(k): v for k, v in raw_data.items()}
        logger.info("Loaded %d pincode records", len(_PINCODE_DATA))
    except Exception as exc:
        logger.error("Failed to load pincode data: %s", exc)
        _PINCODE_DATA = {}

    return _PINCODE_DATA


def get_pincode_location(pincode: str) -> PincodeLocation | None:
    """Get location details for a pincode."""
    data = _load_pincode_data()
    if not data:
        return None

    pin_str = str(pincode).strip()
    if pin_str not in data:
        # Try prefix match for 3-digit sorting
        prefix = pin_str[:3]
        matches = [v for k, v in data.items() if k.startswith(prefix)]
        if matches:
            return PincodeLocation(
                pincode=pin_str,
                latitude=matches[0]["lat"],
                longitude=matches[0]["lon"],
                city=matches[0].get("city", ""),
                state=matches[0].get("state", ""),
            )
        return None

    info = data[pin_str]
    return PincodeLocation(
        pincode=pin_str,
        latitude=info["lat"],
        longitude=info["lon"],
        city=info.get("city", ""),
        state=info.get("state", ""),
    )


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance between two points in kilometers."""
    from math import radians, sin, cos, sqrt, atan2

    R = 6371.0  # Earth radius in km

    lat1_r = radians(lat1)
    lon1_r = radians(lon1)
    lat2_r = radians(lat2)
    lon2_r = radians(lon2)

    dlat = lat2_r - lat1_r
    dlon = lon2_r - lon1_r

    a = sin(dlat / 2) ** 2 + cos(lat1_r) * cos(lat2_r) * sin(dlon / 2) ** 2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))

    return R * c


def calculate_distance_km(origin_pincode: str, destination_pincode: str) -> int | None:
    """
    Calculate approximate road distance between two pincodes in km.

    Uses Haversine formula (straight-line) with a 1.3x road factor.
    Returns None if pincodes not found.
    """
    origin = get_pincode_location(origin_pincode)
    dest = get_pincode_location(destination_pincode)

    if not origin or not dest:
        logger.warning("Could not find location for pincodes: %s -> %s", origin_pincode, destination_pincode)
        return None

    aerial_km = haversine_distance(origin.latitude, origin.longitude, dest.latitude, dest.longitude)
    # Road distance is typically 1.2-1.4x aerial distance in India
    road_km = int(aerial_km * 1.3)

    # Minimum 1 km, maximum 5000 km (safety bounds)
    return max(1, min(road_km, 5000))


def calculate_eway_bill_validity_hours(distance_km: int) -> int:
    """
    Calculate E-Way Bill validity period based on distance.

    As per GST rules:
    - Up to 100 km: 1 day
    - Every additional 100 km or part thereof: +1 day
    - For Over Dimensional Cargo: up to 20 km = 1 day, every additional 20 km = +1 day
    """
    if distance_km <= 100:
        return 24  # 1 day in hours

    # For every additional 100 km or part thereof
    additional_days = (distance_km - 100 + 99) // 100  # ceiling division
    return 24 * (1 + additional_days)


def get_distance_and_validity(origin_pincode: str, destination_pincode: str) -> dict[str, Any]:
    """Get distance and validity info for E-Way Bill generation."""
    distance = calculate_distance_km(origin_pincode, destination_pincode)
    if distance is None:
        return {
            "distance_km": 0,
            "validity_hours": 24,
            "validity_days": 1,
            "warning": "Pincode distance lookup failed; using default 1-day validity",
        }

    validity_hours = calculate_eway_bill_validity_hours(distance)
    validity_days = (validity_hours + 23) // 24

    return {
        "distance_km": distance,
        "validity_hours": validity_hours,
        "validity_days": validity_days,
        "warning": None,
    }