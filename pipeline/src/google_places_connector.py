from __future__ import annotations

import time
from collections import deque
from typing import Any, Dict, List, Optional

import httpx

from .config import GOOGLE_PLACES_API_KEY
from .geogrid import VIETNAM_CITIES, GridCell, generate_grid_cells, subdivide_cell
from .normalizer import (
    NormalizedBranch,
    extract_brand_and_branch,
    resolve_canonical_brand,
)

NEARBY_SEARCH_NEW_URL = "https://places.googleapis.com/v1/places:searchNearby"
PLACE_DETAILS_NEW_URL = "https://places.googleapis.com/v1/places/{place_id}"

NEARBY_SEARCH_LEGACY_URL = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"
TEXT_SEARCH_LEGACY_URL = "https://maps.googleapis.com/maps/api/place/textsearch/json"
PLACE_DETAILS_LEGACY_URL = "https://maps.googleapis.com/maps/api/place/details/json"

PRESET_TEXT_QUERIES: Dict[str, List[str]] = {
    "hcm_hanoi_chains": [
        "Sense Tea Hồ Chí Minh",
        "Since Tea Việt Nam",
        "trà sữa Quận 1 Hồ Chí Minh",
        "trà sữa Quận 3 Hồ Chí Minh",
        "trà sữa Quận 10 Hồ Chí Minh",
        "trà sữa Phú Nhuận Hồ Chí Minh",
        "trà sữa Bình Thạnh Hồ Chí Minh",
        "trà sữa Cầu Giấy Hà Nội",
        "trà sữa Đống Đa Hà Nội",
        "trà sữa Hoàn Kiếm Hà Nội",
        "chuỗi cà phê Quận 1 Hồ Chí Minh",
        "chuỗi cà phê Cầu Giấy Hà Nội",
        "bánh ngọt bakery Quận 1 Hồ Chí Minh",
        "cơm tấm Quận 1 Hồ Chí Minh",
        "mì cay Hồ Chí Minh",
        "lẩu nướng Quận 1 Hồ Chí Minh",
    ],
    "hcm_hanoi_missing_fnb": [
        "quán nhậu chuỗi Hồ Chí Minh",
        "quán nhậu chuỗi Hà Nội",
        "craft beer pub Hồ Chí Minh",
        "cloud kitchen bếp mây Hồ Chí Minh",
        "trà sữa Vinhomes Grand Park Thủ Đức",
        "cà phê Vinhomes Grand Park Thủ Đức",
        "trà sữa Vinhomes Ocean Park Hà Nội",
        "nhà hàng Vinhomes Ocean Park Hà Nội",
        "trà sữa Vinhomes Smart City Hà Nội",
        "nhà hàng Vinhomes Smart City Hà Nội",
        "bánh mì mang về take away Hồ Chí Minh",
        "bánh mì mang về take away Hà Nội",
    ],
}

INCLUDED_FNB_TYPES = [
    "restaurant",
    "cafe",
    "coffee_shop",
    "fast_food_restaurant",
    "bakery",
    "ice_cream_shop",
    "meal_delivery",
    "meal_takeaway",
    "bar",
]

LEGACY_FNB_TYPES = ["restaurant", "cafe", "bakery", "meal_takeaway", "meal_delivery", "bar"]

CHAIN_KEYWORD_PRESETS: Dict[str, List[str]] = {
    "fnb_chains": [
        "bbq",
        "lẩu",
        "trà sữa",
        "cà phê",
        "sushi",
        "cá hồi",
        "cơm tấm",
        "bánh ngọt",
        "mì cay",
        "gà rán",
        "pizza",
        "bún đậu",
        "bánh mì",
        "matcha",
        "dimsum",
    ],
    "top_chains": [
        "bbq",
        "lẩu",
        "trà sữa",
        "sushi",
        "cơm tấm",
        "bánh ngọt",
        "mì cay",
        "gà rán",
    ],
}

FIELD_MASK_PRO = ",".join(
    [
        "places.id",
        "places.displayName",
        "places.formattedAddress",
        "places.location",
        "places.primaryTypeDisplayName",
        "places.types",
        "places.googleMapsUri",
        "places.businessStatus",
    ]
)

