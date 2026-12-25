from __future__ import annotations

import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx

from .config import DATABASE_URL, SERPER_API_KEY
from .contact_crawler import FB_IGNORED_SEGMENTS
from .delivery_apps_checker import SERPER_ENDPOINT, matches_brand_name
from .importer import get_connection

VIETQR_BUSINESS_API = "https://api.vietqr.io/v2/business/{tax_code}"

REP_PATTERNS = (
    re.compile(
        r"(?:ng[uư][oờ]i\s*[dđ][aạ]i\s*di[eệ]n(?:\s*(?:theo\s*)?ph[aá]p\s*lu[aậ]t)?|[dđ][aạ]i\s*di[eệ]n\s*ph[aá]p\s*lu[aậ]t|gi[aá]m\s*[dđ][oố]c)"
        r"[\s:.\-–—]{0,8}([A-ZÀ-Ỹ][A-ZÀ-Ỹa-zà-ỹ\s]{4,48})",
        re.I,
    ),
)

MST_RE = re.compile(r"\b(\d{10}(?:-\d{3})?)\b")

COMPANY_TITLE_RE = re.compile(
    r"((?:CÔNG\s*TY|CTY)\s+(?:TNHH|CỔ\s*PHẦN|CP|TRÁCH\s*NHIỆM\s*HỮU\s*HẠN)[^|\-–—\n\r]{4,100})",
    re.I,
)


INVALID_REP_SUBSTRINGS = (
    "pháp luật",
    "phap luat",
    "theo pháp",
    "theo phap",
    "hợp pháp",
    "hop phap",
    "đại diện",
    "dai dien",
    "để xem",
    "de xem",
    "dulieuphapluat",
    "masothue",
    "thông tin",
    "thong tin",
    "và ngành",
    "va nganh",
    "doanh nghiệp",
    "doanh nghiep",
    "số cccd",
    "so cccd",
    "họ và tên",
    "ho va ten",
    "nhãn hàng",
    "nhan hang",
    "thôn ",
    "xã ",
    "phường ",
    "quận ",
    "huyện ",
    "tỉnh ",
    "thành phố",
    "công ty",
    "cong ty",
    "chi nhánh",
    "chi nhanh",
    "văn phòng",
    "van phong",
    "cửa hàng",
    "cua hang",
    "quán ",
    "quan ",
)


def parse_legal_rep_from_text(text: str) -> Optional[str]:
    if not text:
        return None
    for pat in REP_PATTERNS:
        m = pat.search(text)
        if not m:
            continue
        raw = m.group(1).strip()
        # Strip leading Vietnamese filler words like "là", "của công ty là", "ông", "bà"
        raw = re.sub(
            r"^(?:theo\s+ph[aá]p\s+lu[aậ]t\s+)?(?:c[uủ]a\s+(?:c[oô]ng\s*ty|doanh\s*nghi[eệ]p)\s+)?(?:l[aà]|[oô]ng|b[aà])\s+",
            "",
            raw,
            flags=re.I,
        ).strip()
        # Trim trailing metadata words that often follow in Vietnamese Google snippets
        cleaned = re.split(
            r"\b(?:địa\s*chỉ|dia\s*chi|số\s*nhà|so\s*nha|ngày\s*hoạt|ngay\s*hoat|ngày\s*cấp|ngay\s*cap|mã\s*số|ma\s*so|mst|tình\s*trạng|tinh\s*trang|điện\s*thoại|dien\s*thoai|quản\s*lý|quan\s*ly|ngành\s*nghề|nganh\s*nghe|cập\s*nhật|cap\s*nhat|trạng\s*thái|trang\s*thai|loại\s*hình|loai\s*hinh|ngoài\s*ra|ngoai\s*ra|quốc\s*tịch|quoc\s*tich|nơi\s*đăng|noi\s*dang)\b",
            raw,
            maxsplit=1,
            flags=re.I,
        )[0].strip(" .,:;-–—|()[]\"'")
        if not cleaned or cleaned[0].islower():
            continue
        low_clean = cleaned.lower()
        if any(bad in low_clean for bad in INVALID_REP_SUBSTRINGS):
            continue
        words = [w for w in cleaned.split() if len(w) >= 1]
        # Vietnamese person names typically have 2 to 5 words and no digits
        if 2 <= len(words) <= 5 and not any(ch.isdigit() for ch in cleaned):
            return " ".join(words).title() if cleaned.isupper() else " ".join(words)
    return None


