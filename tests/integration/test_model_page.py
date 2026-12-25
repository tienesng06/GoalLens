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
    assert_only_the_theme_changes,
    everything,
    forget,
    html_text,
    run_page,
    use_test_database,  # noqa: F401  (fixture)
    words,
)
from tests.integration.test_scoring import A, register
from tests.integration.test_scoring import predict as write_predictions
from tests.synthetic_shots import make_shots

pytestmark = pytest.mark.integration

VERSION = "logreg-page"
NOTE = "is not proof of a good model"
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


def test_without_a_model_the_page_says_how_to_train_one(built):
    app = run_page(PAGE)
    assert "make train" in words(app.info)
    assert not app.dataframe
    overview = run_page("overview.py")
    assert "has not activated a model" in words(overview.info)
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
    assert "No model is active" in words(app.info)
    assert f"model evaluate {VERSION}" in words(app.warning)
    assert "Measured on" not in words(app.info)  # nothing to conclude yet
    assert "Test-set results" not in words(app.subheader)
    assert app.dataframe[0].value["Part"].tolist() == [
        "Train (learning)",
        "Validation (choosing features)",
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
        assert f"active model is `{VERSION}`" in words(app.warning)
        assert "`statsbomb`" in words(app.warning) and "make score marts" in words(app.warning)
        assert NOTE not in everything(app)


def test_the_page_shows_the_registered_test_metrics(built, metrics):
    app = run_page(PAGE)
    shown = app.dataframe[0].value
    assert shown["Log loss"].tolist() == [
        metrics[1]["metrics"][name]["log_loss"] for name in ("baseline", "model", "statsbomb")
    ]
    compared = app.dataframe[1].value
    assert compared["Difference"].tolist() == [
        f"{metrics[1]['model_minus'][other][loss]['difference']:+.4f}"
        for other, loss in COMPARISONS
    ]
    assert compared["GoalLens model"].tolist() == [
        "Better",
        "No clear difference",
        "Worse",
        "No clear difference",
    ]
    assert "been used for logreg-0" in words(app.markdown)


def test_the_page_says_how_to_read_better_and_worse(built):
    """The words must be those of verdicts.reading: a loss, and an interval on one side of zero."""
    assert (
        "Lower is better for both measures. Better or worse: the 95% confidence interval of the "
        "difference leaves out zero. No clear difference: it does not."
    ) in [c.value for c in run_page(PAGE).caption]


def conclusions(app) -> list[str]:
    (box,) = [i.value for i in app.info if "Measured on" in i.value]
    return box.split("\n")


def test_the_page_opens_with_three_conclusions_from_the_registry(built, metrics):
    test = metrics[1]

    def numbers(other):
        ours, theirs = test["metrics"]["model"], test["metrics"][other]
        return ", ".join(
            f"{label} {ours[loss]:.4f} against {theirs[loss]:.4f}"
            for loss, label in (("log_loss", "Log loss"), ("brier", "Brier"))
        )

    app = run_page(PAGE)
    assert conclusions(app) == [
        "- **Mixed against guessing the average goal rate: better on Log loss, no clear difference "
        f"on Brier.** {numbers('baseline')}.",
        "- **Mixed against StatsBomb's xG: worse on Log loss, no clear difference on Brier.** "
        f"{numbers('statsbomb')}.",
        f"- **Measured on {test['partition']['matches']} matches only,** the last of "
        "Premier League 2015/2016. How good it is in other leagues and seasons is not known.",
    ]
    order = [e.type for e in app.main if e.type in ("info", "subheader", "arrow_data_frame")]
    assert order[0] == "info"  # above every table and heading


def test_the_conclusions_change_with_the_registry(built, engine, metrics):
    """A model worse than guessing, on other matches."""
    entry, test = json.loads(json.dumps(metrics))
    test["metrics"]["model"] |= {"log_loss": 0.4112, "brier": 0.1203}
    test["metrics"]["baseline"] |= {"log_loss": 0.3344, "brier": 0.0951}
    for loss in ("log_loss", "brier"):
        test["model_minus"]["baseline"][loss]["interval"] = [0.01, 0.12]
        test["model_minus"]["statsbomb"][loss]["interval"] = [-0.03, 0.04]
    test["partition"]["matches"] = 12
    write = "metrics = CAST(:m AS jsonb), training_scope = CAST(:s AS jsonb)"
    update(engine, write, m=json.dumps(entry | {"test": test}), s=json.dumps(["2:27", "99:1"]))
    try:
        forget()
        app = run_page(PAGE)
    finally:
        update(engine, write, m=json.dumps(entry | {"test": metrics[1]}), s=json.dumps(["2:27"]))
    worse, unclear, measured = conclusions(app)
    assert worse == (
        "- **Worse than guessing the average goal rate.** "
        "Log loss 0.4112 against 0.3344, Brier 0.1203 against 0.0951."
    )
    assert unclear.startswith("- **No clear difference from StatsBomb's xG.** Log loss 0.4112")
    # A season that is not loaded has no name: its key, here and under Training.
    assert measured.startswith(
        "- **Measured on 12 matches only,** the last of Premier League 2015/2016, 99:1."
    )
    assert "- Data: Premier League 2015/2016, 99:1. " in words(app.markdown)


def test_the_theme_changes_colours_only_on_the_model_page(built):
    assert assert_only_the_theme_changes(PAGE) == 3


def test_every_page_names_the_model_once_the_marts_use_it(built, engine, settings, request):
    with engine.begin() as conn:
        write_predictions(conn, VERSION, A)
    assert run_marts(settings, engine) == 0
    request.getfixturevalue("full_season")  # the club and league pages need a full season
    for name in PAGES:
        app = run_page(name)
        page = everything(app)
        assert "temporary" not in page, name
        assert "active model is" not in page, name
        assert (NOTE in page) == (name != "data_quality.py"), name
        assert f"xG model: GoalLens · {VERSION}" in words(app.main.caption), name
        assert ("See the xG model page" in page) == (name not in ("data_quality.py", PAGE)), name
    app = run_page("match_explorer.py")
    assert {"xG", "xG (StatsBomb)"} <= set(app.dataframe[0].value.columns)
    assert "GoalLens does not see the goalkeeper or the defenders" in words(app.caption)
    assert "|xG (StatsBomb)|" in html_text(app)
    # One penalty in the fixtures, scored, given 0.75.
    assert "In Premier League 2015/2016, 1 penalty got 0.8 xG and brought 1 goal" in words(
        run_page(PAGE).markdown
    )


def test_pages_say_that_the_model_has_not_seen_a_league(built, engine):
    """The fixture season is not in the training scope of the model the marts use."""
    update(engine, "training_scope = CAST(:s AS jsonb)", s=json.dumps(["11:27"]))
    forget()
    for name in PAGES:
        page = everything(run_page(name))
        assert NOTE not in page, name
        unseen = "has not seen any match of Premier League 2015/2016" in page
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
    assert "has not seen any match of Premier League 2015/2016" in page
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
        (["2:27"], "In Premier League 2015/2016, 1 penalty got 0.8 xG and brought 1 goal"),
        (["11:27"], None),  # not loaded
    ],
)
def test_the_penalty_total_covers_only_the_training_scope(z_league, engine, scope, sentence):
    update(engine, "training_scope = CAST(:s AS jsonb)", s=json.dumps(scope))
    forget()
    shown = words(run_page(PAGE).markdown)
    assert "Each one gets the goal rate" in shown
    if sentence:
        assert sentence in shown
    else:
        assert "penalty got" not in shown


def test_overview_names_the_seen_and_the_unseen_seasons(z_league, engine):
    update(engine, "training_scope = CAST(:s AS jsonb)", s=json.dumps(["2:27"]))
    forget()
    note = everything(run_page("overview.py"))
    assert "of the matches of Premier League 2015/2016, and" in note
    assert "has not seen any match of Z League 2015/2016, and" in note
