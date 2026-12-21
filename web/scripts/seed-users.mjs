import crypto from "crypto";
import { Pool } from "pg";

function hashPassword(pw) {
  const salt = crypto.randomBytes(16).toString("hex");
  const derived = crypto.scryptSync(pw, salt, 64).toString("hex");
  return `${salt}:${derived}`;
}

const connectionString =
  process.env.DATABASE_URL ||
  "postgresql://grabfood:grabfood_secret@localhost:5432/grabfood_b2b";

const isLocalhost =
  connectionString.includes("localhost") || connectionString.includes("127.0.0.1");

const pool = new Pool({
  connectionString,
  ssl: isLocalhost ? false : { rejectUnauthorized: false },
});

const users = [
  ["tony@opero.vn", "Tony (Admin)", "123.vietnam", "admin"],
  ["vuong.tran@opero.vn", "Vương Trần", "123.vietnam", "sale"],
];

for (const [email, name, pw, role] of users) {
  const hash = hashPassword(pw);
  await pool.query(
    `INSERT INTO users (email, full_name, password_hash, role)
     VALUES ($1, $2, $3, $4)
     ON CONFLICT (email)
     DO UPDATE SET
       full_name = EXCLUDED.full_name,
       password_hash = EXCLUDED.password_hash,
       role = EXCLUDED.role,
       is_active = TRUE,
       updated_at = NOW()`,
    [email, name, hash, role]
  );
}

const res = await pool.query(
  "SELECT id, email, full_name, role, is_active FROM users ORDER BY id"
);
console.log("SEEDED_USERS:", res.rows);
await pool.end();
