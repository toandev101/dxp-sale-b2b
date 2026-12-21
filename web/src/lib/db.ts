import { Pool } from "pg";

const globalForPg = globalThis as unknown as { pgPool?: Pool };

const connectionString =
  process.env.DATABASE_URL ||
  "postgresql://grabfood:grabfood_secret@localhost:5432/grabfood_b2b";

const isLocalhost =
  connectionString.includes("localhost") || connectionString.includes("127.0.0.1");

export const pool =
  globalForPg.pgPool ??
  new Pool({
    connectionString,
    ssl: isLocalhost ? false : { rejectUnauthorized: false },
    max: 10,
  });

if (process.env.NODE_ENV !== "production") {
  globalForPg.pgPool = pool;
}