FIELD_MASK_FULL = ",".join(
    [
        FIELD_MASK_PRO,
        "places.rating",
        "places.userRatingCount",
        "places.websiteUri",
        "places.nationalPhoneNumber",
    ]
)

DETAILS_FIELD_MASK = "id,websiteUri,nationalPhoneNumber,rating,userRatingCount"

GOOGLE_TYPE_MAP = {
    "coffee_shop": "Cà Phê",
    "cafe": "Cà Phê",
    "fast_food_restaurant": "Thức Ăn Nhanh",
    "bakery": "Bánh Ngọt",
    "ice_cream_shop": "Kem",
    "pizza_restaurant": "Pizza",
    "hamburger_restaurant": "Burger",
    "vietnamese_restaurant": "Món Việt",
    "japanese_restaurant": "Món Nhật",
    "korean_restaurant": "Món Hàn",
    "chinese_restaurant": "Món Hoa",
    "thai_restaurant": "Món Thái",
    "seafood_restaurant": "Hải Sản",
    "barbecue_restaurant": "Nướng / BBQ",
    "vegetarian_restaurant": "Chay",
    "meal_delivery": "Giao Đồ Ăn",
    "meal_takeaway": "Mang Về",
    "bar": "Quán Nhậu / Bar",
    "restaurant": "Nhà Hàng",
}


def google_place_to_branch(
    place: Dict[str, Any],
    city_name: str,
    city_id: int,
) -> Optional[NormalizedBranch]:
    """Convert either Places API (New) or Places API (Legacy) result into NormalizedBranch."""
    status = place.get("businessStatus") or place.get("business_status")
    if status == "CLOSED_PERMANENTLY":
        return None

    place_id = str(place.get("id") or place.get("place_id") or "").strip()
    display_name_obj = place.get("displayName")
    if isinstance(display_name_obj, dict):
        full_name = str(display_name_obj.get("text") or "").strip()
    else:
        full_name = str(place.get("name") or "").strip()

    if not place_id or not full_name:
        return None

    brand_display, branch_name = extract_brand_and_branch(full_name=full_name)
    brand_key, brand_display = resolve_canonical_brand(brand_display)
    if not brand_key:
        return None

    loc = place.get("location") or (place.get("geometry") or {}).get("location") or {}
    lat = loc.get("latitude") if "latitude" in loc else loc.get("lat")
    lng = loc.get("longitude") if "longitude" in loc else loc.get("lng")

    types = place.get("types") or []
    cuisines = [GOOGLE_TYPE_MAP[t] for t in types if t in GOOGLE_TYPE_MAP]
    if not cuisines:
        primary = (place.get("primaryTypeDisplayName") or {}).get("text")
        if primary:
            cuisines = [str(primary)]
    cuisines = list(dict.fromkeys(cuisines))

    rating_raw = place.get("rating")
    votes_raw = place.get("userRatingCount") if "userRatingCount" in place else place.get("user_ratings_total")
    address_raw = place.get("formattedAddress") or place.get("formatted_address") or place.get("vicinity")
    phone_raw = place.get("nationalPhoneNumber") or place.get("formatted_phone_number")
    website_raw = place.get("websiteUri") or place.get("website")
    maps_url = (
        place.get("googleMapsUri")
        or place.get("url")
        or f"https://www.google.com/maps/place/?q=place_id:{place_id}"
    )

    return NormalizedBranch(
        merchant_id=f"gplace-{place_id}",
        full_name=full_name,
        brand_display_name=brand_display,
        brand_normalized_name=brand_key,
        chain_name=None,
        branch_name=branch_name,
        address=str(address_raw).strip() if address_raw else None,
        city=city_name,
        city_id=city_id,
        latitude=float(lat) if lat is not None else None,
        longitude=float(lng) if lng is not None else None,
        rating=float(rating_raw) if rating_raw is not None else None,
        vote_count=int(votes_raw or 0),
        cuisines=cuisines,
        photo_url=None,
        grab_url=str(maps_url),
        raw_payload=place,
        source="google_places",
        phone=str(phone_raw).strip() if phone_raw else None,
        website=str(website_raw).strip() if website_raw else None,
    )


