"""The status line of Data quality, from meta.dq_results, and the pages on a phone (UI-C)."""

import json
from uuid import uuid4

import pytest
from sqlalchemy import text

from tests.integration.test_app import (
    big_numbers,
    forget,
    run_page,
    use_test_database,  # noqa: F401  (fixture)
    words,
)
from tests.integration.test_football_pages import change, copy_row  # noqa: F401  (fixture)
from tests.integration.test_repository import add_run

pytestmark = pytest.mark.integration

PAGE = "data_quality.py"
KINDS = ("info", "success", "warning", "error")
SHOTS_WARN = ("core", "test", "fact_shots_location_in_pitch", "warn", 1)
MATCHES_WARN = ("core", "test", "assert_matches_not_below_expected", "warn", 2)
PASS = [
    ("core", "model", "dim_team", "success", None),
    ("core", "test", "unique_dim_team", "pass", 0),
    ("core", "unit_test", "ties", "pass", 0),
    ("marts", "model", "mart_x", "success", None),
    ("marts", "test", "unique_mart_x", "pass", 0),
]


@pytest.fixture
def record(engine):
    """Put these results in meta.dq_results instead of the recorded builds, for one test."""
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE meta.dq_results RENAME TO dq_results_away"))
        conn.execute(
            text(
                "CREATE TABLE meta.dq_results (LIKE meta.dq_results_away INCLUDING IDENTITY "
                "INCLUDING DEFAULTS)"
            )
        )

    def run(rows) -> None:
        """One build of each step, for the latest load."""
        ids = {"core": uuid4(), "marts": uuid4()}
        with engine.begin() as conn:
            for step, kind, name, status, failures in sorted(rows, key=lambda row: row[0]):
                conn.execute(
                    text(
                        "INSERT INTO meta.dq_results (run_id, step, invocation_id, resource_type, "
                        "node_name, status, failures) SELECT run_id, :step, :id, :kind, :name, "
                        ":status, :failures FROM meta.pipeline_runs WHERE status = 'success' "
                        "ORDER BY started_at DESC LIMIT 1"
                    ),
                    {
                        "step": step,
                        "id": ids[step],
                        "kind": kind,
                        "name": name,
                        "status": status,
                        "failures": failures,
                    },
                )
        forget()

    yield run
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE meta.dq_results"))
        conn.execute(text("ALTER TABLE meta.dq_results_away RENAME TO dq_results"))
        conn.execute(text("DELETE FROM meta.pipeline_runs WHERE commit_sha = repeat('b', 40)"))


def status(app) -> tuple[str, str]:
    """The status line: what kind of message, and the text. It stands above the first heading; the
    frame may put a message of its own above the title."""
    seen = [(e.type, e.value) for e in app.main if e.type in ("title", "subheader", *KINDS)]
    under_title = seen[seen.index(("title", "Data quality")) + 1 :]
    assert under_title[0][0] in KINDS
    return under_title[0]


def test_all_checks_passed(built, record):
    record([("core", "test", "unique_dim_team", "fail", 3)])  # an older build does not count
    record(PASS)
    app = run_page(PAGE)
    assert status(app) == ("success", "**Data OK:** 3 checks passed.")
    assert "**Warnings**" not in words(app.markdown)


def test_warnings_leave_the_data_ok_and_are_explained(built, record):
    record([*PASS, SHOTS_WARN, MATCHES_WARN])
    app = run_page(PAGE)
    assert status(app) == ("success", "**Data OK:** 3 checks passed, 2 warnings.")
    (box,) = [m.value for m in app.markdown if m.value.startswith("**Warnings**")]
    assert "- Fewer matches are loaded than were played, in 2 seasons." in box
    assert "- Some shots are recorded off the pitch." in box


def test_a_failed_check_is_not_ok(built, record):
    record([*PASS, SHOTS_WARN, ("marts", "test", "not_null_mart_x", "fail", 4)])
    assert status(run_page(PAGE)) == (
        "error",
        "**Data not OK:** 1 check failed, 3 checks passed, 1 warning.",
    )


def test_no_build_yet(built, record):
    kind, line = status(run_page(PAGE))
    assert (kind, line.split(" no ")[0]) == ("info", "**Not checked yet:**")


@pytest.mark.parametrize("newer", ["load", "core"])
def test_old_marts_are_not_called_ok(built, record, engine, newer):
    record(PASS)
    if newer == "core":
        record(PASS[:3])
    else:
        with engine.begin() as conn:
            add_run(conn, "success")
        forget()
    kind, line = status(run_page(PAGE))
    assert kind == "warning" and line.startswith("**Not up to date:**")
    assert line.endswith("3 checks passed.")


# A phone. The browser tells its width through components/theme.py; here the tests do.


def named_blocks(app) -> set[str]:
    """The keys of the containers on the page whose metrics stay side by side."""
    found, todo = set(), [app.main]
    while todo:
        for child in getattr(todo.pop(), "children", {}).values():
            todo.append(child)
            if "-numbers" in (name := str(getattr(child.proto, "id", ""))):
                found.add(name.rsplit("-", 1)[1])
    return found


