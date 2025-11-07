from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from integration.config import IntegrationConfig
from integration.logging_setup import configure_logging
from integration.runner import IntegrationRunner


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Synchronize ImageShop listings as main images in FEED."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config.json"),
        help="Path to the integration configuration file.",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        default=Path("logs/integration.log"),
        help="Destination for the execution log file.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config = IntegrationConfig.load(args.config)
    logger = configure_logging(args.log_file, level=logging.INFO)
    runner = IntegrationRunner(config, logger)

    try:
        runner.run()
    except Exception as exc:
        logger.exception("Integration run failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
