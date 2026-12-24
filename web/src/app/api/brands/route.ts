import { NextRequest, NextResponse } from "next/server";
import { getSessionUser } from "@/lib/auth";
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
    const assignedTo = (searchParams.get("assignedTo") || "").trim();
    const followUp = (searchParams.get("followUp") || "").trim();
    const deliveryApp = (searchParams.get("deliveryApp") || "").trim();
    const sortByKey = searchParams.get("sortBy") || "branch_count";
    const sortBy = ALLOWED_SORT_FIELDS[sortByKey] || "branch_count";
    const sortDir = searchParams.get("sortDir") === "asc" ? "ASC" : "DESC";

    const conditions: string[] = ["b.branch_count >= $1"];
    const values: unknown[] = [minBranches];
    let idx = 2;

    if (q) {
      conditions.push(
        `(b.display_name ILIKE $${idx} OR b.normalized_name ILIKE $${idx} OR COALESCE(b.phone, '') ILIKE $${idx} OR COALESCE(b.email, '') ILIKE $${idx} OR COALESCE(b.company_name, '') ILIKE $${idx} OR COALESCE(b.tax_code, '') ILIKE $${idx} OR COALESCE(b.website, '') ILIKE $${idx} OR array_to_string(b.cuisines, ' ') ILIKE $${idx} OR array_to_string(b.cities, ' ') ILIKE $${idx})`
      );
      values.push(`%${q}%`);
      idx++;
    }

    if (city === "KEY_HUBS") {
      conditions.push(`b.cities && ARRAY['TP. Hồ Chí Minh', 'Hà Nội']::TEXT[]`);
    } else if (city) {
      conditions.push(`$${idx} = ANY(b.cities)`);
      values.push(city);
      idx++;
    }

    if (cuisine) {
      conditions.push(`$${idx} = ANY(b.cuisines)`);
      values.push(cuisine);
      idx++;
    }

    if (tier) {
      conditions.push(`b.tier = $${idx}`);
      values.push(tier);
      idx++;
    }

    if (salesStatus) {
      conditions.push(`b.sales_status = $${idx}`);
      values.push(salesStatus);
      idx++;
    }

    if (assignedTo === "mine") {
      const me = await getSessionUser();
      if (me) {
        conditions.push(`b.assigned_to_user_id = $${idx}`);
        values.push(me.id);
        idx++;
      }
    } else if (assignedTo === "unassigned") {
      conditions.push(`b.assigned_to_user_id IS NULL`);
    } else if (assignedTo && /^\d+$/.test(assignedTo)) {
      conditions.push(`b.assigned_to_user_id = $${idx}`);
      values.push(Number(assignedTo));
      idx++;
    }

    if (followUp === "due") {
      conditions.push(
        `b.next_follow_up_at IS NOT NULL AND b.next_follow_up_at <= CURRENT_DATE AND b.sales_status NOT IN ('won', 'lost')`
      );
    } else if (followUp === "overdue") {
      conditions.push(
        `b.next_follow_up_at IS NOT NULL AND b.next_follow_up_at < CURRENT_DATE AND b.sales_status NOT IN ('won', 'lost')`
      );
    } else if (followUp === "scheduled") {
      conditions.push(`b.next_follow_up_at IS NOT NULL`);
    }

    if (deliveryApp === "any") {
      conditions.push(`(b.on_grabfood = TRUE OR b.on_shopeefood = TRUE)`);
    } else if (deliveryApp === "both") {
      conditions.push(`(b.on_grabfood = TRUE AND b.on_shopeefood = TRUE)`);
    } else if (deliveryApp === "grabfood") {
      conditions.push(`b.on_grabfood = TRUE`);
    } else if (deliveryApp === "shopeefood") {
      conditions.push(`b.on_shopeefood = TRUE`);
    } else if (deliveryApp === "none") {
      conditions.push(`(b.delivery_checked_at IS NOT NULL AND b.on_grabfood = FALSE AND b.on_shopeefood = FALSE)`);
    }

    if (confidence === "high_only") {
      conditions.push(`b.chain_confidence IN ('verified', 'high')`);
    } else if (confidence === "active") {
      conditions.push(`b.chain_confidence NOT IN ('not_a_chain', 'low')`);
    } else if (confidence === "low") {
      conditions.push(`b.chain_confidence = 'low'`);
    } else if (confidence === "not_a_chain") {
      conditions.push(`b.chain_confidence = 'not_a_chain'`);
    } else if (confidence === "verified") {
      conditions.push(`b.chain_confidence = 'verified'`);
    }

    const whereClause = `WHERE ${conditions.join(" AND ")}`;

    const [brandsRes, summaryRes, filtersRes, salesRepsRes, salesKpiRes, byCityRes, byTierRes, byCuisineRes] =
      await Promise.all([
        pool.query(
          `
          SELECT
            b.id,
            b.normalized_name,
            b.display_name,
            b.branch_count,
            b.avg_rating::FLOAT AS avg_rating,
            b.total_votes,
            b.cuisines,
            b.cities,
            b.sample_photo_url,
            b.tier,
            b.lead_score,
            b.website,
            b.phone,
            b.ordering_status,
            b.tech_stack,
            b.chain_confidence,
            b.sales_status,
            b.sales_notes,
            b.assigned_to_user_id,
            u.full_name AS assigned_to_name,
            u.email AS assigned_to_email,
            TO_CHAR(b.next_follow_up_at, 'YYYY-MM-DD') AS next_follow_up_at,
            b.on_grabfood,
            b.grabfood_url,
            b.grabfood_branches,
            b.on_shopeefood,
            b.shopeefood_url,
            b.shopeefood_branches,
            b.delivery_checked_at,
            b.email,
            b.hotline,
            b.facebook_url,
            b.instagram_url,
            b.tiktok_url,
            b.zalo_oa_url,
            b.company_name,
            b.tax_code,
            b.data_sources,
            b.updated_at
          FROM brands b
          LEFT JOIN users u ON u.id = b.assigned_to_user_id
          ${whereClause}
          ORDER BY b.${sortBy} ${sortDir} NULLS LAST, b.lead_score DESC, b.total_votes DESC, b.display_name ASC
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
          `SELECT id, email, full_name, role FROM users WHERE is_active = TRUE ORDER BY id ASC`
        ),
        pool.query(
          `
          SELECT
            u.id AS user_id,
            COALESCE(NULLIF(u.full_name, ''), u.email) AS name,
            u.email,
            COUNT(b.id)::INT AS assigned,
            COUNT(b.id) FILTER (WHERE b.sales_status IN ('contacted', 'demo', 'proposal', 'won'))::INT AS contacted,
            COUNT(b.id) FILTER (WHERE b.sales_status IN ('demo', 'proposal', 'won'))::INT AS demo,
            COUNT(b.id) FILTER (WHERE b.sales_status = 'proposal')::INT AS proposal,
            COUNT(b.id) FILTER (WHERE b.sales_status = 'won')::INT AS won,
            COUNT(b.id) FILTER (
              WHERE b.next_follow_up_at IS NOT NULL
                AND b.next_follow_up_at <= CURRENT_DATE
                AND b.sales_status NOT IN ('won', 'lost')
            )::INT AS due_today
          FROM users u
          LEFT JOIN brands b ON b.assigned_to_user_id = u.id
          WHERE u.is_active = TRUE
          GROUP BY u.id, u.full_name, u.email
          ORDER BY u.id ASC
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
      salesKpi: salesKpiRes.rows.map((r) => ({
        userId: r.user_id,
        name: r.name,
        email: r.email,
        assigned: r.assigned ?? 0,
        contacted: r.contacted ?? 0,
        demo: r.demo ?? 0,
        proposal: r.proposal ?? 0,
        won: r.won ?? 0,
        dueToday: r.due_today ?? 0,
      })),
      filters: {
        cities: f.cities || [],
        cuisines: f.cuisines || [],
        salesReps: salesRepsRes.rows || [],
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