NON_FNB_COMPANY_RE = re.compile(
    r"(?:d[uư][oợ]c\s*ph[aẩ]m|x[aâ]y\s*d[uự]ng|b[aấ]t\s*[dđ][oộ]ng\s*s[aả]n|v[aậ]n\s*t[aả]i|"
    r"c[oơ]\s*kh[ií]|d[eệ]t\s*may|may\s*m[aặ]c|[dđ]i[eệ]n\s*l[aạ]nh|[dđ]i[eệ]n\s*m[aá]y|"
    r"th[oờ]i\s*trang|m[yỹ]\s*ph[aẩ]m|b[aả]o\s*hi[eể]m|n[oộ]i\s*th[aấ]t|ki[eế]n\s*tr[uú]c|"
    r"ph[aầ]n\s*m[eề]m|thi[eế]t\s*b[iị]\s*y\s*t[eế]|nha\s*khoa|th[aẩ]m\s*m[yỹ]|logistics|"
    r"v[aậ]t\s*li[eệ]u|h[oó]a\s*ch[aấ]t|bao\s*b[iì]|gi[aá]o\s*d[uụ]c|anh\s*ng[uữ]|du\s*h[oọ]c|"
    r"[oô]\s*t[oô]|xe\s*m[aá]y|vi[eễ]n\s*th[oô]ng|b[eệ]nh\s*vi[eệ]n|ph[oò]ng\s*kh[aá]m|"
    r"ch[uứ]ng\s*kho[aá]n|ph[aâ]n\s*b[oó]n|thu[oố]c\s*b[aả]o\s*v[eệ])",
    re.I,
)


def parse_mst_and_company_from_serper(
    items: List[Dict[str, Any]],
    brand_name: str,
    existing_mst: Optional[str] = None,
) -> Dict[str, Optional[str]]:
    found_mst: Optional[str] = existing_mst
    found_company: Optional[str] = None
    found_rep: Optional[str] = None

    for item in items:
        title = str(item.get("title") or "")
        snippet = str(item.get("snippet") or "")
        link = str(item.get("link") or "")
        combined = f"{title} | {snippet}"

        # If searching by brand name (no existing MST), verify relevance and reject clearly non-F&B industries
        if not existing_mst:
            if not matches_brand_name(brand_name, combined, link):
                continue
            if NON_FNB_COMPANY_RE.search(title):
                continue

        if not found_mst:
            # Prefer MST in URL slug (masothue.com/0316930509-...) or combined text
            m_link = MST_RE.search(link)
            m_txt = MST_RE.search(combined)
            found_mst = (m_link.group(1) if m_link else None) or (m_txt.group(1) if m_txt else None)

        if not found_company:
            m_comp = COMPANY_TITLE_RE.search(combined)
            if m_comp:
                found_company = re.sub(r"\s+", " ", m_comp.group(1)).strip(" .,:;-–—|")

        if not found_rep:
            found_rep = parse_legal_rep_from_text(combined)

        if found_mst and found_company and found_rep:
            break

    return {
        "tax_code": found_mst,
        "company_name": found_company,
        "legal_representative": found_rep,
    }


def parse_facebook_from_serper(items: List[Dict[str, Any]], brand_name: str) -> Optional[str]:
    for item in items:
        link = str(item.get("link") or "").strip()
        title = str(item.get("title") or "").strip()
        low = link.lower()
        if "facebook.com/" not in low and "fb.com/" not in low:
            continue
        if any(seg in low for seg in FB_IGNORED_SEGMENTS) or "/posts/" in low or "/videos/" in low:
            continue
        if not matches_brand_name(brand_name, title, link):
            continue
        parsed = urlparse(link)
        path = (parsed.path or "").strip("/")
        if not path or path.lower() in ("home", "watch", "marketplace", "gaming", "pages"):
            continue
        if "profile.php" in low:
            return link.split("&")[0]
        return f"https://www.facebook.com/{path}"
    return None


def fetch_vietqr_business(tax_code: str) -> Optional[Dict[str, Optional[str]]]:
    clean_mst = re.sub(r"[^0-9\-]", "", (tax_code or "").strip())
    if len(clean_mst) < 10:
        return None
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(VIETQR_BUSINESS_API.format(tax_code=clean_mst))
            if resp.status_code != 200:
                return None
            payload = resp.json()
            if payload.get("code") != "00" or not isinstance(payload.get("data"), dict):
                return None
            data = payload["data"]
            name = str(data.get("name") or "").strip() or None
            addr = str(data.get("address") or "").strip() or None
            return {"company_name": name, "hq_address": addr}
    except Exception:
        return None


