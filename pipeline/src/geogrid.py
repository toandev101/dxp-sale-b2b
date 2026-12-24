from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class CitySpec:
    key: str
    name: str
    city_id: int
    tier_group: str  # "Tier-1" or "Tier-2"
    # Urban core bounding box: (south, west, north, east)
    bbox: Tuple[float, float, float, float]
    default_step_km: float = 2.5


@dataclass(frozen=True)
class GridCell:
    south: float
    west: float
    north: float
    east: float
    center_lat: float
    center_lng: float
    radius_m: int
    depth: int = 0


# Curated urban-core bounding boxes covering ~90% of Vietnam's F&B chain density
VIETNAM_CITIES: Dict[str, CitySpec] = {
    "hcm": CitySpec(
        key="hcm",
        name="TP. Hồ Chí Minh",
        city_id=9,
        tier_group="Tier-1",
        bbox=(10.70, 106.60, 10.87, 106.79),
        default_step_km=2.0,
    ),
    "hanoi": CitySpec(
        key="hanoi",
        name="Hà Nội",
        city_id=10,
        tier_group="Tier-1",
        bbox=(20.95, 105.75, 21.09, 105.91),
        default_step_km=2.0,
    ),
    "danang": CitySpec(
        key="danang",
        name="Đà Nẵng",
        city_id=11,
        tier_group="Tier-1",
        bbox=(16.00, 108.15, 16.10, 108.26),
        default_step_km=2.0,
    ),
    "cantho": CitySpec(
        key="cantho",
        name="Cần Thơ",
        city_id=12,
        tier_group="Tier-2",
        bbox=(9.99, 105.73, 10.08, 105.81),
        default_step_km=2.5,
    ),
    "haiphong": CitySpec(
        key="haiphong",
        name="Hải Phòng",
        city_id=13,
        tier_group="Tier-2",
        bbox=(20.80, 106.64, 20.89, 106.74),
        default_step_km=2.5,
    ),
    "binhduong": CitySpec(
        key="binhduong",
        name="Bình Dương",
        city_id=14,
        tier_group="Tier-2",
        bbox=(10.88, 106.63, 11.03, 106.78),
        default_step_km=3.0,
    ),
    "dongnai": CitySpec(
        key="dongnai",
        name="Đồng Nai",
        city_id=15,
        tier_group="Tier-2",
        bbox=(10.90, 106.78, 11.00, 106.92),
        default_step_km=3.0,
    ),
    "nhatrang": CitySpec(
        key="nhatrang",
        name="Khánh Hòa",
        city_id=16,
        tier_group="Tier-2",
        bbox=(12.20, 109.16, 12.29, 109.22),
        default_step_km=2.0,
    ),
    "vungtau": CitySpec(
        key="vungtau",
        name="Bà Rịa - Vũng Tàu",
        city_id=17,
        tier_group="Tier-2",
        bbox=(10.32, 107.06, 10.42, 107.15),
        default_step_km=2.5,
    ),
    "hue": CitySpec(
        key="hue",
        name="Thừa Thiên Huế",
        city_id=18,
        tier_group="Tier-2",
        bbox=(16.43, 107.55, 16.50, 107.63),
        default_step_km=2.5,
    ),
    # New mega-urban growth zones outside core HCM & Hanoi bboxes
    "hcm_suburb": CitySpec(
        key="hcm_suburb",
        name="TP. Hồ Chí Minh",
        city_id=9,
        tier_group="Tier-1",
        bbox=(10.76, 106.76, 10.89, 106.86),  # TP. Thủ Đức & Vinhomes Grand Park
        default_step_km=2.0,
    ),
    "hanoi_suburb": CitySpec(
        key="hanoi_suburb",
        name="Hà Nội",
        city_id=10,
        tier_group="Tier-1",
        bbox=(20.96, 105.91, 21.05, 106.00),  # Vinhomes Ocean Park / Gia Lâm / Ecopark
        default_step_km=2.0,
    ),
    # 8 Tier-2.5 major tourism & industrial cities
    "dalat": CitySpec(
        key="dalat",
        name="Lâm Đồng",
        city_id=19,
        tier_group="Tier-2.5",
        bbox=(11.90, 108.40, 11.98, 108.48),
        default_step_km=2.5,
    ),
    "halong": CitySpec(
        key="halong",
        name="Quảng Ninh",
        city_id=20,
        tier_group="Tier-2.5",
        bbox=(20.93, 107.01, 20.99, 107.14),
        default_step_km=2.5,
    ),
    "bacninh": CitySpec(
        key="bacninh",
        name="Bắc Ninh",
        city_id=21,
        tier_group="Tier-2.5",
        bbox=(21.14, 106.03, 21.21, 106.10),
        default_step_km=2.5,
    ),
    "vinh": CitySpec(
        key="vinh",
        name="Nghệ An",
        city_id=22,
        tier_group="Tier-2.5",
        bbox=(18.64, 105.65, 18.71, 105.72),
        default_step_km=2.5,
    ),
    "thanhhoa": CitySpec(
        key="thanhhoa",
        name="Thanh Hóa",
        city_id=23,
        tier_group="Tier-2.5",
        bbox=(19.77, 105.75, 19.84, 105.82),
        default_step_km=2.5,
    ),
    "phuquoc": CitySpec(
        key="phuquoc",
        name="Kiên Giang",
        city_id=24,
        tier_group="Tier-2.5",
        bbox=(10.17, 103.94, 10.25, 104.01),
        default_step_km=2.5,
    ),
    "quynhon": CitySpec(
        key="quynhon",
        name="Bình Định",
        city_id=25,
        tier_group="Tier-2.5",
        bbox=(13.74, 109.19, 13.80, 109.25),
        default_step_km=2.5,
    ),
    "bmt": CitySpec(
        key="bmt",
        name="Đắk Lắk",
        city_id=26,
        tier_group="Tier-2.5",
        bbox=(12.64, 108.01, 12.71, 108.08),
        default_step_km=2.5,
    ),
    # 17 Ultra-dense urban core districts (TP.HCM & Ha Noi) for 350m rankby=distance fine sweeps
    "hcm_q1": CitySpec("hcm_q1", "TP. Hồ Chí Minh", 9, "District", (10.761, 106.687, 10.795, 106.710), 0.35),
    "hcm_q3": CitySpec("hcm_q3", "TP. Hồ Chí Minh", 9, "District", (10.768, 106.674, 10.793, 106.695), 0.35),
    "hcm_q5": CitySpec("hcm_q5", "TP. Hồ Chí Minh", 9, "District", (10.748, 106.653, 10.767, 106.685), 0.35),
    "hcm_q6": CitySpec("hcm_q6", "TP. Hồ Chí Minh", 9, "District", (10.734, 106.625, 10.758, 106.655), 0.40),
    "hcm_q7": CitySpec("hcm_q7", "TP. Hồ Chí Minh", 9, "District", (10.720, 106.695, 10.756, 106.742), 0.45),
    "hcm_q10": CitySpec("hcm_q10", "TP. Hồ Chí Minh", 9, "District", (10.762, 106.658, 10.784, 106.681), 0.35),
    "hcm_phunhuan": CitySpec("hcm_phunhuan", "TP. Hồ Chí Minh", 9, "District", (10.788, 106.670, 10.810, 106.694), 0.35),
    "hcm_binhthanh": CitySpec("hcm_binhthanh", "TP. Hồ Chí Minh", 9, "District", (10.789, 106.690, 10.822, 106.726), 0.40),
    "hcm_tanbinh": CitySpec("hcm_tanbinh", "TP. Hồ Chí Minh", 9, "District", (10.784, 106.638, 10.818, 106.672), 0.40),
    "hcm_govap": CitySpec("hcm_govap", "TP. Hồ Chí Minh", 9, "District", (10.818, 106.645, 10.852, 106.688), 0.45),
    "hn_hoankiem": CitySpec("hn_hoankiem", "Hà Nội", 10, "District", (21.016, 105.842, 21.042, 105.862), 0.35),
    "hn_dongda": CitySpec("hn_dongda", "Hà Nội", 10, "District", (21.001, 105.814, 21.028, 105.842), 0.35),
    "hn_caugiay": CitySpec("hn_caugiay", "Hà Nội", 10, "District", (21.016, 105.780, 21.046, 105.806), 0.40),
    "hn_haibatrung": CitySpec("hn_haibatrung", "Hà Nội", 10, "District", (20.996, 105.842, 21.018, 105.870), 0.40),
    "hn_badinh": CitySpec("hn_badinh", "Hà Nội", 10, "District", (21.025, 105.807, 21.048, 105.842), 0.40),
    "hn_thanhxuan": CitySpec("hn_thanhxuan", "Hà Nội", 10, "District", (20.985, 105.796, 21.010, 105.826), 0.40),
    "hn_tayho": CitySpec("hn_tayho", "Hà Nội", 10, "District", (21.048, 105.806, 21.080, 105.840), 0.45),
}

