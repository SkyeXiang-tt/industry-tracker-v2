"""手动触发某个维度的采集（CLI）。

用法：
    python -m scripts.run_collector national_funding
    python -m scripts.run_collector pe_financing --industries low_altitude_economy commercial_space
"""
from __future__ import annotations

import argparse
import sys

from app.collectors.registry import COLLECTORS, get_collector
from app.core.database import init_db, session_scope
from app.services.aggregation import aggregate_snapshots
from app.services.config_loader import sync_industries_to_db
from app.utils.logging import logger, setup_logger


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a collector manually")
    parser.add_argument("dimension", choices=list(COLLECTORS.keys()))
    parser.add_argument("--industries", nargs="*", default=None, help="可选：行业 code 列表")
    parser.add_argument("--no-aggregate", action="store_true", help="跳过趋势聚合")
    args = parser.parse_args()

    setup_logger()
    init_db()
    with session_scope() as s:
        sync_industries_to_db(s)

    collector = get_collector(args.dimension)
    run = collector.run(trigger="manual", industry_codes=args.industries)
    logger.info(f"run done: id={run.run_id} status={run.status} new={run.new_count}")

    if not args.no_aggregate:
        with session_scope() as s:
            aggregate_snapshots(s, period_type="month")
    return 0


if __name__ == "__main__":
    sys.exit(main())