def _fetch_city_legacy(
    client: httpx.Client,
    city_key: str,
    key: str,
    step_km: Optional[float],
    max_cells: int,
    max_depth: int,
    delay_seconds: float,
    max_pages: int = 3,
    place_types: Optional[List[str]] = None,
    rankby: str = "prominence",
    keywords: Optional[List[str]] = None,
) -> List[NormalizedBranch]:
    """
    Legacy Nearby Search collector supporting:
      - Standard radius + prominence (with adaptive quadtree subdivision up to max_depth)
      - rankby='distance' (omits radius, returns 60 nearest outlets from each fine grid center — catches alley & new shops!)
      - keywords=['bbq', 'sushi', ...] (each keyword gets its own 60-result ceiling per cell!)
    """
    spec = VIETNAM_CITIES[city_key]
    queue: deque[GridCell] = deque(generate_grid_cells(city_key, step_km=step_km))
    deduped: Dict[str, NormalizedBranch] = {}
    requests_made = 0

    # When keywords are provided, iterate over keywords (type='food' or omitted) instead of broad types
    search_slices: List[tuple[Optional[str], Optional[str]]] = (
        [(None, kw) for kw in keywords]
        if keywords
        else [(pt, None) for pt in (place_types or LEGACY_FNB_TYPES)]
    )

    while queue and requests_made < max_cells:
        cell = queue.popleft()
        cell_hit_cap = False

        for place_type, kw in search_slices:
            if requests_made >= max_cells:
                break

            next_token: Optional[str] = None
            page = 0
            while page < max_pages and requests_made < max_cells:
                if next_token:
                    # Google Places requires ~2s delay before next_page_token becomes valid
                    time.sleep(2.1)
                    params: Dict[str, str] = {"pagetoken": next_token, "key": key}
                else:
                    params = {
                        "location": f"{cell.center_lat},{cell.center_lng}",
                        "language": "vi",
                        "key": key,
                    }
                    if rankby == "distance":
                        params["rankby"] = "distance"
                    else:
                        params["radius"] = str(cell.radius_m)

                    if place_type:
                        params["type"] = place_type
                    if kw:
                        params["keyword"] = kw

                resp = None
                for attempt in range(3):
                    try:
                        resp = client.get(NEARBY_SEARCH_LEGACY_URL, params=params)
                        resp.raise_for_status()
                        break
                    except httpx.HTTPError:
                        if attempt == 2:
                            raise
                        time.sleep(2.0 * (attempt + 1))
                assert resp is not None
                payload = resp.json()
                status = payload.get("status")

                # Handle occasional INVALID_REQUEST (token warming) or transient Google INTERNAL/UNKNOWN_ERROR
                if status in ("INVALID_REQUEST", "INTERNAL", "UNKNOWN_ERROR"):
                    for _retry in range(2):
                        time.sleep(2.5)
                        resp = client.get(NEARBY_SEARCH_LEGACY_URL, params=params)
                        resp.raise_for_status()
                        payload = resp.json()
                        status = payload.get("status")
                        if status in ("OK", "ZERO_RESULTS"):
                            break

                if status not in ("OK", "ZERO_RESULTS"):
                    if status in ("INVALID_REQUEST", "INTERNAL", "UNKNOWN_ERROR"):
                        break
                    raise RuntimeError(
                        f"Google Places Legacy error: {status} - {payload.get('error_message', '')}"
                    )

                requests_made += 1
                page += 1
                results = payload.get("results", [])

                for place in results:
                    branch = google_place_to_branch(
                        place, city_name=spec.name, city_id=spec.city_id
                    )
                    if branch:
                        deduped[branch.merchant_id] = branch

                next_token = payload.get("next_page_token")
                if page == max_pages and next_token:
                    cell_hit_cap = True
                if not next_token:
                    break

            if delay_seconds > 0:
                time.sleep(delay_seconds)

        # Adaptive quadtree subdivision only applies in radius/prominence mode
        if rankby != "distance" and cell_hit_cap and cell.depth < max_depth:
            for sub in subdivide_cell(cell):
                queue.append(sub)

    return list(deduped.values())


