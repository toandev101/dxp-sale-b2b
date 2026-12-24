import { NextRequest, NextResponse } from "next/server";
import { pool } from "@/lib/db";
import { classifyOrderingStatus, classifyTier, computeLeadScore } from "@/lib/b2b";
import type { ChainConfidence, OrderingStatus, SalesStatus } from "@/lib/types";

const ALLOWED_CONFIDENCE = new Set<ChainConfidence>([
  "verified",
  "high",
  "medium",
  "low",
  "not_a_chain",
]);

const ALLOWED_SALES_STATUSES = new Set<SalesStatus>([
  "new",
  "contacted",
  "demo",
  "proposal",
  "won",
  "lost",
]);

const ALLOWED_ORDERING_STATUSES = new Set<OrderingStatus>([
  "none",
  "facebook_only",
  "static_web",
  "has_ordering",
  "unknown",
]);

export async function GET(
  _request: NextRequest,
  context: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await context.params;
    const brandId = Number(id);
    if (!Number.isInteger(brandId) || brandId <= 0) {
      return NextResponse.json({ error: "Invalid brand ID" }, { status: 400 });
    }

    const [brandRes, branchesRes] = await Promise.all([
      pool.query(
        `
        SELECT
          b.id, b.normalized_name, b.display_name, b.branch_count,
          b.avg_rating::FLOAT AS avg_rating, b.total_votes,
          b.cuisines, b.cities, b.sample_photo_url,
          b.tier, b.lead_score, b.website, b.phone, b.ordering_status, b.tech_stack, b.chain_confidence,
          b.sales_status, b.sales_notes, b.assigned_to_user_id,
          u.full_name AS assigned_to_name, u.email AS assigned_to_email,
          TO_CHAR(b.next_follow_up_at, 'YYYY-MM-DD') AS next_follow_up_at,
          b.on_grabfood, b.grabfood_url, b.grabfood_branches,
          b.on_shopeefood, b.shopeefood_url, b.shopeefood_branches,
          b.delivery_checked_at,
          b.email, b.hotline, b.facebook_url, b.instagram_url, b.tiktok_url,
          b.zalo_oa_url, b.company_name, b.tax_code, b.legal_representative, b.hq_address,
          b.data_sources, b.updated_at
        FROM brands b
        LEFT JOIN users u ON u.id = b.assigned_to_user_id
        WHERE b.id = $1
        `,
        [brandId]
      ),
      pool.query(
        `
        SELECT
          merchant_id, brand_id, source, full_name, chain_name, branch_name,
          address, city, city_id, latitude, longitude,
          rating::FLOAT AS rating, vote_count, cuisines, phone, website, photo_url, grab_url
        FROM branches
        WHERE brand_id = $1
        ORDER BY city ASC NULLS LAST, vote_count DESC, full_name ASC
        `,
        [brandId]
      ),
    ]);

    if (brandRes.rows.length === 0) {
      return NextResponse.json({ error: "Brand not found" }, { status: 404 });
    }

    return NextResponse.json({
      brand: brandRes.rows[0],
      branches: branchesRes.rows,
    });
  } catch (err) {
    console.error("GET /api/brands/[id] error:", err);
    return NextResponse.json(
      { error: "Failed to load brand details" },
      { status: 500 }
    );
  }
}

