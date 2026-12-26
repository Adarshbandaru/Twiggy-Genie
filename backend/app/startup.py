"""Production startup validation utility (never prints secret values).

Usage:
    python -m app.startup --check-config
    python -m app.startup --verify-catalog
"""

from __future__ import annotations

import argparse
import logging
import sys

from app.config import settings
from app.db import SessionLocal
from app.seed import EXPECTED_DISH_COUNT, EXPECTED_RESTAURANT_COUNT, get_catalog_counts

logger = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Twiggy Genie production startup invariants.")
    parser.add_argument("--check-config", action="store_true", help="Validate required production settings.")
    parser.add_argument(
        "--verify-catalog",
        action="store_true",
        help="Assert exact immutable catalog counts (120 restaurants, 3,000 dishes).",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)

    if args.check_config:
        settings.validate_production_config()
        logger.info("Configuration validation passed (app_env=%s).", settings.app_env)

    if args.verify_catalog:
        with SessionLocal() as db:
            counts = get_catalog_counts(db)
        if counts["restaurants"] != EXPECTED_RESTAURANT_COUNT or counts["dishes"] != EXPECTED_DISH_COUNT:
            logger.error(
                "Catalog count verification failed: expected (%s, %s), got %s",
                EXPECTED_RESTAURANT_COUNT,
                EXPECTED_DISH_COUNT,
                counts,
            )
            return 1
        logger.info("Catalog count verification passed: %s", counts)

    return 0


if __name__ == "__main__":
    sys.exit(main())
