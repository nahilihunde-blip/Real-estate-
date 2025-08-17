from __future__ import annotations

import csv
from datetime import datetime, date
from pathlib import Path
from typing import Iterable, Optional, Sequence

from .base import DataSource
from ..models import Listing


class CSVSource(DataSource):
    def __init__(self, csv_path: str) -> None:
        super().__init__(name="csv")
        self.csv_path = str(csv_path)

    def fetch_listings(
        self,
        market: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        property_types: Optional[Sequence[str]] = None,
        status_in: Optional[Sequence[str]] = ("Active", "Back On Market"),
        updated_since: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> Iterable[Listing]:
        path = Path(self.csv_path)
        if not path.exists():
            return
        count = 0
        with path.open("r", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    listing = self._row_to_listing(row)
                except Exception:
                    continue

                if status_in and listing.standard_status and listing.standard_status not in status_in:
                    continue

                if min_price is not None and listing.list_price is not None and listing.list_price < min_price:
                    continue
                if max_price is not None and listing.list_price is not None and listing.list_price > max_price:
                    continue

                if property_types and listing.property_type and listing.property_type not in property_types:
                    continue

                yield listing
                count += 1
                if limit is not None and count >= limit:
                    break

    def _parse_date(self, value: str) -> Optional[date]:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value).date()
        except Exception:
            try:
                return datetime.strptime(value, "%Y-%m-%d").date()
            except Exception:
                return None

    def _parse_datetime(self, value: str) -> Optional[datetime]:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value)
        except Exception:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
                try:
                    return datetime.strptime(value, fmt)
                except Exception:
                    continue
        return None

    def _row_to_listing(self, row: dict) -> Listing:
        def to_float(x: str) -> Optional[float]:
            try:
                return float(x) if x not in (None, "",) else None
            except Exception:
                return None

        def to_int(x: str) -> Optional[int]:
            try:
                return int(float(x)) if x not in (None, "",) else None
            except Exception:
                return None

        return Listing(
            listing_id=str(row.get("ListingId") or row.get("listing_id") or row.get("id")),
            data_source=self.name,
            address=row.get("Address") or row.get("address"),
            city=row.get("City") or row.get("city"),
            state=row.get("State") or row.get("state"),
            postal_code=row.get("Zip") or row.get("postal_code") or row.get("ZipCode"),
            list_price=to_float(row.get("ListPrice") or row.get("list_price")),
            original_list_price=to_float(row.get("OriginalListPrice") or row.get("original_list_price")),
            living_area_sqft=to_float(row.get("LivingArea") or row.get("living_area_sqft")),
            lot_area_sqft=to_float(row.get("LotAreaSqft") or row.get("lot_area_sqft")),
            year_built=to_int(row.get("YearBuilt") or row.get("year_built")),
            property_type=row.get("PropertyType") or row.get("property_type"),
            standard_status=row.get("StandardStatus") or row.get("status") or row.get("standard_status"),
            list_date=self._parse_date(row.get("ListDate") or row.get("list_date")),
            days_on_market=to_int(row.get("DaysOnMarket") or row.get("dom") or row.get("days_on_market")),
            remarks=row.get("Remarks") or row.get("PublicRemarks") or row.get("remarks"),
            latitude=to_float(row.get("Latitude") or row.get("lat") or row.get("latitude")),
            longitude=to_float(row.get("Longitude") or row.get("lng") or row.get("longitude")),
            price_change_count=to_int(row.get("PriceChangeCount") or row.get("price_change_count")),
            price_change_timestamp=self._parse_datetime(row.get("PriceChangeTimestamp") or row.get("price_change_timestamp")),
            modification_timestamp=self._parse_datetime(row.get("ModificationTimestamp") or row.get("modification_timestamp")),
            url=row.get("Url") or row.get("url"),
        )