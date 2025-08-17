from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List, Optional, Sequence, Tuple

from .datasources.base import DataSource
from .db import init_db, upsert_lead_score, upsert_listing
from .models import LeadScore, Listing
from .scoring import LeadScorer, compute_market_stats


@dataclass
class AgentConfig:
    db_path: str
    output_dir: str


class LeadFindingAgent:
    def __init__(self, data_sources: Sequence[DataSource], config: AgentConfig) -> None:
        self.data_sources = list(data_sources)
        self.config = config
        os.makedirs(self.config.output_dir, exist_ok=True)
        init_db(self.config.db_path)

    def run(
        self,
        market: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        property_types: Optional[Sequence[str]] = None,
        status_in: Optional[Sequence[str]] = ("Active", "Back On Market"),
        updated_since: Optional[str] = None,
        limit_per_source: Optional[int] = None,
        min_score: float = 70.0,
        top_k: int = 20,
    ) -> List[Tuple[Listing, LeadScore]]:
        listings: List[Listing] = []
        for src in self.data_sources:
            for listing in src.fetch_listings(
                market=market,
                min_price=min_price,
                max_price=max_price,
                property_types=property_types,
                status_in=status_in,
                updated_since=updated_since,
                limit=limit_per_source,
            ):
                listings.append(listing)

        # de-duplicate by (listing_id, data_source)
        unique: dict[Tuple[str, str], Listing] = {}
        for l in listings:
            unique[(l.listing_id, l.data_source)] = l
        listings = list(unique.values())

        # persist listings
        for l in listings:
            upsert_listing(self.config.db_path, l)

        # compute stats and score
        stats = compute_market_stats(listings)
        scorer = LeadScorer(stats)
        scored: List[Tuple[Listing, LeadScore]] = []
        for l in listings:
            s = scorer.score(l)
            upsert_lead_score(self.config.db_path, s)
            if s.score >= min_score:
                scored.append((l, s))

        # sort by score desc
        scored.sort(key=lambda x: x[1].score, reverse=True)
        top = scored[:top_k]

        # export CSV
        self._export_csv(top)
        return top

    def _export_csv(self, items: List[Tuple[Listing, LeadScore]]) -> None:
        if not items:
            return
        path = os.path.join(self.config.output_dir, f"leads_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv")
        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "score", "reasons", "listing_id", "data_source", "address", "city", "state", "postal_code",
                "list_price", "original_list_price", "living_area_sqft", "property_type", "status", "dom", "url",
            ])
            for l, s in items:
                writer.writerow([
                    f"{s.score:.1f}",
                    "; ".join(s.reasons),
                    l.listing_id,
                    l.data_source,
                    l.address or "",
                    l.city or "",
                    l.state or "",
                    l.postal_code or "",
                    l.list_price or "",
                    l.original_list_price or "",
                    l.living_area_sqft or "",
                    l.property_type or "",
                    l.standard_status or "",
                    l.days_on_market or "",
                    l.url or "",
                ])