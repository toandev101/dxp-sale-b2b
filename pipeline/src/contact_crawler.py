from __future__ import annotations

import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse

import httpx

from .config import DATABASE_URL
from .enrichment import SOCIAL_DOMAINS
from .importer import get_connection

EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,12}\b")
IGNORED_EMAIL_DOMAINS = {
    "example.com",
    "domain.com",
    "email.com",
    "sentry.io",
    "wixpress.com",
    "w3.org",
    "schema.org",
    "cloudflare.com",
    "googleapis.com",
    "google.com",
    "facebook.com",
    "instagram.com",
    "tiktok.com",
    "shopify.com",
    "wordpress.org",
    "gravatar.com",
}
IGNORED_EMAIL_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js", ".woff", ".woff2")

# Vietnamese hotlines (1900xxxx, 1800xxxx, 028/024..., or mobile 03/05/07/08/09...)
HOTLINE_1900_RE = re.compile(r"\b(?:1900|1800)(?:[\s.\-]?\d){4,6}\b")
VN_PHONE_RE = re.compile(r"(?:\+?84|0)(?:[\s.\-]?\d){8,10}\b")

# Social links
FB_RE = re.compile(r"https?://(?:www\.|m\.)?(?:facebook\.com|fb\.com)/[A-Za-z0-9._/?=&%-]+", re.I)
IG_RE = re.compile(r"https?://(?:www\.)?instagram\.com/[A-Za-z0-9._-]+/?", re.I)
TT_RE = re.compile(r"https?://(?:www\.)?tiktok\.com/@[A-Za-z0-9._-]+", re.I)
ZALO_RE = re.compile(r"https?://(?:zalo\.me|oa\.zalo\.me)/[A-Za-z0-9._-]+", re.I)

FB_IGNORED_SEGMENTS = (
    "/sharer",
    "/share.php",
    "/dialog/",
    "/plugins/",
    "/tr?",
    "/tr/",
    "/events/",
    "/groups/",
    "/policies",
    "/privacy",
    "/help",
    "/login",
    "facebook.com/tr",
)

# Vietnamese legal company name & MST (tax code: 10 digits or 10-3 digits)
TAX_CODE_RE = re.compile(
    r"(?:m[aã]\s*s[oố]\s*thu[eế]|m[aã]\s*s[oố]\s*dn|m[aã]\s*s[oố]\s*doanh\s*nghi[eệ]p|mst|msdn|gpkd|tax\s*(?:code|id))"
    r"[\s:.\-–—]{0,8}(\d{10}(?:-\d{3})?)",
    re.I,
)
COMPANY_NAME_RE = re.compile(
    r"((?:c[oô]ng\s*ty|cty)\s+(?:tnhh|c[oổ]\s*ph[aầ]n|cp|tr[aá]ch\s*nhi[eệ]m\s*h[uữ]u\s*h[aạ]n)[^<\n\r|•·]{4,110})",
    re.I,
)

CONTACT_PATH_HINTS = (
    "lien-he",
    "contact",
    "gioi-thieu",
    "about",
    "nhuong-quyen",
    "franchise",
    "ve-chung-toi",
)

HREF_RE = re.compile(r'href=["\']([^"\'#]+)["\']', re.I)


@dataclass
class ContactCrawlResult:
    brand_id: int
    display_name: str
    email: Optional[str] = None
    hotline: Optional[str] = None
    facebook_url: Optional[str] = None
    instagram_url: Optional[str] = None
    tiktok_url: Optional[str] = None
    zalo_oa_url: Optional[str] = None
    company_name: Optional[str] = None
    tax_code: Optional[str] = None
    pages_fetched: int = 0


def _strip_html(html: str) -> str:
    text = re.sub(r"<script[^>]*>.*?</script>", " ", html, flags=re.I | re.S)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;|&#160;", " ", text, flags=re.I)
    text = re.sub(r"\s+", " ", text)
    return text


