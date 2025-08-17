from __future__ import annotations

import argparse
import os
from dotenv import load_dotenv

from lead_agent.agent import AgentConfig, LeadFindingAgent
from lead_agent.datasources.mock_csv import CSVSource
from lead_agent.datasources.reso import RESOCredentials, RESODataSource


def build_agent_from_args(args: argparse.Namespace) -> LeadFindingAgent:
    data_sources = []

    if args.source == "csv":
        if not args.csv_path:
            raise SystemExit("--csv-path is required when --source csv")
        data_sources.append(CSVSource(args.csv_path))
    elif args.source == "reso":
        base_url = args.reso_base_url or os.getenv("RESO_BASE_URL")
        token_url = args.reso_token_url or os.getenv("RESO_TOKEN_URL")
        client_id = args.reso_client_id or os.getenv("RESO_CLIENT_ID")
        client_secret = args.reso_client_secret or os.getenv("RESO_CLIENT_SECRET")
        if not all([base_url, token_url, client_id, client_secret]):
            raise SystemExit("Missing RESO credentials. Provide args or environment variables.")
        creds = RESOCredentials(
            base_url=base_url,
            token_url=token_url,
            client_id=client_id,
            client_secret=client_secret,
            resource=args.reso_resource or "Property",
        )
        data_sources.append(RESODataSource(creds))
    else:
        raise SystemExit("Unknown --source")

    config = AgentConfig(db_path=args.db_path, output_dir=args.output_dir)
    return LeadFindingAgent(data_sources, config)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Wholesale lead finder agent")
    parser.add_argument("--source", choices=["csv", "reso"], default="csv")
    parser.add_argument("--csv-path", help="Path to listings CSV when source=csv")

    parser.add_argument("--reso-base-url")
    parser.add_argument("--reso-token-url")
    parser.add_argument("--reso-client-id")
    parser.add_argument("--reso-client-secret")
    parser.add_argument("--reso-resource", default="Property")

    parser.add_argument("--market", help="Free-form market string like 'Phoenix, AZ'")
    parser.add_argument("--min-price", type=float)
    parser.add_argument("--max-price", type=float)
    parser.add_argument("--property-types", help="Comma-separated property types")
    parser.add_argument("--status", help="Comma-separated statuses", default="Active,Back On Market")

    parser.add_argument("--db-path", default="/workspace/realestate_leads_agent/output/leads.sqlite3")
    parser.add_argument("--output-dir", default="/workspace/realestate_leads_agent/output")
    parser.add_argument("--limit-per-source", type=int, default=1000)
    parser.add_argument("--min-score", type=float, default=70.0)
    parser.add_argument("--top-k", type=int, default=20)

    return parser.parse_args()


def main() -> None:
    load_dotenv()
    args = parse_args()

    if args.property_types:
        property_types = [x.strip() for x in args.property_types.split(",") if x.strip()]
    else:
        property_types = None

    statuses = [x.strip() for x in (args.status or "").split(",") if x.strip()]

    agent = build_agent_from_args(args)
    top = agent.run(
        market=args.market,
        min_price=args.min_price,
        max_price=args.max_price,
        property_types=property_types,
        status_in=statuses,
        limit_per_source=args.limit_per_source,
        min_score=args.min_score,
        top_k=args.top_k,
    )

    if not top:
        print("No leads matched the criteria.")
    else:
        print(f"Top {len(top)} leads:")
        for listing, score in top:
            addr = ", ".join([x for x in [listing.address, listing.city, listing.state] if x])
            print(f"- {score.score:.1f} | {addr or listing.listing_id} | ${listing.list_price or 'N/A'} | {listing.standard_status or ''}")


if __name__ == "__main__":
    main()