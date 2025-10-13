from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional


@dataclass(frozen=True)
class FeatureSpec:
    name: str
    weight: float
    # direction: +1 if higher is better (e.g., job_growth), -1 if lower is better (e.g., unemployment)
    direction: int = 1
    # optional bounds; if None, computed from data
    min_value: Optional[float] = None
    max_value: Optional[float] = None


DEFAULT_FEATURES: Dict[str, FeatureSpec] = {
    # Growth/affordability examples; users can override via config
    "job_growth": FeatureSpec(name="job_growth", weight=0.20, direction=+1),
    "population_growth": FeatureSpec(name="population_growth", weight=0.20, direction=+1),
    "median_income_growth": FeatureSpec(name="median_income_growth", weight=0.15, direction=+1),
    "housing_supply_growth": FeatureSpec(name="housing_supply_growth", weight=0.10, direction=+1),
    "unemployment_rate": FeatureSpec(name="unemployment_rate", weight=0.10, direction=-1),
    "price_to_income": FeatureSpec(name="price_to_income", weight=0.10, direction=-1),
    "rent_to_price": FeatureSpec(name="rent_to_price", weight=0.10, direction=+1),
    "capex_to_rent": FeatureSpec(name="capex_to_rent", weight=0.05, direction=-1),
}


def _load_json_config(path: str) -> Dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _normalize_weights(specs: Iterable[FeatureSpec]) -> List[FeatureSpec]:
    items = list(specs)
    total = sum(abs(s.weight) for s in items) or 1.0
    # Scale weights to sum to 1.0 by absolute value; preserve sign via direction only
    normalized: List[FeatureSpec] = []
    for s in items:
        w = abs(s.weight) / total
        normalized.append(
            FeatureSpec(
                name=s.name,
                weight=w,
                direction=1 if s.direction >= 0 else -1,
                min_value=s.min_value,
                max_value=s.max_value,
            )
        )
    return normalized


def load_feature_config(config_path: Optional[str], dataset_columns: List[str]) -> List[FeatureSpec]:
    """
    Resolve feature configuration using a JSON file if provided, otherwise defaults.

    JSON format example:
    {
      "features": [
        {"name": "job_growth", "weight": 0.25, "direction": 1},
        {"name": "unemployment_rate", "weight": 0.15, "direction": -1, "min": 2, "max": 10}
      ]
    }

    Only features present in the dataset columns are returned.
    """
    features: Dict[str, FeatureSpec]

    if config_path:
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"config file not found: {config_path}")
        payload = _load_json_config(config_path)
        cfg_features = payload.get("features", []) or []
        candidate: Dict[str, FeatureSpec] = {}
        for f in cfg_features:
            name = f.get("name")
            if not name:
                continue
            weight = float(f.get("weight", 0))
            direction = int(f.get("direction", 1))
            min_value = f.get("min")
            max_value = f.get("max")
            candidate[name] = FeatureSpec(
                name=name,
                weight=weight,
                direction=1 if direction >= 0 else -1,
                min_value=float(min_value) if min_value is not None else None,
                max_value=float(max_value) if max_value is not None else None,
            )
        features = candidate if candidate else DEFAULT_FEATURES
    else:
        features = DEFAULT_FEATURES

    # Filter to dataset columns
    filtered = [s for name, s in features.items() if name in dataset_columns]
    # Normalize weights
    return _normalize_weights(filtered)
