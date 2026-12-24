from pipeline.src.delivery_apps_checker import (
    extract_grabfood_slug,
    extract_shopeefood_slug,
    matches_brand_name,
    parse_delivery_results,
)


def test_extract_grabfood_slug():
    url = "https://food.grab.com/vn/vi/restaurant/tocotoco-62-pho-quang-delivery/5-C6VTBCA2L4AUNJ"
    assert extract_grabfood_slug(url) == "5-c6vtbca2l4aunj"
    assert extract_grabfood_slug("https://food.grab.com/vn/vi/restaurants") is None


def test_extract_shopeefood_slug():
    url = "https://shopeefood.vn/ho-chi-minh/sense-tea-tart-391a-an-duong-vuong"
    assert extract_shopeefood_slug(url) == "ho-chi-minh/sense-tea-tart-391a-an-duong-vuong"
    assert extract_shopeefood_slug("https://shopeefood.vn/ho-chi-minh/danh-sach-dia-diem-giao-tan-noi") is None


def test_matches_brand_name_and_parse():
    assert matches_brand_name(
        "Sense Tea",
        "SENSE TEA TART - 391A An Dương Vương - GrabFood",
        "https://food.grab.com/vn/vi/restaurant/sense-tea-391a/5-ABC",
    )
    assert not matches_brand_name(
        "Sense Tea",
        "Highlands Coffee - Nguyễn Huệ",
        "https://food.grab.com/vn/vi/restaurant/highlands-coffee/5-XYZ",
    )

    grab_items = [
        {
            "title": "SENSE TEA - 391A An Dương Vương",
            "link": "https://food.grab.com/vn/vi/restaurant/sense-tea-391a/5-AAA",
        },
        {
            "title": "SENSE TEA - 258 Hai Bà Trưng",
            "link": "https://food.grab.com/vn/vi/restaurant/sense-tea-258/5-BBB",
        },
        {
            "title": "Unrelated Coffee Shop",
            "link": "https://food.grab.com/vn/vi/restaurant/unrelated/5-CCC",
        },
    ]
    shopee_items = [
        {
            "title": "SENSE TEA TART - 223 Phan Xích Long",
            "link": "https://shopeefood.vn/ho-chi-minh/sense-tea-tart-223-phan-xich-long",
        },
        {
            "title": "Food Delivery - SENSE TEA - Thảo Điền",
            "link": "https://www.google.com/goto?url=CAEScQ12345",
        },
        {
            "title": "Danh sách địa điểm",
            "link": "https://shopeefood.vn/ho-chi-minh/danh-sach-dia-diem-giao-tan-noi",
        },
    ]
    g_url, g_cnt, s_url, s_cnt = parse_delivery_results("Sense Tea", grab_items, shopee_items)
    assert g_cnt == 2
    assert g_url == "https://food.grab.com/vn/vi/restaurant/sense-tea-391a/5-AAA"
    assert s_cnt == 2
    assert s_url == "https://shopeefood.vn/ho-chi-minh/sense-tea-tart-223-phan-xich-long"
