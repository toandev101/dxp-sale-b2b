import type { BrandTier, OrderingStatus } from "./types";

const SOCIAL_DOMAINS = [
  "facebook.com",
  "fb.com",
  "m.facebook.com",
  "instagram.com",
  "tiktok.com",
  "zalo.me",
];

const ORDERING_HINTS = [
  "order.",
  "datmon",
  "delivery.",
  "shop.",
  "store.",
  "sapo.vn",
  "kiotviet",
  "ipos.vn",
  "haravan.com",
  "myharavan.com",
  "cukcuk",
  "opero.vn",
  "food.grab.com",
  "shopeefood.vn",
];

export function classifyTier(branchCount: number): BrandTier {
  if (branchCount > 50) return "C";
  if (branchCount >= 16) return "B";
  if (branchCount >= 3) return "A";
  if (branchCount === 2) return "S2";
  return "S1";
}

export function classifyOrderingStatus(website?: string | null): OrderingStatus {
  if (!website || !website.trim()) return "none";
  const lower = website.trim().toLowerCase();
  if (SOCIAL_DOMAINS.some((d) => lower.includes(d))) return "facebook_only";
  if (ORDERING_HINTS.some((h) => lower.includes(h))) return "has_ordering";
  return "static_web";
}

export function computeLeadScore(params: {
  branchCount: number;
  tier: BrandTier;
  orderingStatus: OrderingStatus;
  phone?: string | null;
  avgRating?: number | null;
  totalVotes?: number;
  onDeliveryApps?: boolean;
}): number {
  const tierPoints: Record<BrandTier, number> = { A: 45, B: 35, C: 20, S2: 18, S1: 8 };
  const orderingPoints: Record<OrderingStatus, number> = {
    facebook_only: 25,
    none: 22,
    static_web: 18,
    unknown: 12,
    has_ordering: 5,
  };

  const contactPoints = params.phone && params.phone.trim() ? 10 : 0;
  const tractionPoints = Math.min(12, Math.max(0, params.branchCount));
  const votes = params.totalVotes ?? 0;
  const rating = params.avgRating ?? null;
  let qualityPoints = 0;
  if (votes >= 500 || (rating !== null && rating >= 4.5)) {
    qualityPoints = 8;
  } else if (votes >= 100 || (rating !== null && rating >= 4.0)) {
    qualityPoints = 4;
  }

  const deliveryBonus = params.onDeliveryApps
    ? params.orderingStatus === "has_ordering"
      ? 5
      : 10
    : 0;

  return Math.max(
    0,
    Math.min(
      100,
      tierPoints[params.tier] +
        orderingPoints[params.orderingStatus] +
        contactPoints +
        tractionPoints +
        qualityPoints +
        deliveryBonus
    )
  );
}
