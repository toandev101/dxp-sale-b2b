from pipeline.src.cleanup import canonical_variant_keys, is_generic_or_coincidental_name
from pipeline.src.contact_crawler import extract_contacts_from_html


def test_canonical_variant_keys_merges_real_duplicates():
    # Space/prefix variants collapse to identical compact core
    assert canonical_variant_keys("yi he tang")[0] == canonical_variant_keys("yihetang")[0]
    assert canonical_variant_keys("tra sua yi he tang")[0] == canonical_variant_keys("yi he tang")[0]
    assert canonical_variant_keys("bia hoi hai xom")[0] == canonical_variant_keys("bia hai xom")[0]
    assert (
        canonical_variant_keys("bun dau mam tom mac van khoa")[0]
        == canonical_variant_keys("bun dau mac van khoa")[0]
    )
    assert canonical_variant_keys("nha hang hatoyama")[0] == canonical_variant_keys("hatoyama")[0]
    assert canonical_variant_keys("phuc long coffee")[0] == canonical_variant_keys("phuc long kiosk")[0]

    # Token permutation variants collapse via sorted key
    assert canonical_variant_keys("kohaku ramen udon")[1] == canonical_variant_keys("kohaku udon ramen")[1]

    # Generic names return (None, None) so they never over-merge
    assert canonical_variant_keys("quan bun bo") == (None, None)
    assert canonical_variant_keys("tiem ca phe") == (None, None)


def test_generic_noise_classifier_demotes_noise_and_keeps_real_chains():
    # Noise dish/venue/person names -> True
    for bad in [
        "lo banh mi",
        "banh sinh nhat",
        "tiem ca phe",
        "chao dinh duong",
        "quan bun bo",
        "tiem an vat",
        "thuy linh",
        "minh anh",
        "co ba",
        "thanh",
        "banh mi xiu",
        "lau bo",
        "bun rieu",
    ]:
        assert is_generic_or_coincidental_name(bad) is True, f"Expected noise: {bad}"

    # Real chains -> False
    for good in [
        "highlands coffee",
        "the coffee house",
        "katinat coffee tea house",
        "tocotoco",
        "sense tea",
        "salmon kat",
        "banh mi huynh hoa",
        "com tam phuc loc tho",
        "som tum thai",
        "basta hiro",
        "givral bakery",
        "mi cay seoul",
        "ga ran fkt",
        "fresh garden",
    ]:
        assert is_generic_or_coincidental_name(good) is False, f"Expected real chain: {good}"

    # Matching custom domain protects any brand
    assert is_generic_or_coincidental_name("chang", "https://changvn.com/") is False


def test_extract_contacts_from_html():
    html = """
    <html>
      <body>
        <footer>
          <p>CÔNG TY CỔ PHẦN THƯƠNG MẠI DỊCH VỤ TRÀ CÀ PHÊ VN</p>
          <p>Mã số thuế: 0312867172 cấp ngày 23/07/2014</p>
          <p>Hotline: 1900 636 936</p>
          <p>Email: franchise@example-fnb.vn | cskh@example-fnb.vn | ignore@sentry.io</p>
          <a href="https://www.facebook.com/TheCoffeeHouseVN/">Facebook</a>
          <a href="https://www.instagram.com/thecoffeehousevn/">Instagram</a>
          <a href="https://www.tiktok.com/@thecoffeehousevn">TikTok</a>
          <a href="https://zalo.me/1234567890">Zalo</a>
        </footer>
      </body>
    </html>
    """
    res = extract_contacts_from_html([html])
    assert res["email"] == "franchise@example-fnb.vn"
    assert res["hotline"] == "1900 636 936"
    assert res["tax_code"] == "0312867172"
    assert res["company_name"] == "CÔNG TY CỔ PHẦN THƯƠNG MẠI DỊCH VỤ TRÀ CÀ PHÊ VN"
    assert res["facebook_url"] == "https://www.facebook.com/TheCoffeeHouseVN"
    assert res["instagram_url"] == "https://www.instagram.com/thecoffeehousevn"
    assert res["tiktok_url"] == "https://www.tiktok.com/@thecoffeehousevn"
    assert res["zalo_oa_url"] == "https://zalo.me/1234567890"
