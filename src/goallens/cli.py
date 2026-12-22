"""Command-line entry point: goallens <command>. Airflow calls these same commands (SPEC §9.1)."""

import argparse
import json
import logging
import sys

from goallens import drift
from goallens.config import get_settings
from goallens.db.engine import make_engine
from goallens.extract import ExtractError, landing_dir, run_extract
from goallens.load import STOP_RUN, LoadError, run_load
from goallens.transform import TransformError, run_marts, run_transform

logger = logging.getLogger("goallens")


def _summary(title: str, stats: dict) -> None:
    print(f"{title}\n{json.dumps(stats, indent=2, default=str)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="goallens", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    extract = commands.add_parser("extract", help="download the scope's files at the pinned commit")
    extract.add_argument(
        "--full",
        action="store_true",
        help="fetch events and lineups of every match, even if its record is unchanged "
        "(use after changing the pinned commit)",
    )
    commands.add_parser("load", help="load landed files into the raw layer")
    commands.add_parser(
        "transform", help="build and test staging, core and features; record results"
    )
    commands.add_parser("marts", help="build and test the marts; record results")
    commands.add_parser("known-keys", help="rebuild known_keys.json from the landed files")
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    settings = get_settings()
    try:
        if args.command == "known-keys":
            paths = drift.write_known(landing_dir(settings), settings.competition_seasons)
            _summary(f"wrote {drift.KNOWN_KEYS_PATH}", paths)
            return 0
        engine = make_engine()
        if args.command == "extract":
            _summary("extract finished", run_extract(settings, engine, full=args.full))
            return 0
        if args.command == "transform":
            return run_transform(settings, engine)
        if args.command == "marts":
            return run_marts(settings, engine)
        result = run_load(settings, engine)
    except (ExtractError, LoadError, TransformError) as error:
        logger.error("%s", error)
        return 1
    except STOP_RUN as error:
        logger.error("database unavailable (is it up? run make up): %s", error)
        return 1
    _summary(f"load {result['status']}", result)  # failures were logged as they happened
    return 0 if result["status"] == "success" else 1


if __name__ == "__main__":
    sys.exit(main())
