from __future__ import annotations

import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse

import httpx

from .config import DATABASE_URL, SERPER_API_KEY
from .enrichment import classify_tier, compute_lead_score
from .importer import get_connection

SERPER_ENDPOINT = "https://google.serper.dev/search"

SHOPEEFOOD_EXCLUDED_SEGMENTS = (
    "danh-sach-dia-diem",
    "bo-suu-tap",
    "thuong-hieu",
    "tin-tuc",
    "bai-viet",
    "khuyen-mai",
    "gioi-thieu",
)


@dataclass
class DeliveryAppCheckResult:
    brand_id: int
    display_name: str
    on_grabfood: bool
    grabfood_url: Optional[str]
    grabfood_branches: int
    on_shopeefood: bool
    shopeefood_url: Optional[str]
    shopeefood_branches: int
    queries_used: int
    error: Optional[str] = None


def strip_accents(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def tokenize_name(text: str) -> List[str]:
    clean = strip_accents(text).lower()
    return [tok for tok in re.findall(r"[a-z0-9]+", clean) if tok]


def matches_brand_name(brand_name: str, candidate_title: str, candidate_url: str) -> bool:
    """Verify a GrabFood/ShopeeFood search result actually belongs to the target brand."""
    brand_tokens = tokenize_name(brand_name)
    if not brand_tokens:
        return False

    title_norm = " ".join(tokenize_name(candidate_title))
    url_norm = " ".join(tokenize_name(candidate_url))
    combined = f"{title_norm} {url_norm}"
    compact_brand = "".join(brand_tokens)
    compact_combined = combined.replace(" ", "")

    # Exact phrase or compact brand name match (e.g. "tocotoco" in "tocotoco-62-pho-quang")
    if " ".join(brand_tokens) in combined or (len(compact_brand) >= 4 and compact_brand in compact_combined):
        return True

    # Otherwise require all significant tokens (length >= 2) to appear in the title
    sig_tokens = [t for t in brand_tokens if len(t) >= 2] or brand_tokens
    title_tok_set = set(tokenize_name(candidate_title))
    url_tok_set = set(tokenize_name(candidate_url))
    all_tok_set = title_tok_set | url_tok_set
    matched = sum(1 for t in sig_tokens if t in all_tok_set)
    return matched == len(sig_tokens)


def extract_grabfood_slug(url: str) -> Optional[str]:
    try:
        parsed = urlparse(url)
    except Exception:
        return None
    host = (parsed.netloc or "").lower()
    path = (parsed.path or "").strip("/")
    if "food.grab.com" not in host:
        return None
    parts = [p for p in path.split("/") if p]
    if "restaurant" not in parts:
        return None
    idx = parts.index("restaurant")
    if idx + 1 >= len(parts):
        return None
    # GrabFood restaurant URLs look like /vn/vi/restaurant/<slug>/<merchant-id>
    return parts[-1].lower()


def extract_shopeefood_slug(url: str) -> Optional[str]:
    try:
        parsed = urlparse(url)
    except Exception:
        return None
    host = (parsed.netloc or "").lower()
    path = (parsed.path or "").strip("/")
    if "shopeefood.vn" not in host:
        return None
    lower_path = path.lower()
    if any(seg in lower_path for seg in SHOPEEFOOD_EXCLUDED_SEGMENTS):
        return None
    parts = [p for p in lower_path.split("/") if p]
    # Store pages look like /ho-chi-minh/<store-slug> or /ha-noi/<store-slug>
    if len(parts) < 2:
        return None
    return f"{parts[0]}/{parts[1]}"


def parse_delivery_results(
    brand_name: str,
    grab_items: List[Dict[str, Any]],
    shopee_items: List[Dict[str, Any]],
) -> Tuple[Optional[str], int, Optional[str], int]:
    grab_slugs: Set[str] = set()
    grab_url: Optional[str] = None
    for item in grab_items:
        link = str(item.get("link") or "").strip()
        title = str(item.get("title") or "").strip()
        slug = extract_grabfood_slug(link)
        if not slug:
            continue
        if not matches_brand_name(brand_name, title, link):
            continue
        if slug not in grab_slugs:
            grab_slugs.add(slug)
            if grab_url is None:
                grab_url = link

    shopee_slugs: Set[str] = set()
    shopee_url: Optional[str] = None
    for item in shopee_items:
        link = str(item.get("link") or "").strip()
        title = str(item.get("title") or "").strip()
        slug = extract_shopeefood_slug(link)
        if not slug:
            continue
        if not matches_brand_name(brand_name, title, link):
            continue
        if slug not in shopee_slugs:
            shopee_slugs.add(slug)
            if shopee_url is None:
                shopee_url = link

    return grab_url, len(grab_slugs), shopee_url, len(shopee_slugs)


def _serper_search(
    client: httpx.Client,
    api_key: str,
    query: str,
    num: int = 10,
) -> List[Dict[str, Any]]:
    resp = client.post(
        SERPER_ENDPOINT,
        headers={
            "X-API-KEY": api_key,
            "Content-Type": "application/json",
        },
        json={"q": query, "gl": "vn", "hl": "vi", "num": num},
    )
    if resp.status_code == 402 or resp.status_code == 403:
        raise RuntimeError(f"Serper API quota/auth error (HTTP {resp.status_code}): {resp.text[:200]}")
    resp.raise_for_status()
    data = resp.json()
    return list(data.get("organic") or [])


def check_single_brand_serper(
    brand_id: int,
    display_name: str,
    api_key: str,
    mode: str = "dual",
) -> DeliveryAppCheckResult:
    clean_query_name = display_name.replace('"', "").strip()
    try:
        with httpx.Client(timeout=15.0) as client:
            if mode == "single":
                q = f'(site:food.grab.com/vn/vi/restaurant OR site:shopeefood.vn) "{clean_query_name}"'
                items = _serper_search(client, api_key, q, num=10)
                grab_url, grab_cnt, shopee_url, shopee_cnt = parse_delivery_results(
                    display_name, items, items
                )
                queries_used = 1
            else:
                q_grab = f'site:food.grab.com/vn/vi/restaurant "{clean_query_name}"'
                q_shopee = f'site:shopeefood.vn "{clean_query_name}"'
                grab_items = _serper_search(client, api_key, q_grab, num=10)
                shopee_items = _serper_search(client, api_key, q_shopee, num=10)
                grab_url, grab_cnt, shopee_url, shopee_cnt = parse_delivery_results(
                    display_name, grab_items, shopee_items
                )
                queries_used = 2

        return DeliveryAppCheckResult(
            brand_id=brand_id,
            display_name=display_name,
            on_grabfood=grab_cnt > 0,
            grabfood_url=grab_url,
            grabfood_branches=grab_cnt,
            on_shopeefood=shopee_cnt > 0,
            shopeefood_url=shopee_url,
            shopeefood_branches=shopee_cnt,
            queries_used=queries_used,
        )
    except Exception as exc:
        return DeliveryAppCheckResult(
            brand_id=brand_id,
            display_name=display_name,
            on_grabfood=False,
            grabfood_url=None,
            grabfood_branches=0,
            on_shopeefood=False,
            shopeefood_url=None,
            shopeefood_branches=0,
            queries_used=0,
            error=str(exc),
        )


def check_delivery_apps_for_brands(
    min_branches: int = 3,
    max_brands: int = 200,
    workers: int = 8,
    mode: str = "dual",
    key_hubs: bool = True,
    only_unchecked: bool = True,
    api_key: Optional[str] = None,
    database_url: str = DATABASE_URL,
) -> Dict[str, int]:
    resolved_key = (api_key or SERPER_API_KEY).strip()
    if not resolved_key:
        raise ValueError(
            "Missing SERPER_API_KEY. Register free (2,500 queries) at https://serper.dev "
            "and pass --api-key or set SERPER_API_KEY in .env"
        )

    filters = ["branch_count >= %s", "chain_confidence NOT IN ('not_a_chain', 'low')"]
    params: List[Any] = [min_branches]

    if key_hubs:
        filters.append("cities && ARRAY['TP. Hồ Chí Minh', 'Hà Nội']::TEXT[]")
    if only_unchecked:
        filters.append("delivery_checked_at IS NULL")

    where_sql = " AND ".join(filters)

    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT id, display_name
                FROM brands
                WHERE {where_sql}
                ORDER BY
                    (phone IS NOT NULL AND phone <> '') DESC,
                    lead_score DESC,
                    branch_count DESC,
                    id ASC
                LIMIT %s
                """,
                (*params, max_brands),
            )
            targets = cur.fetchall()

    if not targets:
        print("[Delivery Apps] No unchecked qualifying brands found.", flush=True)
        return {
            "checked": 0,
            "on_grabfood": 0,
            "on_shopeefood": 0,
            "on_both": 0,
            "errors": 0,
            "queries_used": 0,
        }

    print(
        f"[Delivery Apps] Checking {len(targets)} chains via Serper (mode={mode}, workers={workers}, key_hubs={key_hubs})...",
        flush=True,
    )

    results: List[DeliveryAppCheckResult] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(check_single_brand_serper, bid, name, resolved_key, mode)
            for bid, name in targets
        ]
        completed = 0
        for fut in as_completed(futures):
            res = fut.result()
            results.append(res)
            completed += 1
            if res.error:
                print(f"  ! [{completed}/{len(targets)}] {res.display_name}: {res.error}", file=sys.stderr, flush=True)
            elif res.on_grabfood or res.on_shopeefood:
                print(
                    f"  + [{completed}/{len(targets)}] {res.display_name}: "
                    f"Grab={res.grabfood_branches} | Shopee={res.shopeefood_branches}",
                    flush=True,
                )

    stats = {
        "checked": 0,
        "on_grabfood": 0,
        "on_shopeefood": 0,
        "on_both": 0,
        "errors": 0,
        "queries_used": 0,
    }

    ok_results = [r for r in results if not r.error]
    stats["errors"] = len(results) - len(ok_results)

    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            for r in sorted(ok_results, key=lambda x: x.brand_id):
                stats["checked"] += 1
                stats["queries_used"] += r.queries_used
                if r.on_grabfood:
                    stats["on_grabfood"] += 1
                if r.on_shopeefood:
                    stats["on_shopeefood"] += 1
                if r.on_grabfood and r.on_shopeefood:
                    stats["on_both"] += 1

                cur.execute(
                    """
                    UPDATE brands
                    SET
                        on_grabfood = %s,
                        grabfood_url = COALESCE(%s, grabfood_url),
                        grabfood_branches = GREATEST(%s, grabfood_branches),
                        on_shopeefood = %s,
                        shopeefood_url = COALESCE(%s, shopeefood_url),
                        shopeefood_branches = GREATEST(%s, shopeefood_branches),
                        chain_confidence = CASE
                            WHEN chain_confidence IN ('verified', 'not_a_chain') THEN chain_confidence
                            WHEN (%s >= 2 OR %s >= 2) THEN 'high'
                            ELSE chain_confidence
                        END,
                        delivery_checked_at = NOW(),
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    (
                        r.on_grabfood,
                        r.grabfood_url,
                        r.grabfood_branches,
                        r.on_shopeefood,
                        r.shopeefood_url,
                        r.shopeefood_branches,
                        r.grabfood_branches,
                        r.shopeefood_branches,
                        r.brand_id,
                    ),
                )

            if ok_results:
                checked_ids = [r.brand_id for r in ok_results]
                cur.execute(
                    """
                    SELECT id, branch_count, avg_rating::FLOAT, total_votes, phone, ordering_status,
                           on_grabfood, on_shopeefood
                    FROM brands
                    WHERE id = ANY(%s)
                    ORDER BY id ASC
                    """,
                    (checked_ids,),
                )
                for bid, bcount, rating, votes, phone, ostatus, on_g, on_s in cur.fetchall():
                    tier = classify_tier(bcount)
                    score = compute_lead_score(
                        bcount,
                        tier,
                        ostatus,
                        phone,
                        rating,
                        votes or 0,
                        on_delivery_apps=bool(on_g or on_s),
                    )
                    cur.execute(
                        "UPDATE brands SET tier = %s, lead_score = %s WHERE id = %s",
                        (tier, score, bid),
                    )
        conn.commit()

    return stats
