from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import asdict
from pathlib import Path

from dotenv import dotenv_values

from .cleanup import clean_database
from .config import DATABASE_URL, ROOT_DIR
from .geogrid import VIETNAM_CITIES, VIETNAM_REGIONS, generate_grid_cells
from .google_places_connector import (
    CHAIN_KEYWORD_PRESETS,
    PRESET_TEXT_QUERIES,
    fetch_google_place_details,
    fetch_google_places_city,
    fetch_google_places_text,
)


def _resolve_db_url(db_target: str = "local") -> str:
    if db_target == "neon":
        env = dotenv_values(ROOT_DIR / "web" / ".env.local")
        url = env.get("DATABASE_URL_UNPOOLED") or env.get("DATABASE_URL")
        if not url or "localhost" in url:
            raise RuntimeError("Neon DATABASE_URL not found in web/.env.local")
        return url
    return DATABASE_URL
from .importer import (
    enrich_all_brands,
    get_connection,
    import_branches,
    import_json_file,
    init_db,
    query_brand_stats,
)
from .osm_connector import fetch_osm_city
from .delivery_apps_checker import check_delivery_apps_for_brands
from .website_scanner import scan_brand_websites


def cmd_init_db(_args: argparse.Namespace) -> None:
    init_db(DATABASE_URL)
    print("Database schema and B2B migrations applied successfully.")


def cmd_list_cities(_args: argparse.Namespace) -> None:
    print(f"{'Key':<12} {'City':<22} {'Tier':<8} {'Default Grid Cells':>18}")
    print("-" * 64)
    for key, spec in VIETNAM_CITIES.items():
        cells = len(generate_grid_cells(key))
        print(f"{key:<12} {spec.name:<22} {spec.tier_group:<8} {cells:>18}")


def cmd_import(args: argparse.Namespace) -> None:
    target = Path(args.path)
    if not target.exists():
        print(f"Path not found: {target}", file=sys.stderr)
        sys.exit(1)

    files = sorted(target.glob("*.json")) if target.is_dir() else [target]
    if not files:
        print(f"No JSON files found in: {target}", file=sys.stderr)
        sys.exit(1)

    total_upserted = 0
    for f in files:
        res = import_json_file(f, DATABASE_URL)
        total_upserted += res["upserted_branches"]
        print(
            f"Imported {f.name}: {res['upserted_branches']} branches across {res['brands_affected']} brands."
        )
    print(f"Done. Total branches processed: {total_upserted}")