def _pick_best_email(candidates: Set[str]) -> Optional[str]:
    valid: List[str] = []
    for raw in candidates:
        em = raw.strip().lower().rstrip(".,;:")
        if any(em.endswith(ext) for ext in IGNORED_EMAIL_EXTS):
            continue
        parts = em.split("@")
        if len(parts) != 2:
            continue
        local, dom = parts
        if dom in IGNORED_EMAIL_DOMAINS or any(dom.endswith("." + ig) for ig in IGNORED_EMAIL_DOMAINS):
            continue
        if len(local) < 2 or len(dom) < 4:
            continue
        valid.append(em)
    if not valid:
        return None

    def priority(e: str) -> Tuple[int, str]:
        local = e.split("@")[0]
        if any(k in local for k in ("franchise", "nhuongquyen", "partner", "business", "b2b", "sales", "ceo", "founder")):
            return (0, e)
        if any(k in local for k in ("contact", "lienhe", "info", "hello", "hi", "marketing", "mkt", "office")):
            return (1, e)
        if any(k in local for k in ("cskh", "support", "care", "customerservice")):
            return (2, e)
        if any(k in local for k in ("hr", "tuyendung", "recruit", "jobs")):
            return (3, e)
        return (2, e)

    valid.sort(key=priority)
    return valid[0]


def _pick_best_hotline(text: str) -> Optional[str]:
    m1900 = HOTLINE_1900_RE.search(text)
    if m1900:
        return re.sub(r"[\s.\-]+", " ", m1900.group(0)).strip()

    # Look near hotline/tel keywords first
    near = re.search(
        r"(?:hotline|t[oổ]ng\s*[dđ][aà]i|[dđ]i[eệ]n\s*tho[aạ]i|li[eê]n\s*h[eệ]|tel|phone)[\s:.\-]{0,12}((?:\+?84|0)(?:[\s.\-]?\d){8,10})",
        text,
        re.I,
    )
    if near:
        digits = re.sub(r"\D", "", near.group(1))
        if 9 <= len(digits) <= 12:
            return near.group(1).strip()
    return None


def _clean_facebook_url(raw_urls: List[str]) -> Optional[str]:
    for u in raw_urls:
        clean = u.split("&")[0].rstrip(".,;)\"'")
        lower = clean.lower()
        if any(seg in lower for seg in FB_IGNORED_SEGMENTS):
            continue
        parsed = urlparse(clean)
        path = (parsed.path or "").strip("/")
        if not path or path.lower() in ("home", "watch", "marketplace", "gaming", "pages"):
            continue
        # Strip tracking query unless profile.php?id=...
        if "profile.php" in lower:
            return clean
        return f"https://www.facebook.com/{path}"
    return None


def _clean_company_name(raw: str) -> Optional[str]:
    cleaned = re.sub(r"\s+", " ", raw).strip(" .,:;-–—|•\"'")
    # Trim trailing metadata like MST / Địa chỉ / Giấy chứng nhận
    cleaned = re.split(
        r"\b(?:mst|m[aã]\s*s[oố]|[dđ][iị]a\s*ch[iỉ]|tr[uụ]\s*s[oở]|gi[aấ]y\s*ch[uứ]ng|gpkd|hotline|email|tel|phone)\b",
        cleaned,
        maxsplit=1,
        flags=re.I,
    )[0].strip(" .,:;-–—|•\"'()")
    if len(cleaned) < 10 or len(cleaned) > 110:
        return None
    return cleaned


