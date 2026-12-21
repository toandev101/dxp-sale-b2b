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
            phone = COALESCE(dst.phone, src.phone),
            website = COALESCE(dst.website, src.website),
            sales_notes = COALESCE(dst.sales_notes, src.sales_notes),
            tech_stack = COALESCE(dst.tech_stack, src.tech_stack),
            chain_confidence = CASE
                WHEN dst.chain_confidence = 'verified' OR src.chain_confidence = 'verified' THEN 'verified'
                ELSE dst.chain_confidence
            END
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
