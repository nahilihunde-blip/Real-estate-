from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Iterable, Optional, Sequence

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

from .base import DataSource
from ..models import Listing


log = logging.getLogger(__name__)


@dataclass
class RESOCredentials:
    base_url: str
    token_url: str
    client_id: str
    client_secret: str
    resource: str = "Property"


class RESODataSource(DataSource):
    def __init__(self, creds: RESOCredentials, request_timeout: int = 30) -> None:
        super().__init__(name="reso")
        self.creds = creds
        self.request_timeout = request_timeout
        self._access_token: Optional[str] = None

    @retry(wait=wait_exponential(multiplier=1, min=1, max=10), stop=stop_after_attempt(3))
    def _get_access_token(self) -> str:
        data = {
            "grant_type": "client_credentials",
            "client_id": self.creds.client_id,
            "client_secret": self.creds.client_secret,
        }
        resp = requests.post(self.creds.token_url, data=data, timeout=self.request_timeout)
        resp.raise_for_status()
        token = resp.json().get("access_token")
        if not token:
            raise RuntimeError("No access_token in token response")
        return token

    def _auth_headers(self) -> Dict[str, str]:
        if not self._access_token:
            self._access_token = self._get_access_token()
        return {"Authorization": f"Bearer {self._access_token}"}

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
        params = {
            "$top": 200,
            "$orderby": "ModificationTimestamp desc",
        }
        filters = []
        if status_in:
            statuses = ",".join([f"'{s}'" for s in status_in])
            filters.append(f"StandardStatus in ({statuses})")
        if min_price is not None:
            filters.append(f"ListPrice ge {int(min_price)}")
        if max_price is not None:
            filters.append(f"ListPrice le {int(max_price)}")
        if property_types:
            types = ",".join([f"'{t}'" for t in property_types])
            filters.append(f"PropertyType in ({types})")
        if updated_since:
            filters.append(f"ModificationTimestamp ge {updated_since}")
        if market:
            # heuristic: allow City filter if market looks like "City, ST"
            city = market.split(",")[0].strip()
            filters.append(f"contains(City, '{city}')")
        if filters:
            params["$filter"] = " and ".join(filters)

        url = f"{self.creds.base_url.rstrip('/')}/{self.creds.resource}"
        seen = 0
        next_url: Optional[str] = url

        while next_url:
            resp = requests.get(next_url, headers=self._auth_headers(), params=params, timeout=self.request_timeout)
            if resp.status_code == 401:
                # refresh token and retry once
                self._access_token = None
                resp = requests.get(next_url, headers=self._auth_headers(), params=params, timeout=self.request_timeout)
            resp.raise_for_status()
            data = resp.json()
            value = data.get("value") or []
            for item in value:
                listing = self._map_reso_item(item)
                if listing:
                    yield listing
                    seen += 1
                    if limit is not None and seen >= limit:
                        return
            next_url = data.get("@odata.nextLink")
            params = None  # nextLink already contains query

    def _safe_float(self, v) -> Optional[float]:
        try:
            return float(v) if v is not None else None
        except Exception:
            return None

    def _safe_int(self, v) -> Optional[int]:
        try:
            return int(v) if v is not None else None
        except Exception:
            return None

    def _parse_dt(self, v: Optional[str]) -> Optional[datetime]:
        if not v:
            return None
        try:
            return datetime.fromisoformat(v.replace("Z", "+00:00"))
        except Exception:
            return None

    def _map_reso_item(self, item: Dict) -> Optional[Listing]:
        try:
            return Listing(
                listing_id=str(item.get("ListingId")),
                data_source=self.name,
                address=item.get("UnparsedAddress") or item.get("StreetNumber") or None,
                city=item.get("City"),
                state=item.get("StateOrProvince"),
                postal_code=item.get("PostalCode"),
                list_price=self._safe_float(item.get("ListPrice")),
                original_list_price=self._safe_float(item.get("OriginalListPrice")),
                living_area_sqft=self._safe_float(
                    item.get("LivingArea") or item.get("BuildingAreaTotal")
                ),
                lot_area_sqft=self._safe_float(item.get("LotSizeSquareFeet")),
                year_built=self._safe_int(item.get("YearBuilt")),
                property_type=item.get("PropertyType"),
                standard_status=item.get("StandardStatus"),
                list_date=self._parse_dt(item.get("ListingContractDate")).date() if item.get("ListingContractDate") else None,
                days_on_market=self._safe_int(item.get("DaysOnMarket")),
                remarks=item.get("PublicRemarks"),
                latitude=self._safe_float(item.get("Latitude")),
                longitude=self._safe_float(item.get("Longitude")),
                price_change_count=self._safe_int(item.get("PriceChangeTimestampCount") or item.get("PriceChangeCount")),
                price_change_timestamp=self._parse_dt(item.get("PriceChangeTimestamp")),
                modification_timestamp=self._parse_dt(item.get("ModificationTimestamp")),
                url=item.get("ListingKeyNumeric") and None,
            )
        except Exception:
            return None