# Full Vietnam territory split into 8 regional bounding boxes (lat 8.3..23.4, lng 102.1..109.5)
# so Overpass queries stay fast and cover 100% of Vietnam including all smaller provinces.
VIETNAM_REGIONS: Dict[str, CitySpec] = {
    "taybac": CitySpec(
        key="taybac",
        name="Tây Bắc",
        city_id=101,
        tier_group="Region",
        bbox=(20.50, 102.10, 23.40, 105.50),
        default_step_km=10.0,
    ),
    "dongbac": CitySpec(
        key="dongbac",
        name="Đông Bắc",
        city_id=102,
        tier_group="Region",
        bbox=(21.10, 105.50, 23.40, 108.15),
        default_step_km=10.0,
    ),
    "dbsh": CitySpec(
        key="dbsh",
        name="Đồng bằng sông Hồng",
        city_id=103,
        tier_group="Region",
        bbox=(19.80, 105.50, 21.10, 107.20),
        default_step_km=8.0,
    ),
    "bactrungbo": CitySpec(
        key="bactrungbo",
        name="Bắc Trung Bộ",
        city_id=104,
        tier_group="Region",
        bbox=(16.10, 103.80, 19.80, 108.15),
        default_step_km=10.0,
    ),
    "namtrungbo": CitySpec(
        key="namtrungbo",
        name="Nam Trung Bộ",
        city_id=105,
        tier_group="Region",
        bbox=(10.70, 107.80, 16.10, 109.50),
        default_step_km=10.0,
    ),
    "taynguyen": CitySpec(
        key="taynguyen",
        name="Tây Nguyên",
        city_id=106,
        tier_group="Region",
        bbox=(11.20, 107.20, 15.50, 108.90),
        default_step_km=10.0,
    ),
    "dongnambo": CitySpec(
        key="dongnambo",
        name="Đông Nam Bộ",
        city_id=107,
        tier_group="Region",
        bbox=(10.30, 106.00, 12.20, 107.80),
        default_step_km=8.0,
    ),
    "mientay": CitySpec(
        key="mientay",
        name="Đồng bằng sông Cửu Long",
        city_id=108,
        tier_group="Region",
        bbox=(8.30, 103.80, 11.00, 106.80),
        default_step_km=10.0,
    ),
}


