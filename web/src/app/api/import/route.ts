import { NextRequest, NextResponse } from "next/server";
import { pool } from "@/lib/db";
import { normalizeGrabPayload } from "@/lib/normalizer";

export async function POST(request: NextRequest) {
  const client = await pool.connect();
  try {
    const body = await request.json();
    const payload = body && typeof body === "object" && "payload" in body ? body.payload : body;
    const sourceName =
      body && typeof body === "object" && typeof body.sourceName === "string"
        ? body.sourceName
        : "dashboard-upload.json";

    const branches = normalizeGrabPayload(payload);
    if (branches.length === 0) {
      return NextResponse.json(
        { error: "Không tìm thấy nhà hàng hợp lệ trong file JSON." },
        { status: 400 }
      );
    }

    await client.query("BEGIN");
    const brandCache = new Map<string, number>();
    const affectedBrandIds = new Set<number>();

    for (const branch of branches) {
      let brandId = brandCache.get(branch.brand_normalized_name);
      if (brandId === undefined) {
        const res = await client.query<{ id: number }>(
          `
          INSERT INTO brands (normalized_name, display_name)
          VALUES ($1, $2)
          ON CONFLICT (normalized_name)
          DO UPDATE SET updated_at = NOW()
          RETURNING id
          `,
          [branch.brand_normalized_name, branch.brand_display_name]
        );
        brandId = res.rows[0].id;
        brandCache.set(branch.brand_normalized_name, brandId);
      }

      affectedBrandIds.add(brandId);

      await client.query(
        `
        INSERT INTO branches (
          merchant_id, brand_id, full_name, chain_name, branch_name,
          address, city, city_id, latitude, longitude,
          rating, vote_count, cuisines, photo_url, grab_url, raw_payload, updated_at
        )
        VALUES (
          $1, $2, $3, $4, $5,
          $6, $7, $8, $9, $10,
          $11, $12, $13, $14, $15, $16::jsonb, NOW()
        )
        ON CONFLICT (merchant_id)
        DO UPDATE SET
          brand_id = EXCLUDED.brand_id,
          full_name = EXCLUDED.full_name,
          chain_name = COALESCE(EXCLUDED.chain_name, branches.chain_name),
          branch_name = COALESCE(EXCLUDED.branch_name, branches.branch_name),
          address = COALESCE(EXCLUDED.address, branches.address),
          city = COALESCE(EXCLUDED.city, branches.city),
          city_id = COALESCE(EXCLUDED.city_id, branches.city_id),
          latitude = COALESCE(EXCLUDED.latitude, branches.latitude),
          longitude = COALESCE(EXCLUDED.longitude, branches.longitude),
          rating = COALESCE(EXCLUDED.rating, branches.rating),
          vote_count = GREATEST(EXCLUDED.vote_count, branches.vote_count),
          cuisines = CASE
            WHEN cardinality(EXCLUDED.cuisines) > 0 THEN EXCLUDED.cuisines
            ELSE branches.cuisines
          END,
          photo_url = COALESCE(EXCLUDED.photo_url, branches.photo_url),
          grab_url = COALESCE(EXCLUDED.grab_url, branches.grab_url),
          raw_payload = EXCLUDED.raw_payload,
          updated_at = NOW()
        `,
        [
          branch.merchant_id,
          brandId,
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
          branch.photo_url,
          branch.grab_url,
          JSON.stringify(branch.raw_payload),
        ]
      );
    }

    const ids = Array.from(affectedBrandIds);
    await client.query(
      `
      UPDATE brands b
      SET
        branch_count = agg.branch_count,
        avg_rating = agg.avg_rating,
        total_votes = agg.total_votes,
        cuisines = agg.cuisines,
        cities = agg.cities,
        sample_photo_url = agg.sample_photo_url,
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
          MAX(br.photo_url) FILTER (WHERE br.photo_url IS NOT NULL) AS sample_photo_url
        FROM branches br
        WHERE br.brand_id = ANY($1::INT[])
        GROUP BY br.brand_id
      ) AS agg
      WHERE b.id = agg.brand_id
      `,
      [ids]
    );

    await client.query(
      `
      INSERT INTO import_runs (source_name, total_records, upserted_branches, brands_affected)
      VALUES ($1, $2, $3, $4)
      `,
      [sourceName, branches.length, branches.length, ids.length]
    );

    await client.query("COMMIT");

    return NextResponse.json({
      upsertedBranches: branches.length,
      brandsAffected: ids.length,
    });
  } catch (err) {
    await client.query("ROLLBACK");
    console.error("POST /api/import error:", err);
    return NextResponse.json(
      {
        error: "Import thất bại",
        details: err instanceof Error ? err.message : String(err),
      },
      { status: 500 }
    );
  } finally {
    client.release();
  }
}
