from __future__ import annotations

import math
import re
from typing import Dict, List, Optional, Tuple

from .config import DATABASE_URL
from .importer import enrich_all_brands, get_connection
from .normalizer import (
    BRAND_CANONICAL_ALIASES,
    extract_brand_and_branch,
    resolve_canonical_brand,
)

# Thai, Lao, Khmer, CJK Unicode blocks (border spillover noise from rectangular OSM boxes)
FOREIGN_SCRIPT_RE = re.compile(r"[\u0E00-\u0E7F\u0E80-\u0EFF\u1780-\u17FF\u4E00-\u9FFF]")

# Generic Vietnamese & English dish/venue names that are NOT real restaurant chains
GENERIC_NON_BRAND_KEYS = {
    "pho",
    "pho bo",
    "pho ga",
    "pho ha noi",
    "quan pho",
    "banh mi",
    "banh my",
    "banh mi chay",
    "tiem banh mi",
    "banh mi hoi an",
    "banh pia soc trang",
    "com",
    "com tam",
    "com chay",
    "com binh dan",
    "com van phong",
    "com ga",
    "com ga hai nam",
    "com ga xoi mo",
    "quan com",
    "nha hang com chay",
    "bun",
    "bun bo",
    "bun bo hue",
    "bun cha",
    "bun cha ha noi",
    "bun thit nuong",
    "bun rieu",
    "bun rieu cua",
    "bun dau mam tom",
    "banh canh",
    "banh cuon",
    "banh cuon nong",
    "hu tieu",
    "hu tieu muc",
    "mi quang",
    "chao long",
    "xoi",
    "ca phe",
    "cafe",
    "coffee",
    "coffee shop",
    "coffee house",
    "quan ca phe",
    "quan cafe",
    "ca phe vong",
    "cafe muoi",
    "cafe buon ma thuot",
    "tra sua",
    "quan nuoc",
    "nuoc mia",
    "sinh to",
    "giai khat",
    "nha hang",
    "quan an",
    "quan chay",
    "quan nhau",
    "quan oc",
    "nha an",
    "restaurant",
    "buffet",
    "street food",
    "local food",
    "vegetarian restaurant",
    "dac san hoi an",
    "tap hoa",
    "can tin",
    "canteen",
    "bakery",
    "tiem banh",
    "tra chanh",
    "bia hoi",
    "lau",
    "hai san",
    "nha hang hai san",
    "quan hai san",
    "bistro",
    "bar",
    "pub",
    "lounge",
    "banh xeo",
    "hu tieu nam vang",
    "quan nhau binh dan",
    "bia hoi ha noi",
    "ca phe pha may",
    "pho bo nam dinh",
    "banh mi ha noi",
    "banh mi sai gon",
    "bun ca",
    "quan com binh dan",
    "cafe giai khat",
    "quan cafe vong",
    "cafe vong",
    "banh canh ca loc",
    "cafe sach",
    "banh trang tron",
    "quan giai khat",
    "banh beo",
    "trung tam hoi nghi",
    "an vat",
    "bot chien",
    "banh trang nuong",
    "banh canh cua",
    "che ngon",
    "com ngon",
    "am thuc",
    "chay",
    "chuoi chien",
    "ca vien chien",
    "tiem banh kem",
    "tiem banh kem sinh nhat",
    "quan tra sua",
    "quan banh mi",
    "tra da",
    "ca phe muoi",
    "com tam sai gon",
    "hu tieu my tho",
    "quan com tam",
    "banh mi thit nuong",
    "banh mi cha ca",
    "banh mi chao",
    "pho ga ta",
    "bun dau met",
    "banh xeo mien trung",
    "banh xeo mien tay",
    "tra sua dai loan",
    "cafe tra sua",
    "cafe ngon",
    "bun ca chau doc",
    "bun mam bac lieu",
    "bun nuoc leo soc trang",
    "banh da cua hai phong",
    "banh cuon cao bang",
    "banh cuon gia truyen",
    "che hue",
    "com tam dem",
    "cafe bong da",
    "ca phe diem tam sang",
    "quan oc binh dan",
}

EXTRA_MERGE_ALIASES: Dict[str, Tuple[str, str]] = {
    **BRAND_CANONICAL_ALIASES,
    "dominos": ("dominos pizza", "Domino's Pizza"),
    "ca phe aha": ("aha cafe", "AHA Cafe"),
    "ca phe passio": ("passio coffee", "Passio Coffee"),
    "tra sua phuc long": ("phuc long coffee tea", "Phúc Long Coffee & Tea"),
    "nha hang kichi kichi": ("kichi kichi", "Kichi-Kichi"),
    "nha hang don chicken": ("don chicken", "Don Chicken"),
    "nha hang bornga": ("bornga", "Bornga"),
    "tiem banh kem sinh nhat bii best": ("bii best", "Bii Best"),
    "tiem banh sinh nhat bii best": ("bii best", "Bii Best"),
    "banh sinh nhat bii best": ("bii best", "Bii Best"),
    "tiem banh sinh nhat candanii": ("candanii", "CanDanii"),
    "tiem banh kem sinh nhat candanii": ("candanii", "CanDanii"),
    "banh sinh nhat candanii": ("candanii", "CanDanii"),
    "highland coffee": ("highlands coffee", "Highlands Coffee"),
    "milano": ("milano coffee", "Milano Coffee"),
    "trung nguyen legend cafe": ("trung nguyen legend", "Trung Nguyên Legend"),
    "tra sua bobapop": ("bobapop", "Bobapop"),
    "bobapop": ("bobapop", "Bobapop"),
    "cafe trung nguyen": ("trung nguyen", "Trung Nguyên"),
    "ca phe trung nguyen": ("trung nguyen", "Trung Nguyên"),
    "cafe milano": ("milano coffee", "Milano Coffee"),
    "mcdonalds": ("mcdonalds", "McDonald's"),
    "bami king": ("bami king", "Bami King"),
    "kebab torki": ("kebab torki", "Torki Food / Kebab Torki"),
}


# First words that are generic Vietnamese venue/dish prefixes — NEVER auto-merge by prefix
GENERIC_FIRST_WORD_STOP = {
    "an", "anh", "ba", "banh", "bao", "bbq", "bep", "bia", "bistro", "bo", "bun",
    "ca", "cafe", "caffe", "chao", "chay", "che", "chicken", "co", "coffee", "com",
    "cua", "dac", "do", "ga", "giai", "hai", "he", "hu", "kem", "lau", "lo", "mi",
    "my", "nem", "nha", "noodle", "nuoc", "oc", "pho", "pizza", "quan", "restaurant",
    "sinh", "street", "sua", "tap", "tea", "the", "tiem", "tra", "trung", "vit", "vua", "xoi",
}


