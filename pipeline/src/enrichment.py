from __future__ import annotations

from typing import Optional

SOCIAL_DOMAINS = (
    "facebook.com",
    "fb.com",
    "m.facebook.com",
    "instagram.com",
    "tiktok.com",
    "zalo.me",
)

ORDERING_HINTS = (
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
)


def classify_tier(branch_count: int) -> str:
    """
    Opero Ordering ICP tiering:
      - C (>50 branches): Enterprise chains
      - B (16-50 branches): Mid-market omnichannel chains
      - A (3-15 branches): Highest-priority B2B sweet spot
      - S2 (2 branches): Emerging 2-store brands
      - S1 (1 branch): Single-store restaurants
    """
    if branch_count > 50:
        return "C"
    if branch_count >= 16:
        return "B"
    if branch_count >= 3:
        return "A"
    if branch_count == 2:
        return "S2"
    return "S1"


def classify_ordering_status(website: Optional[str]) -> str:
    if not website or not website.strip():
        return "none"
    lower = website.strip().lower()
    if any(dom in lower for dom in SOCIAL_DOMAINS):
        return "facebook_only"
    if any(hint in lower for hint in ORDERING_HINTS):
        return "has_ordering"
    return "static_web"


def compute_lead_score(
    branch_count: int,
    tier: str,
    ordering_status: str,
    phone: Optional[str],
    avg_rating: Optional[float],
    total_votes: int,
    on_delivery_apps: bool = False,
) -> int:
    """Compute a 0-100 B2B Lead Score tailored for pitching Opero Ordering."""
    tier_points = {"A": 45, "B": 35, "C": 20, "S2": 18, "S1": 8}.get(tier, 8)
    ordering_points = {
        "facebook_only": 25,
        "none": 22,
        "static_web": 18,
        "unknown": 12,
        "has_ordering": 5,
    }.get(ordering_status, 10)

    contact_points = 10 if (phone and phone.strip()) else 0
    traction_points = min(12, max(0, branch_count))

    quality_points = 0
    if total_votes >= 500 or (avg_rating is not None and avg_rating >= 4.5):
        quality_points = 8
    elif total_votes >= 100 or (avg_rating is not None and avg_rating >= 4.0):
        quality_points = 4

    delivery_bonus = 0
    if on_delivery_apps:
        delivery_bonus = 5 if ordering_status == "has_ordering" else 10

    score = (
        tier_points
        + ordering_points
        + contact_points
        + traction_points
        + quality_points
        + delivery_bonus
    )
    return max(0, min(100, score))


COMMON_COINCIDENCE_WORDS = {
    "an", "anh", "ba", "bao", "cat", "co", "family", "garden", "gau", "gia", "gold",
    "green", "hai", "hello", "hoa", "home", "hong", "huong", "joy", "kim", "la", "lam",
    "lan", "lee", "like", "long", "mai", "may", "me", "min", "minh", "moc", "moon",
    "nang", "nga", "ngoc", "ngo", "nha", "nho", "nhu", "phuc", "phuong", "sky", "son",
    "sun", "sunny", "susu", "tam", "thanh", "thao", "thien", "thuy", "tien", "tom",
    "trang", "tram", "truc", "tuan", "ty", "van", "viet", "win", "xanh", "xua", "yen",
    "yummy", "cf", "t", "g", "v", "bida", "chao", "hue", "coco",
}

GENERIC_VENUE_WORDS = {
    "coffee", "cafe", "ca", "phe", "quan", "tra", "tea", "pho", "banh", "mi", "com",
}


def classify_chain_confidence(
    normalized_name: str,
    branch_count: int,
    structured_branches: int,
    shared_contact: bool,
    website: Optional[str],
    existing_confidence: Optional[str] = None,
    zero_vote_ratio: float = 0.0,
) -> str:
    """
    Score whether a grouped brand is a genuine multi-branch chain vs. coincidental name match
    or Google Maps SEO pin-spam farm (e.g. 500 pins with 95%+ zero reviews).
    Preserves manual human labels ('verified', 'not_a_chain').
    """
    if existing_confidence in ("verified", "not_a_chain"):
        return existing_confidence

    if branch_count <= 1:
        return "medium"

    # Flag likely Google Maps SEO pin-spam farms (many pins, almost all 0 reviews)
    if branch_count >= 15 and zero_vote_ratio >= 0.80:
        return "low"

    has_real_web = bool(
        website
        and website.strip()
        and not any(dom in website.lower() for dom in SOCIAL_DOMAINS)
    )

    if shared_contact or structured_branches >= 2 or has_real_web or branch_count >= 16:
        return "high"

    tokens = normalized_name.split()
    if len(tokens) == 1 and tokens[0] in COMMON_COINCIDENCE_WORDS:
        return "low"
    if len(tokens) == 2 and (
        tokens[0] in COMMON_COINCIDENCE_WORDS or tokens[1] in COMMON_COINCIDENCE_WORDS
    ):
        if tokens[0] in GENERIC_VENUE_WORDS or tokens[1] in GENERIC_VENUE_WORDS:
            return "low"
        if branch_count <= 8:
            return "low"
    if (
        normalized_name.startswith(("quan ", "tiem ", "cafe ", "ca phe ", "pho "))
        and len(tokens) <= 3
        and not website
    ):
        return "low"

    return "medium"
