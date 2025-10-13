from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional

from .config import FeatureSpec


@dataclass
class NormalizationStats:
    min_value: float
    max_value: float

    @property
    def span(self) -> float:
        return max(1e-12, self.max_value - self.min_value)


def _parse_float(value: object) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        s = value.strip().replace("%", "")
        if s == "" or s.lower() in ("na", "nan", "null"):
            return None
        try:
            return float(s)
        except ValueError:
            return None
    return None


def _compute_stats(rows: List[Dict[str, object]], feature: FeatureSpec) -> NormalizationStats:
    if feature.min_value is not None and feature.max_value is not None:
        return NormalizationStats(min_value=feature.min_value, max_value=feature.max_value)

    observed: List[float] = []
    for r in rows:
        v = _parse_float(r.get(feature.name))
        if v is not None:
            observed.append(v)
    if not observed:
        # fallback to [0,1] to avoid division by zero; contributes nothing
        return NormalizationStats(min_value=0.0, max_value=1.0)

    return NormalizationStats(min_value=min(observed), max_value=max(observed))


def _normalize(value: Optional[float], stats: NormalizationStats) -> float:
    if value is None:
        return 0.0
    return (value - stats.min_value) / stats.span


def score_markets(
    rows: List[Dict[str, object]],
    feature_specs: Iterable[FeatureSpec],
    market_col: str = "market",
) -> List[Dict[str, object]]:
    specs = list(feature_specs)

    # Precompute stats for all features
    stats_map: Dict[str, NormalizationStats] = {s.name: _compute_stats(rows, s) for s in specs}

    scored: List[Dict[str, object]] = []
    for r in rows:
        total_score = 0.0
        output_row: Dict[str, object] = dict(r)

        for s in specs:
            raw_value = _parse_float(r.get(s.name))
            norm_value = _normalize(raw_value, stats_map[s.name])
            # Apply direction: if lower is better (direction = -1), invert
            directed = norm_value if s.direction >= 0 else 1.0 - norm_value
            contribution = directed * s.weight
            total_score += contribution
            output_row[f"contrib:{s.name}"] = round(contribution, 6)

        output_row["score"] = round(total_score, 6)
        scored.append(output_row)

    return scored