LEADING_CATEGORY_PREFIXES = (
    "nha hang chay ",
    "nha hang ",
    "quan chay ",
    "quan ",
    "tiem banh mi ",
    "tiem banh ",
    "tiem tra sua ",
    "tiem ",
    "banh mi ",
    "ca phe ",
    "cafe ",
    "coffee ",
    "tra sua ",
)

AGGREGATOR_DOMAINS = (
    "facebook.com",
    "fb.com",
    "instagram.com",
    "tiktok.com",
    "zalo.me",
    "shopee.vn",
    "s.shopee.vn",
    "grab.com",
    "shopeefood.vn",
    "foody.vn",
    "tripadvisor.com",
    "maps.app.goo.gl",
    "google.com",
    "blog.naver.com",
    "linktr.ee",
    "bit.ly",
    "youtu.be",
    "youtube.com",
)


def _extract_root_domain(url: str) -> str:
    m = re.search(r"https?://(?:www\.)?([^/\s?#]+)", url.strip().lower())
    return m.group(1) if m else ""


def _meaningful_tokens(norm_name: str) -> set[str]:
    return {
        t
        for t in norm_name.split()
        if len(t) >= 3 and t not in GENERIC_FIRST_WORD_STOP
    }


def _haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


SOURCE_PRIORITY = {"google_places": 3, "grabfood": 2, "osm": 1}


def _deduplicate_branches_spatially(cur, max_distance_m: float = 80.0) -> int:
    """
    Remove cross-source duplicate physical outlets (e.g. OSM + Google Places for the exact
    same store within 80m belonging to the same brand_id), keeping the richer record.
    """
    cur.execute(
        """
        SELECT brand_id, merchant_id, source, latitude, longitude, vote_count, phone, website, address
        FROM branches
        WHERE latitude IS NOT NULL AND longitude IS NOT NULL
          AND brand_id IN (
              SELECT brand_id FROM branches GROUP BY brand_id HAVING COUNT(*) >= 2
          )
        ORDER BY brand_id
        """
    )
    by_brand: Dict[int, List[tuple]] = {}
    for row in cur.fetchall():
        by_brand.setdefault(row[0], []).append(row)

    removed_ids: List[str] = []
    merges: List[tuple[Optional[str], Optional[str], Optional[str], str]] = []

    for _bid, items in by_brand.items():
        # Sort highest priority first: google_places > grabfood > osm, then higher vote_count
        items.sort(
            key=lambda x: (
                SOURCE_PRIORITY.get(x[2], 0),
                1 if x[6] else 0,
                1 if x[7] else 0,
                x[5] or 0,
            ),
            reverse=True,
        )
        kept: List[tuple] = []
        for cand in items:
            _, mid, _src, lat, lng, _votes, ph, web, addr = cand
            dup_of = None
            for k in kept:
                if abs(lat - k[3]) > 0.001 or abs(lng - k[4]) > 0.001:
                    continue
                if _haversine_meters(lat, lng, k[3], k[4]) <= max_distance_m:
                    dup_of = k
                    break
            if dup_of is not None:
                removed_ids.append(mid)
                # Preserve phone/website/address from loser if winner lacks them
                if (not dup_of[6] and ph) or (not dup_of[7] and web) or (not dup_of[8] and addr):
                    merges.append((ph, web, addr, dup_of[1]))
            else:
                kept.append(cand)

    for ph, web, addr, winner_mid in merges:
        cur.execute(
            """
            UPDATE branches
            SET phone = COALESCE(phone, %s),
                website = COALESCE(website, %s),
                address = COALESCE(address, %s)
            WHERE merchant_id = %s
            """,
            (ph, web, addr, winner_mid),
        )

    if removed_ids:
        cur.execute("DELETE FROM branches WHERE merchant_id = ANY(%s)", (removed_ids,))

    return len(removed_ids)


def _merge_brand_into(cur, src_id: int, dst_id: int) -> None:
    if src_id == dst_id:
        return
    cur.execute("UPDATE branches SET brand_id = %s WHERE brand_id = %s", (dst_id, src_id))
    cur.execute(
        """
        UPDATE brands dst
        SET
            phone = COALESCE(NULLIF(dst.phone, ''), src.phone),
            website = COALESCE(NULLIF(dst.website, ''), src.website),
            email = COALESCE(NULLIF(dst.email, ''), src.email),
            hotline = COALESCE(NULLIF(dst.hotline, ''), src.hotline),
            facebook_url = COALESCE(NULLIF(dst.facebook_url, ''), src.facebook_url),
            instagram_url = COALESCE(NULLIF(dst.instagram_url, ''), src.instagram_url),
            tiktok_url = COALESCE(NULLIF(dst.tiktok_url, ''), src.tiktok_url),
            zalo_oa_url = COALESCE(NULLIF(dst.zalo_oa_url, ''), src.zalo_oa_url),
            company_name = COALESCE(NULLIF(dst.company_name, ''), src.company_name),
            tax_code = COALESCE(NULLIF(dst.tax_code, ''), src.tax_code),
            on_grabfood = COALESCE(dst.on_grabfood, FALSE) OR COALESCE(src.on_grabfood, FALSE),
            grabfood_url = COALESCE(NULLIF(dst.grabfood_url, ''), src.grabfood_url),
            grabfood_branches = GREATEST(COALESCE(dst.grabfood_branches, 0), COALESCE(src.grabfood_branches, 0)),
            on_shopeefood = COALESCE(dst.on_shopeefood, FALSE) OR COALESCE(src.on_shopeefood, FALSE),
            shopeefood_url = COALESCE(NULLIF(dst.shopeefood_url, ''), src.shopeefood_url),
            shopeefood_branches = GREATEST(COALESCE(dst.shopeefood_branches, 0), COALESCE(src.shopeefood_branches, 0)),
            delivery_checked_at = COALESCE(dst.delivery_checked_at, src.delivery_checked_at),
            contacts_crawled_at = COALESCE(dst.contacts_crawled_at, src.contacts_crawled_at),
            assigned_to_user_id = COALESCE(dst.assigned_to_user_id, src.assigned_to_user_id),
            next_follow_up_at = LEAST(dst.next_follow_up_at, src.next_follow_up_at),
            sales_status = CASE
                WHEN dst.sales_status = 'won' OR src.sales_status = 'won' THEN 'won'
                WHEN dst.sales_status = 'proposal' OR src.sales_status = 'proposal' THEN 'proposal'
                WHEN dst.sales_status = 'demo' OR src.sales_status = 'demo' THEN 'demo'
                WHEN dst.sales_status = 'contacted' OR src.sales_status = 'contacted' THEN 'contacted'
                ELSE dst.sales_status
            END,
            sales_notes = CASE
                WHEN NULLIF(dst.sales_notes, '') IS NULL THEN src.sales_notes
                WHEN NULLIF(src.sales_notes, '') IS NULL OR dst.sales_notes = src.sales_notes THEN dst.sales_notes
                ELSE dst.sales_notes || E'\n' || src.sales_notes
            END,
            tech_stack = COALESCE(NULLIF(dst.tech_stack, ''), src.tech_stack),
            chain_confidence = CASE
                WHEN dst.chain_confidence = 'verified' OR src.chain_confidence = 'verified' THEN 'verified'
                WHEN dst.chain_confidence = 'high' OR src.chain_confidence = 'high' THEN 'high'
                ELSE dst.chain_confidence
            END,
            updated_at = NOW()
        FROM brands src
        WHERE dst.id = %s AND src.id = %s
        """,
        (dst_id, src_id),
    )
    cur.execute("DELETE FROM brands WHERE id = %s", (src_id,))


