from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import psycopg
from psycopg.types.json import Jsonb

from .config import DATABASE_URL, MIGRATIONS_DIR, SCHEMA_PATH
from .enrichment import (
    classify_chain_confidence,
    classify_ordering_status,
    classify_tier,
    compute_lead_score,
)
from .normalizer import NormalizedBranch, normalize_payload


def get_connection(database_url: str = DATABASE_URL) -> psycopg.Connection:
    return psycopg.connect(database_url)


def init_db(
    database_url: str = DATABASE_URL,
    schema_path: Path = SCHEMA_PATH,
    migrations_dir: Path = MIGRATIONS_DIR,
) -> None:
    sql = schema_path.read_text(encoding="utf-8")
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            if migrations_dir.exists():
                for mig in sorted(migrations_dir.glob("*.sql")):
                    cur.execute(mig.read_text(encoding="utf-8"))
        conn.commit()


def _recompute_brand_enrichment(
    cur: psycopg.Cursor,
    brand_ids: Optional[List[int]] = None,
) -> int:
    if brand_ids is not None:
        if not brand_ids:
            return 0
        cur.execute(
            """
            SELECT
                b.id, b.normalized_name, b.branch_count, b.avg_rating::FLOAT, b.total_votes,
                b.website, b.phone, b.ordering_status, b.tech_stack, b.chain_confidence,
                COALESCE(b.on_grabfood, FALSE) OR COALESCE(b.on_shopeefood, FALSE),
                COALESCE(st.structured_branches, 0),
                COALESCE(st.shared_contact, FALSE),
                COALESCE(st.zero_vote_ratio, 0.0)
            FROM brands b
            LEFT JOIN (
                SELECT
                    brand_id,
                    COUNT(*) FILTER (WHERE branch_name IS NOT NULL OR chain_name IS NOT NULL)::INT AS structured_branches,
                    (
                        (COUNT(phone) FILTER (WHERE phone IS NOT NULL AND phone <> '') >= 2
                         AND COUNT(DISTINCT phone) FILTER (WHERE phone IS NOT NULL AND phone <> '') < COUNT(phone) FILTER (WHERE phone IS NOT NULL AND phone <> ''))
                        OR
                        (COUNT(website) FILTER (WHERE website IS NOT NULL AND website <> '') >= 2
                         AND COUNT(DISTINCT website) FILTER (WHERE website IS NOT NULL AND website <> '') < COUNT(website) FILTER (WHERE website IS NOT NULL AND website <> ''))
                    ) AS shared_contact,
                    (COUNT(*) FILTER (WHERE COALESCE(vote_count, 0) = 0)::FLOAT / GREATEST(COUNT(*), 1)) AS zero_vote_ratio
                FROM branches
                WHERE brand_id = ANY(%s)
                GROUP BY brand_id
            ) st ON st.brand_id = b.id
            WHERE b.id = ANY(%s)
            """,
            (brand_ids, brand_ids),
        )
    else:
        cur.execute(
            """
            SELECT
                b.id, b.normalized_name, b.branch_count, b.avg_rating::FLOAT, b.total_votes,
                b.website, b.phone, b.ordering_status, b.tech_stack, b.chain_confidence,
                COALESCE(b.on_grabfood, FALSE) OR COALESCE(b.on_shopeefood, FALSE),
                COALESCE(st.structured_branches, 0),
                COALESCE(st.shared_contact, FALSE),
                COALESCE(st.zero_vote_ratio, 0.0)
            FROM brands b
            LEFT JOIN (
                SELECT
                    brand_id,
                    COUNT(*) FILTER (WHERE branch_name IS NOT NULL OR chain_name IS NOT NULL)::INT AS structured_branches,
                    (
                        (COUNT(phone) FILTER (WHERE phone IS NOT NULL AND phone <> '') >= 2
                         AND COUNT(DISTINCT phone) FILTER (WHERE phone IS NOT NULL AND phone <> '') < COUNT(phone) FILTER (WHERE phone IS NOT NULL AND phone <> ''))
                        OR
                        (COUNT(website) FILTER (WHERE website IS NOT NULL AND website <> '') >= 2
                         AND COUNT(DISTINCT website) FILTER (WHERE website IS NOT NULL AND website <> '') < COUNT(website) FILTER (WHERE website IS NOT NULL AND website <> ''))
                    ) AS shared_contact,
                    (COUNT(*) FILTER (WHERE COALESCE(vote_count, 0) = 0)::FLOAT / GREATEST(COUNT(*), 1)) AS zero_vote_ratio
                FROM branches
                GROUP BY brand_id
            ) st ON st.brand_id = b.id
            """
        )

    from .cleanup import is_generic_or_coincidental_name

    rows = cur.fetchall()
    update_batch = []
    for (
        brand_id, normalized_name, branch_count, avg_rating, total_votes,
        website, phone, existing_ordering, tech_stack, existing_conf, on_delivery_apps,
        structured_branches, shared_contact, zero_vote_ratio
    ) in rows:
        tier = classify_tier(branch_count)
        ordering_status = (
            existing_ordering
            if (tech_stack and existing_ordering and existing_ordering != "unknown")
            else classify_ordering_status(website)
        )
        confidence = classify_chain_confidence(
            normalized_name=normalized_name,
            branch_count=branch_count,
            structured_branches=structured_branches,
            shared_contact=bool(shared_contact),
            website=website,
            existing_confidence=existing_conf,
            zero_vote_ratio=float(zero_vote_ratio or 0.0),
        )
        if existing_conf not in ("verified", "not_a_chain") and (
            is_generic_or_coincidental_name(normalized_name, website)
            or normalized_name.startswith(("karaoke", "sieu thi"))
            or normalized_name in ("tram sac", "tiec cuoi", "breakfast", "can tho")
        ):
            confidence = "low"
        lead_score = compute_lead_score(
            branch_count=branch_count,
            tier=tier,
            ordering_status=ordering_status,
            phone=phone,
            avg_rating=avg_rating,
            total_votes=total_votes or 0,
            on_delivery_apps=bool(on_delivery_apps),
        )
        update_batch.append((tier, ordering_status, confidence, lead_score, brand_id))

    if update_batch:
        cur.executemany(
            """
            UPDATE brands
            SET tier = %s,
                ordering_status = %s,
                chain_confidence = %s,
                lead_score = %s,
                updated_at = NOW()
            WHERE id = %s
            """,
            update_batch,
        )
    return len(rows)


