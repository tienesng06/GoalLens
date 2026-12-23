"""What the dashboard says about the model, from "no model" to "used by the marts" (M4).

The tests run in order: each one moves the registry one step further.
"""

import json

import numpy as np
import pytest
from sqlalchemy import text

from goallens.ml.dataset import split_by_date
from goallens.ml.evaluate import measure
from goallens.ml.shot_features import FEATURES
from goallens.ml.train import _metrics, fit, predict
from goallens.transform import run_marts
from tests.integration.test_app import (
    PAGES,
    forget,
    run_page,
    shown_names,
    use_test_database,  # noqa: F401  (fixture)
    words,
)
from tests.integration.test_scoring import A, register
from tests.integration.test_scoring import predict as write_predictions
from tests.synthetic_shots import make_shots

pytestmark = pytest.mark.integration

VERSION = "logreg-page"
NOTE = "không chứng minh mô hình tốt"
PAGE = "model_evaluation.py"
COMPARISONS = [(o, m) for o in ("baseline", "statsbomb") for m in ("log_loss", "brier")]


@pytest.fixture(scope="module")
def metrics():
    shots = make_shots()
    split = split_by_date(shots.groupby("match_date")["match_id"].nunique().items())
    dates = shots["match_date"]
    train = shots[dates <= split.train_end]
    validation = shots[(dates > split.train_end) & (dates <= split.validation_end)]
    held_out = shots[dates > split.validation_end].reset_index(drop=True)
    model = fit(train, FEATURES)
    entry = _metrics(model, train, validation)
    entry["penalties"] = {"shots": 63, "goals": 55, "interval": [0.769, 0.934]}
    test = measure(held_out, predict(model, held_out), float(np.mean(train["is_goal"])), 42)
    # Every reading the page can give, each written out in the test below.
    intervals = ([-0.02, -0.01], [-0.01, 0.002], [0.001, 0.02], [-0.001, 0.003])
    for (other, loss), interval in zip(COMPARISONS, intervals, strict=True):
        test["model_minus"][other][loss]["interval"] = interval
    test["evaluations"] = [
        {
            "at": "2026-01-02T03:04:05+00:00",
            "commit": "c" * 40,
            "test_already_seen_by": ["logreg-0"],
        }
    ]
    return entry, test


def update(engine, assignment, **params):
    with engine.begin() as conn:
        conn.execute(text(f"UPDATE ml.model_registry SET {assignment}"), params)


def everything(app) -> str:
    """All text on the page, labels and table headers included."""
    parts = [words(e) for e in (app.markdown, app.caption, app.info, app.warning, app.error)]
    parts += [m.label for m in app.metric] + [name for t in shown_names(app) for name in t]
    return "\n".join(parts)


def test_without_a_model_the_page_says_how_to_train_one(built):
    app = run_page(PAGE)
    assert "make train" in words(app.info)
    assert not app.dataframe
    overview = run_page("overview.py")
    assert "chưa kích hoạt mô hình nào" in words(overview.info)
    assert NOTE not in everything(overview)


def test_a_model_that_was_not_evaluated_shows_no_test_result(built, engine, metrics):
    with engine.begin() as conn:
        register(conn, VERSION)
    scope, features = json.dumps(["2:27"]), json.dumps(FEATURES)
    update(
        engine,
        "metrics = CAST(:m AS jsonb), training_scope = CAST(:s AS jsonb), "
        "feature_list = CAST(:f AS jsonb)",
        m=json.dumps(metrics[0]),
        s=scope,
        f=features,
    )
    app = run_page(PAGE)
    assert "Chưa có mô hình nào được kích hoạt" in words(app.info)
    assert f"model evaluate {VERSION}" in words(app.warning)
    assert "Kết quả trên tập test" not in words(app.subheader)
    assert app.dataframe[0].value["Phần"].tolist() == [
        "Train (học)",
        "Validation (chọn feature)",
    ]
    assert "55/63 = **0.873**" in words(app.markdown)
    assert "Premier League 2015/2016" in words(app.markdown)


def test_an_active_model_the_marts_do_not_use_yet_is_a_warning(built, engine, metrics):
    entry, test = metrics
    update(
        engine,
        "is_active = true, metrics = CAST(:m AS jsonb)",
        m=json.dumps(entry | {"test": test}),
    )
    for name in ("overview.py", PAGE):
        app = run_page(name)
        assert f"đang active là `{VERSION}`" in words(app.warning)
        assert "`statsbomb`" in words(app.warning) and "make score marts" in words(app.warning)
        assert NOTE not in everything(app)


