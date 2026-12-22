"""dbt build on the synthetic fixtures, in the throwaway database (M2).

The fixtures and their traps are described in tests/fixtures/make_fixtures.py. Match 1 lasts
2850 + 2880 = 5730 s (95.50 min); match 2 lasts 2770 + 2730 = 5500 s (91.67 min).
"""

import json
import subprocess
from decimal import Decimal

import pytest
from sqlalchemy import text

from goallens.db import repository
from goallens.load import LOCK_KEY, LoadLocked
from goallens.transform import (
    DBT_PROJECT,
    MANIFEST,
    SELECTION,
    TransformError,
    _dbt_env,
    run_marts,
    run_transform,
)
from tests.integration.conftest import latest_results, rows
from tests.integration.test_repository import add_run, undo_results  # noqa: F401  (fixture)

pytestmark = pytest.mark.integration

M1, M2 = 9000001, 9000002
EXPECTED_WARNINGS = {
    "fact_shots_location_in_pitch",  # the corner kick scored from [120.2, 1.0]
    "assert_matches_not_below_expected",  # 2 of 380 matches
    "assert_shots_per_match_plausible",  # 3 in-game shots per fixture match
}


def test_build_passes_with_only_the_expected_warnings(built, engine):
    assert built == (0, 0)
    results = latest_results(engine)
    assert {name for name, _, status in results if status == "warn"} == EXPECTED_WARNINGS
    assert {status for _, _, status in results} <= {"pass", "warn", "success"}


def test_every_test_is_recorded(built, engine):
    manifest = json.loads(MANIFEST.read_text())
    tests = {n["name"] for n in manifest["nodes"].values() if n["resource_type"] == "test"}
    unit_tests = {n["name"] for n in manifest["unit_tests"].values()}
    recorded = latest_results(engine)
    assert {name for name, kind, _ in recorded if kind == "test"} == tests
    assert {name for name, kind, _ in recorded if kind == "unit_test"} == unit_tests


def test_dbt_creates_only_its_own_schemas(built, engine):
    schemas = rows(
        engine,
        "SELECT schema_name FROM information_schema.schemata "
        "WHERE schema_name ~ 'staging|core|features|marts'",
    )
    assert sorted(schemas) == [("core",), ("features",), ("marts",), ("staging",)]


def test_model_input_has_only_the_shots_a_model_can_score(built, engine):
    """Not the penalty (2013), the shot from outside the pitch (1007) or the shootout. The goal of
    1007 still counts: 2012 shoots one down, 2016 at 1-1."""
    found = rows(
        engine,
        "SELECT s.player_id, i.assist_type, i.score_diff_before_shot, i.under_pressure, i.is_goal "
        "FROM features.shot_model_input AS i INNER JOIN core.fact_shots AS s USING (shot_id) "
        "ORDER BY s.match_id, s.event_index",
    )
    assert found == [
        (1010, "pass", 0, True, True),
        (2010, "none", -1, False, False),
        (2012, "none", -1, False, True),
        (2016, "none", 0, False, False),
    ]


@pytest.mark.parametrize(
    ("match_id", "player_id", "minutes", "appeared", "is_starter", "sent_off"),
    [
        (M1, 1001, "95.50", True, True, False),  # whole match, added time included
        (M1, 2004, "57.50", True, True, True),  # Second Yellow at 2850 + 600 s
        (M1, 2006, "47.50", True, True, True),  # Red Card after Half End: clamped to 2850 s
        (M1, 1009, "67.50", True, True, True),  # off at 2850 + 1200 s, red card afterwards
        (M1, 1015, "0", False, False, True),  # red card on the bench
        (M1, 1016, "0", False, False, False),  # unused substitute
        (M1, 1011, "47.51", True, True, False),  # half-time substitution at 2850.5 s
        (M1, 1012, "47.99", True, False, False),  # its replacement: 5730 - 2850.5 s
        (M1, 2016, "13.00", True, False, False),  # on at 2850 + 2100 s, for Away FC
        (M2, 2016, "35.50", True, False, False),  # on at 2770 + 600 s, for Home FC
        (M2, 2005, "88.17", True, True, False),  # off 1200-1410 s: 5500 - 210 s
        (M2, 2011, "46.17", True, True, False),  # off at the start of period 2 (2770 s)
    ],
)
def test_minutes_played_match_hand_calculation(
    built, engine, match_id, player_id, minutes, appeared, is_starter, sent_off
):
    found = rows(
        engine,
        "SELECT minutes_played, appeared, is_starter, sent_off "
        "FROM core.fact_player_appearances WHERE match_id = :m AND player_id = :p",
        m=match_id,
        p=player_id,
    )
    assert found == [(Decimal(minutes), appeared, is_starter, sent_off)]


def test_a_player_can_play_for_two_teams(built, engine):
    teams = rows(
        engine,
        "SELECT match_id, team_id FROM core.fact_player_appearances "
        "WHERE player_id = 2016 ORDER BY match_id",
    )
    assert teams == [(M1, 102), (M2, 101)]