def column_widths(table) -> dict[str, int]:
    return {
        name: how["width"]
        for name, how in json.loads(table.proto.columns).items()
        if how.get("width")
    }


def test_leagues_opens_with_the_points_in_sight_on_a_phone(full_season):
    phone, wide = run_page("league_analysis.py", _phone=True), run_page("league_analysis.py")
    table = phone.dataframe[0]
    assert phone.segmented_control[0].value == "Short"
    assert table.value.columns.tolist() == ["Pos", "Team", "Pl", "W", "GD", "Pts"]
    widths = column_widths(table)
    assert list(widths) == table.value.columns.tolist() and sum(widths.values()) <= 356
    assert wide.segmented_control[0].value == "Full"
    assert set(column_widths(wide.dataframe[0])) <= {"Team"}
    phone.segmented_control[0].select("Full").run()
    assert "xGD" in phone.dataframe[0].value


def turned(app, phone: bool) -> str:
    """The columns chosen after the screen changes its width, as follow_browser reports it."""
    app.session_state["_phone"] = phone
    app.run()
    chosen = app.segmented_control[0].value
    assert ("xGD" in app.dataframe[0].value) == (chosen == "Full")
    return chosen


def test_the_chosen_columns_survive_turning_the_phone(full_season):
    app = run_page("league_analysis.py", _phone=True)
    app.segmented_control[0].select("Full").run()
    assert [turned(app, phone) for phone in (False, True)] == ["Full", "Full"]
    app.segmented_control[0].select("Short").run()
    assert app.segmented_control[0].value == "Short"
    assert [turned(app, phone) for phone in (False, True)] == ["Short", "Short"]


def test_without_a_choice_the_columns_follow_the_screen(full_season):
    app = run_page("league_analysis.py", _phone=True)
    assert [turned(app, phone) for phone in (False, True)] == ["Full", "Short"]


def test_the_home_tables_fit_a_phone_with_the_same_figures(full_season, change):  # noqa: F811
    for team, name in ((101, "Borussia Mönchengladbach"), (102, "Bayer Leverkusen")):
        change(
            "mart_match_summary",
            "UPDATE marts.mart_match_summary SET "
            "team_name = CASE WHEN team_id = :team THEN :name ELSE team_name END, "
            "opponent_name = CASE WHEN team_id = :team THEN opponent_name ELSE :name END",
            team=team,
            name=name,
        )
    change("mart_league_table", "UPDATE marts.mart_league_table SET xg_difference = 1.0 / 3")
    phone, wide = run_page("overview.py", _phone=True), run_page("overview.py")
    assert big_numbers(phone) == big_numbers(wide)
    assert len(phone.dataframe) == 3 and len(wide.dataframe) == 4
    for small, large in zip(phone.dataframe, wide.dataframe, strict=False):
        assert small.value.equals(large.value)
        assert sum(column_widths(small).values()) <= 356
    # As wide as what is shown, not as the value behind it; on a wide screen Streamlit decides.
    xgd = phone.dataframe[1]
    assert len(str(xgd.value["xGD"].iloc[0])) > 6 and column_widths(xgd)["xGD"] < 60
    assert "xGD" not in column_widths(wide.dataframe[1])
    wins = phone.dataframe[2]
    assert wins.value["Match"].tolist() == ["Borussia Mönchengladbach 2–1 Bayer Leverkusen"]
    assert wins.proto.row_height == 66 and not phone.dataframe[0].proto.row_height


def test_the_coverage_list_of_a_phone_has_the_figures_of_the_table(full_season, change):  # noqa: F811
    copy_row(
        change,
        "mart_coverage",
        "competition_id = 2 AND season_id = 27",
        competition_id=99,
        competition_name="1. Z League",
        matches_loaded=3,
        expected_matches=None,
        missing_matches=None,
        shots=70,
        goals=7,
        goals_per_match=2.333,
    )
    listed = [m.value for m in run_page("overview.py", _phone=True).markdown if "Shots:" in m.value]
    # The season counts own goals in; what is not known is a dash, not a zero.
    assert listed == [
        "**1. Z League 2015/2016** · Full season  \n"
        "Matches: 3 loaded, – expected, – missing  \n"
        "Shots: 70 · Goals: 7, 2.33 per match",
        "**Premier League 2015/2016** · Full season  \n"
        "Matches: 2 loaded, 2 expected, 0 missing  \n"
        "Shots: 6 · Goals: 5, 2.50 per match",
    ]


@pytest.mark.parametrize(
    ("name", "keys"),
    [
        ("league_analysis.py", {"numbers_league"}),
        (PAGE, {"numbers_freshness", "numbers_build"}),
    ],
)
def test_metrics_stay_side_by_side(full_season, name, keys):
    """page_style lays out the containers with these keys, see tests/unit/test_phone.py."""
    assert named_blocks(run_page(name)) == keys
