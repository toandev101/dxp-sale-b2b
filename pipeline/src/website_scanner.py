from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import httpx

from .config import DATABASE_URL
from .enrichment import SOCIAL_DOMAINS
from .importer import enrich_all_brands, get_connection

PLATFORM_SIGNATURES: List[Tuple[str, Tuple[str, ...]]] = [
    ("iPOS", ("ipos.vn", "fab.ipos", "weborder.ipos", "order.ipos")),
    ("Sapo", ("sapo.vn", "bizweb.dktcdn.net", "mysapo.net", "sapocdn")),
    ("Haravan", ("haravan.com", "hstatic.net", "myharavan.com")),
    ("KiotViet", ("kiotviet.vn", "kvcdn.vn", "kiotviet")),
    ("CukCuk", ("cukcuk.vn", "misa.vn/cukcuk")),
    ("PosApp", ("posapp.vn", "ocha.vn")),
    ("Opero", ("opero.vn",)),
    ("Shopify", ("cdn.shopify.com", "myshopify.com")),
    ("WooCommerce", ("woocommerce", "wc-add-to-cart")),
    ("WordPress", ("wp-content/", "wp-includes/")),
    ("Wix", ("wixstatic.com", "wix.com")),
    ("GrabFood", ("food.grab.com", "app.grab.com")),
    ("ShopeeFood", ("shopeefood.vn", "s.shopee.vn", "shopee.vn")),
]

ORDERING_HTML_SIGNALS = (
    "giỏ hàng",
    "gio-hang",
    "gio hang",
    "đặt món",
    "dat-mon",
    "đặt hàng",
    "dat-hang",
    "add-to-cart",
    "add_to_cart",
    "woocommerce-cart",
    "order online",
    "mua ngay",
    "thanh toán",
    "/checkout",
    "/cart",
)


@dataclass
class WebsiteScanResult:
    brand_id: int
    display_name: str
    website: str
    ordering_status: str
    tech_stack: str
    http_status: Optional[int] = None


def analyze_website(brand_id: int, display_name: str, website: str) -> WebsiteScanResult:
    url = website.strip()
    lower_url = url.lower()

    if any(dom in lower_url for dom in SOCIAL_DOMAINS):
        platform = "TikTok" if "tiktok.com" in lower_url else "Instagram" if "instagram.com" in lower_url else "Zalo" if "zalo.me" in lower_url else "Facebook"
        return WebsiteScanResult(
            brand_id=brand_id,
            display_name=display_name,
            website=url,
            ordering_status="facebook_only",
            tech_stack=platform,
        )

    if any(k in lower_url for k in ("grab.com", "shopeefood.vn", "shopee.vn")):
        platform = "GrabFood" if "grab.com" in lower_url else "ShopeeFood"
        return WebsiteScanResult(
            brand_id=brand_id,
            display_name=display_name,
            website=url,
            ordering_status="has_ordering",
            tech_stack=platform,
        )

    if not lower_url.startswith(("http://", "https://")):
        url = "https://" + url

    try:
        with httpx.Client(
            timeout=10.0,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
            },
        ) as client:
            resp = client.get(url)
            status = resp.status_code
            final_url = str(resp.url).lower()
            html = resp.text[:150000].lower() if resp.text else ""
    except Exception:
        return WebsiteScanResult(
            brand_id=brand_id,
            display_name=display_name,
            website=website,
            ordering_status="none",
            tech_stack="Unreachable",
            http_status=None,
        )

    if status >= 400:
        return WebsiteScanResult(
            brand_id=brand_id,
            display_name=display_name,
            website=website,
            ordering_status="none",
            tech_stack=f"HTTP {status}",
            http_status=status,
        )

    if any(dom in final_url for dom in SOCIAL_DOMAINS):
        return WebsiteScanResult(
            brand_id=brand_id,
            display_name=display_name,
            website=website,
            ordering_status="facebook_only",
            tech_stack="Facebook",
            http_status=status,
        )

    combined = final_url + "\n" + html
    detected_platforms: List[str] = []
    for name, markers in PLATFORM_SIGNATURES:
        if any(m in combined for m in markers):
            detected_platforms.append(name)

    # Deduplicate WordPress if WooCommerce is already detected
    if "WooCommerce" in detected_platforms and "WordPress" in detected_platforms:
        detected_platforms.remove("WordPress")

    has_order_signals = any(sig in combined for sig in ORDERING_HTML_SIGNALS)
    has_ordering_platform = any(
        p in detected_platforms
        for p in ("iPOS", "Sapo", "Haravan", "KiotViet", "CukCuk", "PosApp", "Opero", "Shopify", "WooCommerce")
    )

    if has_ordering_platform or has_order_signals:
        ordering_status = "has_ordering"
        tech_stack = ", ".join(detected_platforms[:2]) if detected_platforms else "Custom Ordering"
    else:
        ordering_status = "static_web"
        tech_stack = ", ".join(detected_platforms[:2]) if detected_platforms else "Static Web"

    return WebsiteScanResult(
        brand_id=brand_id,
        display_name=display_name,
        website=website,
        ordering_status=ordering_status,
        tech_stack=tech_stack,
        http_status=status,
    )