def enrich_legal_from_vietqr(
    database_url: str = DATABASE_URL,
    max_brands: int = 200,
) -> Dict[str, int]:
    """
    Free, official Cục Thuế lookup via api.vietqr.io/v2/business/{mst} for all brands
    that have a tax_code, populating official legal company_name and hq_address.
    """
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, display_name, tax_code
                FROM brands
                WHERE tax_code IS NOT NULL AND tax_code <> ''
                  AND (hq_address IS NULL OR hq_address = '' OR company_name IS NULL OR company_name = '')
                ORDER BY branch_count DESC, id ASC
                LIMIT %s
                """,
                (max_brands,),
            )
            targets = cur.fetchall()

    if not targets:
        print("[VietQR Legal] All MST brands already have company_name & hq_address.", flush=True)
        return {"checked": 0, "updated": 0}

    print(f"[VietQR Legal] Looking up {len(targets)} tax codes via official VietQR Business API...", flush=True)
    updates = []
    for bid, dname, mst in targets:
        info = fetch_vietqr_business(mst)
        if info and (info["company_name"] or info["hq_address"]):
            updates.append((info["company_name"], info["hq_address"], bid))
            print(
                f"  + {dname} (MST {mst}): {info['company_name'] or '-'} | HQ: {(info['hq_address'] or '-')[:60]}",
                flush=True,
            )
        time.sleep(0.25)

    if updates:
        with get_connection(database_url) as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    UPDATE brands
                    SET
                        company_name = COALESCE(%s, company_name),
                        hq_address = COALESCE(%s, hq_address),
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    updates,
                )
            conn.commit()

    return {"checked": len(targets), "updated": len(updates)}


@dataclass
class SocialCeoResult:
    brand_id: int
    display_name: str
    facebook_url: Optional[str] = None
    tax_code: Optional[str] = None
    company_name: Optional[str] = None
    legal_representative: Optional[str] = None
    hq_address: Optional[str] = None
    queries_used: int = 0
    error: Optional[str] = None


def _serper_query(client: httpx.Client, api_key: str, query: str, num: int = 5) -> List[Dict[str, Any]]:
    resp = client.post(
        SERPER_ENDPOINT,
        headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
        json={"q": query, "gl": "vn", "hl": "vi", "num": num},
    )
    if resp.status_code in (402, 403):
        raise RuntimeError(f"Serper quota/auth error (HTTP {resp.status_code}): {resp.text[:200]}")
    resp.raise_for_status()
    return list(resp.json().get("organic") or [])


def _enrich_one_social_ceo(
    brand_id: int,
    display_name: str,
    cur_fb: Optional[str],
    cur_mst: Optional[str],
    cur_company: Optional[str],
    cur_rep: Optional[str],
    api_key: str,
    mode: str,
) -> SocialCeoResult:
    res = SocialCeoResult(brand_id=brand_id, display_name=display_name)
    clean_name = display_name.replace('"', "").strip()
    try:
        with httpx.Client(timeout=15.0) as client:
            # 1. Lookup CEO / Legal Representative & MST via Google Index (masothue / thuvienphapluat snippets)
            if not cur_rep:
                if cur_mst:
                    q_mst = f'"{cur_mst}" "Người đại diện"'
                elif cur_company:
                    q_mst = f'"{cur_company}" "Người đại diện"'
                else:
                    q_mst = f'site:masothue.com "{clean_name}"'
                items = _serper_query(client, api_key, q_mst, num=5)
                res.queries_used += 1
                parsed = parse_mst_and_company_from_serper(items, display_name, existing_mst=cur_mst)
                res.tax_code = parsed["tax_code"]
                res.company_name = parsed["company_name"]
                res.legal_representative = parsed["legal_representative"]

                # If we discovered a new MST, immediately pull official Company Name & HQ Address free from VietQR!
                if res.tax_code and not cur_mst:
                    vq = fetch_vietqr_business(res.tax_code)
                    if vq:
                        if vq["company_name"] and NON_FNB_COMPANY_RE.search(vq["company_name"]):
                            res.tax_code = None
                            res.company_name = None
                            res.legal_representative = None
                        else:
                            res.company_name = vq["company_name"] or res.company_name
                            res.hq_address = vq["hq_address"]

            # 2. Lookup missing Facebook Fanpage (only in full mode)
            if mode == "full" and not cur_fb:
                q_fb = f'site:facebook.com "{clean_name}"'
                fb_items = _serper_query(client, api_key, q_fb, num=5)
                res.queries_used += 1
                res.facebook_url = parse_facebook_from_serper(fb_items, display_name)
    except Exception as exc:
        res.error = str(exc)

    return res


def enrich_social_and_ceo_serper(
    min_branches: int = 3,
    max_brands: int = 200,
    workers: int = 5,
    mode: str = "ceo_only",
    key_hubs: bool = True,
    only_checked_within_hours: Optional[int] = None,
    api_key: Optional[str] = None,
    database_url: str = DATABASE_URL,
) -> Dict[str, int]:
    """
    Enrich Legal Representative (CEO), MST, Company Name, HQ Address, and Facebook Fanpage
    via Serper Google Index + free official VietQR Business API.
    - mode='ceo_only': only targets brands that already have tax_code or company_name (1 credit/brand!)
    - mode='full': targets clean HCM/HN chains missing legal_representative or facebook_url
    """
    resolved_key = (api_key or SERPER_API_KEY).strip()
    if not resolved_key:
        raise ValueError("Missing SERPER_API_KEY in .env or --api-key")

    filters = ["branch_count >= %s", "chain_confidence NOT IN ('not_a_chain', 'low')"]
    params: List[Any] = [min_branches]
    if key_hubs:
        filters.append("cities && ARRAY['TP. Hồ Chí Minh', 'Hà Nội']::TEXT[]")

    if mode == "ceo_only":
        filters.append(
            "((tax_code IS NOT NULL AND tax_code <> '') OR (company_name IS NOT NULL AND company_name <> ''))"
        )
        filters.append("(legal_representative IS NULL OR legal_representative = '')")
        if only_checked_within_hours is not None:
            filters.append("social_mst_checked_at >= NOW() - (%s * INTERVAL '1 hour')")
            params.append(only_checked_within_hours)
    else:
        filters.append("social_mst_checked_at IS NULL")
        filters.append(
            "((facebook_url IS NULL OR facebook_url = '') OR (legal_representative IS NULL OR legal_representative = ''))"
        )

    where_sql = " AND ".join(filters)
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT id, display_name, facebook_url, tax_code, company_name, legal_representative
                FROM brands
                WHERE {where_sql}
                ORDER BY
                    (tax_code IS NOT NULL AND tax_code <> '') DESC,
                    (company_name IS NOT NULL AND company_name <> '') DESC,
                    branch_count DESC,
                    lead_score DESC,
                    id ASC
                LIMIT %s
                """,
                (*params, max_brands),
            )
            targets = cur.fetchall()

    if not targets:
        print(f"[Social/CEO ({mode})] No matching chains left to enrich.", flush=True)
        return {"checked": 0, "ceos": 0, "msts": 0, "facebooks": 0, "queries_used": 0, "errors": 0}

    print(f"[Social/CEO ({mode})] Enriching {len(targets)} chains via Serper + VietQR...", flush=True)
    results: List[SocialCeoResult] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(_enrich_one_social_ceo, bid, name, fb, mst, comp, rep, resolved_key, mode)
            for bid, name, fb, mst, comp, rep in targets
        ]
        for idx, fut in enumerate(as_completed(futures), 1):
            r = fut.result()
            results.append(r)
            if r.error:
                print(f"  ! [{idx}/{len(targets)}] {r.display_name}: {r.error}", file=sys.stderr, flush=True)
            elif r.legal_representative or r.tax_code or r.facebook_url:
                print(
                    f"  + [{idx}/{len(targets)}] {r.display_name}: CEO={r.legal_representative or '-'} | "
                    f"MST={r.tax_code or '-'} | FB={'yes' if r.facebook_url else '-'}",
                    flush=True,
                )

    ok_res = [r for r in results if not r.error]
    update_rows = [
        (
            r.facebook_url,
            r.tax_code,
            r.company_name,
            r.legal_representative,
            r.hq_address,
            r.brand_id,
        )
        for r in sorted(ok_res, key=lambda x: x.brand_id)
    ]

    if update_rows:
        with get_connection(database_url) as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    UPDATE brands
                    SET
                        facebook_url = COALESCE(NULLIF(facebook_url, ''), %s),
                        tax_code = COALESCE(NULLIF(tax_code, ''), %s),
                        company_name = COALESCE(NULLIF(company_name, ''), %s),
                        legal_representative = COALESCE(NULLIF(legal_representative, ''), %s),
                        hq_address = COALESCE(NULLIF(hq_address, ''), %s),
                        social_mst_checked_at = NOW(),
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    update_rows,
                )
            conn.commit()

    return {
        "checked": len(ok_res),
        "ceos": sum(1 for r in ok_res if r.legal_representative),
        "msts": sum(1 for r in ok_res if r.tax_code),
        "facebooks": sum(1 for r in ok_res if r.facebook_url),
        "queries_used": sum(r.queries_used for r in ok_res),
        "errors": len(results) - len(ok_res),
    }