def clean_database(database_url: str = DATABASE_URL) -> Dict[str, int]:
    removed_foreign = 0
    removed_generic = 0
    merged_aliases = 0
    merged_prefixes = 0
    merged_domains = 0
    reclustered_branches = 0

    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            # 0. Re-cluster branches whose names match improved Vietnamese branch-suffix rules
            cur.execute(
                """
                SELECT br.merchant_id, br.full_name, br.chain_name, br.branch_name, br.brand_id, b.normalized_name
                FROM branches br
                JOIN brands b ON b.id = br.brand_id
                """
            )
            brand_id_cache: Dict[str, int] = {}
            rows = cur.fetchall()
            for merchant_id, full_name, chain_name, branch_name, current_brand_id, current_norm in rows:
                brand_display, derived_branch = extract_brand_and_branch(
                    full_name=full_name,
                    chain_name=chain_name,
                    branch_name=branch_name,
                )
                new_norm, new_display = resolve_canonical_brand(brand_display)
                if new_norm in EXTRA_MERGE_ALIASES:
                    new_norm, new_display = EXTRA_MERGE_ALIASES[new_norm]
                if not new_norm or new_norm == current_norm:
                    continue

                target_brand_id = brand_id_cache.get(new_norm)
                if target_brand_id is None:
                    cur.execute(
                        """
                        INSERT INTO brands (normalized_name, display_name)
                        VALUES (%s, %s)
                        ON CONFLICT (normalized_name)
                        DO UPDATE SET updated_at = NOW()
                        RETURNING id
                        """,
                        (new_norm, new_display),
                    )
                    target_brand_id = cur.fetchone()[0]
                    brand_id_cache[new_norm] = target_brand_id

                if target_brand_id != current_brand_id:
                    cur.execute(
                        """
                        UPDATE branches
                        SET brand_id = %s,
                            branch_name = COALESCE(%s, branch_name),
                            updated_at = NOW()
                        WHERE merchant_id = %s
                        """,
                        (target_brand_id, derived_branch, merchant_id),
                    )
                    reclustered_branches += 1

            # 1. Remove foreign-script border noise (Thai/Khmer/Lao/CJK)
            cur.execute("SELECT id, display_name FROM brands")
            foreign_ids = [
                row[0]
                for row in cur.fetchall()
                if row[1] and FOREIGN_SCRIPT_RE.search(row[1])
            ]
            if foreign_ids:
                cur.execute("DELETE FROM brands WHERE id = ANY(%s)", (foreign_ids,))
                removed_foreign = len(foreign_ids)

            # 2. Remove generic non-brand dish/venue names
            cur.execute(
                "DELETE FROM brands WHERE normalized_name = ANY(%s) RETURNING id",
                (list(GENERIC_NON_BRAND_KEYS),),
            )
            removed_generic = len(cur.fetchall())

            # 3. Merge duplicate aliases into canonical brands
            for alias_key, (canon_key, canon_display) in EXTRA_MERGE_ALIASES.items():
                if alias_key == canon_key:
                    cur.execute(
                        "UPDATE brands SET display_name = %s WHERE normalized_name = %s",
                        (canon_display, canon_key),
                    )
                    continue

                cur.execute(
                    "SELECT id FROM brands WHERE normalized_name = %s",
                    (alias_key,),
                )
                alias_row = cur.fetchone()
                if not alias_row:
                    continue
                alias_id = alias_row[0]

                cur.execute(
                    """
                    INSERT INTO brands (normalized_name, display_name)
                    VALUES (%s, %s)
                    ON CONFLICT (normalized_name)
                    DO UPDATE SET display_name = EXCLUDED.display_name, updated_at = NOW()
                    RETURNING id
                    """,
                    (canon_key, canon_display),
                )
                canon_id = cur.fetchone()[0]

                if alias_id != canon_id:
                    cur.execute(
                        "UPDATE branches SET brand_id = %s WHERE brand_id = %s",
                        (canon_id, alias_id),
                    )
                    cur.execute(
                        """
                        UPDATE brands dst
                        SET
                            phone = COALESCE(dst.phone, src.phone),
                            website = COALESCE(dst.website, src.website),
                            sales_notes = COALESCE(dst.sales_notes, src.sales_notes)
                        FROM brands src
                        WHERE dst.id = %s AND src.id = %s
                        """,
                        (canon_id, alias_id),
                    )
                    cur.execute("DELETE FROM brands WHERE id = %s", (alias_id,))
                    merged_aliases += 1

            # 3b. Safe prefix-clustering: merge "<Brand> <Street/Mall>" into existing 2+ word "<Brand>"
            # e.g. "Sense Tea Nguyễn Huệ" -> "Sense Tea", "Since Tea TimesCity" -> "Since Tea"
            cur.execute("SELECT id, normalized_name, display_name FROM brands ORDER BY LENGTH(normalized_name) ASC")
            all_brands = cur.fetchall()
            norm_to_id = {norm: bid for bid, norm, _ in all_brands}
            deleted_ids = set()

            for bid, norm, _disp in all_brands:
                if bid in deleted_ids:
                    continue
                tokens = norm.split()
                if len(tokens) < 3:
                    continue
                # Check 3-word first (more specific: "The Pizza Company", "The Coffee House", "Cơm Tấm Phúc Lộc Thọ"),
                # then 2-word existing parent brand prefixes ("Sense Tea", "The Alley")
                matched_parent_id = None
                for k in (3, 2):
                    if len(tokens) <= k:
                        continue
                    prefix = " ".join(tokens[:k])
                    if len(prefix) < 7 or prefix in GENERIC_NON_BRAND_KEYS:
                        continue
                    if k == 2 and tokens[0] in GENERIC_FIRST_WORD_STOP:
                        # Allow distinctive "The <Brand>" (e.g. "The Alley") except generic "The Coffee/House/Bar..."
                        if not (
                            tokens[0] == "the"
                            and tokens[1]
                            not in {"coffee", "cafe", "tea", "house", "garden", "pub", "bar", "lounge", "bistro", "kitchen", "restaurant", "shop", "store"}
                        ):
                            continue
                    if k == 3 and prefix in {
                        "nha hang hai san", "quan an gia dinh", "quan com binh dan",
                        "quan nhau binh dan", "tiem banh sinh nhat", "tiem banh kem",
                        "ca phe nguyen chat", "ca phe pha may", "ca phe mang di",
                        "bun bo hue", "bun cha ha noi", "bun dau mam tom",
                        "com tam sai gon", "banh mi hoi an", "banh mi ha noi",
                        "banh mi sai gon", "banh xeo mien trung", "banh xeo mien tay",
                    }:
                        continue
                    parent_id = norm_to_id.get(prefix)
                    if parent_id and parent_id != bid and parent_id not in deleted_ids:
                        matched_parent_id = parent_id
                        break

                if matched_parent_id:
                    _merge_brand_into(cur, bid, matched_parent_id)
                    deleted_ids.add(bid)
                    merged_prefixes += 1

            # 3c. Strip leading venue/category prefix when the remaining core matches an existing brand
            # e.g. "Bánh Mì Bami Bread" -> "Bami Bread", "Cà Phê Three O'Clock" -> "Three O'Clock"
            cur.execute("SELECT id, normalized_name FROM brands")
            live_brands = cur.fetchall()
            live_norm_to_id = {norm: bid for bid, norm in live_brands}
            for bid, norm in live_brands:
                if bid in deleted_ids:
                    continue
                for cat_prefix in LEADING_CATEGORY_PREFIXES:
                    if norm.startswith(cat_prefix):
                        core = norm[len(cat_prefix) :].strip()
                        if len(core) >= 4 and core not in GENERIC_NON_BRAND_KEYS:
                            parent_id = live_norm_to_id.get(core)
                            if parent_id and parent_id != bid and parent_id not in deleted_ids:
                                _merge_brand_into(cur, bid, parent_id)
                                deleted_ids.add(bid)
                                merged_prefixes += 1
                                break

            # 3d. Merge different brands sharing the EXACT same non-aggregator website domain
            # ONLY when their names share at least 1 meaningful token (protects multi-brand parent groups)
            cur.execute(
                """
                SELECT id, normalized_name, branch_count, website
                FROM brands
                WHERE website IS NOT NULL AND website <> ''
                ORDER BY branch_count DESC, id ASC
                """
            )
            domain_groups: Dict[str, list[tuple[int, str, int]]] = {}
            for bid, norm, bcnt, web in cur.fetchall():
                if bid in deleted_ids:
                    continue
                dom = _extract_root_domain(web)
                if not dom or any(agg in dom for agg in AGGREGATOR_DOMAINS):
                    continue
                domain_groups.setdefault(dom, []).append((bid, norm, bcnt))

            for _dom, members in domain_groups.items():
                if len(members) < 2:
                    continue
                anchor_id, anchor_norm, _ = members[0]
                anchor_tokens = _meaningful_tokens(anchor_norm)
                if not anchor_tokens:
                    continue
                for bid, norm, _ in members[1:]:
                    if bid in deleted_ids or bid == anchor_id:
                        continue
                    if anchor_tokens & _meaningful_tokens(norm):
                        _merge_brand_into(cur, bid, anchor_id)
                        deleted_ids.add(bid)
                        merged_domains += 1

            # 3e. Spatial deduplication (< 80m) across OSM / Google Places / GrabFood for same brand
            deduped_spatial = _deduplicate_branches_spatially(cur, max_distance_m=80.0)

            # 4. Recompute brand aggregates across all remaining brands
            cur.execute(
                """
                UPDATE brands b
                SET
                    branch_count = agg.branch_count,
                    avg_rating = agg.avg_rating,
                    total_votes = agg.total_votes,
                    cuisines = agg.cuisines,
                    cities = agg.cities,
                    data_sources = agg.data_sources,
                    phone = COALESCE(b.phone, agg.phone),
                    website = COALESCE(b.website, agg.website),
                    updated_at = NOW()
                FROM (
                    SELECT
                        br.brand_id,
                        COUNT(*)::INT AS branch_count,
                        ROUND(AVG(br.rating)::NUMERIC, 2) AS avg_rating,
                        COALESCE(SUM(br.vote_count), 0)::INT AS total_votes,
                        COALESCE(
                            (
                                SELECT ARRAY_AGG(DISTINCT c ORDER BY c)
                                FROM branches br2, UNNEST(br2.cuisines) AS c
                                WHERE br2.brand_id = br.brand_id
                            ),
                            '{}'::TEXT[]
                        ) AS cuisines,
                        COALESCE(
                            ARRAY_AGG(DISTINCT br.city ORDER BY br.city)
                                FILTER (WHERE br.city IS NOT NULL AND br.city <> ''),
                            '{}'::TEXT[]
                        ) AS cities,
                        ARRAY_AGG(DISTINCT br.source ORDER BY br.source) AS data_sources,
                        MAX(br.phone) FILTER (WHERE br.phone IS NOT NULL AND br.phone <> '') AS phone,
                        MAX(br.website) FILTER (WHERE br.website IS NOT NULL AND br.website <> '') AS website
                    FROM branches br
                    GROUP BY br.brand_id
                ) AS agg
                WHERE b.id = agg.brand_id
                """
            )

            # Remove any orphaned brands with 0 branches
            cur.execute(
                "DELETE FROM brands WHERE id NOT IN (SELECT DISTINCT brand_id FROM branches)"
            )

        conn.commit()

    enriched = enrich_all_brands(database_url)
    return {
        "reclustered_branches": reclustered_branches,
        "removed_foreign": removed_foreign,
        "removed_generic": removed_generic,
        "merged_aliases": merged_aliases,
        "merged_prefixes": merged_prefixes,
        "merged_domains": merged_domains,
        "deduped_spatial": deduped_spatial,
        "recomputed_brands": enriched,
    }


