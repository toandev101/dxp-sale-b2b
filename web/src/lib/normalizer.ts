export interface NormalizedBranchInput {
  merchant_id: string;
  full_name: string;
  brand_display_name: string;
  brand_normalized_name: string;
  chain_name: string | null;
  branch_name: string | null;
  address: string | null;
  city: string | null;
  city_id: number | null;
  latitude: number | null;
  longitude: number | null;
  rating: number | null;
  vote_count: number;
  cuisines: string[];
  photo_url: string | null;
  grab_url: string;
  raw_payload: Record<string, unknown>;
}

const CITY_ID_MAP: Record<number, string> = {
  9: "TP. Hồ Chí Minh",
  10: "Hà Nội",
  11: "Đà Nẵng",
  12: "Cần Thơ",
  13: "Hải Phòng",
  14: "Bình Dương",
  15: "Đồng Nai",
  16: "Khánh Hòa",
};

function stripDiacritics(str: string): string {
  return str
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d")
    .replace(/Đ/g, "D");
}

export function normalizeBrandKey(name: string): string {
  const cleaned = name.replace(/[’‘`]/g, "'").trim();
  return stripDiacritics(cleaned)
    .toLowerCase()
    .replace(/'/g, "")
    .replace(/[^a-z0-9\s]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function extractBrandAndBranch(
  fullName: string,
  chainName?: string | null,
  branchName?: string | null
): { brandDisplay: string; branchName: string | null } {
  const cleanFull = fullName.replace(/\s+/g, " ").trim();
  const cleanChain = chainName ? chainName.replace(/\s+/g, " ").trim() : "";
  let cleanBranch = branchName ? branchName.replace(/\s+/g, " ").trim() : null;

  if (cleanChain) {
    if (!cleanBranch) {
      const parts = cleanFull.split(/\s+[-–—]\s+/);
      if (parts.length >= 2) {
        cleanBranch = parts[parts.length - 1].trim() || null;
      }
    }
    return { brandDisplay: cleanChain, branchName: cleanBranch };
  }

  const parts = cleanFull.split(/\s+[-–—]\s+/);
  if (parts.length >= 2) {
    const derivedBrand = parts.slice(0, -1).join(" - ").trim();
    const derivedBranch = parts[parts.length - 1].trim() || null;
    if (derivedBrand) {
      return { brandDisplay: derivedBrand, branchName: cleanBranch || derivedBranch };
    }
  }

  return { brandDisplay: cleanFull, branchName: cleanBranch };
}

function normalizeCity(city?: string | null, cityId?: number | null): string | null {
  if (city) {
    const lower = stripDiacritics(city).toLowerCase().trim();
    if (lower.includes("ho chi minh") || lower.includes("hcm") || lower.includes("sai gon")) {
      return "TP. Hồ Chí Minh";
    }
    if (lower.includes("ha noi") || lower.includes("hanoi")) return "Hà Nội";
    if (lower.includes("da nang") || lower.includes("danang")) return "Đà Nẵng";
    if (lower.includes("can tho")) return "Cần Thơ";
    if (lower.includes("hai phong")) return "Hải Phòng";
    return city.trim();
  }
  if (cityId && CITY_ID_MAP[cityId]) {
    return CITY_ID_MAP[cityId];
  }
  return null;
}

function buildGrabUrl(fullName: string, merchantId: string): string {
  const slug = fullName
    .toLowerCase()
    .replace(/\s+-\s+/g, "-")
    .replace(/\s+/g, "-")
    .replace(/-+/g, "-")
    .replace(/^-|-$/g, "");
  return `https://food.grab.com/vn/vi/restaurant/${encodeURIComponent(slug)}-delivery/${merchantId}`;
}

function extractRawMerchants(payload: unknown): Record<string, unknown>[] {
  if (Array.isArray(payload)) {
    const results: Record<string, unknown>[] = [];
    for (const item of payload) {
      if (item && typeof item === "object") {
        const obj = item as Record<string, unknown>;
        if ("searchResult" in obj || "merchant" in obj || "merchants" in obj) {
          results.push(...extractRawMerchants(obj));
        } else {
          results.push(obj);
        }
      }
    }
    return results;
  }

  if (payload && typeof payload === "object") {
    const obj = payload as Record<string, unknown>;
    const sr = obj.searchResult as Record<string, unknown> | undefined;
    if (sr && Array.isArray(sr.searchMerchants)) {
      return sr.searchMerchants.filter((m): m is Record<string, unknown> => !!m && typeof m === "object");
    }
    if (obj.merchant && typeof obj.merchant === "object") {
      return [obj.merchant as Record<string, unknown>];
    }
    if (Array.isArray(obj.merchants)) {
      return obj.merchants.filter((m): m is Record<string, unknown> => !!m && typeof m === "object");
    }
    if ("id" in obj || "ID" in obj || "merchant_id" in obj) {
      return [obj];
    }
  }
  return [];
}

export function normalizeGrabPayload(payload: unknown): NormalizedBranchInput[] {
  const rawList = extractRawMerchants(payload);
  const deduped = new Map<string, NormalizedBranchInput>();

  for (const raw of rawList) {
    const merchantId = String(raw.id ?? raw.ID ?? raw.merchant_id ?? "").trim();
    if (!merchantId) continue;

    const addressObj =
      raw.address && typeof raw.address === "object"
        ? (raw.address as Record<string, unknown>)
        : {};
    const briefObj =
      raw.merchantBrief && typeof raw.merchantBrief === "object"
        ? (raw.merchantBrief as Record<string, unknown>)
        : {};
    const latlngObj =
      raw.latlng && typeof raw.latlng === "object"
        ? (raw.latlng as Record<string, unknown>)
        : {};

    const fullName = String(addressObj.name ?? raw.name ?? raw.full_name ?? "").trim();
    if (!fullName) continue;

    const chainName = typeof raw.chainName === "string" ? raw.chainName : typeof raw.chain_name === "string" ? raw.chain_name : null;
    const branchName = typeof raw.branchName === "string" ? raw.branchName : typeof raw.branch_name === "string" ? raw.branch_name : null;

    const { brandDisplay, branchName: resolvedBranch } = extractBrandAndBranch(
      fullName,
      chainName,
      branchName
    );
    const brandKey = normalizeBrandKey(brandDisplay);
    if (!brandKey) continue;

    const cityIdVal = Number(addressObj.cityId ?? addressObj.cityID ?? raw.cityId ?? raw.city_id);
    const cityId = Number.isFinite(cityIdVal) && cityIdVal > 0 ? cityIdVal : null;
    const city = normalizeCity(
      (addressObj.combined_city ?? addressObj.city ?? raw.city) as string | undefined,
      cityId
    );

    const addressStr =
      (addressObj.combined_address as string | undefined) ??
      (addressObj.street as string | undefined) ??
      (raw.street as string | undefined) ??
      (typeof raw.address === "string" ? raw.address : null);

    const lat = Number(latlngObj.latitude ?? raw.latitude ?? addressObj.latitude);
    const lng = Number(latlngObj.longitude ?? raw.longitude ?? addressObj.longitude);
    const ratingVal = Number(briefObj.rating ?? raw.rating);
    const voteVal = Number(briefObj.vote_count ?? raw.vote_count ?? raw.ratingCount ?? 0);

    const rawCuisines = briefObj.cuisine ?? raw.cuisine ?? raw.cuisines ?? [];
    const cuisines = Array.isArray(rawCuisines)
      ? rawCuisines.map((c) => String(c).trim()).filter(Boolean)
      : typeof rawCuisines === "string"
        ? rawCuisines.split(",").map((c) => c.trim()).filter(Boolean)
        : [];

    const photoUrl =
      (briefObj.photoHref as string | undefined) ??
      (briefObj.smallPhotoHref as string | undefined) ??
      (raw.photoHref as string | undefined) ??
      (raw.photo_url as string | undefined) ??
      null;

    const candidate: NormalizedBranchInput = {
      merchant_id: merchantId,
      full_name: fullName,
      brand_display_name: brandDisplay,
      brand_normalized_name: brandKey,
      chain_name: chainName?.trim() || null,
      branch_name: resolvedBranch,
      address: addressStr?.trim() || null,
      city,
      city_id: cityId,
      latitude: Number.isFinite(lat) ? lat : null,
      longitude: Number.isFinite(lng) ? lng : null,
      rating: Number.isFinite(ratingVal) && ratingVal > 0 ? ratingVal : null,
      vote_count: Number.isFinite(voteVal) ? Math.max(0, Math.round(voteVal)) : 0,
      cuisines,
      photo_url: photoUrl,
      grab_url: (raw.grab_url as string | undefined) || buildGrabUrl(fullName, merchantId),
      raw_payload: raw,
    };

    const prev = deduped.get(merchantId);
    if (prev) {
      deduped.set(merchantId, {
        ...prev,
        ...candidate,
        chain_name: candidate.chain_name ?? prev.chain_name,
        branch_name: candidate.branch_name ?? prev.branch_name,
        address: candidate.address ?? prev.address,
        city: candidate.city ?? prev.city,
        city_id: candidate.city_id ?? prev.city_id,
        latitude: candidate.latitude ?? prev.latitude,
        longitude: candidate.longitude ?? prev.longitude,
        rating: candidate.rating ?? prev.rating,
        vote_count: Math.max(prev.vote_count, candidate.vote_count),
        cuisines: Array.from(new Set([...prev.cuisines, ...candidate.cuisines])),
        photo_url: candidate.photo_url ?? prev.photo_url,
      });
    } else {
      deduped.set(merchantId, candidate);
    }
  }

  return Array.from(deduped.values());
}