export async function PATCH(
  request: NextRequest,
  context: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await context.params;
    const brandId = Number(id);
    if (!Number.isInteger(brandId) || brandId <= 0) {
      return NextResponse.json({ error: "Invalid brand ID" }, { status: 400 });
    }

    const body = await request.json();
    const existingRes = await pool.query(
      `
      SELECT id, branch_count, avg_rating::FLOAT AS avg_rating, total_votes,
             phone, website, ordering_status, chain_confidence, sales_status, sales_notes,
             assigned_to_user_id, TO_CHAR(next_follow_up_at, 'YYYY-MM-DD') AS next_follow_up_at,
             on_grabfood, grabfood_url, on_shopeefood, shopeefood_url
      FROM brands
      WHERE id = $1
      `,
      [brandId]
    );

    if (existingRes.rows.length === 0) {
      return NextResponse.json({ error: "Brand not found" }, { status: 404 });
    }

    const cur = existingRes.rows[0];
    const nextSalesStatus: SalesStatus =
      typeof body.sales_status === "string" && ALLOWED_SALES_STATUSES.has(body.sales_status as SalesStatus)
        ? (body.sales_status as SalesStatus)
        : cur.sales_status;

    const nextPhone: string | null =
      body.phone !== undefined ? (String(body.phone || "").trim() || null) : cur.phone;
    const nextWebsite: string | null =
      body.website !== undefined ? (String(body.website || "").trim() || null) : cur.website;
    const nextNotes: string | null =
      body.sales_notes !== undefined ? (String(body.sales_notes || "").trim() || null) : cur.sales_notes;

    let nextOrderingStatus: OrderingStatus = cur.ordering_status;
    if (
      typeof body.ordering_status === "string" &&
      ALLOWED_ORDERING_STATUSES.has(body.ordering_status as OrderingStatus)
    ) {
      nextOrderingStatus = body.ordering_status as OrderingStatus;
    } else if (body.website !== undefined) {
      nextOrderingStatus = classifyOrderingStatus(nextWebsite);
    }

    const nextOnGrab =
      typeof body.on_grabfood === "boolean" ? body.on_grabfood : Boolean(cur.on_grabfood);
    const nextGrabUrl: string | null =
      body.grabfood_url !== undefined ? (String(body.grabfood_url || "").trim() || null) : cur.grabfood_url;
    const nextOnShopee =
      typeof body.on_shopeefood === "boolean" ? body.on_shopeefood : Boolean(cur.on_shopeefood);
    const nextShopeeUrl: string | null =
      body.shopeefood_url !== undefined ? (String(body.shopeefood_url || "").trim() || null) : cur.shopeefood_url;

    const tier = classifyTier(cur.branch_count);
    const leadScore = computeLeadScore({
      branchCount: cur.branch_count,
      tier,
      orderingStatus: nextOrderingStatus,
      phone: nextPhone,
      avgRating: cur.avg_rating,
      totalVotes: cur.total_votes,
      onDeliveryApps: nextOnGrab || nextOnShopee,
    });

    const nextConfidence: ChainConfidence =
      typeof body.chain_confidence === "string" &&
      ALLOWED_CONFIDENCE.has(body.chain_confidence as ChainConfidence)
        ? (body.chain_confidence as ChainConfidence)
        : cur.chain_confidence;

    const effectiveSalesStatus: SalesStatus =
      nextConfidence === "not_a_chain" && body.sales_status === undefined
        ? "lost"
        : nextSalesStatus;

    const nextAssignedTo: number | null =
      body.assigned_to_user_id === undefined
        ? cur.assigned_to_user_id
        : body.assigned_to_user_id === null || body.assigned_to_user_id === ""
          ? null
          : Number.isInteger(Number(body.assigned_to_user_id)) && Number(body.assigned_to_user_id) > 0
            ? Number(body.assigned_to_user_id)
            : cur.assigned_to_user_id;

    const nextFollowUp: string | null =
      body.next_follow_up_at === undefined
        ? cur.next_follow_up_at
        : body.next_follow_up_at === null || String(body.next_follow_up_at).trim() === ""
          ? null
          : /^\d{4}-\d{2}-\d{2}$/.test(String(body.next_follow_up_at).trim())
            ? String(body.next_follow_up_at).trim()
            : cur.next_follow_up_at;

    const updated = await pool.query(
      `
      UPDATE brands
      SET
        sales_status = $1,
        phone = $2,
        website = $3,
        ordering_status = $4,
        sales_notes = $5,
        tier = $6,
        lead_score = $7,
        chain_confidence = $8,
        assigned_to_user_id = $9,
        next_follow_up_at = $10::DATE,
        on_grabfood = $11,
        grabfood_url = $12,
        on_shopeefood = $13,
        shopeefood_url = $14,
        updated_at = NOW()
      WHERE id = $15
      RETURNING
        id, normalized_name, display_name, branch_count,
        avg_rating::FLOAT AS avg_rating, total_votes,
        cuisines, cities, sample_photo_url,
        tier, lead_score, website, phone, ordering_status, tech_stack, chain_confidence,
        sales_status, sales_notes, assigned_to_user_id,
        TO_CHAR(next_follow_up_at, 'YYYY-MM-DD') AS next_follow_up_at,
        on_grabfood, grabfood_url, grabfood_branches,
        on_shopeefood, shopeefood_url, shopeefood_branches, delivery_checked_at,
        email, hotline, facebook_url, instagram_url, tiktok_url, zalo_oa_url, company_name, tax_code,
        legal_representative, hq_address,
        data_sources, updated_at
      `,
      [
        effectiveSalesStatus,
        nextPhone,
        nextWebsite,
        nextOrderingStatus,
        nextNotes,
        tier,
        leadScore,
        nextConfidence,
        nextAssignedTo,
        nextFollowUp,
        nextOnGrab,
        nextGrabUrl,
        nextOnShopee,
        nextShopeeUrl,
        brandId,
      ]
    );

    return NextResponse.json({ brand: updated.rows[0] });
  } catch (err) {
    console.error("PATCH /api/brands/[id] error:", err);
    return NextResponse.json(
      { error: "Failed to update brand CRM fields" },
      { status: 500 }
    );
  }
}