def test_dim_player_has_one_repaired_name_per_player(built, engine):
    assert rows(engine, "SELECT count(*), count(DISTINCT player_id) FROM core.dim_player") == [
        (33, 33)
    ]
    chosen = rows(
        engine,
        "SELECT player_id, player_name, country_name FROM core.dim_player "
        "WHERE player_id IN (1003, 1004) ORDER BY 1",
    )
    # 1004: England once, Wales once; the tie goes to the latest match.
    assert chosen == [(1003, "Jack O'Name", "England"), (1004, "Player 1004", "Wales")]


def test_out_of_pitch_shot_is_kept_and_flagged(built, engine):
    shot = rows(
        engine,
        "SELECT shot_id::text, has_valid_location, is_goal FROM core.fact_shots WHERE x > 120",
    )
    assert len(shot) == 1 and shot[0][1:] == (False, True)
    flagged = rows(
        engine,
        "SELECT event_id::text, type_name, reason_code FROM core.flagged_events ORDER BY 2, 3",
    )
    assert [f[1:] for f in flagged] == [
        ("Pass", "location_out_of_range"),
        ("Shot", "location_out_of_range"),
        ("Shot", "penalty_shootout"),
        ("Shot", "penalty_shootout"),
    ]
    assert shot[0][0] in {f[0] for f in flagged}


def test_shootout_shots_are_not_in_fact_shots(built, engine):
    assert rows(engine, "SELECT count(*), max(period) FROM core.fact_shots") == [(6, 2)]


def test_coverage_class(built, engine):
    classes = rows(
        engine,
        "SELECT competition_id, season_id, matches_loaded, coverage_class "
        "FROM core.dim_competition_season ORDER BY 1",
    )
    assert classes == [(2, 27, 2, "sparse"), (11, 27, 0, "not_loaded")]


def test_the_two_builds_share_no_test_and_miss_none(built, settings):
    """A test outside both would never run; in both, it could run before its tables exist."""

    def tests(*selection):
        kinds = ["--resource-type", "test", "--resource-type", "unit_test"]
        found = subprocess.run(
            ["dbt", "ls", "--quiet", "--profiles-dir", ".", *kinds, *selection],
            cwd=DBT_PROJECT,
            env=_dbt_env(settings),
            check=True,
            capture_output=True,
            text=True,
        )
        return found.stdout.split()

    core, marts = tests(*SELECTION["core"]), tests(*SELECTION["marts"])
    assert core and marts
    assert sorted(core + marts) == sorted(tests())


@pytest.mark.parametrize("run", [run_transform, run_marts])
def test_builds_refuse_to_run_during_a_load(built, engine, settings, run):
    with engine.connect() as other:
        other.execute(text("SELECT pg_advisory_lock(:k)"), {"k": LOCK_KEY})
        with pytest.raises(LoadLocked, match="another goallens command is running"):
            run(settings, engine)
        other.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": LOCK_KEY})


def test_marts_ask_for_a_transform_when_no_core_build_is_recorded(built, engine, settings):
    """The state right after migration 0005, whose old rows are all 'marts'."""
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE meta.dq_results RENAME TO dq_results_away"))
        conn.execute(
            text(
                "CREATE TABLE meta.dq_results AS "
                "SELECT * FROM meta.dq_results_away WHERE step = 'marts'"
            )
        )
    try:
        with pytest.raises(TransformError, match="run make transform first"):
            run_marts(settings, engine)
    finally:
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE meta.dq_results"))
            conn.execute(text("ALTER TABLE meta.dq_results_away RENAME TO dq_results"))


def test_marts_are_recorded_under_the_load_that_core_read(
    built,
    engine,
    settings,
    undo_results,  # noqa: F811
):
    """A newer load that was not transformed yet is not what the marts show."""
    core = "SELECT DISTINCT run_id FROM meta.dq_results WHERE step = 'core'"
    [(core_run,)] = rows(engine, core)
    last = rows(engine, "SELECT max(id) FROM meta.dq_results")[0][0]
    with engine.begin() as conn:
        add_run(conn, "success")
    newest = "SELECT run_id FROM meta.pipeline_runs ORDER BY started_at DESC LIMIT 1"
    assert rows(engine, newest) != [(core_run,)]
    assert run_marts(settings, engine) == 0
    recorded = "SELECT DISTINCT run_id FROM meta.dq_results WHERE id > :last"
    assert rows(engine, recorded, last=last) == [(core_run,)]


def test_score_mismatch_fails_the_build_and_is_recorded(built, engine, settings):
    """Runs last: it leaves the core tables built from the corrupted score."""
    set_score = text(
        "UPDATE raw.matches SET payload = jsonb_set(payload, '{home_score}', to_jsonb(:s)) "
        "WHERE match_id = :m"
    )
    with engine.begin() as conn:
        conn.execute(set_score, {"s": 5, "m": M1})
    try:
        assert run_transform(settings, engine) != 0
        failed = [(n, s) for n, kind, s in latest_results(engine) if s in ("fail", "error")]
        assert failed == [("assert_score_reconciles", "fail")]
        with pytest.raises(TransformError, match="run make transform again"):
            run_marts(settings, engine)
        assert repository.marts_behind(engine)
    finally:
        with engine.begin() as conn:
            conn.execute(set_score, {"s": 2, "m": M1})
