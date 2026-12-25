from pipeline.src.legal_enricher import (
    parse_facebook_from_serper,
    parse_legal_rep_from_text,
    parse_mst_and_company_from_serper,
)


def test_parse_legal_rep_from_snippet():
    snippet = (
        "0316930509 - CÔNG TY CỔ PHẦN LAHA CAFE VIỆT NAM. "
        "Người đại diện: HOÀNG VĂN VIỆT Địa chỉ: 16A6 Vũ Ngọc Phan, TP HCM"
    )
    assert parse_legal_rep_from_text(snippet) == "Hoàng Văn Việt"

    snippet2 = "CÔNG TY TNHH ABC. Đại diện pháp luật: Nguyễn Minh Tuấn - Ngày hoạt động: 01/02/2020"
    assert parse_legal_rep_from_text(snippet2) == "Nguyễn Minh Tuấn"


def test_parse_mst_and_company_from_serper():
    items = [
        {
            "title": "0316930509 - CÔNG TY CỔ PHẦN LAHA CAFE VIỆT NAM - MaSoThue",
            "link": "https://masothue.com/0316930509-cong-ty-co-phan-laha-cafe-viet-nam",
            "snippet": "Người đại diện: HOÀNG VĂN VIỆT. Địa chỉ: 16A6 Vũ Ngọc Phan.",
        }
    ]
    res = parse_mst_and_company_from_serper(items, "Laha Café")
    assert res["tax_code"] == "0316930509"
    assert "LAHA CAFE" in (res["company_name"] or "")
    assert res["legal_representative"] == "Hoàng Văn Việt"


def test_parse_facebook_from_serper():
    items = [
        {
            "title": "Laha Coffee - Posts | Facebook",
            "link": "https://www.facebook.com/lahacoffee/posts/12345",
        },
        {
            "title": "Laha Coffee | Ho Chi Minh City",
            "link": "https://www.facebook.com/LahaCoffeeVN/?locale=vi_VN",
        },
    ]
    assert parse_facebook_from_serper(items, "Laha Coffee") == "https://www.facebook.com/LahaCoffeeVN"


def test_parse_mst_skips_unrelated_non_fnb_industry():
    items = [
        {
            "title": "0108641658 - CÔNG TY TNHH DƯỢC PHẨM POPEYES - MaSoThue",
            "link": "https://masothue.com/0108641658-cong-ty-tnhh-duoc-pham-popeyes",
            "snippet": "Người đại diện: NGUYỄN VĂN A.",
        }
    ]
    res = parse_mst_and_company_from_serper(items, "Popeyes")
    assert res["tax_code"] is None
    assert res["company_name"] is None
    assert res["legal_representative"] is None


def test_parse_legal_rep_rejects_snippet_boilerplate():
    assert parse_legal_rep_from_text("Người đại diện: Để xem thông tin") is None
    assert parse_legal_rep_from_text("Người đại diện trên dulieuphapluat") is None
    assert parse_legal_rep_from_text("Người đại diện theo pháp luật") is None
    assert parse_legal_rep_from_text("Người đại diện: Thông tin bổ sung") is None
    assert parse_legal_rep_from_text("Người đại diện: Tống Thị Như Phúc") == "Tống Thị Như Phúc"