def extract_contacts_from_html(html_pages: List[str], initial_url: str = "") -> Dict[str, Optional[str]]:
    emails: Set[str] = set()
    fb_urls: List[str] = []
    ig_url: Optional[str] = None
    tt_url: Optional[str] = None
    zalo_url: Optional[str] = None
    hotline: Optional[str] = None
    tax_code: Optional[str] = None
    company_name: Optional[str] = None

    # Check if the brand website itself is already a social URL
    lower_init = (initial_url or "").lower()
    if "facebook.com" in lower_init or "fb.com" in lower_init:
        fb_urls.append(initial_url)
    elif "instagram.com" in lower_init:
        ig_url = initial_url
    elif "tiktok.com" in lower_init:
        tt_url = initial_url
    elif "zalo.me" in lower_init:
        zalo_url = initial_url

    for html in html_pages:
        if not html:
            continue
        for em in EMAIL_RE.findall(html):
            emails.add(em)
        fb_urls.extend(FB_RE.findall(html))
        if not ig_url:
            m_ig = IG_RE.search(html)
            if m_ig and "/p/" not in m_ig.group(0).lower():
                ig_url = m_ig.group(0).rstrip("/")
        if not tt_url:
            m_tt = TT_RE.search(html)
            if m_tt:
                tt_url = m_tt.group(0)
        if not zalo_url:
            m_zl = ZALO_RE.search(html)
            if m_zl:
                zalo_url = m_zl.group(0)

        plain = _strip_html(html)
        if not hotline:
            hotline = _pick_best_hotline(plain)
        if not tax_code:
            m_tax = TAX_CODE_RE.search(plain)
            if m_tax:
                tax_code = m_tax.group(1)
        if not company_name:
            m_comp = COMPANY_NAME_RE.search(plain)
            if m_comp:
                company_name = _clean_company_name(m_comp.group(1))

    return {
        "email": _pick_best_email(emails),
        "hotline": hotline,
        "facebook_url": _clean_facebook_url(fb_urls),
        "instagram_url": ig_url,
        "tiktok_url": tt_url,
        "zalo_oa_url": zalo_url,
        "company_name": company_name,
        "tax_code": tax_code,
    }


def crawl_single_brand_contacts(brand_id: int, display_name: str, website: str) -> ContactCrawlResult:
    raw_url = (website or "").strip()
    lower_url = raw_url.lower()

    # If website is directly a Facebook/Instagram/TikTok/Zalo page, record it cleanly without scraping social login walls
    if any(dom in lower_url for dom in SOCIAL_DOMAINS):
        extracted = extract_contacts_from_html([], initial_url=raw_url)
        return ContactCrawlResult(
            brand_id=brand_id,
            display_name=display_name,
            email=extracted["email"],
            hotline=extracted["hotline"],
            facebook_url=extracted["facebook_url"],
            instagram_url=extracted["instagram_url"],
            tiktok_url=extracted["tiktok_url"],
            zalo_oa_url=extracted["zalo_oa_url"],
            company_name=extracted["company_name"],
            tax_code=extracted["tax_code"],
            pages_fetched=0,
        )

    if any(k in lower_url for k in ("grab.com", "shopeefood.vn", "shopee.vn")):
        return ContactCrawlResult(brand_id=brand_id, display_name=display_name, pages_fetched=0)

    url = raw_url if lower_url.startswith(("http://", "https://")) else f"https://{raw_url}"
    html_pages: List[str] = []

    try:
        with httpx.Client(
            timeout=10.0,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
                "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
            },
        ) as client:
            resp = client.get(url)
            if resp.status_code < 400 and resp.text:
                home_html = resp.text[:250000]
                html_pages.append(home_html)
                base_url = str(resp.url)
                base_host = (urlparse(base_url).netloc or "").lower()

                # Discover up to 2 internal contact / about / franchise pages
                candidate_subpages: List[str] = []
                seen_paths: Set[str] = {urlparse(base_url).path.rstrip("/")}
                for href in HREF_RE.findall(home_html):
                    href_clean = href.strip()
                    if not href_clean or href_clean.startswith(("mailto:", "tel:", "javascript:")):
                        continue
                    full = urljoin(base_url, href_clean)
                    parsed = urlparse(full)
                    if (parsed.netloc or "").lower() != base_host:
                        continue
                    path_low = (parsed.path or "").lower().rstrip("/")
                    if path_low in seen_paths:
                        continue
                    if any(hint in path_low for hint in CONTACT_PATH_HINTS):
                        seen_paths.add(path_low)
                        candidate_subpages.append(full)
                        if len(candidate_subpages) >= 2:
                            break

                for sub_url in candidate_subpages:
                    try:
                        sub_resp = client.get(sub_url)
                        if sub_resp.status_code < 400 and sub_resp.text:
                            html_pages.append(sub_resp.text[:200000])
                    except Exception:
                        pass
    except Exception:
        pass

    extracted = extract_contacts_from_html(html_pages, initial_url=raw_url)
    return ContactCrawlResult(
        brand_id=brand_id,
        display_name=display_name,
        email=extracted["email"],
        hotline=extracted["hotline"],
        facebook_url=extracted["facebook_url"],
        instagram_url=extracted["instagram_url"],
        tiktok_url=extracted["tiktok_url"],
        zalo_oa_url=extracted["zalo_oa_url"],
        company_name=extracted["company_name"],
        tax_code=extracted["tax_code"],
        pages_fetched=len(html_pages),
    )