GENERIC_DISH_AND_VENUE_TOKENS = {
    "am", "an", "away", "bac", "bakery", "banh", "bao", "bar", "be", "beo", "bia", "bida",
    "biet", "binh", "bistro", "bo", "bong", "bot", "bread", "buffet", "bun", "ca", "cafe",
    "cake", "cam", "can", "cang", "canh", "canteen", "cao", "cay", "cha", "chan", "chanh",
    "chao", "chay", "che", "chi", "chicken", "chien", "cho", "chuoi", "co", "coffee", "com",
    "corner", "cua", "cuon", "da", "dac", "dan", "dau", "day", "de", "delivery", "dem", "di",
    "dich", "diem", "dinh", "do", "doanh", "dong", "drink", "dua", "duc", "duong", "ech",
    "ep", "fast", "flan", "food", "fried", "ga", "garden", "ghe", "gia", "giai", "gio",
    "goi", "gon", "ha", "hai", "hang", "hap", "hat", "heo", "hieu", "ho", "hoa", "hoc",
    "hoi", "hong", "hotpot", "house", "hu", "hue", "karaoke", "kem", "khat", "kho", "khoai",
    "khot", "khuya", "kinh", "kitchen", "la", "lam", "lan", "lap", "lat", "lau", "leo", "lo",
    "loc", "local", "lon", "long", "lounge", "luoc", "ma", "mai", "mam", "mang", "me", "met",
    "mi", "mia", "mien", "milk", "mo", "moc", "mon", "muc", "muoi", "my", "nam", "nanh",
    "ne", "nem", "ngan", "ngon", "ngot", "nha", "nhat", "nhau", "nhanh", "noi", "nong",
    "noodle", "nuoc", "nuong", "oc", "online", "ot", "pate", "pha", "phan", "phe", "pho",
    "phong", "pia", "pizza", "pub", "qua", "quan", "quang", "quay", "que", "rau", "restaurant",
    "rice", "rieng", "rieu", "ro", "sa", "sach", "sai", "san", "sang", "sau", "seafood",
    "shop", "sinh", "song", "sot", "soup", "steak", "store", "street", "su", "sua", "sui",
    "sun", "suon", "sup", "ta", "take", "tam", "tap", "tay", "te", "tea", "thang", "thanh",
    "thap", "thao", "thien", "thiet", "thit", "thu", "thuc", "thui", "tiem", "tieu", "tin",
    "to", "toi", "trai", "tra", "tram", "trang", "tre", "tri", "tron", "trung", "truyen",
    "tuoi", "u", "uon", "van", "vat", "ve", "vien", "vit", "vong", "vu", "vua", "vuon",
    "xao", "xe", "xeo", "xien", "xiu", "xoi", "xu", "xua", "xuc", "xich", "xuyen", "y",
    "han", "quoc", "nhat", "ban", "dai", "loan", "thai", "lan", "phap", "my", "duc",
    "cap", "do", "hong", "kong", "singapore", "viet", "bbq", "goi", "cuon", "nang", "nong",
}

