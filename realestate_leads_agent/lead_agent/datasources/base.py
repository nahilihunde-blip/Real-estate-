from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterable, Optional, Sequence

from ..models import Listing


class DataSource(ABC):
    name: str

    def __init__(self, name: str) -> None:
        self.name = name

    @abstractmethod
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
        """
        Yield normalized Listing objects for the given filters.

        - market: free-form market string (e.g., "Phoenix, AZ"). Data-source specific.
        - property_types: list like ["Residential", "Single Family Residence"].
        - status_in: statuses to include.
        - updated_since: ISO timestamp string to support incremental fetches.
        - limit: maximum number of listings to return.
        """
        raise NotImplementedError