def crawl_brand_contacts(
    min_branches: int = 3,
    max_brands: int = 500,
    workers: int = 16,
    key_hubs: bool = False,
    only_uncrawled: bool = True,
    database_url: str = DATABASE_URL,
) -> Dict[str, int]:
    filters = [
        "branch_count >= %s",
        "website IS NOT NULL",
        "website <> ''",
        "chain_confidence NOT IN ('not_a_chain', 'low')",
    ]
    params: List[object] = [min_branches]
    if key_hubs:
        filters.append("cities && ARRAY['TP. Hồ Chí Minh', 'Hà Nội']::TEXT[]")
    if only_uncrawled:
        filters.append("contacts_crawled_at IS NULL")

    where_sql = " AND ".join(filters)
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT id, display_name, website
                FROM brands
                WHERE {where_sql}
                ORDER BY branch_count DESC, lead_score DESC, id ASC
                LIMIT %s
                """,
                (*params, max_brands),
            )
            targets = cur.fetchall()

    if not targets:
        print("[Contact Crawler] No matching websites to crawl.", flush=True)
        return {
            "crawled": 0,
            "emails": 0,
            "hotlines": 0,
            "facebook": 0,
            "companies": 0,
            "tax_codes": 0,
        }

    print(f"[Contact Crawler] Crawling {len(targets)} brand websites (workers={workers})...", flush=True)
    results: List[ContactCrawlResult] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(crawl_single_brand_contacts, bid, name, web)
            for bid, name, web in targets
        ]
        for idx, fut in enumerate(as_completed(futures), 1):
            r = fut.result()
            results.append(r)
            if r.email or r.company_name or r.tax_code or r.facebook_url or r.hotline:
                print(
                    f"  + [{idx}/{len(targets)}] {r.display_name}: "
                    f"email={r.email or '-'} | hotline={r.hotline or '-'} | "
                    f"fb={'yes' if r.facebook_url else '-'} | mst={r.tax_code or '-'}",
                    flush=True,
                )

    stats = {
        "crawled": len(results),
        "emails": sum(1 for r in results if r.email),
        "hotlines": sum(1 for r in results if r.hotline),
        "facebook": sum(1 for r in results if r.facebook_url),
        "companies": sum(1 for r in results if r.company_name),
        "tax_codes": sum(1 for r in results if r.tax_code),
    }

    update_rows = [
        (
            r.email,
            r.hotline,
            r.hotline,
            r.facebook_url,
            r.instagram_url,
            r.tiktok_url,
            r.zalo_oa_url,
            r.company_name,
            r.tax_code,
            r.brand_id,
        )
        for r in sorted(results, key=lambda x: x.brand_id)
    ]

    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                UPDATE brands
                SET
                    email = COALESCE(%s, email),
                    hotline = COALESCE(%s, hotline),
                    phone = COALESCE(NULLIF(phone, ''), %s),
                    facebook_url = COALESCE(%s, facebook_url),
                    instagram_url = COALESCE(%s, instagram_url),
                    tiktok_url = COALESCE(%s, tiktok_url),
                    zalo_oa_url = COALESCE(%s, zalo_oa_url),
                    company_name = COALESCE(%s, company_name),
                    tax_code = COALESCE(%s, tax_code),
                    contacts_crawled_at = NOW(),
                    updated_at = NOW()
                WHERE id = %s
                """,
                update_rows,
            )
        conn.commit()

    return stats
