from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://grabfood:grabfood_secret@localhost:5432/grabfood_b2b",
)
GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_PLACES_API_KEY", "").strip()
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "").strip()
SCHEMA_PATH = ROOT_DIR / "db" / "schema.sql"
MIGRATIONS_DIR = ROOT_DIR / "db" / "migrations"
