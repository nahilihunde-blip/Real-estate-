from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Iterable, Tuple

from .models import LeadScore, Listing


def init_db(db_path: str) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS listings (
                listing_id TEXT NOT NULL,
                data_source TEXT NOT NULL,
                address TEXT,
                city TEXT,
                state TEXT,
                postal_code TEXT,
                list_price REAL,
                original_list_price REAL,
                living_area_sqft REAL,
                lot_area_sqft REAL,
                year_built INTEGER,
                property_type TEXT,
                standard_status TEXT,
                list_date TEXT,
                days_on_market INTEGER,
                remarks TEXT,
                latitude REAL,
                longitude REAL,
                price_change_count INTEGER,
                price_change_timestamp TEXT,
                modification_timestamp TEXT,
                url TEXT,
                created_at TEXT NOT NULL,
                PRIMARY KEY (listing_id, data_source)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS lead_scores (
                listing_id TEXT NOT NULL,
                data_source TEXT NOT NULL,
                score REAL NOT NULL,
                reasons TEXT NOT NULL,
                metrics_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (listing_id, data_source)
            )
            """
        )


def upsert_listing(db_path: str, listing: Listing) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO listings (
                listing_id, data_source, address, city, state, postal_code, list_price, original_list_price,
                living_area_sqft, lot_area_sqft, year_built, property_type, standard_status, list_date,
                days_on_market, remarks, latitude, longitude, price_change_count, price_change_timestamp,
                modification_timestamp, url, created_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(listing_id, data_source) DO UPDATE SET
                address=excluded.address,
                city=excluded.city,
                state=excluded.state,
                postal_code=excluded.postal_code,
                list_price=excluded.list_price,
                original_list_price=excluded.original_list_price,
                living_area_sqft=excluded.living_area_sqft,
                lot_area_sqft=excluded.lot_area_sqft,
                year_built=excluded.year_built,
                property_type=excluded.property_type,
                standard_status=excluded.standard_status,
                list_date=excluded.list_date,
                days_on_market=excluded.days_on_market,
                remarks=excluded.remarks,
                latitude=excluded.latitude,
                longitude=excluded.longitude,
                price_change_count=excluded.price_change_count,
                price_change_timestamp=excluded.price_change_timestamp,
                modification_timestamp=excluded.modification_timestamp,
                url=excluded.url
            """,
            (
                listing.listing_id,
                listing.data_source,
                listing.address,
                listing.city,
                listing.state,
                listing.postal_code,
                listing.list_price,
                listing.original_list_price,
                listing.living_area_sqft,
                listing.lot_area_sqft,
                listing.year_built,
                listing.property_type,
                listing.standard_status,
                listing.list_date.isoformat() if listing.list_date else None,
                listing.days_on_market,
                listing.remarks,
                listing.latitude,
                listing.longitude,
                listing.price_change_count,
                listing.price_change_timestamp.isoformat() if listing.price_change_timestamp else None,
                listing.modification_timestamp.isoformat() if listing.modification_timestamp else None,
                listing.url,
                datetime.utcnow().isoformat(),
            ),
        )


def upsert_lead_score(db_path: str, score: LeadScore) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO lead_scores (
                listing_id, data_source, score, reasons, metrics_json, created_at
            ) VALUES (?,?,?,?,?,?)
            ON CONFLICT(listing_id, data_source) DO UPDATE SET
                score=excluded.score,
                reasons=excluded.reasons,
                metrics_json=excluded.metrics_json,
                created_at=excluded.created_at
            """,
            (
                score.listing_id,
                score.data_source,
                score.score,
                "\n".join(score.reasons),
                json.dumps(score.metrics, separators=(",", ":")),
                score.created_at.isoformat(),
            ),
        )