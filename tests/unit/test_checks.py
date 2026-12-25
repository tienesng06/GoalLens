"""The status line of the Data quality page, and the warnings in words."""

import re
from pathlib import Path

import pandas as pd
import pytest

from components.checks import WARNINGS, build_status, warning_texts

DBT = Path(__file__).parents[2] / "dbt" / "goallens"


def build(*rows):
    columns = ["step", "resource_type", "node_name", "status", "failures", "message"]
    return pd.DataFrame(rows, columns=columns)


def check(status, name="unique_x", step="marts", kind="test", failures=0, message=None):
    return (step, kind, name, status, failures, message)


# Two steps: 3 checks pass, one of them a unit test, and 2 tables that are not checks.
CLEAN = [
    ("core", "model", "dim_team", "success", None, None),
    ("marts", "model", "mart_x", "success", None, None),
    check("pass", step="core"),
    check("pass", "not_null_x"),
    check("pass", "ties", kind="unit_test"),
]
CORE = [row for row in CLEAN if row[0] == "core"]
SHOTS = check("warn", "fact_shots_location_in_pitch", "core", failures=1)
MATCHES = check("warn", "assert_matches_not_below_expected", failures=2)


@pytest.mark.parametrize(
    ("rows", "up_to_date", "kind", "line"),
    [
        (CLEAN, True, "success", "**Data OK:** 3 checks passed."),
        (CORE, True, "warning", "**Not finished:** the marts are not built yet. 1 check pas"),
        ([*CLEAN, SHOTS], True, "success", "**Data OK:** 3 checks passed, 1 warning."),
        ([*CLEAN, SHOTS, MATCHES], True, "success", "**Data OK:** 3 checks passed, 2 warnings."),
        (CLEAN, False, "warning", "**Not up to date:** newer data is not in the marts yet. 3 che"),
        (
            [*CLEAN, SHOTS, check("fail", "a"), check("error", "b", kind="unit_test")],
            True,
            "error",
            "**Data not OK:** 2 checks failed, 3 checks passed, 1 warning.",
        ),
        (
            [*CLEAN, ("marts", "model", "m", "error", None, "boom"), check("skipped", "c")],
            True,
            "error",
            "**Data not OK:** 1 table not built, 1 step skipped, 3 checks passed.",
        ),
        (
            [*CORE, ("marts", "invocation", None, "error", None, "exit 2")],
            False,
            "error",
            "**Data not OK:** the marts build stopped without results, 1 check passed.",
        ),
    ],
    ids=["all pass", "no marts", "warning", "warnings", "behind", "failed", "table", "stopped"],
)
def test_the_status_line(rows, up_to_date, kind, line):
    shown_kind, shown = build_status(build(*rows), up_to_date)
    assert shown_kind == kind
    assert shown.startswith(line) and (shown == line or not line.endswith("."))


def test_no_build_is_not_a_good_build():
    kind, line = build_status(build(), True)
    assert kind == "info"
    assert line.startswith("**Not checked yet:**") and "make transform score marts" in line


def test_warnings_are_sentences_with_the_number_of_the_build():
    assert warning_texts(build(*CLEAN)) == []
    shots, matches = warning_texts(build(*CLEAN, SHOTS, MATCHES))
    assert shots.startswith("Some shots are recorded off the pitch.")
    # As on the maps: pitch.py draws has_valid_location only, the marts count every shot.
    assert "They are not drawn on the shot maps, but count in goals and xG." in shots
    assert matches.startswith("Fewer matches are loaded than were played, in 2 seasons.")
    (one,) = warning_texts(build(check("warn", MATCHES[2], failures=1)))
    assert "in 1 season." in one


def test_a_warning_without_words_shows_its_name_and_message():
    row = check("warn", "assert_new", failures=3, message="Got 3 results")
    assert warning_texts(build(row)) == ["`assert_new`: Got 3 results."]


def test_a_warning_without_a_number_shows_its_name_and_message():
    """The database gives NaN for a missing number when another row has one."""
    rows = build(SHOTS, check("warn", "assert_own_goal_pairs", failures=None, message="Got ?"))
    assert rows["failures"].isna().tolist() == [False, True]
    assert warning_texts(rows)[1] == "`assert_own_goal_pairs`: Got ?."


def test_every_dbt_test_that_only_warns_has_words():
    """A new one must get a sentence here, and a removed one leaves none behind."""
    warns = re.compile(r"severity\s*[:=]\s*'?warn")
    found = {p.stem for p in (DBT / "tests").glob("*.sql") if warns.search(p.read_text())}
    for path in (DBT / "models").rglob("*.yml"):
        for part in re.split(r"\n\s*- ", path.read_text()):
            if warns.search(part):
                found.add(re.search(r"name: (\w+)", part).group(1))
    assert found == set(WARNINGS)


def test_the_limits_in_words_are_the_limits_of_the_dbt_test():
    sql = (DBT / "tests" / "assert_shots_per_match_plausible.sql").read_text()
    low, high = re.search(r"not between (\d+) and (\d+)", sql).groups()
    assert f"Fewer than {low} or more than {high} shots, in 1 match:" in WARNINGS[
        "assert_shots_per_match_plausible"
    ](1)