def fetch_google_places_city(
    city_key: str,
    api_key: Optional[str] = None,
    step_km: Optional[float] = None,
    max_cells: int = 40,
    max_depth: int = 2,
    delay_seconds: float = 0.2,
    mode: str = "pro",
    max_pages: int = 3,
    place_types: Optional[List[str]] = None,
    rankby: str = "prominence",
    keywords: Optional[List[str]] = None,
) -> List[NormalizedBranch]:
    """
    Adaptive Geo-Grid collector using official Google Places API.
    Supports rankby='distance' (350m fine district sweeps) and keyword-targeted grids.
    """
    key = (api_key or GOOGLE_PLACES_API_KEY or "").strip()
    if not key:
        raise ValueError(
            "Missing GOOGLE_PLACES_API_KEY. Set it in .env or pass --api-key."
        )
    if city_key not in VIETNAM_CITIES:
        raise ValueError(
            f"Unknown city '{city_key}'. Supported: {', '.join(sorted(VIETNAM_CITIES))}"
        )

    # rankby=distance and keyword grid use Legacy Nearby Search directly
    if rankby == "distance" or keywords:
        with httpx.Client(timeout=30) as client:
            return _fetch_city_legacy(
                client=client,
                city_key=city_key,
                key=key,
                step_km=step_km,
                max_cells=max_cells,
                max_depth=max_depth,
                delay_seconds=delay_seconds,
                max_pages=max_pages,
                place_types=place_types,
                rankby=rankby,
                keywords=keywords,
            )

    spec = VIETNAM_CITIES[city_key]
    queue: deque[GridCell] = deque(generate_grid_cells(city_key, step_km=step_km))
    deduped: Dict[str, NormalizedBranch] = {}
    cells_scanned = 0

    field_mask = FIELD_MASK_FULL if mode == "full" else FIELD_MASK_PRO
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": key,
        "X-Goog-FieldMask": field_mask,
    }

    with httpx.Client(timeout=30) as client:
        while queue and cells_scanned < max_cells:
            cell = queue.popleft()
            body = {
                "includedTypes": INCLUDED_FNB_TYPES,
                "maxResultCount": 20,
                "languageCode": "vi",
                "regionCode": "VN",
                "locationRestriction": {
                    "circle": {
                        "center": {
                            "latitude": cell.center_lat,
                            "longitude": cell.center_lng,
                        },
                        "radius": float(cell.radius_m),
                    }
                },
            }

            resp = client.post(NEARBY_SEARCH_NEW_URL, headers=headers, json=body)
            if resp.status_code == 403 and cells_scanned == 0:
                print(
                    "[Google Places] Places API (New) returned 403 -> falling back to Places API (Legacy)...",
                    flush=True,
                )
                return _fetch_city_legacy(
                    client=client,
                    city_key=city_key,
                    key=key,
                    step_km=step_km,
                    max_cells=max_cells,
                    max_depth=max_depth,
                    delay_seconds=delay_seconds,
                    max_pages=max_pages,
                    place_types=place_types,
                )

            resp.raise_for_status()
            places = resp.json().get("places", [])
            cells_scanned += 1

            for place in places:
                branch = google_place_to_branch(
                    place, city_name=spec.name, city_id=spec.city_id
                )
                if branch:
                    deduped[branch.merchant_id] = branch

            if len(places) >= 20 and cell.depth < max_depth:
                for sub in subdivide_cell(cell):
                    queue.append(sub)

            if delay_seconds > 0:
                time.sleep(delay_seconds)

    return list(deduped.values())


