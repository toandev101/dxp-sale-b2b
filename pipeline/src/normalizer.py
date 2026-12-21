from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import quote

from unidecode import unidecode


DASH_SPLIT_RE = re.compile(r"\s+[-–—]\s+")
PIPE_SPLIT_RE = re.compile(r"\s*\|\s*")
COMMA_ADDR_RE = re.compile(
    r",\s*(?:\d+|s[oố]\s*\d+|[dđ][uư][oờ]ng|ph[oố]|qu[aậ]n|q\.|p\.|ph[uư][oờ]ng|k[dđ]t|kdc|t[aầ]ng|tttm)\b",
    re.IGNORECASE,
)
NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]+")
WHITESPACE_RE = re.compile(r"\s+")

# Common Vietnamese branch suffixes without a " - " separator:
# e.g. "Cơm Tấm X Chi nhánh 2", "Trà Sữa Y CN3", "Lẩu Z Cơ sở 1", "Cafe A Quận 7", "Bánh Mì B (CN 2)"
BRANCH_SUFFIX_RE = re.compile(
    r"""
    \s*
    (?:
        \(\s*(?:chi\s*nh[aá]nh|c[oơ]\s*s[oở]|cn|cs|qu[aậ]n|q\.?)\b[^)]*\)
        |
        \b(?:chi\s*nh[aá]nh|c[oơ]\s*s[oở])\s*[:#-]?\s*.*$
        |
        \b(?:cn|cs)\s*[:#.-]?\s*\d+.*$
        |
        \b(?:qu[aậ]n|q\.)\s*(?:\d+|t[aâ]n\s*b[iì]nh|b[iì]nh\s*th[aạ]nh|ph[uú]\s*nhu[aậ]n|g[oò]\s*v[aấ]p|th[uủ]\s*[dđ][uứ]c|ho[aà]n\s*ki[eế]m|c[aầ]u\s*gi[aấ]y|[dđ][oố]ng\s*[dđ]a|hai\s*b[aà]\s*tr[uư]ng|ba\s*[dđ][iì]nh|thanh\s*xu[aâ]n|t[aâ]y\s*h[oồ]|h[aả]i\s*ch[aâ]u|s[oơ]n\s*tr[aà]|thanh\s*kh[eê])\b.*$
    )
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Canonical aliases for major Vietnam F&B chains so OSM / GrabFood / Google variants merge cleanly
BRAND_CANONICAL_ALIASES: Dict[str, Tuple[str, str]] = {
    "highlands": ("highlands coffee", "Highlands Coffee"),
    "highlands coffee": ("highlands coffee", "Highlands Coffee"),
    "starbucks": ("starbucks coffee", "Starbucks Coffee"),
    "starbucks coffee": ("starbucks coffee", "Starbucks Coffee"),
    "katinat": ("katinat coffee tea house", "Katinat Coffee & Tea House"),
    "katinat saigon kafe": ("katinat coffee tea house", "Katinat Coffee & Tea House"),
    "katinat coffee tea house": ("katinat coffee tea house", "Katinat Coffee & Tea House"),
    "phuc long": ("phuc long coffee tea", "Phúc Long Coffee & Tea"),
    "phuc long coffee tea": ("phuc long coffee tea", "Phúc Long Coffee & Tea"),
    "phuc long coffee tea house": ("phuc long coffee tea", "Phúc Long Coffee & Tea"),
    "tocotoco": ("tocotoco", "ToCoToCo"),
    "toco toco": ("tocotoco", "ToCoToCo"),
    "tocotoco bubble tea": ("tocotoco", "ToCoToCo"),
    "cong caphe": ("cong ca phe", "Cộng Cà Phê"),
    "cong ca phe": ("cong ca phe", "Cộng Cà Phê"),
    "cong coffee": ("cong ca phe", "Cộng Cà Phê"),
    "the coffee house": ("the coffee house", "The Coffee House"),
    "mixue": ("mixue", "Mixue"),
    "mixue ice cream tea": ("mixue", "Mixue"),
    "gong cha": ("gong cha", "Gong Cha"),
    "gongcha": ("gong cha", "Gong Cha"),
    "koi the": ("koi the", "KOI Thé"),
    "kfc": ("kfc", "KFC"),
    "lotteria": ("lotteria", "Lotteria"),
    "jollibee": ("jollibee", "Jollibee"),
    "mcdonalds": ("mcdonalds", "McDonald's"),
    "pizza 4ps": ("pizza 4ps", "Pizza 4P's"),
    "pizza hut": ("pizza hut", "Pizza Hut"),
    "dominos pizza": ("dominos pizza", "Domino's Pizza"),
    "the pizza company": ("the pizza company", "The Pizza Company"),
    "passio": ("passio coffee", "Passio Coffee"),
    "passio coffee": ("passio coffee", "Passio Coffee"),
    "gogi house": ("gogi house", "GoGi House"),
    "kichi kichi": ("kichi kichi", "Kichi-Kichi"),
    "manwah": ("manwah", "Manwah"),
    "hadilao": ("haidilao", "Haidilao"),
    "haidilao": ("haidilao", "Haidilao"),
    "trung nguyen legend": ("trung nguyen legend", "Trung Nguyên Legend"),
    "trung nguyen e coffee": ("trung nguyen e coffee", "Trung Nguyên E-Coffee"),
    "phe la": ("phe la", "Phê La"),
    "cheese coffee": ("cheese coffee", "Cheese Coffee"),
    "aha cafe": ("aha cafe", "Aha Cafe"),
    "aha coffee": ("aha cafe", "Aha Cafe"),
    "texas chicken": ("texas chicken", "Texas Chicken"),
    "popeyes": ("popeyes", "Popeyes"),
    "burger king": ("burger king", "Burger King"),
    "paris baguettes": ("paris baguette", "Paris Baguette"),
    "paris baguette": ("paris baguette", "Paris Baguette"),
    "tous les jours": ("tous les jours", "Tous Les Jours"),
    "mi cay sasin": ("mi cay sasin", "Mì Cay Sasin"),
    "sasin": ("mi cay sasin", "Mì Cay Sasin"),
    "mi cay seoul": ("mi cay seoul", "Mì Cay Seoul"),
    "guta": ("guta cafe", "Guta Cafe"),
    "guta cafe": ("guta cafe", "Guta Cafe"),
    "laika cafe": ("laika cafe", "Laïka Café"),
    "laika": ("laika cafe", "Laïka Café"),
    "three oclock": ("three oclock", "Three O'Clock"),
    "chagee": ("chagee", "Chagee"),
    "dookki": ("dookki", "Dookki"),
}

# Distinctive 1-word chain brands that often appear as "<Brand> <Street/Mall>" without a dash
DISTINCTIVE_SINGLE_WORD_CHAINS: Dict[str, Tuple[str, str]] = {
    "katinat": ("katinat coffee tea house", "Katinat Coffee & Tea House"),
    "guta": ("guta cafe", "Guta Cafe"),
    "haidilao": ("haidilao", "Haidilao"),
    "manwah": ("manwah", "Manwah"),
    "chagee": ("chagee", "Chagee"),
    "dookki": ("dookki", "Dookki"),
    "sasin": ("mi cay sasin", "Mì Cay Sasin"),
    "highlands": ("highlands coffee", "Highlands Coffee"),
    "starbucks": ("starbucks coffee", "Starbucks Coffee"),
    "lotteria": ("lotteria", "Lotteria"),
    "jollibee": ("jollibee", "Jollibee"),
    "popeyes": ("popeyes", "Popeyes"),
    "passio": ("passio coffee", "Passio Coffee"),
    "laika": ("laika cafe", "Laïka Café"),
    "tocotoco": ("tocotoco", "ToCoToCo"),
    "mixue": ("mixue", "Mixue"),
    "bobapop": ("bobapop", "Bobapop"),
    "papparoti": ("papparoti", "Papparoti"),
    "kombo": ("kombo", "KOMBO"),
}


def resolve_canonical_brand(display_name: str) -> Tuple[str, str]:
    key = normalize_brand_key(display_name)
    if key in BRAND_CANONICAL_ALIASES:
        return BRAND_CANONICAL_ALIASES[key]
    tokens = key.split()
    if tokens and tokens[0] in DISTINCTIVE_SINGLE_WORD_CHAINS:
        return DISTINCTIVE_SINGLE_WORD_CHAINS[tokens[0]]
    return key, display_name

CITY_ID_MAP = {
    9: "TP. Hồ Chí Minh",
    10: "Hà Nội",
    11: "Đà Nẵng",
    12: "Cần Thơ",
    13: "Hải Phòng",
    14: "Bình Dương",
    15: "Đồng Nai",
    16: "Khánh Hòa",
}


@dataclass
class NormalizedBranch:
    merchant_id: str
    full_name: str
    brand_display_name: str
    brand_normalized_name: str
    chain_name: Optional[str]
    branch_name: Optional[str]
    address: Optional[str]
    city: Optional[str]
    city_id: Optional[int]
    latitude: Optional[float]
    longitude: Optional[float]
    rating: Optional[float]
    vote_count: int
    cuisines: List[str]
    photo_url: Optional[str]
    grab_url: str
    raw_payload: Dict[str, Any]
    source: str = "grabfood"
    phone: Optional[str] = None
    website: Optional[str] = None


def normalize_brand_key(name: str) -> str:
    """Create a canonical grouping key for a brand name."""
    cleaned = name.replace("’", "'").replace("‘", "'").replace("`", "'").strip()
    ascii_text = unidecode(cleaned).lower()
    # Keep apostrophe-joined words consistent (e.g. McDonald's -> mcdonalds)
    ascii_text = ascii_text.replace("'", "")
    ascii_text = NON_ALNUM_RE.sub(" ", ascii_text)
    normalized = WHITESPACE_RE.sub(" ", ascii_text).strip()
    # Unify Vietnamese i/y spelling variants in F&B terms (bánh mỳ -> bánh mì, mỳ cay -> mì cay)
    normalized = re.sub(r"\bbanh my\b", "banh mi", normalized)
    normalized = re.sub(r"\bmy cay\b", "mi cay", normalized)
    normalized = re.sub(r"\bmy quang\b", "mi quang", normalized)
    return normalized


def extract_brand_and_branch(
    full_name: str,
    chain_name: Optional[str] = None,
    branch_name: Optional[str] = None,
) -> Tuple[str, Optional[str]]:
    """
    Determine (brand_display_name, branch_name) from GrabFood merchant fields.
    Priority:
      1. Explicit `chainName` from GrabFood API.
      2. Split `full_name` on the last ` - ` / ` – ` / ` — ` separator.
      3. Fallback to `full_name` as the brand name.
    """
    clean_full = WHITESPACE_RE.sub(" ", full_name).strip()
    clean_chain = WHITESPACE_RE.sub(" ", chain_name).strip() if chain_name else ""
    clean_branch = WHITESPACE_RE.sub(" ", branch_name).strip() if branch_name else None

    if clean_chain:
        if not clean_branch and DASH_SPLIT_RE.search(clean_full):
            parts = DASH_SPLIT_RE.split(clean_full)
            if len(parts) >= 2:
                clean_branch = parts[-1].strip() or None
        return clean_chain, clean_branch

    # Strip trailing pipe descriptor (e.g. "The Amazing Taco | In Da Nang")
    if "|" in clean_full:
        pipe_parts = PIPE_SPLIT_RE.split(clean_full)
        if len(pipe_parts) >= 2 and len(pipe_parts[0].strip()) >= 3:
            clean_full = pipe_parts[0].strip()

    # Strip trailing comma + street address (e.g. "Mì Cay SaSin, 85 Nguyễn Thị Thập, KDC HIMLAM")
    cm = COMMA_ADDR_RE.search(clean_full)
    if cm and cm.start() >= 3:
        derived_brand = clean_full[: cm.start()].strip(" -–—,")
        derived_branch = clean_full[cm.start() + 1 :].strip() or None
        if derived_brand:
            return derived_brand, clean_branch or derived_branch

    parts = DASH_SPLIT_RE.split(clean_full)
    if len(parts) >= 2:
        derived_brand = " - ".join(parts[:-1]).strip()
        derived_branch = parts[-1].strip() or None
        if derived_brand:
            # Also strip trailing branch suffix from derived_brand if present
            m = BRANCH_SUFFIX_RE.search(derived_brand)
            if m and m.start() >= 3:
                derived_brand = derived_brand[: m.start()].strip(" -–—,")
            return derived_brand, clean_branch or derived_branch

    # Fallback: detect Vietnamese branch suffixes without " - " (e.g., "Chi nhánh 2", "CN3", "Cơ sở 1", "Quận 7")
    m = BRANCH_SUFFIX_RE.search(clean_full)
    if m and m.start() >= 3:
        derived_brand = clean_full[: m.start()].strip(" -–—,")
        derived_branch = clean_full[m.start() :].strip(" ()-–—,") or None
        if derived_brand:
            return derived_brand, clean_branch or derived_branch

    return clean_full, clean_branch


def build_grab_url(full_name: str, merchant_id: str) -> str:
    slug_base = full_name.lower().replace(" - ", "-").replace(" ", "-")
    slug_base = re.sub(r"-+", "-", slug_base).strip("-")
    encoded_slug = quote(slug_base, safe="-")
    return f"https://food.grab.com/vn/vi/restaurant/{encoded_slug}-delivery/{merchant_id}"


def _parse_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_int(value: Any, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _normalize_city(city: Optional[str], city_id: Optional[int]) -> Optional[str]:
    if city:
        lower = unidecode(city).lower().strip()
        if "ho chi minh" in lower or "hcm" in lower or "sai gon" in lower:
            return "TP. Hồ Chí Minh"
        if "ha noi" in lower or "hanoi" in lower:
            return "Hà Nội"
        if "da nang" in lower or "danang" in lower:
            return "Đà Nẵng"
        if "can tho" in lower:
            return "Cần Thơ"
        if "hai phong" in lower:
            return "Hải Phòng"
        return city.strip()
    if city_id is not None:
        return CITY_ID_MAP.get(city_id)
    return None


def extract_raw_merchants(payload: Any) -> List[Dict[str, Any]]:
    """
    Accept multiple GrabFood JSON shapes:
      - `/foodweb/guest/v2/search` response: {"searchResult": {"searchMerchants": [...]}}
      - `/foodweb/guest/v2/merchants/{id}` response: {"merchant": {...}}
      - List of merchant dicts
      - List of search response dicts (e.g. merged geo-grid dumps)
      - Wrapper dict: {"merchants": [...]}
    """
    if isinstance(payload, list):
        results: List[Dict[str, Any]] = []
        for item in payload:
            if isinstance(item, dict) and (
                "searchResult" in item or "merchant" in item or "merchants" in item
            ):
                results.extend(extract_raw_merchants(item))
            elif isinstance(item, dict):
                results.append(item)
        return results

    if isinstance(payload, dict):
        if "searchResult" in payload and isinstance(payload["searchResult"], dict):
            merchants = payload["searchResult"].get("searchMerchants", [])
            if isinstance(merchants, list):
                return [m for m in merchants if isinstance(m, dict)]
        if "merchant" in payload and isinstance(payload["merchant"], dict):
            return [payload["merchant"]]
        if "merchants" in payload and isinstance(payload["merchants"], list):
            return [m for m in payload["merchants"] if isinstance(m, dict)]
        if "id" in payload or "ID" in payload or "merchant_id" in payload:
            return [payload]

    return []


def normalize_merchant(raw: Dict[str, Any]) -> Optional[NormalizedBranch]:
    merchant_id = str(
        raw.get("id") or raw.get("ID") or raw.get("merchant_id") or ""
    ).strip()
    if not merchant_id:
        return None

    address_obj = raw.get("address") if isinstance(raw.get("address"), dict) else {}
    brief_obj = (
        raw.get("merchantBrief") if isinstance(raw.get("merchantBrief"), dict) else {}
    )
    latlng_obj = raw.get("latlng") if isinstance(raw.get("latlng"), dict) else {}

    full_name = str(
        address_obj.get("name")
        or raw.get("name")
        or raw.get("full_name")
        or ""
    ).strip()
    if not full_name:
        return None

    chain_name = raw.get("chainName") or raw.get("chain_name")
    branch_name = raw.get("branchName") or raw.get("branch_name")

    brand_display, resolved_branch = extract_brand_and_branch(
        full_name=full_name,
        chain_name=chain_name,
        branch_name=branch_name,
    )
    brand_key, brand_display = resolve_canonical_brand(brand_display)
    if not brand_key:
        return None

    street = (
        address_obj.get("combined_address")
        or address_obj.get("street")
        or raw.get("street")
        or (raw.get("address") if isinstance(raw.get("address"), str) else None)
    )
    city_id = _parse_int(
        address_obj.get("cityId")
        or address_obj.get("cityID")
        or raw.get("cityId")
        or raw.get("city_id"),
        default=0,
    ) or None
    city = _normalize_city(
        address_obj.get("combined_city")
        or address_obj.get("city")
        or raw.get("city"),
        city_id,
    )

    latitude = _parse_float(
        latlng_obj.get("latitude")
        or raw.get("latitude")
        or address_obj.get("latitude")
    )
    longitude = _parse_float(
        latlng_obj.get("longitude")
        or raw.get("longitude")
        or address_obj.get("longitude")
    )

    rating = _parse_float(brief_obj.get("rating") if "rating" in brief_obj else raw.get("rating"))
    vote_count = _parse_int(
        brief_obj.get("vote_count")
        if "vote_count" in brief_obj
        else raw.get("vote_count") or raw.get("ratingCount")
    )

    raw_cuisines = brief_obj.get("cuisine") or raw.get("cuisine") or raw.get("cuisines") or []
    if isinstance(raw_cuisines, str):
        cuisines = [c.strip() for c in raw_cuisines.split(",") if c.strip()]
    elif isinstance(raw_cuisines, list):
        cuisines = [str(c).strip() for c in raw_cuisines if str(c).strip()]
    else:
        cuisines = []

    photo_url = (
        brief_obj.get("photoHref")
        or brief_obj.get("smallPhotoHref")
        or raw.get("photoHref")
        or raw.get("photo_url")
    )

    grab_url = raw.get("grab_url") or build_grab_url(full_name, merchant_id)
    source = str(raw.get("source") or "grabfood").strip()
    phone = raw.get("phone") or address_obj.get("phone")
    website = raw.get("website") or address_obj.get("website")

    return NormalizedBranch(
        merchant_id=merchant_id,
        full_name=full_name,
        brand_display_name=brand_display,
        brand_normalized_name=brand_key,
        chain_name=chain_name.strip() if isinstance(chain_name, str) and chain_name.strip() else None,
        branch_name=resolved_branch,
        address=street.strip() if isinstance(street, str) and street.strip() else None,
        city=city,
        city_id=city_id,
        latitude=latitude,
        longitude=longitude,
        rating=rating,
        vote_count=vote_count,
        cuisines=cuisines,
        photo_url=photo_url,
        grab_url=grab_url,
        raw_payload=raw,
        source=source,
        phone=phone.strip() if isinstance(phone, str) and phone.strip() else None,
        website=website.strip() if isinstance(website, str) and website.strip() else None,
    )


def _merge_branch(existing: NormalizedBranch, incoming: NormalizedBranch) -> NormalizedBranch:
    merged_cuisines = list(dict.fromkeys([*existing.cuisines, *incoming.cuisines]))
    return NormalizedBranch(
        merchant_id=existing.merchant_id,
        full_name=incoming.full_name or existing.full_name,
        brand_display_name=existing.brand_display_name if existing.chain_name else (incoming.brand_display_name or existing.brand_display_name),
        brand_normalized_name=existing.brand_normalized_name if existing.chain_name else (incoming.brand_normalized_name or existing.brand_normalized_name),
        chain_name=incoming.chain_name or existing.chain_name,
        branch_name=incoming.branch_name or existing.branch_name,
        address=incoming.address or existing.address,
        city=incoming.city or existing.city,
        city_id=incoming.city_id or existing.city_id,
        latitude=incoming.latitude if incoming.latitude is not None else existing.latitude,
        longitude=incoming.longitude if incoming.longitude is not None else existing.longitude,
        rating=incoming.rating if incoming.rating is not None else existing.rating,
        vote_count=max(existing.vote_count, incoming.vote_count),
        cuisines=merged_cuisines,
        photo_url=incoming.photo_url or existing.photo_url,
        grab_url=incoming.grab_url or existing.grab_url,
        raw_payload=incoming.raw_payload,
        source=incoming.source or existing.source,
        phone=incoming.phone or existing.phone,
        website=incoming.website or existing.website,
    )


def normalize_payload(payload: Any) -> List[NormalizedBranch]:
    """Extract, normalize, and deduplicate merchants by merchant_id."""
    raw_items = extract_raw_merchants(payload)
    deduped: Dict[str, NormalizedBranch] = {}
    for item in raw_items:
        branch = normalize_merchant(item)
        if branch:
            if branch.merchant_id in deduped:
                deduped[branch.merchant_id] = _merge_branch(deduped[branch.merchant_id], branch)
            else:
                deduped[branch.merchant_id] = branch
    return list(deduped.values())
