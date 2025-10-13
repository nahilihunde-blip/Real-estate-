#!/usr/bin/env python3
import argparse
import csv
import json
import os
import sys
from typing import List, Dict, Any

# Lazy imports to allow scaffolding before modules exist

def _die(message: str, code: int = 2) -> None:
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(code)


def _read_csv(path: str, delimiter: str = ",") -> List[Dict[str, Any]]:
    if not os.path.exists(path):
        _die(f"data file not found: {path}")
    with open(path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter=delimiter)
        rows: List[Dict[str, Any]] = [dict(r) for r in reader]
    if not rows:
        _die("data file is empty or has no rows")
    return rows


def _write_csv(path: str, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        return
    # Preserve column order: keys of first row
    fieldnames = list(rows[0].keys())
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)


def _write_json(path: str, rows: List[Dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)


def _print_table(scored: List[Dict[str, Any]], market_col: str, explain: bool) -> None:
    # Determine columns to show
    base_cols = ["rank", market_col, "score"]
    contrib_cols: List[str] = []
    if explain and scored:
        # Find all contrib columns
        for k in scored[0].keys():
            if k.startswith("contrib:"):
                contrib_cols.append(k)
        contrib_cols.sort()
    cols = base_cols + contrib_cols

    # Compute widths
    col_widths: Dict[str, int] = {}
    for c in cols:
        col_widths[c] = max(len(c), max((len(str(row.get(c, ""))) for row in scored), default=0))
    # Header
    header = "  ".join(c.ljust(col_widths[c]) for c in cols)
    print(header)
    print("  ".join("-" * col_widths[c] for c in cols))
    # Rows
    for row in scored:
        print("  ".join(str(row.get(c, "")).ljust(col_widths[c]) for c in cols))


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Rank real-estate markets by composite growth potential score "
            "based on configurable features and weights."
        )
    )
    parser.add_argument("--data", required=True, help="Path to markets CSV file")
    parser.add_argument("--config", help="Path to JSON config for features/weights")
    parser.add_argument("--top", type=int, default=10, help="Show top N markets (default: 10)")
    parser.add_argument("--output", help="Optional output path (.csv or .json) for all scored rows")
    parser.add_argument("--delimiter", default=",", help="CSV delimiter (default: ,)")
    parser.add_argument(
        "--market-col",
        default="market",
        help="Name of the column containing market name (default: market)",
    )
    parser.add_argument(
        "--explain",
        action="store_true",
        help="Include per-feature contribution columns in console output",
    )

    args = parser.parse_args(argv)

    rows = _read_csv(args.data, delimiter=args.delimiter)

    # Import here so that the CLI script can be created before modules exist
    try:
        from .config import load_feature_config
        from .scoring import score_markets
    except Exception as e:  # pragma: no cover
        _die(f"failed to import modules: {e}")

    dataset_columns = list(rows[0].keys())
    feature_specs = load_feature_config(args.config, dataset_columns)

    if not feature_specs:
        _die("no usable features after applying config and dataset columns")

    scored = score_markets(rows, feature_specs, market_col=args.market_col)

    # Rank and trim
    scored_sorted = sorted(scored, key=lambda r: r["score"], reverse=True)
    for idx, row in enumerate(scored_sorted, start=1):
        row["rank"] = idx
    top_n = max(1, min(args.top, len(scored_sorted)))
    to_show = scored_sorted[:top_n]

    _print_table(to_show, args.market_col, explain=args.explain)

    if args.output:
        out_ext = os.path.splitext(args.output)[1].lower()
        if out_ext == ".csv":
            _write_csv(args.output, scored_sorted)
            print(f"\nWrote scored dataset to {args.output}")
        elif out_ext == ".json":
            _write_json(args.output, scored_sorted)
            print(f"\nWrote scored dataset to {args.output}")
        else:
            _die("output extension must be .csv or .json")

    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
