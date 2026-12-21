import { NextRequest, NextResponse } from "next/server";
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

    const conditions: string[] = ["branch_count >= $1"];
    const values: unknown[] = [minBranches];
    let idx = 2;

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

    const res = await pool.query(
      `
      SELECT
        display_name, branch_count, tier, lead_score, chain_confidence,
        ordering_status, tech_stack, phone, website, sales_status, sales_notes,
        avg_rating::FLOAT AS avg_rating, total_votes, cuisines, cities, data_sources
      FROM brands
      WHERE ${conditions.join(" AND ")}
      ORDER BY lead_score DESC, branch_count DESC, display_name ASC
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
      "SĐT",
      "Website",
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
          r.phone ?? "",
          r.website ?? "",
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