COMMON_PERSON_OR_GENERIC_WORDS = {
    "an", "anh", "ba", "bao", "be", "bin", "binh", "bon", "bong", "bui", "cat", "chau",
    "chi", "chill", "co", "coco", "cuong", "dat", "diamond", "diem", "dung", "duong",
    "duyen", "em", "family", "gau", "gia", "goc", "gold", "green", "ha", "hai", "han",
    "hana", "hanh", "hanoi", "heaven", "hen", "hien", "hieu", "hihi", "hoa", "hoai",
    "hoang", "hoi", "home", "hong", "hung", "huong", "huy", "huyen", "joy", "khanh",
    "kieu", "kim", "la", "lam", "lan", "lang", "lee", "like", "linh", "lion", "loan",
    "long", "ly", "mai", "may", "me", "meo", "min", "minh", "mint", "moc", "moon", "my",
    "nam", "nang", "nga", "ngan", "ngo", "ngoc", "ngon", "nguyen", "nha", "nhi", "nhien",
    "nho", "nhu", "nhung", "oanh", "ong", "phat", "pho", "phuc", "phuong", "quang", "que",
    "quynh", "ruby", "saigon", "sakura", "sam", "sang", "sao", "seoul", "sky", "smile",
    "son", "song", "sun", "sunny", "susu", "tai", "tam", "tan", "thang", "thanh", "thao",
    "thien", "thinh", "thoi", "thu", "thuan", "thuy", "tien", "tigon", "time", "tin",
    "toan", "tom", "tram", "tran", "trang", "tri", "trinh", "truc", "trung", "tu", "tuan",
    "tung", "tuyen", "tuyet", "ty", "ut", "uy", "van", "viet", "vinh", "vu", "vy", "win",
    "xanh", "xinh", "xoai", "xua", "xuan", "yen", "yummy", "bang", "sung", "cam", "dao",
    "sen", "truc", "mai", "cuc", "phuong", "suong", "mua", "gio", "may", "nui", "bien",
    "rung", "doi", "cay", "hoa", "la", "co", "nha", "pho", "goc", "hem", "cho", "lang",
    "nha", "cua", "va", "nay", "toi", "ban", "em", "chi", "co", "chu", "bac", "di", "me",
}