def fetch_google_place_details(
    place_id: str,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Fetch phone, website, and rating for a single Google Place ID (New with Legacy fallback)."""
    key = (api_key or GOOGLE_PLACES_API_KEY or "").strip()
    if not key:
        raise ValueError("Missing GOOGLE_PLACES_API_KEY.")
    clean_id = place_id.removeprefix("gplace-")
    headers = {
        "X-Goog-Api-Key": key,
        "X-Goog-FieldMask": DETAILS_FIELD_MASK,
    }
    with httpx.Client(timeout=20) as client:
        resp = client.get(
            PLACE_DETAILS_NEW_URL.format(place_id=clean_id),
            headers=headers,
            params={"languageCode": "vi"},
        )
        if resp.status_code == 403:
            leg = client.get(
                PLACE_DETAILS_LEGACY_URL,
                params={
                    "place_id": clean_id,
                    "fields": "formatted_phone_number,website,rating,user_ratings_total",
                    "language": "vi",
                    "key": key,
                },
            )
            leg.raise_for_status()
            res = leg.json().get("result", {})
            return {
                "nationalPhoneNumber": res.get("formatted_phone_number"),
                "websiteUri": res.get("website"),
                "rating": res.get("rating"),
                "userRatingCount": res.get("user_ratings_total"),
            }
        resp.raise_for_status()
        return resp.json()


def _infer_city_from_address(address: str) -> tuple[str, int]:
    lower = address.lower()
    if "hồ chí minh" in lower or "ho chi minh" in lower or "tp.hcm" in lower or "sài gòn" in lower:
        return "TP. Hồ Chí Minh", 9
    if "hà nội" in lower or "ha noi" in lower or "hanoi" in lower:
        return "Hà Nội", 10
    if "đà nẵng" in lower or "da nang" in lower:
        return "Đà Nẵng", 11
    if "cần thơ" in lower or "can tho" in lower:
        return "Cần Thơ", 12
    if "hải phòng" in lower or "hai phong" in lower:
        return "Hải Phòng", 13
    if "bình dương" in lower or "binh duong" in lower:
        return "Bình Dương", 14
    if "đồng nai" in lower or "dong nai" in lower or "biên hòa" in lower:
        return "Đồng Nai", 15
    if "khánh hòa" in lower or "nha trang" in lower:
        return "Khánh Hòa", 16
    if "vũng tàu" in lower or "vung tau" in lower:
        return "Bà Rịa - Vũng Tàu", 17
    if "huế" in lower or "thừa thiên" in lower:
        return "Thừa Thiên Huế", 18
    return "Việt Nam", 0


def fetch_google_places_text(
    queries: List[str],
    api_key: Optional[str] = None,
    max_pages: int = 3,
    delay_seconds: float = 0.25,
) -> List[NormalizedBranch]:
    """
    Search Google Places via Text Search (not limited by type=cafe/restaurant),
    ideal for catching newly opened chains like 'Sense Tea' or dense downtown areas.
    """
    key = (api_key or GOOGLE_PLACES_API_KEY or "").strip()
    if not key:
        raise ValueError("Missing GOOGLE_PLACES_API_KEY.")

    deduped: Dict[str, NormalizedBranch] = {}

    with httpx.Client(timeout=30) as client:
        for q_idx, query in enumerate(queries, start=1):
            print(f"[Google Text {q_idx}/{len(queries)}] Searching: '{query}'...", flush=True)
            next_token: Optional[str] = None
            page = 0

            while page < max_pages:
                if next_token:
                    time.sleep(2.1)
                    params = {"pagetoken": next_token, "key": key}
                else:
                    params = {
                        "query": query,
                        "language": "vi",
                        "region": "vn",
                        "key": key,
                    }

                resp = None
                for attempt in range(3):
                    try:
                        resp = client.get(TEXT_SEARCH_LEGACY_URL, params=params)
                        resp.raise_for_status()
                        break
                    except httpx.HTTPError:
                        if attempt == 2:
                            raise
                        time.sleep(2.0 * (attempt + 1))
                assert resp is not None
                payload = resp.json()
                status = payload.get("status")

                if status == "INVALID_REQUEST" and next_token:
                    time.sleep(2.0)
                    resp = client.get(TEXT_SEARCH_LEGACY_URL, params=params)
                    resp.raise_for_status()
                    payload = resp.json()
                    status = payload.get("status")

                if status not in ("OK", "ZERO_RESULTS"):
                    if status == "INVALID_REQUEST" and next_token:
                        break
                    raise RuntimeError(f"Google Text Search error: {status} - {payload.get('error_message', '')}")

                page += 1
                for place in payload.get("results", []):
                    addr = str(place.get("formatted_address") or "")
                    city_name, city_id = _infer_city_from_address(addr)
                    branch = google_place_to_branch(place, city_name=city_name, city_id=city_id)
                    if branch:
                        deduped[branch.merchant_id] = branch

                next_token = payload.get("next_page_token")
                if not next_token:
                    break

            if delay_seconds > 0:
                time.sleep(delay_seconds)

    return list(deduped.values())
