import { NextRequest, NextResponse } from "next/server";
import { pool } from "@/lib/db";

const ALLOWED_SORT_FIELDS: Record<string, string> = {
  branch_count: "branch_count",
  lead_score: "lead_score",
  avg_rating: "avg_rating",
  total_votes: "total_votes",
  display_name: "display_name",
};

const TIER_LABELS: Record<string, string> = {
  A: "Tier A (3–15 CN • Ưu tiên)",
  B: "Tier B (16–50 CN)",
  C: "Tier C (> 50 CN)",
  S2: "2 Cửa hàng",
  S1: "1 Cửa hàng",
};

export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const q = (searchParams.get("q") || "").trim();
    const minBranchesParam = Number(searchParams.get("minBranches") ?? "3");
    const minBranches = Number.isFinite(minBranchesParam) && minBranchesParam >= 1 ? minBranchesParam : 3;
    const city = (searchParams.get("city") || "").trim();
    const cuisine = (searchParams.get("cuisine") || "").trim();
    const tier = (searchParams.get("tier") || "").trim();
    const salesStatus = (searchParams.get("salesStatus") || "").trim();
    const confidence = (searchParams.get("confidence") || "active").trim();
    const sortByKey = searchParams.get("sortBy") || "branch_count";
    const sortBy = ALLOWED_SORT_FIELDS[sortByKey] || "branch_count";
    const sortDir = searchParams.get("sortDir") === "asc" ? "ASC" : "DESC";

    const conditions: string[] = ["branch_count >= $1"];
    const values: unknown[] = [minBranches];
    let idx = 2;

    if (q) {
      conditions.push(
        `(display_name ILIKE $${idx} OR normalized_name ILIKE $${idx} OR COALESCE(phone, '') ILIKE $${idx} OR COALESCE(website, '') ILIKE $${idx} OR array_to_string(cuisines, ' ') ILIKE $${idx} OR array_to_string(cities, ' ') ILIKE $${idx})`
      );
      values.push(`%${q}%`);
      idx++;
    }

    if (city === "KEY_HUBS") {
      conditions.push(`cities && ARRAY['TP. Hồ Chí Minh', 'Hà Nội']::TEXT[]`);
    } else if (city) {
      conditions.push(`$${idx} = ANY(cities)`);
      values.push(city);
      idx++;
    }

    if (cuisine) {
      conditions.push(`$${idx} = ANY(cuisines)`);
      values.push(cuisine);
      idx++;
    }

    if (tier) {
      conditions.push(`tier = $${idx}`);
      values.push(tier);
      idx++;
    }

    if (salesStatus) {
      conditions.push(`sales_status = $${idx}`);
      values.push(salesStatus);
      idx++;
    }

    if (confidence === "high_only") {
      conditions.push(`chain_confidence IN ('verified', 'high')`);
    } else if (confidence === "active") {
      conditions.push(`chain_confidence NOT IN ('not_a_chain', 'low')`);
    } else if (confidence === "low") {
      conditions.push(`chain_confidence = 'low'`);
    } else if (confidence === "not_a_chain") {
      conditions.push(`chain_confidence = 'not_a_chain'`);
    } else if (confidence === "verified") {
      conditions.push(`chain_confidence = 'verified'`);
    }

    const whereClause = `WHERE ${conditions.join(" AND ")}`;

    const [brandsRes, summaryRes, filtersRes, byCityRes, byTierRes, byCuisineRes] =
      await Promise.all([
        pool.query(
          `
          SELECT
            id,
            normalized_name,
            display_name,
            branch_count,
            avg_rating::FLOAT AS avg_rating,
            total_votes,
            cuisines,
            cities,
            sample_photo_url,
            tier,
            lead_score,
            website,
            phone,
            ordering_status,
            tech_stack,
            chain_confidence,
            sales_status,
            sales_notes,
            data_sources,
            updated_at
          FROM brands
          ${whereClause}
          ORDER BY ${sortBy} ${sortDir} NULLS LAST, lead_score DESC, total_votes DESC, display_name ASC
          LIMIT 500
          `,
          values
        ),
        pool.query(
          `
          SELECT
            COUNT(*) FILTER (WHERE branch_count >= $1)::INT AS qualifying_brands,
            COUNT(*)::INT AS total_brands,
            COALESCE(SUM(branch_count) FILTER (WHERE branch_count >= $1), 0)::INT AS qualifying_branches,
            COALESCE(SUM(branch_count), 0)::INT AS total_branches,
            COUNT(*) FILTER (WHERE tier = 'A')::INT AS tier_a_count,
            ROUND(AVG(lead_score) FILTER (WHERE branch_count >= $1)::NUMERIC, 1)::FLOAT AS avg_lead_score,
            ROUND(AVG(avg_rating) FILTER (WHERE branch_count >= $1)::NUMERIC, 2)::FLOAT AS avg_rating
          FROM brands
          `,
          [minBranches]
        ),
        pool.query(
          `
          SELECT
            COALESCE(
              (SELECT ARRAY_AGG(DISTINCT c ORDER BY c) FROM brands, UNNEST(cities) AS c),
              '{}'::TEXT[]
            ) AS cities,
            COALESCE(
              (SELECT ARRAY_AGG(DISTINCT cu ORDER BY cu) FROM brands, UNNEST(cuisines) AS cu),
              '{}'::TEXT[]
            ) AS cuisines
          `
        ),
        pool.query(
          `
          SELECT
            br.city AS label,
            COUNT(DISTINCT br.brand_id)::INT AS brands,
            COUNT(*)::INT AS branches
          FROM branches br
          JOIN brands b ON b.id = br.brand_id
          WHERE b.branch_count >= $1 AND br.city IS NOT NULL AND br.city <> ''
          GROUP BY br.city
          ORDER BY branches DESC, brands DESC
          LIMIT 8
          `,
          [minBranches]
        ),
        pool.query(
          `
          SELECT
            tier,
            COUNT(*)::INT AS brands,
            COALESCE(SUM(branch_count), 0)::INT AS branches
          FROM brands
          GROUP BY tier
          ORDER BY CASE tier WHEN 'A' THEN 1 WHEN 'B' THEN 2 WHEN 'C' THEN 3 WHEN 'S2' THEN 4 ELSE 5 END
          `
        ),
        pool.query(
          `
          SELECT
            cu AS label,
            COUNT(*)::INT AS brands,
            COALESCE(SUM(branch_count), 0)::INT AS branches
          FROM brands, UNNEST(cuisines) AS cu
          WHERE branch_count >= $1
          GROUP BY cu
          ORDER BY brands DESC, branches DESC
          LIMIT 8
          `,
          [minBranches]
        ),
      ]);

    const s = summaryRes.rows[0] || {};
    const f = filtersRes.rows[0] || { cities: [], cuisines: [] };

    return NextResponse.json({
      brands: brandsRes.rows,
      summary: {
        qualifyingBrands: s.qualifying_brands ?? 0,
        totalBrands: s.total_brands ?? 0,
        qualifyingBranches: s.qualifying_branches ?? 0,
        totalBranches: s.total_branches ?? 0,
        tierACount: s.tier_a_count ?? 0,
        avgLeadScore: s.avg_lead_score ?? null,
        avgRating: s.avg_rating ?? null,
        totalCities: (f.cities || []).length,
      },
      charts: {
        byCity: byCityRes.rows,
        byTier: byTierRes.rows.map((r) => ({
          tier: r.tier,
          label: TIER_LABELS[r.tier] || r.tier,
          brands: r.brands,
          branches: r.branches,
        })),
        byCuisine: byCuisineRes.rows,
      },
      filters: {
        cities: f.cities || [],
        cuisines: f.cuisines || [],
      },
    });
  } catch (err) {
    console.error("GET /api/brands error:", err);
    return NextResponse.json(
      {
        error: "Không thể kết nối PostgreSQL. Hãy đảm bảo Docker/PostgreSQL đang chạy và schema đã được khởi tạo.",
        details: err instanceof Error ? err.message : String(err),
      },
      { status: 500 }
    );
  }
}