WHITELIST_REAL_BRAND_KEYS = {
    "the coffee house",
    "fresh garden",
    "the pizza company",
    "the running bean",
    "the local",
    "the kafe",
    "highlands coffee",
    "phuc long",
    "phuc long coffee",
    "phuc long coffee tea",
    "trung nguyen legend",
    "trung nguyen e coffee",
    "trung nguyen coffee",
    "cong ca phe",
    "katinat coffee tea house",
    "katinat",
    "milano coffee",
    "passio coffee",
    "aha cafe",
    "viva star",
    "viva star coffee",
    "napoli coffee",
    "thuc coffee",
    "kai coffee",
    "three o clock",
    "wayne s coffee",
    "waynes coffee",
    "twitter beans coffee",
    "bami bread",
    "banh mi huynh hoa",
    "banh mi ma hai",
    "banh mi oi",
    "banh bao tho phat",
    "minibao tho phat",
    "givral bakery",
    "dong tien bakery",
    "anh quan bakery",
    "dai phat bakery",
    "mi cay seoul",
    "mi cay sasin",
    "ga ran fkt",
    "com tam phuc loc tho",
    "com ngon siba",
    "com tam moc",
    "suon muoi",
    "bun cha sinh tu",
    "banh trang hoang beo",
    "hong ky mi gia",
    "som tum thai",
    "basta hiro",
    "gyu shige",
    "crystal jade kitchen",
    "chang",
    "tocotoco",
    "lotteria",
    "jollibee",
    "popeyes",
    "dookki",
    "bornga",
    "sukiya",
    "manwah",
    "haidilao",
    "kafa",
    "pozaa",
    "pozaa tea",
    "bingxue",
    "miutea",
    "bobapop",
    "papparoti",
    "laboong",
    "origato",
    "mokchang",
    "sense tea",
    "since tea",
    "koi the",
    "yu tang",
    "hot cold",
    "gongfu chicken",
    "don chicken",
    "texas chicken",
    "gogi house",
    "king bbq",
    "kichi kichi",
    "dominos pizza",
    "pizza 4p s",
    "pizza 4ps",
    "starbucks coffee",
    "dairy queen",
    "swensens",
    "chewy junior",
    "cing hu tang",
    "yi he tang",
    "rosier fresh tea coffee",
    "tra chanh bui pho",
    "tra sua sunday basic",
    "tra sua tutimi",
    "goofoo gelato",
    "kom phe cha",
    "phe xiu",
    "hugo bbq",
    "salmon kat",
    "1mm bbq",
    "sushi kei",
    "spicy box",
    "hotpot story",
    "kem trang tien",
    "oc dao",
    "lau bo giao si",
    "truyen thuyet champong",
    "ganh hao",
    "long wang",
}

SOCIAL_HOST_HINTS = (
    "facebook.com",
    "fb.com",
    "instagram.com",
    "tiktok.com",
    "zalo.me",
    "shopeefood.vn",
    "shopee.vn",
    "grab.com",
    "google.com",
)


def _has_matching_brand_domain(normalized_name: str, website: Optional[str]) -> bool:
    if not website or not website.strip():
        return False
    low = website.strip().lower()
    if any(sh in low for sh in SOCIAL_HOST_HINTS):
        return False
    from urllib.parse import urlparse

    url = low if low.startswith(("http://", "https://")) else f"https://{low}"
    try:
        host = (urlparse(url).netloc or "").replace("www.", "")
    except ValueError:
        return False
    host_base = host.split(".")[0]
    tokens = [t for t in normalized_name.split() if len(t) >= 3]
    if not host_base or not tokens:
        return False
    compact = "".join(normalized_name.split())
    if len(compact) >= 4 and (compact in host_base or host_base in compact):
        return True
    # Only count domain match if a NON-generic token appears in the domain
    non_generic = [
        t for t in tokens
        if t not in GENERIC_DISH_AND_VENUE_TOKENS and t not in COMMON_PERSON_OR_GENERIC_WORDS
    ]
    return any(t in host_base for t in non_generic)


NON_FNB_NOISE_RE = re.compile(
    r"\b("
    r"dien may|the gioi di dong|tgdd|playstation|quan net|cyber\s*game|gaming|computer|laptop|vi tinh|"
    r"sua bep|dung cu bep|thiet bi bep|dai ly gao|cua hang gao|du hoc|anh ngu|giao duc|lop ve|"
    r"cong vien|so xay dung|ngan hang|livebank|tpbank|vietcombank|techcombank|bidv|agribank|"
    r"hair salon|hair studio|nail|barber|fitness|yoga|gym|spa|tham my|tri seo|nha khoa|clinic|"
    r"benh vien|nha thuoc|pharmacy|khach san|homestay|karaoke|bida|billiards|travel|du lich|"
    r"kho gach|cho do cu|duc nhom|bat dong san|ac quy|hoa tuoi|flower|xi ma|suri store|"
    r"sieu thi|cua hang tien loi|gara|sua xe|rua xe|giat ui|chung cu|complex"
    r")\b",
    re.I,
)


def is_generic_or_coincidental_name(
    normalized_name: str,
    website: Optional[str] = None,
) -> bool:
    """
    Returns True when a grouped brand name is clearly a non-F&B business,
    a generic dish/venue description (e.g. 'lo banh mi', 'quan bun bo', 'tiem an vat'),
    or a common Vietnamese person/coincidental name ('thanh', 'thuy linh', 'co ba')
    without a matching custom brand domain.
    """
    key = " ".join(normalized_name.strip().lower().split())
    if not key:
        return True
    if key in WHITELIST_REAL_BRAND_KEYS:
        return False
    if NON_FNB_NOISE_RE.search(key):
        return True
    if _has_matching_brand_domain(key, website):
        return False
    if key in GENERIC_NON_BRAND_KEYS:
        return True

    tokens = key.split()
    if len(tokens) == 1:
        tok = tokens[0]
        if len(tok) <= 2:
            return True
        if tok in GENERIC_DISH_AND_VENUE_TOKENS or tok in COMMON_PERSON_OR_GENERIC_WORDS:
            return True
        return False

    # Pure dish / venue description (all tokens are generic food/venue words)
    if all(t in GENERIC_DISH_AND_VENUE_TOKENS for t in tokens):
        return True

    # Pure common Vietnamese person name / coincidental words (2-3 words, e.g. 'thuy linh', 'co ba', 'cay bang')
    if len(tokens) <= 3 and all(t in COMMON_PERSON_OR_GENERIC_WORDS for t in tokens):
        return True

    # Generic venue + single common person/place word (e.g. 'quan nga', 'ca phe moc', 'nha hang mai', 'com tam thao')
    non_venue = [t for t in tokens if t not in GENERIC_DISH_AND_VENUE_TOKENS]
    if non_venue and len(non_venue) <= 2 and all(t in COMMON_PERSON_OR_GENERIC_WORDS for t in non_venue):
        return True

    return False