def cmd_fetch_osm(args: argparse.Namespace) -> None:
    import time

    if args.city == "all":
        cities = list(VIETNAM_CITIES.keys())
    elif args.city == "regions":
        cities = list(VIETNAM_REGIONS.keys())
    elif args.city == "vietnam":
        cities = list(VIETNAM_CITIES.keys()) + list(VIETNAM_REGIONS.keys())
    else:
        cities = [c.strip() for c in args.city.split(",") if c.strip()]

    for idx, city_key in enumerate(cities, start=1):
        print(f"[OSM {idx}/{len(cities)}] Fetching F&B outlets for '{city_key}'...", flush=True)
        try:
            branches = fetch_osm_city(city_key, timeout_seconds=args.timeout)
            print(f"[OSM {idx}/{len(cities)}] Retrieved {len(branches)} outlets for '{city_key}'.", flush=True)

            if args.save_dir:
                out_dir = Path(args.save_dir)
                out_dir.mkdir(parents=True, exist_ok=True)
                out_file = out_dir / f"osm_{city_key}.json"
                out_file.write_text(
                    json.dumps([asdict(b) for b in branches], ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                print(f"[OSM] Saved raw dump to {out_file}", flush=True)

            if not args.no_import:
                res = import_branches(branches, source_name=f"osm:{city_key}", database_url=DATABASE_URL)
                print(
                    f"[OSM {idx}/{len(cities)}] Imported {res['upserted_branches']} branches across {res['brands_affected']} brands.",
                    flush=True,
                )
        except Exception as exc:
            print(f"[OSM {idx}/{len(cities)}] ERROR on '{city_key}': {exc}", file=sys.stderr, flush=True)

        if idx < len(cities) and args.delay > 0:
            time.sleep(args.delay)


def cmd_fetch_google(args: argparse.Namespace) -> None:
    db_url = _resolve_db_url(args.db)
    cities = list(VIETNAM_CITIES.keys()) if args.city == "all" else [c.strip() for c in args.city.split(",") if c.strip()]
    keywords = None
    if args.keyword_preset:
        if args.keyword_preset not in CHAIN_KEYWORD_PRESETS:
            print(f"Unknown keyword preset '{args.keyword_preset}'. Available: {', '.join(CHAIN_KEYWORD_PRESETS)}", file=sys.stderr)
            sys.exit(1)
        keywords = CHAIN_KEYWORD_PRESETS[args.keyword_preset]
    elif args.keywords:
        keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]

    for idx, city_key in enumerate(cities, start=1):
        print(
            f"[Google Places {idx}/{len(cities)}] Scanning '{city_key}' (db={args.db}, rankby={args.rankby}, max_cells={args.max_cells}, keywords={len(keywords) if keywords else 0})...",
            flush=True,
        )
        place_types = [t.strip() for t in args.types.split(",") if t.strip()] if args.types else None
        branches = fetch_google_places_city(
            city_key=city_key,
            api_key=args.api_key,
            step_km=args.step_km,
            max_cells=args.max_cells,
            max_depth=args.max_depth,
            mode=args.mode,
            max_pages=args.max_pages,
            place_types=place_types,
            rankby=args.rankby,
            keywords=keywords,
        )
        print(f"[Google Places {idx}/{len(cities)}] Retrieved {len(branches)} unique places for '{city_key}'.", flush=True)

        if args.save_dir:
            out_dir = Path(args.save_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            out_file = out_dir / f"google_places_{city_key}.json"
            out_file.write_text(
                json.dumps([asdict(b) for b in branches], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            print(f"[Google Places] Saved raw dump to {out_file}", flush=True)

        if not args.no_import:
            res = import_branches(
                branches,
                source_name=f"google_places:{city_key}:{args.rankby}",
                database_url=db_url,
            )
            print(
                f"[Google Places {idx}/{len(cities)}] Imported {res['upserted_branches']} branches across {res['brands_affected']} brands into {args.db}.",
                flush=True,
            )


def cmd_fetch_google_text(args: argparse.Namespace) -> None:
    if args.preset:
        if args.preset not in PRESET_TEXT_QUERIES:
            print(f"Unknown preset '{args.preset}'. Available: {', '.join(PRESET_TEXT_QUERIES)}", file=sys.stderr)
            sys.exit(1)
        queries = PRESET_TEXT_QUERIES[args.preset]
    else:
        queries = [q.strip() for q in (args.query or "").split(",") if q.strip()]

    if not queries:
        print("Provide --query or --preset.", file=sys.stderr)
        sys.exit(1)

    branches = fetch_google_places_text(
        queries=queries,
        api_key=args.api_key,
        max_pages=args.max_pages,
    )
    print(f"[Google Text] Retrieved {len(branches)} unique places across {len(queries)} queries.", flush=True)
    res = import_branches(
        branches,
        source_name=f"google_text:{args.preset or queries[0][:30]}",
        database_url=DATABASE_URL,
    )
    print(
        f"[Google Text] Imported {res['upserted_branches']} branches across {res['brands_affected']} brands.",
        flush=True,
    )


def cmd_enrich_google_details(args: argparse.Namespace) -> None:
    """Enrich phone, website, and rating via Place Details ONLY for qualifying chains (>= min_branches)."""
    import time

    db_url = _resolve_db_url(args.db)
    extra_filter = (
        "AND b.cities && ARRAY['TP. Hồ Chí Minh', 'Hà Nội']::TEXT[] AND b.chain_confidence NOT IN ('not_a_chain', 'low')"
        if args.key_hubs
        else ""
    )

    with get_connection(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT b.id, b.display_name, br.merchant_id
                FROM brands b
                JOIN LATERAL (
                    SELECT merchant_id
                    FROM branches
                    WHERE brand_id = b.id AND source = 'google_places'
                    ORDER BY updated_at DESC
                    LIMIT 1
                ) br ON TRUE
                WHERE b.branch_count >= %s
                  AND (b.phone IS NULL OR b.website IS NULL OR b.avg_rating IS NULL)
                  {extra_filter}
                ORDER BY b.branch_count DESC, b.lead_score DESC
                LIMIT %s
                """,
                (args.min_branches, args.max_brands),
            )
            targets = cur.fetchall()

    print(
        f"[Google Details ({args.db})] Enriching {len(targets)} qualifying chains (min_branches={args.min_branches}, key_hubs={args.key_hubs})...",
        flush=True,
    )
    enriched = 0
    for brand_id, display_name, merchant_id in targets:
        try:
            details = fetch_google_place_details(merchant_id, api_key=args.api_key)
            phone = str(details.get("nationalPhoneNumber") or "").strip() or None
            website = str(details.get("websiteUri") or "").strip() or None
            rating = float(details["rating"]) if details.get("rating") is not None else None
            votes = int(details.get("userRatingCount") or 0)

            with get_connection(db_url) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE branches
                        SET
                            phone = COALESCE(%s, phone),
                            website = COALESCE(%s, website),
                            rating = COALESCE(%s, rating),
                            vote_count = GREATEST(%s, vote_count),
                            updated_at = NOW()
                        WHERE merchant_id = %s
                        """,
                        (phone, website, rating, votes, merchant_id),
                    )
                    cur.execute(
                        """
                        UPDATE brands
                        SET
                            phone = COALESCE(%s, phone),
                            website = COALESCE(%s, website),
                            avg_rating = COALESCE(avg_rating, %s),
                            total_votes = GREATEST(total_votes, %s),
                            updated_at = NOW()
                        WHERE id = %s
                        """,
                        (phone, website, rating, votes, brand_id),
                    )
                conn.commit()
            enriched += 1
            print(f"  + {display_name}: phone={phone or '-'} | web={website or '-'} | rating={rating or '-'}", flush=True)
        except Exception as exc:
            print(f"  ! {display_name} ({merchant_id}): {exc}", file=sys.stderr, flush=True)
        time.sleep(0.15)

    enrich_all_brands(db_url)
    print(f"[Google Details ({args.db})] Done. Enriched {enriched}/{len(targets)} chains and recomputed lead scores.", flush=True)


def cmd_enrich_b2b(_args: argparse.Namespace) -> None:
    count = enrich_all_brands(DATABASE_URL)
    print(f"Recomputed B2B tier, ordering status, and lead score for {count} brands.")


def cmd_clean_db(args: argparse.Namespace) -> None:
    db_url = _resolve_db_url(args.db)
    res = clean_database(db_url)
    print(
        f"Cleanup complete ({args.db}): reclustered {res['reclustered_branches']} branches, "
        f"merged {res.get('merged_prefixes', 0)} prefix-chains, "
        f"merged {res.get('merged_domains', 0)} domain-chains, "
        f"deduped {res.get('deduped_spatial', 0)} spatial duplicates (<80m), "
        f"removed {res['removed_foreign']} foreign-script brands, "
        f"removed {res['removed_generic']} generic non-brand names, "
        f"merged {res['merged_aliases']} duplicate aliases, "
        f"recomputed {res['recomputed_brands']} brands."
    )


def cmd_scan_websites(args: argparse.Namespace) -> None:
    db_url = _resolve_db_url(args.db)
    res = scan_brand_websites(
        min_branches=args.min_branches,
        max_brands=args.max_brands,
        workers=args.workers,
        database_url=db_url,
        key_hubs=args.key_hubs,
        only_unscanned=args.only_unscanned,
    )
    print(
        f"Website scan complete ({args.db}, {res['scanned']} sites): "
        f"has_ordering={res['has_ordering']}, "
        f"static_web={res['static_web']}, "
        f"facebook_only={res['facebook_only']}, "
        f"unreachable={res['unreachable']}."
    )


def cmd_check_delivery_apps(args: argparse.Namespace) -> None:
    db_url = _resolve_db_url(args.db)
    res = check_delivery_apps_for_brands(
        min_branches=args.min_branches,
        max_brands=args.max_brands,
        workers=args.workers,
        mode=args.mode,
        key_hubs=args.key_hubs,
        only_unchecked=not args.recheck,
        api_key=args.api_key,
        database_url=db_url,
    )
    print(
        f"[Delivery Apps ({args.db})] Done: checked={res['checked']}, "
        f"on_grabfood={res['on_grabfood']}, on_shopeefood={res['on_shopeefood']}, "
        f"on_both={res['on_both']}, errors={res['errors']}, queries_used={res['queries_used']}."
    )


def cmd_auto_assign_leads(args: argparse.Namespace) -> None:
    db_url = _resolve_db_url(args.db)
    key_hub_filter = (
        "AND cities && ARRAY['TP. Hồ Chí Minh', 'Hà Nội']::TEXT[]"
        if args.key_hubs
        else ""
    )
    with get_connection(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, email FROM users WHERE is_active = TRUE")
            users_by_email = {email.lower(): uid for uid, email in cur.fetchall()}
            tony_id = users_by_email.get("tony@opero.vn")
            vuong_id = users_by_email.get("vuong.tran@opero.vn")
            if not tony_id or not vuong_id:
                raise SystemExit("Users tony@opero.vn and vuong.tran@opero.vn must exist first.")

            # Assign Tier B & C (>15 branches, with phone) to tony@opero.vn
            cur.execute(
                f"""
                UPDATE brands
                SET assigned_to_user_id = %s, updated_at = NOW()
                WHERE id IN (
                    SELECT id FROM brands
                    WHERE assigned_to_user_id IS NULL
                      AND tier IN ('B', 'C')
                      AND phone IS NOT NULL AND phone <> ''
                      AND chain_confidence NOT IN ('not_a_chain', 'low')
                      {key_hub_filter}
                    ORDER BY lead_score DESC, branch_count DESC
                    LIMIT %s
                )
                """,
                (tony_id, args.limit_enterprise),
            )
            tony_assigned = cur.rowcount

            # Assign Tier A (3-15 branches, with phone, prioritizing no-ordering chains) to vuong.tran@opero.vn
            cur.execute(
                f"""
                UPDATE brands
                SET assigned_to_user_id = %s, updated_at = NOW()
                WHERE id IN (
                    SELECT id FROM brands
                    WHERE assigned_to_user_id IS NULL
                      AND tier = 'A'
                      AND phone IS NOT NULL AND phone <> ''
                      AND chain_confidence NOT IN ('not_a_chain', 'low')
                      {key_hub_filter}
                    ORDER BY
                        CASE ordering_status
                            WHEN 'none' THEN 1
                            WHEN 'facebook_only' THEN 2
                            WHEN 'static_web' THEN 3
                            WHEN 'unknown' THEN 4
                            ELSE 5
                        END,
                        lead_score DESC,
                        branch_count DESC
                    LIMIT %s
                )
                """,
                (vuong_id, args.limit_tier_a),
            )
            vuong_assigned = cur.rowcount
        conn.commit()
    print(
        f"[Auto-Assign ({args.db})] Assigned {tony_assigned} Tier B/C chains to tony@opero.vn "
        f"and {vuong_assigned} Tier A chains to vuong.tran@opero.vn."
    )


def cmd_stats(args: argparse.Namespace) -> None:
    rows = query_brand_stats(min_branches=args.min_branches, database_url=DATABASE_URL)
    if not rows:
        print(f"No brands found with >= {args.min_branches} branches.")
        return

    print(f"{'Brand':<30} {'Br':>4} {'Tier':>4} {'Score':>5} {'Ordering':<14} {'Cities'}")
    print("-" * 92)
    for (
        display_name,
        branch_count,
        tier,
        lead_score,
        _avg_rating,
        _total_votes,
        ordering_status,
        _phone,
        _website,
        _cuisines,
        cities,
    ) in rows:
        cities_str = ", ".join(cities or [])
        print(
            f"{display_name[:29]:<30} {branch_count:>4} {tier:>4} {lead_score:>5} {ordering_status:<14} {cities_str}"
        )
    print("-" * 92)
    print(f"Total qualifying brands (>= {args.min_branches} branches): {len(rows)}")


def cmd_export_csv(args: argparse.Namespace) -> None:
    rows = query_brand_stats(min_branches=args.min_branches, database_url=DATABASE_URL)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "Brand",
                "Branch Count",
                "Tier",
                "Lead Score",
                "Avg Rating",
                "Total Votes",
                "Ordering Status",
                "Phone",
                "Website",
                "Cuisines",
                "Cities",
            ]
        )
        for (
            display_name,
            branch_count,
            tier,
            lead_score,
            avg_rating,
            total_votes,
            ordering_status,
            phone,
            website,
            cuisines,
            cities,
        ) in rows:
            writer.writerow(
                [
                    display_name,
                    branch_count,
                    tier,
                    lead_score,
                    f"{avg_rating:.2f}" if avg_rating is not None else "",
                    total_votes,
                    ordering_status,
                    phone or "",
                    website or "",
                    ", ".join(cuisines or []),
                    ", ".join(cities or []),
                ]
            )
    print(f"Exported {len(rows)} brands to {output}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="grabfood-pipeline",
        description="Vietnam F&B B2B Market Mapping & Chain Intelligence Pipeline (Opero Ordering).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init-db", help="Initialize PostgreSQL tables and apply B2B migrations")
    p_init.set_defaults(func=cmd_init_db)

    p_cities = sub.add_parser("list-cities", help="List supported Vietnam cities and geo-grid sizes")
    p_cities.set_defaults(func=cmd_list_cities)

    p_import = sub.add_parser("import", help="Import GrabFood/normalized JSON file or directory")
    p_import.add_argument("path", help="Path to JSON file or directory of JSON files")
    p_import.set_defaults(func=cmd_import)

    p_osm = sub.add_parser("fetch-osm", help="Fetch free F&B data from OpenStreetMap Overpass API")
    p_osm.add_argument(
        "--city",
        required=True,
        help="City/region key, comma-separated list, 'all' (10 cities), 'regions' (8 regions), or 'vietnam' (full country)",
    )
    p_osm.add_argument("--timeout", type=int, default=90)
    p_osm.add_argument("--delay", type=float, default=3.0, help="Polite delay in seconds between Overpass queries")
    p_osm.add_argument("--save-dir", default=None, help="Optional directory to save raw JSON dumps")
    p_osm.add_argument("--no-import", action="store_true", help="Only fetch/save without importing to PostgreSQL")
    p_osm.set_defaults(func=cmd_fetch_osm)

    p_gp = sub.add_parser("fetch-google", help="Fetch F&B data via official Google Places API geo-grid")
    p_gp.add_argument("--city", required=True, help="City or dense district key (e.g. hcm, hcm_q10, hn_caugiay, or 'all')")
    p_gp.add_argument("--api-key", default=None, help="Override GOOGLE_PLACES_API_KEY from .env")
    p_gp.add_argument("--mode", choices=["pro", "full"], default="pro", help="'pro' (5k free/mo) or 'full' (inline phone/web)")
    p_gp.add_argument("--rankby", choices=["prominence", "distance"], default="prominence", help="'distance' sweeps 60 nearest outlets per cell (catches alley & new shops)")
    p_gp.add_argument("--keywords", default=None, help="Comma-separated keywords (e.g. 'bbq,lẩu,sushi,trà sữa')")
    p_gp.add_argument("--keyword-preset", default=None, help="Keyword preset ('fnb_chains' or 'top_chains')")
    p_gp.add_argument("--step-km", type=float, default=None, help="Initial grid cell step in km")
    p_gp.add_argument("--max-cells", type=int, default=40, help="Max API requests to make per city (budget cap)")
    p_gp.add_argument("--max-depth", type=int, default=2, help="Max quadtree subdivision depth (for prominence mode)")
    p_gp.add_argument("--max-pages", type=int, default=3, help="Max pages per cell/type via next_page_token (up to 3 = 60 results)")
    p_gp.add_argument("--types", default=None, help="Comma-separated place types (e.g. restaurant,cafe,bakery,meal_takeaway,meal_delivery,bar)")
    p_gp.add_argument("--db", choices=["local", "neon"], default="local", help="Target database ('local' or 'neon' live Production)")
    p_gp.add_argument("--save-dir", default=None, help="Optional directory to save raw JSON dumps")
    p_gp.add_argument("--no-import", action="store_true", help="Only fetch/save without importing to PostgreSQL")
    p_gp.set_defaults(func=cmd_fetch_google)

    p_gtext = sub.add_parser("fetch-google-text", help="Search Google Places by text query or preset (catches chains without type=cafe)")
    p_gtext.add_argument("--query", default=None, help="Comma-separated queries (e.g. 'Sense Tea Hồ Chí Minh')")
    p_gtext.add_argument("--preset", default=None, help="Preset query pack (e.g. 'hcm_hanoi_chains')")
    p_gtext.add_argument("--max-pages", type=int, default=3)
    p_gtext.add_argument("--api-key", default=None)
    p_gtext.set_defaults(func=cmd_fetch_google_text)

    p_gdet = sub.add_parser("enrich-google-details", help="Enrich phone/website/rating ONLY for qualifying chains (>= 3 branches)")
    p_gdet.add_argument("--min-branches", type=int, default=3)
    p_gdet.add_argument("--max-brands", type=int, default=150)
    p_gdet.add_argument("--db", choices=["local", "neon"], default="local", help="Target database ('local' or 'neon')")
    p_gdet.add_argument("--key-hubs", action="store_true", help="Only enrich clean chains in TP.HCM & Ha Noi")
    p_gdet.add_argument("--api-key", default=None)
    p_gdet.set_defaults(func=cmd_enrich_google_details)

    p_enrich = sub.add_parser("enrich-b2b", help="Recompute Tier A/B/C/S2/S1, Ordering Status, and Lead Score")
    p_enrich.set_defaults(func=cmd_enrich_b2b)

    p_clean = sub.add_parser("clean-db", help="Remove generic/foreign noise, merge duplicate aliases, and recompute metrics")
    p_clean.add_argument("--db", choices=["local", "neon"], default="local", help="Target database ('local' or 'neon')")
    p_clean.set_defaults(func=cmd_clean_db)

    p_scan = sub.add_parser("scan-websites", help="Scan brand websites to detect ordering capability & competitor platforms")
    p_scan.add_argument("--min-branches", type=int, default=3)
    p_scan.add_argument("--max-brands", type=int, default=300)
    p_scan.add_argument("--workers", type=int, default=12)
    p_scan.add_argument("--db", choices=["local", "neon"], default="local", help="Target database ('local' or 'neon')")
    p_scan.add_argument("--key-hubs", action="store_true", help="Only scan clean chains in TP.HCM & Ha Noi")
    p_scan.add_argument("--only-unscanned", action="store_true", help="Only scan websites where tech_stack is empty")
    p_scan.set_defaults(func=cmd_scan_websites)

    p_deliv = sub.add_parser(
        "check-delivery-apps",
        help="Check GrabFood & ShopeeFood presence via Serper Google Search API",
    )
    p_deliv.add_argument("--min-branches", type=int, default=3)
    p_deliv.add_argument("--max-brands", type=int, default=200)
    p_deliv.add_argument("--workers", type=int, default=8)
    p_deliv.add_argument(
        "--mode",
        choices=["dual", "single"],
        default="dual",
        help="'dual' (2 queries/brand, max accuracy) or 'single' (1 query/brand, 2x coverage)",
    )
    p_deliv.add_argument("--db", choices=["local", "neon"], default="local", help="Target database ('local' or 'neon')")
    p_deliv.add_argument("--key-hubs", action="store_true", help="Only check clean chains in TP.HCM & Ha Noi")
    p_deliv.add_argument("--recheck", action="store_true", help="Re-check brands that already have delivery_checked_at")
    p_deliv.add_argument("--api-key", default=None, help="Override SERPER_API_KEY from .env")
    p_deliv.set_defaults(func=cmd_check_delivery_apps)

    p_assign = sub.add_parser("auto-assign-leads", help="Auto-assign top unassigned HCM/HN chains with phone to sales reps")
    p_assign.add_argument("--db", choices=["local", "neon"], default="local", help="Target database ('local' or 'neon')")
    p_assign.add_argument("--key-hubs", action="store_true", help="Only assign chains in TP.HCM & Ha Noi")
    p_assign.add_argument("--limit-enterprise", type=int, default=60, help="Max Tier B/C leads to assign to tony@opero.vn")
    p_assign.add_argument("--limit-tier-a", type=int, default=120, help="Max Tier A leads to assign to vuong.tran@opero.vn")
    p_assign.set_defaults(func=cmd_auto_assign_leads)

    p_stats = sub.add_parser("stats", help="Show brands with at least N branches (default 3, i.e. Tier A+)")
    p_stats.add_argument("--min-branches", type=int, default=3)
    p_stats.set_defaults(func=cmd_stats)

    p_export = sub.add_parser("export-csv", help="Export qualifying brands to CSV")
    p_export.add_argument("output", help="Output CSV file path")
    p_export.add_argument("--min-branches", type=int, default=3)
    p_export.set_defaults(func=cmd_export_csv)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
