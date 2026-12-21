from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

from .geogrid import VIETNAM_CITIES, VIETNAM_REGIONS
from .normalizer import (
    NormalizedBranch,
    extract_brand_and_branch,
    resolve_canonical_brand,
)

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]

OSM_CUISINE_MAP = {
    "coffee_shop": "Cà Phê",
    "coffee": "Cà Phê",
    "cafe": "Cà Phê",
    "bubble_tea": "Trà Sữa",
    "tea": "Trà",
    "vietnamese": "Món Việt",
    "pho": "Phở",
    "noodle": "Bún / Phở",
    "noodles": "Bún / Phở",
    "rice": "Cơm",
    "pizza": "Pizza",
    "burger": "Burger",
    "chicken": "Gà Rán",
    "fast_food": "Thức Ăn Nhanh",
    "seafood": "Hải Sản",
    "japanese": "Món Nhật",
    "sushi": "Món Nhật",
    "korean": "Món Hàn",
    "chinese": "Món Hoa",
    "thai": "Món Thái",
    "hotpot": "Lẩu",
    "bbq": "Nướng / BBQ",
    "bakery": "Bánh Ngọt",
    "ice_cream": "Kem",
    "vegetarian": "Chay",
    "sandwich": "Bánh Mì",
}


def _map_osm_cuisines(tags: Dict[str, Any]) -> List[str]:
    raw = str(tags.get("cuisine") or "").strip()
    amenity = str(tags.get("amenity") or "").strip().lower()
    mapped: List[str] = []

    if raw:
        for token in raw.replace(",", ";").split(";"):
            key = token.strip().lower().replace(" ", "_")
            if not key:
                continue
            mapped.append(OSM_CUISINE_MAP.get(key, token.strip().title()))

    if not mapped:
        if amenity == "cafe":
            mapped.append("Cà Phê")
        elif amenity == "fast_food":
            mapped.append("Thức Ăn Nhanh")
        elif amenity == "ice_cream":
            mapped.append("Kem")
        elif amenity == "restaurant":
            mapped.append("Nhà Hàng")

    return list(dict.fromkeys(mapped))


def _build_osm_address(tags: Dict[str, Any]) -> Optional[str]:
    if tags.get("addr:full"):
        return str(tags["addr:full"]).strip()
    parts = []
    house = str(tags.get("addr:housenumber") or "").strip()
    street = str(tags.get("addr:street") or "").strip()
    if house and street:
        parts.append(f"{house} {street}")
    elif street:
        parts.append(street)
    subdistrict = str(tags.get("addr:subdistrict") or tags.get("addr:ward") or "").strip()
    district = str(tags.get("addr:district") or tags.get("addr:suburb") or "").strip()
    if subdistrict:
        parts.append(subdistrict)
    if district:
        parts.append(district)
    return ", ".join(parts) if parts else None


def osm_element_to_branch(
    el: Dict[str, Any],
    city_name: str,
    city_id: int,
) -> Optional[NormalizedBranch]:
    tags = el.get("tags") or {}
    name = str(tags.get("name") or tags.get("brand") or "").strip()
    if not name:
        return None

    el_type = str(el.get("type") or "node")
    el_id = str(el.get("id") or "")
    if not el_id:
        return None

    chain_name = str(tags.get("brand") or "").strip() or None
    branch_hint = str(tags.get("branch") or "").strip() or None
    brand_display, branch_name = extract_brand_and_branch(
        full_name=name,
        chain_name=chain_name,
        branch_name=branch_hint,
    )
    brand_key, brand_display = resolve_canonical_brand(brand_display)
    if not brand_key:
        return None

    # Use explicit OSM addr:city / addr:province if present, else fallback to passed city/region name
    osm_city = str(tags.get("addr:city") or tags.get("addr:province") or "").strip()
    resolved_city = city_name
    if city_id >= 100 and osm_city:
        resolved_city = osm_city

    lat = el.get("lat")
    lon = el.get("lon")
    if lat is None and isinstance(el.get("center"), dict):
        lat = el["center"].get("lat")
        lon = el["center"].get("lon")

    phone = (
        tags.get("phone")
        or tags.get("contact:phone")
        or tags.get("mobile")
        or tags.get("contact:mobile")
    )
    website = (
        tags.get("website")
        or tags.get("contact:website")
        or tags.get("contact:facebook")
        or tags.get("facebook")
    )

    osm_url = f"https://www.openstreetmap.org/{el_type}/{el_id}"

    return NormalizedBranch(
        merchant_id=f"osm-{el_type}-{el_id}",
        full_name=name,
        brand_display_name=brand_display,
        brand_normalized_name=brand_key,
        chain_name=chain_name,
        branch_name=branch_name,
        address=_build_osm_address(tags),
        city=resolved_city,
        city_id=city_id,
        latitude=float(lat) if lat is not None else None,
        longitude=float(lon) if lon is not None else None,
        rating=None,
        vote_count=0,
        cuisines=_map_osm_cuisines(tags),
        photo_url=None,
        grab_url=osm_url,
        raw_payload=el,
        source="osm",
        phone=str(phone).strip() if phone else None,
        website=str(website).strip() if website else None,
    )


def _fetch_osm_bbox(
    south: float,
    west: float,
    north: float,
    east: float,
    city_name: str,
    city_id: int,
    timeout_seconds: int = 90,
) -> List[NormalizedBranch]:
    query = f"""
    [out:json][timeout:{timeout_seconds}];
    (
      node["amenity"~"^(restaurant|cafe|fast_food|ice_cream|food_court)$"]["name"]({south},{west},{north},{east});
      way["amenity"~"^(restaurant|cafe|fast_food|ice_cream|food_court)$"]["name"]({south},{west},{north},{east});
    );
    out center tags;
    """

    last_err: Optional[Exception] = None
    data: Optional[Dict[str, Any]] = None

    with httpx.Client(
        timeout=timeout_seconds + 20,
        headers={"User-Agent": "OperoB2BMarketMapper/1.0 (+https://opero.vn)"},
    ) as client:
        for attempt in range(2):
            for endpoint in OVERPASS_ENDPOINTS:
                try:
                    resp = client.post(endpoint, data={"data": query})
                    resp.raise_for_status()
                    data = resp.json()
                    break
                except Exception as exc:
                    last_err = exc
                    time.sleep(2.5)
            if data is not None:
                break
            time.sleep(5.0)

    if data is None:
        raise RuntimeError(f"All Overpass endpoints failed: {last_err}")

    elements = data.get("elements", [])
    deduped: Dict[str, NormalizedBranch] = {}
    for el in elements:
        branch = osm_element_to_branch(el, city_name=city_name, city_id=city_id)
        if branch:
            deduped[branch.merchant_id] = branch
    return list(deduped.values())


def fetch_osm_city(
    city_key: str,
    timeout_seconds: int = 90,
    bbox_override: Optional[Tuple[float, float, float, float]] = None,
) -> List[NormalizedBranch]:
    """Fetch F&B outlets from OpenStreetMap Overpass API for a Vietnam city or region."""
    all_specs = {**VIETNAM_CITIES, **VIETNAM_REGIONS}
    if city_key not in all_specs:
        raise ValueError(
            f"Unknown city/region '{city_key}'. Supported: {', '.join(sorted(all_specs))}"
        )
    spec = all_specs[city_key]
    south, west, north, east = bbox_override or spec.bbox
    return _fetch_osm_bbox(
        south, west, north, east,
        city_name=spec.name,
        city_id=spec.city_id,
        timeout_seconds=timeout_seconds,
    )
