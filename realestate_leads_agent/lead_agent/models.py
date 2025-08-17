from __future__ import annotations

from datetime import date, datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class Listing(BaseModel):
    listing_id: str = Field(..., description="Unique ID for the listing in its source system")
    data_source: str = Field(..., description="Short code for the originating data source")

    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None

    list_price: Optional[float] = None
    original_list_price: Optional[float] = None
    living_area_sqft: Optional[float] = None
    lot_area_sqft: Optional[float] = None
    year_built: Optional[int] = None

    property_type: Optional[str] = None
    standard_status: Optional[str] = None

    list_date: Optional[date] = None
    days_on_market: Optional[int] = None

    remarks: Optional[str] = None

    latitude: Optional[float] = None
    longitude: Optional[float] = None

    price_change_count: Optional[int] = None
    price_change_timestamp: Optional[datetime] = None

    modification_timestamp: Optional[datetime] = None

    url: Optional[str] = None


class LeadScore(BaseModel):
    listing_id: str
    data_source: str
    score: float
    reasons: List[str] = Field(default_factory=list)
    metrics: Dict[str, float] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)