def enrich_all_brands(database_url: str = DATABASE_URL) -> int:
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            # Ensure data_sources, phone, website are aggregated from branches
            cur.execute(
                """
                UPDATE brands b
                SET
                    data_sources = COALESCE(agg.sources, '{}'::TEXT[]),
                    phone = COALESCE(b.phone, agg.phone),
                    website = COALESCE(b.website, agg.website)
                FROM (
                    SELECT
                        brand_id,
                        ARRAY_AGG(DISTINCT source ORDER BY source) AS sources,
                        MAX(phone) FILTER (WHERE phone IS NOT NULL AND phone <> '') AS phone,
                        MAX(website) FILTER (WHERE website IS NOT NULL AND website <> '') AS website
                    FROM branches
                    GROUP BY brand_id
                ) AS agg
                WHERE b.id = agg.brand_id
                """
            )
            updated = _recompute_brand_enrichment(cur, brand_ids=None)
        conn.commit()
    return updated


def import_branches(
    branches: List[NormalizedBranch],
    source_name: str,
    database_url: str = DATABASE_URL,
) -> Dict[str, int]:
    if not branches:
        return {"total_records": 0, "upserted_branches": 0, "brands_affected": 0}

    affected_brand_ids = set()

    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            # 1. Batch upsert unique brands first (fast over remote Neon)
            unique_brands: Dict[str, str] = {}
            for branch in branches:
                unique_brands.setdefault(branch.brand_normalized_name, branch.brand_display_name)

            cur.executemany(
                """
                INSERT INTO brands (normalized_name, display_name)
                VALUES (%s, %s)
                ON CONFLICT (normalized_name)
                DO UPDATE SET updated_at = NOW()
                """,
                list(unique_brands.items()),
            )

            cur.execute(
                "SELECT normalized_name, id FROM brands WHERE normalized_name = ANY(%s)",
                (list(unique_brands.keys()),),
            )
            brand_cache: Dict[str, int] = dict(cur.fetchall())
            affected_brand_ids = set(brand_cache.values())

            # 2. Batch upsert branches using psycopg3 pipelined executemany
            branch_rows = [
                (
                    branch.merchant_id,
                    brand_cache[branch.brand_normalized_name],
                    branch.source,
                    branch.full_name,
                    branch.chain_name,
                    branch.branch_name,
                    branch.address,
                    branch.city,
                    branch.city_id,
                    branch.latitude,
                    branch.longitude,
                    branch.rating,
                    branch.vote_count,
                    branch.cuisines,
                    branch.phone,
                    branch.website,
                    branch.photo_url,
                    branch.grab_url,
                    Jsonb(branch.raw_payload),
                )
                for branch in branches
                if branch.brand_normalized_name in brand_cache
            ]

            cur.executemany(
                """
                INSERT INTO branches (
                    merchant_id, brand_id, source, full_name, chain_name, branch_name,
                    address, city, city_id, latitude, longitude,
                    rating, vote_count, cuisines, phone, website, photo_url, grab_url, raw_payload,
                    updated_at
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s,
                    NOW()
                )
                ON CONFLICT (merchant_id)
                DO UPDATE SET
                    brand_id = EXCLUDED.brand_id,
                    source = EXCLUDED.source,
                    full_name = EXCLUDED.full_name,
                    chain_name = COALESCE(EXCLUDED.chain_name, branches.chain_name),
                    branch_name = COALESCE(EXCLUDED.branch_name, branches.branch_name),
                    address = COALESCE(EXCLUDED.address, branches.address),
                    city = CASE
                        WHEN branches.city_id IS NOT NULL AND branches.city_id < 100
                             AND (EXCLUDED.city_id IS NULL OR EXCLUDED.city_id >= 100)
                        THEN branches.city
                        ELSE COALESCE(EXCLUDED.city, branches.city)
                    END,
                    city_id = CASE
                        WHEN branches.city_id IS NOT NULL AND branches.city_id < 100
                             AND (EXCLUDED.city_id IS NULL OR EXCLUDED.city_id >= 100)
                        THEN branches.city_id
                        ELSE COALESCE(EXCLUDED.city_id, branches.city_id)
                    END,
                    latitude = COALESCE(EXCLUDED.latitude, branches.latitude),
                    longitude = COALESCE(EXCLUDED.longitude, branches.longitude),
                    rating = COALESCE(EXCLUDED.rating, branches.rating),
                    vote_count = GREATEST(EXCLUDED.vote_count, branches.vote_count),
                    cuisines = CASE
                        WHEN cardinality(EXCLUDED.cuisines) > 0 THEN EXCLUDED.cuisines
                        ELSE branches.cuisines
                    END,
                    phone = COALESCE(EXCLUDED.phone, branches.phone),
                    website = COALESCE(EXCLUDED.website, branches.website),
                    photo_url = COALESCE(EXCLUDED.photo_url, branches.photo_url),
                    grab_url = COALESCE(EXCLUDED.grab_url, branches.grab_url),
                    raw_payload = EXCLUDED.raw_payload,
                    updated_at = NOW()
                """,
                branch_rows,
            )

            affected_list = list(affected_brand_ids)

            # Recompute aggregate metrics on all affected brands
            cur.execute(
                """
                UPDATE brands b
                SET
                    branch_count = agg.branch_count,
                    avg_rating = agg.avg_rating,
                    total_votes = agg.total_votes,
                    cuisines = agg.cuisines,
                    cities = agg.cities,
                    sample_photo_url = agg.sample_photo_url,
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
                        MAX(br.photo_url) FILTER (WHERE br.photo_url IS NOT NULL) AS sample_photo_url,
                        ARRAY_AGG(DISTINCT br.source ORDER BY br.source) AS data_sources,
                        MAX(br.phone) FILTER (WHERE br.phone IS NOT NULL AND br.phone <> '') AS phone,
                        MAX(br.website) FILTER (WHERE br.website IS NOT NULL AND br.website <> '') AS website
                    FROM branches br
                    WHERE br.brand_id = ANY(%s)
                    GROUP BY br.brand_id
                ) AS agg
                WHERE b.id = agg.brand_id
                """,
                (affected_list,),
            )

            _recompute_brand_enrichment(cur, brand_ids=affected_list)

            cur.execute(
                """
                INSERT INTO import_runs (source_name, total_records, upserted_branches, brands_affected)
                VALUES (%s, %s, %s, %s)
                """,
                (source_name, len(branches), len(branches), len(affected_list)),
            )

        conn.commit()

    return {
        "total_records": len(branches),
        "upserted_branches": len(branches),
        "brands_affected": len(affected_brand_ids),
    }


def import_json_file(file_path: Path, database_url: str = DATABASE_URL) -> Dict[str, int]:
    payload = json.loads(file_path.read_text(encoding="utf-8"))
    branches = normalize_payload(payload)
    return import_branches(branches, source_name=file_path.name, database_url=database_url)


def query_brand_stats(
    min_branches: int = 4,
    database_url: str = DATABASE_URL,
) -> List[Tuple[Any, ...]]:
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    display_name, branch_count, tier, lead_score,
                    avg_rating, total_votes, ordering_status, phone, website, cuisines, cities
                FROM brands
                WHERE branch_count >= %s
                ORDER BY branch_count DESC, lead_score DESC, display_name ASC
                """,
                (min_branches,),
            )
            return cur.fetchall()
