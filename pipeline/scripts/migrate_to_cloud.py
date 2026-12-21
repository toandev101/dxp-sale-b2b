"""
Migrate all local PostgreSQL data (brands, branches, import_runs) to a Cloud PostgreSQL
(Neon / Supabase / Vercel Postgres) using fast binary/text COPY streaming.

Usage:
  pipeline/.venv/bin/python pipeline/scripts/migrate_to_cloud.py "<CLOUD_DATABASE_URL>"
"""
from __future__ import annotations

import sys
from pathlib import Path

import psycopg

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from pipeline.src.config import DATABASE_URL, MIGRATIONS_DIR, SCHEMA_PATH


def init_target_schema(target_url: str) -> None:
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with psycopg.connect(target_url) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            if MIGRATIONS_DIR.exists():
                for mig in sorted(MIGRATIONS_DIR.glob("*.sql")):
                    cur.execute(mig.read_text(encoding="utf-8"))
        conn.commit()
    print("[1/3] Target schema initialized.", flush=True)


def copy_table(
    src_conn: psycopg.Connection,
    dst_conn: psycopg.Connection,
    table: str,
    columns: list[str],
) -> int:
    col_sql = ", ".join(columns)
    with src_conn.cursor() as src_cur, dst_conn.cursor() as dst_cur:
        with src_cur.copy(f"COPY {table} ({col_sql}) TO STDOUT") as copy_out:
            with dst_cur.copy(f"COPY {table} ({col_sql}) FROM STDIN") as copy_in:
                for chunk in copy_out:
                    copy_in.write(chunk)
        dst_cur.execute(f"SELECT COUNT(*) FROM {table}")
        return dst_cur.fetchone()[0]


def migrate(source_url: str, target_url: str, keep_target_users: bool = True) -> None:
    init_target_schema(target_url)

    with psycopg.connect(source_url) as src, psycopg.connect(target_url) as dst:
        with dst.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM users")
            existing_target_users = cur.fetchone()[0]
            if keep_target_users and existing_target_users > 0:
                cur.execute("TRUNCATE TABLE branches, brands, import_runs RESTART IDENTITY CASCADE")
            else:
                cur.execute("TRUNCATE TABLE branches, brands, import_runs, users RESTART IDENTITY CASCADE")
        dst.commit()

        brand_cols = [
            "id", "normalized_name", "display_name", "branch_count", "avg_rating",
            "total_votes", "cuisines", "cities", "sample_photo_url", "tier",
            "lead_score", "website", "phone", "ordering_status", "tech_stack",
            "chain_confidence", "sales_status", "sales_notes", "data_sources",
            "created_at", "updated_at",
        ]
        branch_cols = [
            "merchant_id", "brand_id", "source", "full_name", "chain_name",
            "branch_name", "address", "city", "city_id", "latitude", "longitude",
            "rating", "vote_count", "cuisines", "phone", "website", "photo_url",
            "grab_url", "raw_payload", "created_at", "updated_at",
        ]
        run_cols = [
            "id", "source_name", "total_records", "upserted_branches",
            "brands_affected", "created_at",
        ]
        user_cols = [
            "id", "email", "full_name", "password_hash", "role",
            "is_active", "created_at", "updated_at",
        ]

        n_brands = copy_table(src, dst, "brands", brand_cols)
        print(f"[2/3] Migrated {n_brands} brands.", flush=True)
        n_branches = copy_table(src, dst, "branches", branch_cols)
        print(f"[2/3] Migrated {n_branches} branches.", flush=True)
        n_runs = copy_table(src, dst, "import_runs", run_cols)
        if keep_target_users and existing_target_users > 0:
            n_users = existing_target_users
            print(f"[2/3] Preserved {n_users} existing users on target DB.", flush=True)
        else:
            n_users = copy_table(src, dst, "users", user_cols)

        # Reset sequences so future inserts work cleanly
        with dst.cursor() as cur:
            cur.execute("SELECT setval('brands_id_seq', COALESCE((SELECT MAX(id) FROM brands), 1))")
            cur.execute("SELECT setval('import_runs_id_seq', COALESCE((SELECT MAX(id) FROM import_runs), 1))")
            cur.execute("SELECT setval('users_id_seq', COALESCE((SELECT MAX(id) FROM users), 1))")
        dst.commit()
        print(f"[3/3] Done! Migrated {n_brands} brands, {n_branches} branches, {n_runs} import_runs, {n_users} users.", flush=True)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python pipeline/scripts/migrate_to_cloud.py '<TARGET_DATABASE_URL>'", file=sys.stderr)
        sys.exit(1)
    migrate(DATABASE_URL, sys.argv[1])
