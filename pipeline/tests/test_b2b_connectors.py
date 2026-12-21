from pipeline.src.enrichment import (
    classify_ordering_status,
    classify_tier,
    compute_lead_score,
)
from pipeline.src.geogrid import generate_grid_cells, subdivide_cell
from pipeline.src.google_places_connector import google_place_to_branch
from pipeline.src.osm_connector import osm_element_to_branch


def test_tier_and_ordering_classification():
    assert classify_tier(1) == "S1"
    assert classify_tier(2) == "S2"
    assert classify_tier(3) == "A"
    assert classify_tier(15) == "A"
    assert classify_tier(16) == "B"
    assert classify_tier(55) == "C"

    assert classify_ordering_status(None) == "none"
    assert classify_ordering_status("https://www.facebook.com/tocotoco") == "facebook_only"
    assert classify_ordering_status("https://order.highlandscoffee.com.vn") == "has_ordering"
    assert classify_ordering_status("https://phuclong.com.vn") == "static_web"


def test_lead_score_prioritizes_tier_a_without_ordering():
    tier_a_fb = compute_lead_score(8, "A", "facebook_only", "0901234567", 4.7, 600)
    tier_c_ordered = compute_lead_score(60, "C", "has_ordering", None, 4.7, 600)
    assert tier_a_fb > tier_c_ordered
    assert 0 <= tier_a_fb <= 100


def test_geogrid_and_subdivision():
    cells = generate_grid_cells("danang", step_km=3.0)
    assert len(cells) >= 4
    sub = subdivide_cell(cells[0])
    assert len(sub) == 4
    assert all(c.depth == 1 for c in sub)


def test_osm_element_conversion():
    el = {
        "type": "node",
        "id": 123456,
        "lat": 16.061,
        "lon": 108.221,
        "tags": {
            "amenity": "cafe",
            "name": "Highlands Coffee - Bạch Đằng",
            "brand": "Highlands Coffee",
            "addr:housenumber": "74",
            "addr:street": "Bạch Đằng",
            "phone": "19001755",
            "website": "https://www.highlandscoffee.com.vn",
            "cuisine": "coffee_shop;tea",
        },
    }
    branch = osm_element_to_branch(el, city_name="Đà Nẵng", city_id=11)
    assert branch is not None
    assert branch.source == "osm"
    assert branch.brand_display_name == "Highlands Coffee"
    assert branch.branch_name == "Bạch Đằng"
    assert branch.phone == "19001755"
    assert "Cà Phê" in branch.cuisines


def test_google_place_conversion():
    place = {
        "id": "ChIJ12345",
        "displayName": {"text": "ToCoToCo - 142 Nguyễn Văn Linh"},
        "formattedAddress": "142 Nguyễn Văn Linh, Hải Châu, Đà Nẵng",
        "location": {"latitude": 16.06, "longitude": 108.21},
        "rating": 4.7,
        "userRatingCount": 310,
        "types": ["cafe", "restaurant"],
        "websiteUri": "https://facebook.com/tocotocodanang",
        "nationalPhoneNumber": "0236 3888 999",
        "businessStatus": "OPERATIONAL",
    }
    branch = google_place_to_branch(place, city_name="Đà Nẵng", city_id=11)
    assert branch is not None
    assert branch.source == "google_places"
    assert branch.brand_display_name == "ToCoToCo"
    assert branch.branch_name == "142 Nguyễn Văn Linh"
    assert branch.phone == "0236 3888 999"
