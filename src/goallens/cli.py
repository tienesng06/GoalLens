"""Command-line entry point: goallens <command>. Airflow calls these same commands (SPEC §9.1)."""

import argparse
import json
import logging
import sys
from pathlib import Path

from sqlalchemy import Engine

from goallens import drift
from goallens.config import Settings, get_settings
from goallens.db.engine import make_engine
from goallens.extract import ExtractError, landing_dir, run_extract
from goallens.load import STOP_RUN, LoadError, run_load
from goallens.ml import ModelError
from goallens.transform import TransformError, run_marts, run_transform

logger = logging.getLogger("goallens")

REPORTS = Path("reports")


def _summary(title: str, stats: dict) -> None:
    print(f"{title}\n{json.dumps(stats, indent=2, default=str)}")


def _run_model_command(args: argparse.Namespace, settings: Settings, engine: Engine) -> None:
    """The commands that need the "ml" dependency group, imported only here."""
    if args.command == "score":
        from goallens.ml.score import run_score

        _summary("score finished", run_score(settings, engine))
    elif args.command == "train":
        from goallens.ml.train import run_train

        entry = run_train(settings, engine)
        shown = ("model_version", "is_active", "feature_list", "split", "penalty_xg", "baseline_xg")
        losses = {p: entry["metrics"][p] for p in ("train", "validation")}
        _summary("train finished", {k: entry[k] for k in shown} | losses)
    elif args.action == "experiment":
        from goallens.ml.experiment import run_experiment

        _summary("experiment finished", {"features": run_experiment(settings, engine, REPORTS)})
    elif args.action == "evaluate":
        from goallens.ml.evaluate import run_evaluate

        test = run_evaluate(settings, engine, args.version, REPORTS, args.reopen_test)
        _summary("evaluate finished", {k: test[k] for k in ("partition", "metrics", "model_minus")})
    else:
        from goallens.ml.registry import activate

        activate(settings, engine, args.version)
        print(f"{args.version} is active; run make score marts to use it")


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
    load = commands.add_parser("load", help="load landed files into the raw layer")
    load.add_argument(
        "--trigger",
        choices=("cli", "airflow"),
        default="cli",
        help="what started the run, for meta.pipeline_runs",
    )
    commands.add_parser(
        "transform", help="build and test staging, core and features; record results"
    )
    commands.add_parser("marts", help="build and test the marts; record results")
    commands.add_parser("score", help="score every shot with the active model")
    commands.add_parser("train", help="train a model and register it, inactive")
    model = commands.add_parser("model", help="try features, evaluate or activate a model")
    actions = model.add_subparsers(dest="action", required=True)
    actions.add_parser("experiment", help="try the optional features on the validation matches")
    evaluate = actions.add_parser("evaluate", help="measure a model on the test matches, once")
    evaluate.add_argument("version")
    evaluate.add_argument(
        "--reopen-test",
        action="store_true",
        help="evaluate although another version has seen these test matches; this is recorded",
    )
    actions.add_parser("activate", help="use a model for the marts").add_argument("version")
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
        if args.command in ("score", "train", "model"):
            _run_model_command(args, settings, engine)
            return 0
        result = run_load(settings, engine, args.trigger)
    except (ExtractError, LoadError, ModelError, TransformError) as error:
        logger.error("%s", error)
        return 1
    except STOP_RUN as error:
        logger.error("database unavailable (is it up? run make up): %s", error)
        return 1
    _summary(f"load {result['status']}", result)  # failures were logged as they happened
    return 0 if result["status"] == "success" else 1


if __name__ == "__main__":
    sys.exit(main())
