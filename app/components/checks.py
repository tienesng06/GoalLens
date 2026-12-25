"""The answer to "is the data all right?", from the latest builds in meta.dq_results."""

import pandas as pd

from components.common import BUILD


def _count(number: int, thing: str) -> str:
    return f"{number:,} {thing}" if number == 1 else f"{number:,} {thing}s"


def _matches(number: int) -> str:
    return "1 match" if number == 1 else f"{number:,} matches"


# What each dbt test that only warns means. The number is that of the failing rows.
WARNINGS = {
    "assert_matches_not_below_expected": lambda n: (
        f"Fewer matches are loaded than were played, in {_count(n, 'season')}. Home names them "
        "under Data coverage."
    ),
    # Its rows are wrong values, not shots.
    "fact_shots_location_in_pitch": lambda n: (
        "Some shots are recorded off the pitch. They are not drawn on the shot maps, but count in "
        "goals and xG. The last table of this page has their number."
    ),
    "assert_shots_per_match_plausible": lambda n: (
        f"Fewer than 5 or more than 60 shots, in {_matches(n)}: events may be missing or double."
    ),
    "assert_own_goal_pairs": lambda n: (
        f"The own goals of the two teams do not agree, in {_matches(n)}."
    ),
    "assert_seasons_have_seed": lambda n: (
        f"It is not known how many matches were played in {_count(n, 'season')}, so they cannot "
        "count as full."
    ),
}


def warning_texts(build: pd.DataFrame) -> list[str]:
    """Each warning in words; a test without words here by its name."""
    return [
        WARNINGS[row.node_name](int(row.failures))
        if row.node_name in WARNINGS and pd.notna(row.failures)
        else f"`{row.node_name}`: {row.message or 'no message'}."
        for row in build[build["status"] == "warn"].itertuples()
    ]


def build_status(build: pd.DataFrame, up_to_date: bool) -> tuple[str, str]:
    """The kind of message (a name in streamlit) and the line itself. `up_to_date`: no load or
    transform is newer than the marts."""
    if build.empty:
        return "info", f"**Not checked yet:** no build is recorded. Run `{BUILD}`."
    is_check = build["resource_type"].isin(["test", "unit_test"])
    stopped = build["resource_type"] == "invocation"
    bad = build["status"].isin(["fail", "error"])
    problems = [
        (is_check & bad, "{} failed", "check"),
        (~is_check & ~stopped & bad, "{} not built", "table"),
        (build["status"] == "skipped", "{} skipped", "step"),
    ]
    found = [how.format(_count(n, what)) for rows, how, what in problems if (n := rows.sum())]
    found += [
        f"the {step} build stopped without results" for step in build.loc[stopped & bad, "step"]
    ]
    counts = [f"{_count((is_check & (build['status'] == 'pass')).sum(), 'check')} passed"]
    if warned := (build["status"] == "warn").sum():
        counts.append(_count(warned, "warning"))
    line = ", ".join(found + counts) + "."
    if found:
        return "error", f"**Data not OK:** {line}"
    if "marts" not in set(build["step"]):
        return "warning", f"**Not finished:** the marts are not built yet. {line}"
    if not up_to_date:
        return "warning", f"**Not up to date:** newer data is not in the marts yet. {line}"
    return "success", f"**Data OK:** {line}"