def reclassify_generic_chains(database_url: str = DATABASE_URL) -> Dict[str, int]:
    """
    Non-destructively demote generic dish/venue/person-name noise in brands (branch_count >= 3)
    to chain_confidence = 'low' so CRM default views show genuine F&B chains.
    Never modifies rows manually marked 'verified' or 'not_a_chain', and never unassigns
    leads where Sales has already started working (sales_status != 'new').
    Also fixes known split-brand aliases such as 'Trung Nguyên E' -> 'Trung Nguyên E-Coffee'.
    """
    demoted = 0
    unassigned = 0
    fixed_aliases = 0

    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            # 1. Fix 'trung nguyen e' -> 'Trung Nguyên E-Coffee'
            cur.execute(
                "SELECT id FROM brands WHERE normalized_name = 'trung nguyen e' LIMIT 1"
            )
            tn_old = cur.fetchone()
            if tn_old:
                old_id = tn_old[0]
                cur.execute(
                    "SELECT id FROM brands WHERE normalized_name = 'trung nguyen e coffee' LIMIT 1"
                )
                tn_target = cur.fetchone()
                if tn_target:
                    _merge_brand_into(cur, old_id, tn_target[0])
                    cur.execute(
                        """
                        UPDATE brands
                        SET branch_count = (SELECT COUNT(*)::INT FROM branches WHERE brand_id = %s),
                            updated_at = NOW()
                        WHERE id = %s
                        """,
                        (tn_target[0], tn_target[0]),
                    )
                else:
                    cur.execute(
                        """
                        UPDATE brands
                        SET normalized_name = 'trung nguyen e coffee',
                            display_name = 'Trung Nguyên E-Coffee',
                            updated_at = NOW()
                        WHERE id = %s
                        """,
                        (old_id,),
                    )
                fixed_aliases += 1

            # 2. Audit all active chains (>= 3 branches) not manually locked
            cur.execute(
                """
                SELECT id, normalized_name, website, assigned_to_user_id, sales_status
                FROM brands
                WHERE branch_count >= 3
                  AND chain_confidence IN ('high', 'medium')
                """
            )
            demote_ids: List[int] = []
            unassign_ids: List[int] = []
            for bid, norm, web, assigned_uid, s_status in cur.fetchall():
                if is_generic_or_coincidental_name(norm, web):
                    demote_ids.append(bid)
                    if assigned_uid is not None and s_status == "new":
                        unassign_ids.append(bid)

            if demote_ids:
                cur.execute(
                    """
                    UPDATE brands
                    SET chain_confidence = 'low', updated_at = NOW()
                    WHERE id = ANY(%s)
                    """,
                    (demote_ids,),
                )
                demoted = len(demote_ids)

            if unassign_ids:
                cur.execute(
                    """
                    UPDATE brands
                    SET assigned_to_user_id = NULL, updated_at = NOW()
                    WHERE id = ANY(%s) AND sales_status = 'new'
                    """,
                    (unassign_ids,),
                )
                unassigned = len(unassign_ids)

        conn.commit()

    return {
        "demoted_to_low": demoted,
        "unassigned_noise": unassigned,
        "fixed_aliases": fixed_aliases,
    }


VARIANT_STRIP_PREFIXES = (
    "ca phe the gioi ",
    "tra sua olong ",
    "curry house ",
    "nha hang chay ",
    "nha hang nhat ban ",
    "nha hang ",
    "cua hang ",
    "quan chay ",
    "quan ",
    "tiem banh mi ",
    "tiem banh ",
    "tiem tra sua ",
    "tiem ca phe ",
    "tiem ",
    "tra sua ",
    "ca phe ",
    "cafe ",
    "coffee ",
    "bia hoi ha noi ",
    "bia hoi ",
    "bia ",
    "bun dau mam tom ",
    "bun dau ",
    "banh mi ",
    "com tam ",
    "mi cay ",
    "ga ran ",
    "lau nuong ",
    "lau ",
)

VARIANT_STRIP_SUFFIXES = (
    " coffee tea house",
    " coffee tea",
    " tea coffee",
    " coffee roasters",
    " vietnamese restaurant",
    " chinese restaurant",
    " japanese dining",
    " restaurant",
    " vietnam",
    " viet nam",
    " ho chi minh",
    " sai gon",
    " ha noi",
    " coffee",
    " cafe",
    " kiosk",
    " express",
    " premium",
    " vn",
)


