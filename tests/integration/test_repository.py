"""Dashboard queries on the synthetic fixtures (M3)."""

import subprocess
import sys
from uuid import uuid4

import pytest
from sqlalchemy import text

from goallens.db import repository
from goallens.transform import run_transform

pytestmark = pytest.mark.integration

PL = (2, 27)
M2 = 9000002
HOME, AWAY = 101, 102


def insert_result(conn, **values):
    """Add one dq_results row for the latest load."""
    row = {
        "step": "core",
        "invocation_id": None,
        "resource_type": "invocation",
        "status": "error",
    } | values
    conn.execute(
        text("""
            INSERT INTO meta.dq_results (run_id, step, invocation_id, resource_type, status)
            SELECT run_id, :step, :invocation_id, :resource_type, :status
            FROM meta.pipeline_runs ORDER BY started_at DESC LIMIT 1
        """),
        row,
    )


@pytest.fixture
def undo_results(engine):
    """Remove the dq_results and pipeline_runs rows a test adds."""
    with engine.connect() as conn:
        last = conn.scalar(text("SELECT max(id) FROM meta.dq_results"))
    yield
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM meta.dq_results WHERE id > :last"), {"last": last})
        conn.execute(text("DELETE FROM meta.pipeline_runs WHERE commit_sha = repeat('b', 40)"))


def add_run(conn, status):
    conn.execute(
        text("""
            INSERT INTO meta.pipeline_runs (run_id, commit_sha, scope, status, finished_at)
            VALUES (gen_random_uuid(), repeat('b', 40), '[]', :status, now())
        """),
        {"status": status},
    )


def test_shot_queries_filter_by_their_arguments(built, engine):
    assert repository.match_shots(engine, M2)["player_name"].tolist() == [
        "Player 1007",
        "Player 2012",
        "Player 2016",
    ]
    assert len(repository.player_shots(engine, *PL, 2016, HOME)) == 1
    assert repository.player_shots(engine, *PL, 2016, AWAY).empty
    assert repository.player_shots(engine, 11, 27, 2016, HOME).empty
    shots = repository.club_shots(engine, *PL, HOME)
    assert shots["team_id"].value_counts().to_dict() == {HOME: 3, AWAY: 3}
    assert repository.club_shots(engine, *PL, 999).empty


def test_match_queries(built, engine):
    found = repository.matches(engine, *PL)
    assert found[["home", "away", "home_goals", "away_goals"]].values.tolist() == [
        ["Home FC", "Away FC", 2, 1],
        ["Home FC", "Away FC", 1, 1],
    ]
    assert repository.matches(engine, 11, 27).empty
    summary = repository.match_summary(engine, M2)
    assert summary["team_name"].tolist() == ["Home FC", "Away FC"]
    assert summary["xg"].tolist() == [0.07, 0.31]


def test_season_queries_offer_only_what_the_marts_hold(built, engine):
    assert len(repository.coverage(engine)) == 2
    assert repository.xg_source(engine) == "statsbomb"
    assert len(repository.players(engine, *PL)) == 30
    assert repository.club_seasons(engine).empty
    assert repository.league_seasons(engine).empty


def test_latest_build_has_every_result(built, engine):
    build = repository.latest_build(engine)
    kinds = build["resource_type"].value_counts()
    assert kinds["test"] > 150 and kinds["unit_test"] == 11
    tests = build[build["resource_type"] == "test"]
    assert "assert_score_reconciles" in tests.loc[tests["model"].isna(), "node_name"].tolist()


def test_latest_build_finds_a_build_without_results(built, engine, undo_results):
    """Such a build has a NULL invocation_id; two in a row are two builds."""
    with engine.begin() as conn:
        insert_result(conn)
        insert_result(conn)
    build = repository.latest_build(engine)
    build = build[build["step"] == "core"]
    assert build[["resource_type", "status"]].values.tolist() == [["invocation", "error"]]


def test_a_later_marts_build_does_not_hide_a_failed_core_build(built, engine, undo_results):
    assert not repository.marts_behind(engine)
    with engine.begin() as conn:
        insert_result(conn, resource_type="test", status="fail", invocation_id=uuid4())
    assert repository.marts_behind(engine)
    with engine.begin() as conn:
        insert_result(
            conn, step="marts", resource_type="model", status="success", invocation_id=uuid4()
        )
    build = repository.latest_build(engine)
    assert build[["step", "status"]].values.tolist() == [["core", "fail"], ["marts", "success"]]
    assert not repository.marts_behind(engine)


def test_freshness_notices_a_successful_load_after_the_build(built, engine, undo_results):
    assert not repository.freshness(engine)["not_built"].item()
    with engine.begin() as conn:
        add_run(conn, "failed")
    assert not repository.freshness(engine)["not_built"].item()
    with engine.begin() as conn:
        add_run(conn, "success")
    assert repository.freshness(engine)["not_built"].item()


def test_data_version_changes_with_every_transform(built, engine, settings):
    before = repository.data_version(engine)
    assert repository.data_version(engine) == before
    run_transform(settings, engine)
    assert repository.data_version(engine) != before


def test_reads_leave_no_transaction_open(built, engine):
    repository.coverage(engine)
    with engine.connect() as conn:
        idle = conn.scalar(
            text(
                "SELECT count(*) FROM pg_stat_activity "
                "WHERE datname = current_database() AND state LIKE 'idle in transaction%'"
            )
        )
    assert idle == 0


def test_club_and_league_queries_in_a_full_season(full_season, engine):
    assert repository.club_seasons(engine)["competition_name"].tolist() == ["Premier League"]
    assert repository.clubs(engine, *PL)["team_name"].tolist() == ["Away FC", "Home FC"]
    trend = repository.club_trend(engine, *PL, AWAY)
    assert trend["cumulative_points"].tolist() == [0, 1]
    table = repository.league_table(engine, *PL)
    assert table[["rank", "team_name", "points"]].values.tolist() == [
        [1, "Home FC", 4],
        [2, "Away FC", 1],
    ]
    assert repository.league_table(engine, 11, 27).empty
    assert len(repository.league_seasons(engine)) == 1
    # Full seasons come first, although La Liga is first by name.
    assert repository.coverage(engine)["competition_name"].tolist() == ["Premier League", "La Liga"]


def test_extract_and_load_need_neither_pandas_nor_scikit_learn():
    code = "import sys, goallens.cli; sys.exit('pandas' in sys.modules or 'sklearn' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0