def scan_brand_websites(
    min_branches: int = 3,
    max_brands: int = 300,
    workers: int = 12,
    database_url: str = DATABASE_URL,
    key_hubs: bool = False,
    only_unscanned: bool = False,
) -> Dict[str, int]:
    key_hub_filter = (
        "AND cities && ARRAY['TP. Hồ Chí Minh', 'Hà Nội']::TEXT[] "
        "AND chain_confidence NOT IN ('not_a_chain', 'low')"
        if key_hubs
        else ""
    )
    unscanned_filter = "AND (tech_stack IS NULL OR tech_stack = '')" if only_unscanned else ""
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT id, display_name, website
                FROM brands
                WHERE branch_count >= %s
                  AND website IS NOT NULL
                  AND website <> ''
                  {key_hub_filter}
                  {unscanned_filter}
                ORDER BY branch_count DESC, lead_score DESC
                LIMIT %s
                """,
                (min_branches, max_brands),
            )
            targets = cur.fetchall()

    results: List[WebsiteScanResult] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(analyze_website, bid, name, web)
            for bid, name, web in targets
        ]
        for fut in as_completed(futures):
            results.append(fut.result())

    counts: Dict[str, int] = {
        "scanned": len(results),
        "has_ordering": 0,
        "static_web": 0,
        "facebook_only": 0,
        "unreachable": 0,
    }

    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            for r in sorted(results, key=lambda x: x.brand_id):
                if r.ordering_status == "has_ordering":
                    counts["has_ordering"] += 1
                elif r.ordering_status == "static_web":
                    counts["static_web"] += 1
                elif r.ordering_status == "facebook_only":
                    counts["facebook_only"] += 1
                else:
                    counts["unreachable"] += 1

                cur.execute(
                    """
                    UPDATE brands
                    SET ordering_status = %s,
                        tech_stack = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    (r.ordering_status, r.tech_stack, r.brand_id),
                )
        conn.commit()

    # Recompute lead scores preserving the scanned ordering_status
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            from .enrichment import classify_tier, compute_lead_score

            cur.execute(
                """
                SELECT id, branch_count, avg_rating::FLOAT, total_votes, phone, ordering_status
                FROM brands
                WHERE id = ANY(%s)
                """,
                ([r.brand_id for r in results],),
            )
            for bid, bcount, rating, votes, phone, ostatus in cur.fetchall():
                tier = classify_tier(bcount)
                score = compute_lead_score(bcount, tier, ostatus, phone, rating, votes or 0)
                cur.execute(
                    "UPDATE brands SET tier = %s, lead_score = %s WHERE id = %s",
                    (tier, score, bid),
                )
        conn.commit()

    return counts
