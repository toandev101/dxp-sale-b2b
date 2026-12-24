import { NextRequest, NextResponse } from "next/server";
import { getSessionUser } from "@/lib/auth";
import { pool } from "@/lib/db";

function escapeCsv(value: unknown): string {
  const s = value === null || value === undefined ? "" : String(value);
  if (/[",\n]/.test(s)) {
    return `"${s.replace(/"/g, '""')}"`;
  }
  return s;
}

export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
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

    const conditions: string[] = ["b.branch_count >= $1"];
    const values: unknown[] = [minBranches];
    let idx = 2;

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

    const res = await pool.query(
      `
      SELECT
        b.display_name, b.branch_count, b.tier, b.lead_score, b.chain_confidence,
        b.ordering_status, b.tech_stack, b.phone, b.hotline, b.email, b.website,
        b.facebook_url, b.company_name, b.tax_code, b.legal_representative, b.hq_address, b.sales_status, b.sales_notes,
        b.on_grabfood, b.grabfood_url, b.grabfood_branches,
        b.on_shopeefood, b.shopeefood_url, b.shopeefood_branches,
        COALESCE(u.full_name, u.email, '') AS assigned_to,
        COALESCE(TO_CHAR(b.next_follow_up_at, 'YYYY-MM-DD'), '') AS next_follow_up_at,
        b.avg_rating::FLOAT AS avg_rating, b.total_votes, b.cuisines, b.cities, b.data_sources
      FROM brands b
      LEFT JOIN users u ON u.id = b.assigned_to_user_id
      WHERE ${conditions.join(" AND ")}
      ORDER BY b.lead_score DESC, b.branch_count DESC, b.display_name ASC
      `,
      values
    );

    const header = [
      "Thương hiệu",
      "Số chi nhánh",
      "Phân khúc (Tier)",
      "Lead Score",
      "Độ tin cậy chuỗi",
      "Ordering Status",
      "Nền tảng / Đối thủ",
      "GrabFood",
      "ShopeeFood",
      "SĐT",
      "Hotline",
      "Email B2B",
      "Website",
      "Facebook Fanpage",
      "Công ty chủ quản",
      "Mã số thuế (MST)",
      "Đại diện pháp luật (CEO)",
      "Trụ sở công ty",
      "Người phụ trách",
      "Hẹn gọi lại",
      "Trạng thái Sales",
      "Ghi chú Sales",
      "Đánh giá TB",
      "Tổng lượt đánh giá",
      "Ẩm thực",
      "Tỉnh / Thành phố",
      "Nguồn dữ liệu",
    ];
    const lines = [
      header.map(escapeCsv).join(","),
      ...res.rows.map((r) =>
        [
          r.display_name,
          r.branch_count,
          r.tier,
          r.lead_score,
          r.chain_confidence,
          r.ordering_status,
          r.tech_stack ?? "",
          r.on_grabfood ? `${r.grabfood_branches || 1} CN (${r.grabfood_url || "Có"})` : "",
          r.on_shopeefood ? `${r.shopeefood_branches || 1} CN (${r.shopeefood_url || "Có"})` : "",
          r.phone ?? "",
          r.hotline ?? "",
          r.email ?? "",
          r.website ?? "",
          r.facebook_url ?? "",
          r.company_name ?? "",
          r.tax_code ?? "",
          r.legal_representative ?? "",
          r.hq_address ?? "",
          r.assigned_to ?? "",
          r.next_follow_up_at ?? "",
          r.sales_status,
          r.sales_notes ?? "",
          r.avg_rating ?? "",
          r.total_votes,
          (r.cuisines || []).join("; "),
          (r.cities || []).join("; "),
          (r.data_sources || []).join("; "),
        ]
          .map(escapeCsv)
          .join(",")
      ),
    ];

    const csv = "\uFEFF" + lines.join("\n");
    return new NextResponse(csv, {
      headers: {
        "Content-Type": "text/csv; charset=utf-8",
        "Content-Disposition": `attachment; filename="opero-fnb-leads-min-${minBranches}.csv"`,
      },
    });
  } catch (err) {
    console.error("GET /api/export error:", err);
    return NextResponse.json({ error: "Export CSV failed" }, { status: 500 });
  }
}
