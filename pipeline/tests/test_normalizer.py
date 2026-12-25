from pipeline.src.normalizer import (
    extract_brand_and_branch,
    normalize_brand_key,
    normalize_payload,
)


def test_extract_prefers_chain_name():
    brand, branch = extract_brand_and_branch(
        full_name="Highlands Coffee - 1B Phổ Quang",
        chain_name="Highlands Coffee",
        branch_name="1B Phổ Quang",
    )
    assert brand == "Highlands Coffee"
    assert branch == "1B Phổ Quang"


def test_extract_splits_on_last_dash_when_no_chain_name():
    brand, branch = extract_brand_and_branch(
        full_name="KUGO XÔI - BÚN THỊT NƯỚNG - Trường Sơn",
        chain_name=None,
        branch_name=None,
    )
    assert brand == "KUGO XÔI - BÚN THỊT NƯỚNG"
    assert branch == "Trường Sơn"


def test_extract_tocotoco_without_chain_name():
    brand, branch = extract_brand_and_branch(
        full_name="ToCoToCo - 62 Phổ Quang",
    )
    assert brand == "ToCoToCo"
    assert branch == "62 Phổ Quang"


def test_extract_vietnamese_branch_suffixes_without_dash():
    assert extract_brand_and_branch("Cơm Tấm Cali Chi nhánh 2")[0] == "Cơm Tấm Cali"
    assert extract_brand_and_branch("Bún Đậu Cô Khàn Cơ sở 3")[0] == "Bún Đậu Cô Khàn"
    assert extract_brand_and_branch("Trà Sữa Gong Cha CN5")[0] == "Trà Sữa Gong Cha"
    assert extract_brand_and_branch("Bánh Mì PewPew (Chi nhánh 2)")[0] == "Bánh Mì PewPew"
    assert extract_brand_and_branch("Phở Hùng Quận 7")[0] == "Phở Hùng"
    assert extract_brand_and_branch("Mì Cay SaSin, 85 Nguyễn Thị Thập, KDC HIMLAM")[0] == "Mì Cay SaSin"
    assert extract_brand_and_branch("The Amazing Taco | In Da Nang")[0] == "The Amazing Taco"


def test_normalize_brand_key_unifies_i_y_spelling():
    assert normalize_brand_key("Mỳ Cay Seoul") == normalize_brand_key("Mì Cay SEOUL")
    assert normalize_brand_key("Bánh Mỳ Hội An") == normalize_brand_key("Bánh Mì Hội An")


def test_normalize_brand_key_handles_apostrophe_and_diacritics():
    assert normalize_brand_key("McDonald’s") == normalize_brand_key("McDonald's")
    assert normalize_brand_key("Phúc Long") == normalize_brand_key("Phuc Long")
    assert normalize_brand_key("ToCoToCo") == normalize_brand_key("tocotoco")


def test_normalize_payload_deduplicates_and_parses_search_shape():
    payload = {
        "searchResult": {
            "totalCount": 2,
            "searchMerchants": [
                {
                    "id": "5-C6VTBCA2L4AUNJ",
                    "address": {
                        "name": "ToCoToCo - 62 Phổ Quang",
                        "street": "62 Phổ Quang, P.Tân Sơn Hòa",
                        "city": "Ho Chi Minh",
                        "cityId": 9,
                    },
                    "merchantBrief": {
                        "cuisine": ["Trà Sữa", "Trà"],
                        "rating": 4.8,
                        "vote_count": 302,
                    },
                },
                {
                    "id": "5-C6VTBCA2L4AUNJ",
                    "address": {"name": "ToCoToCo - 62 Phổ Quang"},
                    "merchantBrief": {"cuisine": ["Trà Sữa"], "rating": 4.8, "vote_count": 302},
                },
            ],
        }
    }
    branches = normalize_payload(payload)
    assert len(branches) == 1
    assert branches[0].brand_display_name == "ToCoToCo"
    assert branches[0].branch_name == "62 Phổ Quang"
    assert branches[0].city == "TP. Hồ Chí Minh"


def test_non_fnb_noise_filter_and_variant_keys():
    from pipeline.src.cleanup import canonical_variant_keys, is_generic_or_coincidental_name

    assert is_generic_or_coincidental_name("the gioi di dong", "https://thegioididong.com") is True
    assert is_generic_or_coincidental_name("dien may xanh", "https://dienmayxanh.com") is True
    assert is_generic_or_coincidental_name("sua bep tu tai nha ha noi") is True
    assert is_generic_or_coincidental_name("max playstation") is True
    assert is_generic_or_coincidental_name("tpbank livebank", "https://tpb.vn") is True
    assert is_generic_or_coincidental_name("kokoria", "https://kokoria.vn") is False
    assert is_generic_or_coincidental_name("bhc chicken") is False

    assert canonical_variant_keys("tra sua olong lasimi")[0] == canonical_variant_keys("lasimi")[0]
    assert (
        canonical_variant_keys("ca phe the gioi trung nguyen legend")[0]
        == canonical_variant_keys("trung nguyen legend")[0]
    )
    assert (
        canonical_variant_keys("curry house coco ichibanya")[0]
        == canonical_variant_keys("coco ichibanya vietnam")[0]
    )