def test_the_page_shows_the_registered_test_metrics(built, metrics):
    app = run_page(PAGE)
    shown = app.dataframe[0].value
    assert shown["Log loss"].tolist() == [
        metrics[1]["metrics"][name]["log_loss"] for name in ("baseline", "model", "statsbomb")
    ]
    compared = app.dataframe[1].value
    assert compared["Mô hình trừ dự đoán kia"].tolist() == [
        f"{metrics[1]['model_minus'][other][loss]['difference']:+.4f}"
        for other, loss in COMPARISONS
    ]
    assert compared["Mô hình GoalLens"].tolist() == [
        "Tốt hơn",
        "Chưa thấy khác biệt",
        "Kém hơn",
        "Chưa thấy khác biệt",
    ]
    assert "được dùng cho logreg-0" in words(app.markdown)


def test_every_page_names_the_model_once_the_marts_use_it(built, engine, settings, request):
    with engine.begin() as conn:
        write_predictions(conn, VERSION, A)
    assert run_marts(settings, engine) == 0
    request.getfixturevalue("full_season")  # the club and league pages need a full season
    for name in PAGES:
        app = run_page(name)
        page = everything(app)
        assert "tạm thời" not in page, name
        assert "đang active là" not in page, name
        assert (NOTE in page) == (name != "data_quality.py"), name
    app = run_page("match_explorer.py")
    assert {f"xG (mô hình {VERSION})", "xG (StatsBomb)"} <= set(app.dataframe[0].value.columns)
    # One penalty in the fixtures, scored, given 0.75.
    assert "Trên Premier League 2015/2016, 1 penalty nhận 0.8 xG và có 1 bàn" in words(
        run_page(PAGE).markdown
    )


def test_pages_say_that_the_model_has_not_seen_a_league(built, engine):
    """The fixture season is not in the training scope of the model the marts use."""
    update(engine, "training_scope = CAST(:s AS jsonb)", s=json.dumps(["11:27"]))
    forget()
    for name in PAGES:
        page = everything(run_page(name))
        assert NOTE not in page, name
        unseen = "chưa học trận nào của Premier League 2015/2016" in page
        assert unseen == (name != "data_quality.py"), name


def test_the_note_follows_the_model_the_marts_use_not_the_active_one(built, engine):
    """The marts still use VERSION, which has not seen the fixture season; the active model has."""
    with engine.begin() as conn:
        conn.execute(text("UPDATE ml.model_registry SET is_active = false"))
        register(conn, "logreg-newer", active=True)
        conn.execute(
            text(
                "UPDATE ml.model_registry SET training_scope = '[\"2:27\"]' "
                "WHERE model_version = 'logreg-newer'"
            )
        )
    try:
        forget()
        page = everything(run_page("league_analysis.py"))
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM ml.model_registry WHERE model_version = 'logreg-newer'"))
            conn.execute(text("UPDATE ml.model_registry SET is_active = true"))
    assert "chưa học trận nào của Premier League 2015/2016" in page
    assert NOTE not in page


@pytest.fixture
def z_league(built, engine):
    """The fixture season once more as competition 99, with the same season_id and one penalty."""
    with engine.begin() as conn:
        for table in ("mart_coverage", "mart_match_shots"):
            conn.execute(text(f"CREATE TEMP TABLE z ON COMMIT DROP AS SELECT * FROM marts.{table}"))
            conn.execute(text("DELETE FROM z WHERE competition_id <> 2"))
            conn.execute(text("UPDATE z SET competition_id = 99"))
            conn.execute(text(f"INSERT INTO marts.{table} SELECT * FROM z"))
            conn.execute(text("DROP TABLE z"))
        conn.execute(
            text(
                "UPDATE marts.mart_coverage SET competition_name = 'Z League' "
                "WHERE competition_id = 99"
            )
        )
    forget()
    yield
    with engine.begin() as conn:
        for table in ("mart_coverage", "mart_match_shots"):
            conn.execute(text(f"DELETE FROM marts.{table} WHERE competition_id = 99"))


@pytest.mark.parametrize(
    ("scope", "sentence"),
    [
        (["2:27"], "Trên Premier League 2015/2016, 1 penalty nhận 0.8 xG và có 1 bàn"),
        (["11:27"], None),  # not loaded
    ],
)
def test_the_penalty_total_covers_only_the_training_scope(z_league, engine, scope, sentence):
    update(engine, "training_scope = CAST(:s AS jsonb)", s=json.dumps(scope))
    forget()
    shown = words(run_page(PAGE).markdown)
    assert "Mỗi quả nhận tỉ lệ thành bàn" in shown
    if sentence:
        assert sentence in shown
    else:
        assert "penalty nhận" not in shown


def test_overview_names_the_seen_and_the_unseen_seasons(z_league, engine):
    update(engine, "training_scope = CAST(:s AS jsonb)", s=json.dumps(["2:27"]))
    forget()
    note = words(run_page("overview.py").caption)
    assert "số trận của Premier League 2015/2016, và" in note
    assert "chưa học trận nào của Z League 2015/2016, và" in note