def canonical_variant_keys(normalized_name: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Returns (compact_core_key, sorted_token_key) for safe deduplication of brand spelling
    and venue-prefix variants (e.g. 'tra sua yi he tang' / 'yihetang', 'bia hoi hai xom' /
    'bia hai xom', 'kohaku ramen udon' / 'kohaku udon ramen', 'phuc long coffee' / 'phuc long kiosk').
    Returns (None, None) if the core name is too short or generic to safely auto-merge.
    """
    s = " ".join(normalized_name.strip().lower().split())
    if not s:
        return None, None

    # Strip up to 2 leading category prefixes (e.g. 'cua hang bun cha ...')
    core = s
    for _ in range(2):
        changed = False
        for pref in VARIANT_STRIP_PREFIXES:
            if core.startswith(pref) and len(core) > len(pref) + 2:
                cand = core[len(pref):].strip()
                if cand and not is_generic_or_coincidental_name(cand):
                    core = cand
                    changed = True
                    break
        if not changed:
            break

    # Strip trailing generic venue suffixes if remaining core is still distinctive
    for suf in VARIANT_STRIP_SUFFIXES:
        if core.endswith(suf) and len(core) > len(suf) + 2:
            cand = core[:-len(suf)].strip()
            if cand and len(cand.replace(" ", "")) >= 4 and not is_generic_or_coincidental_name(cand):
                core = cand
                break

    if is_generic_or_coincidental_name(core):
        return None, None

    compact = core.replace(" ", "")
    if len(compact) < 4:
        return None, None

    toks = core.split()
    sorted_key = " ".join(sorted(toks)) if len(toks) >= 2 else None
    return compact, sorted_key


def dedupe_brand_variants(database_url: str = DATABASE_URL) -> Dict[str, int]:
    """
    CRM-safe deduplication of duplicate brand variants among clean multi-branch chains (>= 2 branches).
    Preserves all sales_status, sales_notes, assigned_to_user_id, next_follow_up_at, Grab/ShopeeFood,
    Email, Hotline, Social, Company & MST fields via _merge_brand_into.
    """
    from .importer import _recompute_brand_enrichment

    merged_variants = 0
    merged_domains = 0
    deduped_spatial = 0
    affected_winners: set[int] = set()

    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, normalized_name, display_name, branch_count, chain_confidence,
                       phone, website, assigned_to_user_id, sales_status
                FROM brands
                WHERE branch_count >= 2
                  AND chain_confidence NOT IN ('low', 'not_a_chain')
                ORDER BY branch_count DESC, id ASC
                """
            )
            rows = cur.fetchall()

            def _winner_rank(r):
                _bid, norm, _dname, bcnt, conf, phone, web, assigned, sstat = r
                return (
                    1 if conf == "verified" else 0,
                    1 if sstat != "new" else 0,
                    1 if assigned is not None else 0,
                    bcnt,
                    1 if (web and web.strip()) else 0,
                    1 if (phone and phone.strip()) else 0,
                    -len(norm),
                )

            deleted_ids: set[int] = set()

            # Pass 1: Compact core key & sorted token-set permutation merge
            by_compact: Dict[str, List[tuple]] = {}
            by_sorted: Dict[str, List[tuple]] = {}
            for r in rows:
                compact, sorted_k = canonical_variant_keys(r[1])
                if compact:
                    by_compact.setdefault(compact, []).append(r)
                if sorted_k:
                    by_sorted.setdefault(sorted_k, []).append(r)

            for group_map in (by_compact, by_sorted):
                for _key, members in group_map.items():
                    alive = [m for m in members if m[0] not in deleted_ids]
                    if len(alive) < 2:
                        continue
                    alive.sort(key=_winner_rank, reverse=True)
                    winner = alive[0]
                    for loser in alive[1:]:
                        _merge_brand_into(cur, loser[0], winner[0])
                        deleted_ids.add(loser[0])
                        affected_winners.add(winner[0])
                        merged_variants += 1
                        print(
                            f"  ~ MERGED: '{loser[2]}' ({loser[3]}) -> '{winner[2]}' ({winner[3]})",
                            flush=True,
                        )

            # Pass 2: Shared non-aggregator root domain + shared distinctive token (>= 4 chars)
            cur.execute(
                """
                SELECT id, normalized_name, display_name, branch_count, chain_confidence,
                       phone, website, assigned_to_user_id, sales_status
                FROM brands
                WHERE branch_count >= 2
                  AND chain_confidence NOT IN ('low', 'not_a_chain')
                  AND website IS NOT NULL AND website <> ''
                ORDER BY branch_count DESC, id ASC
                """
            )
            by_domain: Dict[str, List[tuple]] = {}
            for r in cur.fetchall():
                dom = _extract_root_domain(r[6] or "")
                if not dom or any(agg in dom for agg in AGGREGATOR_DOMAINS):
                    continue
                by_domain.setdefault(dom, []).append(r)

            for dom, members in by_domain.items():
                if len(members) < 2:
                    continue
                members.sort(key=_winner_rank, reverse=True)
                winner = members[0]
                winner_tokens = {
                    t for t in _meaningful_tokens(winner[1])
                    if len(t) >= 4 and t not in COMMON_PERSON_OR_GENERIC_WORDS
                }
                if not winner_tokens:
                    continue
                for loser in members[1:]:
                    if loser[0] in deleted_ids or loser[0] == winner[0]:
                        continue
                    loser_tokens = _meaningful_tokens(loser[1])
                    if winner_tokens & loser_tokens:
                        _merge_brand_into(cur, loser[0], winner[0])
                        deleted_ids.add(loser[0])
                        affected_winners.add(winner[0])
                        merged_domains += 1
                        print(
                            f"  ~ DOMAIN MERGE ({dom}): '{loser[2]}' ({loser[3]}) -> '{winner[2]}' ({winner[3]})",
                            flush=True,
                        )

            # Pass 3: Spatial dedupe (< 80m) + recompute aggregates on affected merged winners
            if affected_winners:
                winner_ids = sorted(affected_winners - deleted_ids)
                if winner_ids:
                    cur.execute(
                        """
                        SELECT brand_id, merchant_id, source, latitude, longitude, vote_count, phone, website, address
                        FROM branches
                        WHERE brand_id = ANY(%s)
                          AND latitude IS NOT NULL AND longitude IS NOT NULL
                        ORDER BY brand_id
                        """,
                        (winner_ids,),
                    )
                    by_brand: Dict[int, List[tuple]] = {}
                    for row in cur.fetchall():
                        by_brand.setdefault(row[0], []).append(row)
                    removed_mids: List[str] = []
                    for _bid, items in by_brand.items():
                        items.sort(
                            key=lambda x: (SOURCE_PRIORITY.get(x[2], 0), 1 if x[6] else 0, 1 if x[7] else 0, x[5] or 0),
                            reverse=True,
                        )
                        kept: List[tuple] = []
                        for cand in items:
                            dup = False
                            for k in kept:
                                if abs(cand[3] - k[3]) <= 0.001 and abs(cand[4] - k[4]) <= 0.001:
                                    if _haversine_meters(cand[3], cand[4], k[3], k[4]) <= 80.0:
                                        dup = True
                                        break
                            if dup:
                                removed_mids.append(cand[1])
                            else:
                                kept.append(cand)
                    if removed_mids:
                        cur.execute("DELETE FROM branches WHERE merchant_id = ANY(%s)", (removed_mids,))
                        deduped_spatial = len(removed_mids)

                    cur.execute(
                        """
                        UPDATE brands b
                        SET
                            branch_count = agg.branch_count,
                            avg_rating = agg.avg_rating,
                            total_votes = agg.total_votes,
                            cuisines = agg.cuisines,
                            cities = agg.cities,
                            data_sources = agg.data_sources,
                            updated_at = NOW()
                        FROM (
                            SELECT
                                br.brand_id,
                                COUNT(*)::INT AS branch_count,
                                ROUND(AVG(br.rating)::NUMERIC, 2) AS avg_rating,
                                COALESCE(SUM(br.vote_count), 0)::INT AS total_votes,
                                COALESCE(
                                    (SELECT ARRAY_AGG(DISTINCT c ORDER BY c) FROM branches br2, UNNEST(br2.cuisines) AS c WHERE br2.brand_id = br.brand_id),
                                    '{}'::TEXT[]
                                ) AS cuisines,
                                COALESCE(
                                    ARRAY_AGG(DISTINCT br.city ORDER BY br.city) FILTER (WHERE br.city IS NOT NULL AND br.city <> ''),
                                    '{}'::TEXT[]
                                ) AS cities,
                                ARRAY_AGG(DISTINCT br.source ORDER BY br.source) AS data_sources
                            FROM branches br
                            WHERE br.brand_id = ANY(%s)
                            GROUP BY br.brand_id
                        ) agg
                        WHERE b.id = agg.brand_id
                        """,
                        (winner_ids,),
                    )
                    _recompute_brand_enrichment(cur, brand_ids=winner_ids)
        conn.commit()

    return {
        "merged_variants": merged_variants,
        "merged_domains": merged_domains,
        "deduped_spatial": deduped_spatial,
        "winners_updated": len(affected_winners),
    }
