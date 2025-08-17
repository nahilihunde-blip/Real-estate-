from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

from .models import LeadScore, Listing


DEFAULT_POSITIVE_KEYWORDS = [
    "fixer", "handyman", "tlc", "as-is", "as is", "investor", "cash only", "estate", "rehab",
    "needs work", "needs repair", "deferred", "distressed", "motivated", "must sell", "vacant",
]
DEFAULT_NEGATIVE_KEYWORDS = [
    "turnkey", "move in ready", "move-in ready", "fully renovated", "updated throughout", "new construction",
]


def _normalize_text(value: Optional[str]) -> str:
    return (value or "").lower()


@dataclass
class MarketStats:
    # price per sqft percentiles by postal code
    ppsf_p25_by_zip: Dict[str, float]


def compute_market_stats(listings: Iterable[Listing]) -> MarketStats:
    values_by_zip: Dict[str, List[float]] = defaultdict(list)
    for l in listings:
        if l.postal_code and l.list_price and l.living_area_sqft and l.living_area_sqft > 0:
            values_by_zip[l.postal_code].append(l.list_price / l.living_area_sqft)
    p25_by_zip: Dict[str, float] = {}
    for z, vals in values_by_zip.items():
        vals_sorted = sorted(vals)
        if not vals_sorted:
            continue
        idx = max(0, min(len(vals_sorted) - 1, int(math.floor(0.25 * (len(vals_sorted) - 1)))))
        p25_by_zip[z] = vals_sorted[idx]
    return MarketStats(ppsf_p25_by_zip=p25_by_zip)


class LeadScorer:
    def __init__(
        self,
        market_stats: MarketStats,
        positive_keywords: Optional[List[str]] = None,
        negative_keywords: Optional[List[str]] = None,
    ) -> None:
        self.market_stats = market_stats
        self.positive_keywords = [k.lower() for k in (positive_keywords or DEFAULT_POSITIVE_KEYWORDS)]
        self.negative_keywords = [k.lower() for k in (negative_keywords or DEFAULT_NEGATIVE_KEYWORDS)]

    def score(self, listing: Listing) -> LeadScore:
        reasons: List[str] = []
        metrics: Dict[str, float] = {}
        score = 0.0

        # Price per sqft vs 25th percentile of zip
        if listing.postal_code and listing.list_price and listing.living_area_sqft and listing.living_area_sqft > 0:
            ppsf = listing.list_price / listing.living_area_sqft
            metrics["price_per_sqft"] = ppsf
            p25 = self.market_stats.ppsf_p25_by_zip.get(listing.postal_code)
            if p25:
                metrics["zip_ppsf_p25"] = p25
                if ppsf < 0.9 * p25:
                    score += 25
                    reasons.append("Price/sqft below 25th percentile for zip")
                elif ppsf < p25:
                    score += 15
                    reasons.append("Price/sqft slightly below 25th percentile for zip")

        # Days on Market
        if listing.days_on_market is not None:
            dom = listing.days_on_market
            metrics["days_on_market"] = float(dom)
            if dom >= 60:
                score += 15
                reasons.append("DOM >= 60")
            elif dom >= 30:
                score += 10
                reasons.append("DOM >= 30")

        # Price reductions
        if listing.list_price is not None and listing.original_list_price:
            if listing.original_list_price > 0:
                drop = (listing.original_list_price - listing.list_price) / listing.original_list_price
                metrics["price_drop_frac"] = drop
                if drop >= 0.15:
                    score += 15
                    reasons.append(">=15% price reduction")
                elif drop >= 0.08:
                    score += 10
                    reasons.append(">=8% price reduction")
        if listing.price_change_count and listing.price_change_count >= 2:
            score += 5
            reasons.append("Multiple price reductions")

        # Keyword analysis
        text = _normalize_text(listing.remarks)
        kw_hits = [kw for kw in self.positive_keywords if kw in text]
        if kw_hits:
            bonus = min(20, 5 * len(kw_hits))
            score += bonus
            reasons.append(f"Keywords: {', '.join(sorted(set(kw_hits)))}")
        bad_hits = [kw for kw in self.negative_keywords if kw in text]
        if bad_hits:
            penalty = min(10, 3 * len(bad_hits))
            score -= penalty
            reasons.append(f"Negative keywords: {', '.join(sorted(set(bad_hits)))}")

        # Status filtering influence
        if listing.standard_status and listing.standard_status.lower() in {"active", "back on market"}:
            score += 5
            reasons.append("Favorable status")

        # Property type slight preference
        if listing.property_type and listing.property_type.lower() in {"residential", "single family residence", "single family"}:
            score += 3

        # Clamp and return
        score = max(0.0, min(100.0, score))
        return LeadScore(
            listing_id=listing.listing_id,
            data_source=listing.data_source,
            score=score,
            reasons=reasons,
            metrics=metrics,
        )