def _make_cell(south: float, west: float, north: float, east: float, depth: int = 0) -> GridCell:
    center_lat = (south + north) / 2.0
    center_lng = (west + east) / 2.0
    lat_km = abs(north - south) * 111.32
    lng_km = abs(east - west) * 111.32 * math.cos(math.radians(center_lat))
    # Circumradius with 10% overlap so circular searches leave no gaps
    radius_m = int(math.ceil(math.hypot(lat_km, lng_km) / 2.0 * 1000 * 1.1))
    return GridCell(
        south=round(south, 6),
        west=round(west, 6),
        north=round(north, 6),
        east=round(east, 6),
        center_lat=round(center_lat, 6),
        center_lng=round(center_lng, 6),
        radius_m=max(250, min(radius_m, 50000)),
        depth=depth,
    )


def generate_grid_cells(city_key: str, step_km: float | None = None) -> List[GridCell]:
    if city_key not in VIETNAM_CITIES:
        raise ValueError(
            f"Unknown city '{city_key}'. Supported: {', '.join(sorted(VIETNAM_CITIES))}"
        )
    spec = VIETNAM_CITIES[city_key]
    step = step_km or spec.default_step_km
    south, west, north, east = spec.bbox
    mid_lat = (south + north) / 2.0

    lat_step = step / 111.32
    lng_step = step / (111.32 * math.cos(math.radians(mid_lat)))

    cells: List[GridCell] = []
    lat = south
    while lat < north:
        next_lat = min(lat + lat_step, north)
        lng = west
        while lng < east:
            next_lng = min(lng + lng_step, east)
            cells.append(_make_cell(lat, lng, next_lat, next_lng, depth=0))
            lng = next_lng
        lat = next_lat
    return cells


def subdivide_cell(cell: GridCell) -> List[GridCell]:
    """Split a dense cell into 4 equal sub-cells (quadtree subdivision)."""
    mid_lat = (cell.south + cell.north) / 2.0
    mid_lng = (cell.west + cell.east) / 2.0
    d = cell.depth + 1
    return [
        _make_cell(cell.south, cell.west, mid_lat, mid_lng, depth=d),
        _make_cell(cell.south, mid_lng, mid_lat, cell.east, depth=d),
        _make_cell(mid_lat, cell.west, cell.north, mid_lng, depth=d),
        _make_cell(mid_lat, mid_lng, cell.north, cell.east, depth=d),
    ]
