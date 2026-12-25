"""xG model: how good the xG model is, from its registry entry.

Test metrics are never computed here from the marts: those hold the training shots too.
"""

import altair as alt
import pandas as pd
import streamlit as st

from components.common import (
    BENCHMARK_XG,
    in_scope,
    loaded_seasons,
    read,
    season_names,
    show_table,
    xg_label,
    xg_note,
)
from components.theme import colours
from components.verdicts import LOSSES, conclusions, reading
from goallens.db import repository

st.title("xG model")
palette = colours()
models = read(repository.models)
if models.empty:
    st.info("No model yet. Run `make train` to train one; the numbers use StatsBomb's xG.")
    st.stop()

models = models.set_index("model_version")
states = models["is_active"].map({True: "active", False: "not active"})
version = st.selectbox("Model", models.index, format_func=lambda v: f"{v} ({states[v]})")
model = models.loc[version]
metrics = model["metrics"]
test = metrics.get("test")
source = read(repository.xg_source)
scope = read(repository.coverage)
keys = scope["competition_id"].astype(str) + ":" + scope["season_id"].astype(str)
labels = dict(zip(keys, scope["competition_name"] + " " + scope["season_name"], strict=True))
trained_on = [labels.get(key, key) for key in model["training_scope"]]

if test:
    st.info("\n".join(f"- {sentence}" for sentence in conclusions(test, trained_on)))
    st.caption(
        "Lower is better for both measures. Better or worse: the 95% confidence interval of the "
        "difference leaves out zero. No clear difference: it does not."
    )
if not models["is_active"].any():
    st.info(
        "No model is active, so the numbers use StatsBomb's xG. "
        "To activate one: `uv run goallens model activate <version>`, then `make score marts`."
    )
xg_note(source, loaded_seasons(), on_model_page=True)

# In display order: jsonb does not keep the order of keys.
NAMES = {
    "baseline": "Baseline (goal rate of the training set)",
    "model": "GoalLens model",
    "statsbomb": BENCHMARK_XG,
}


def interval(low: float, high: float, digits: int = 4) -> str:
    return f"{low:.{digits}f} to {high:.{digits}f}"


def reliability_chart(name: str, colour: str, top: float) -> alt.LayerChart:
    """Observed goal rate against mean prediction, with the baseline's single point."""
    bins = pd.DataFrame(test["reliability"][name])
    baseline = pd.DataFrame(test["reliability"]["baseline"])
    axis = alt.Scale(domain=[0, top], nice=False)
    perfect = (
        alt.Chart(pd.DataFrame({"x": [0, top], "y": [0, top]}))
        .mark_line(color=palette.grey, strokeWidth=1.5, strokeDash=[6, 4])
        .encode(
            alt.X(
                "x:Q",
                title="Average xG of the group",
                scale=axis,
                axis=alt.Axis(format=".1f", tickMinStep=0.1),
            ),
            alt.Y("y:Q", title="Actual goal rate", scale=axis, axis=alt.Axis(format=".0%")),
        )
    )
    tooltip = [
        alt.Tooltip("shots:Q", title="Shots"),
        alt.Tooltip("goals:Q", title="Goals"),
        alt.Tooltip("predicted:Q", title="Average xG", format=".3f"),
        alt.Tooltip("observed:Q", title="Actual goal rate", format=".3f"),
        alt.Tooltip("low:Q", title="95% CI from", format=".3f"),
        alt.Tooltip("high:Q", title="to", format=".3f"),
    ]
    layers = perfect
    for data, ink, shape in ((baseline, palette.ink, "diamond"), (bins, colour, "circle")):
        base = alt.Chart(data).encode(alt.X("predicted:Q", scale=axis), tooltip=tooltip)
        layers += base.mark_rule(color=ink, strokeWidth=1.5).encode(
            alt.Y("low:Q", scale=axis), alt.Y2("high:Q")
        )
        layers += base.mark_point(
            color=ink,
            fill=ink,
            shape=shape,
            size=80,
            opacity=1,
            stroke=palette.surface,
            strokeWidth=1.5,
        ).encode(alt.Y("observed:Q", scale=axis))
    return layers.properties(height=340)


def roc_chart() -> alt.LayerChart:
    names = [NAMES["model"], NAMES["statsbomb"]]
    curves = pd.concat(
        pd.DataFrame(test["roc"][name], columns=["fpr", "tpr"]).assign(name=NAMES[name], order=i)
        for i, name in enumerate(("model", "statsbomb"))
    )
    curves["step"] = range(len(curves))
    chance = alt.Chart(pd.DataFrame({"fpr": [0, 1], "tpr": [0, 1]}))
    return (
        chance.mark_line(color=palette.grey, strokeWidth=1.5, strokeDash=[6, 4]).encode(
            alt.X("fpr:Q", title="False alarms (no goal, but ranked high)"),
            alt.Y("tpr:Q", title="Share of goals caught"),
        )
        + alt.Chart(curves)
        .mark_line(strokeWidth=2)
        .encode(
            alt.X("fpr:Q"),
            alt.Y("tpr:Q"),
            order="step:Q",
            color=alt.Color(
                "name:N",
                title=None,
                scale=alt.Scale(domain=names, range=[palette.blue, palette.orange]),
                legend=alt.Legend(orient="top", labelLimit=300),
            ),
            tooltip=[
                alt.Tooltip("name:N", title="Prediction"),
                alt.Tooltip("fpr:Q", title="False alarms", format=".2f"),
                alt.Tooltip("tpr:Q", title="Goals caught", format=".2f"),
            ],
        )
    ).properties(height=380)


def show_test() -> None:
    part = test["partition"]
    st.subheader("Test-set results")
    st.caption(
        f"{part['shots']:,} non-penalty shots, {part['goals']} goals, {part['matches']} matches "
        f"from {part['first']} to {part['last']}. The model did not learn from these matches."
    )
    rows = [
        {
            "name": NAMES[name],
            "roc_auc": m["roc_auc"],
            "mean_xg": m["mean_xg"],
        }
        | {loss: m[loss] for loss in LOSSES}
        | {f"{loss}_ci": interval(*m[f"{loss}_interval"]) for loss in LOSSES}
        for name in NAMES
        for m in [test["metrics"][name]]
    ]
    show_table(
        pd.DataFrame(rows),
        {
            "name": "Prediction",
            "log_loss": "Log loss",
            "log_loss_ci": "Log loss, 95% CI",
            "brier": "Brier",
            "brier_ci": "Brier, 95% CI",
            "roc_auc": "ROC-AUC",
            "mean_xg": "Average xG",
        },
        decimals=4,
    )
    differences = [
        {
            "other": NAMES[other],
            "loss": LOSSES[loss],
            "difference": f"{d['difference']:+.4f}",
            "ci": interval(*d["interval"]),
            "reading": reading(*d["interval"]),
        }
        for other, by_loss in test["model_minus"].items()
        for loss in LOSSES
        for d in [by_loss[loss]]
    ]
    st.markdown("**The GoalLens model against each other prediction**")
    show_table(
        pd.DataFrame(differences),
        {
            "other": "Compared with",
            "loss": "Metric",
            "difference": "Difference",
            "ci": "95% CI",
            "reading": "GoalLens model",
        },
    )
    st.caption(
        "Log loss and Brier: lower is better. ROC-AUC: higher is better, 0.5 is guessing. "
        "Difference: the GoalLens model minus the other prediction. "
        "The confidence intervals resample whole matches, because the shots of one match are not "
        "independent. StatsBomb is only a reference: it is not known whether their model learned "
        "from these matches, and they may use information this model does not have, such as the "
        "positions of the goalkeeper and defenders."
    )

    st.subheader("Are the probabilities right? (calibration)")
    points = [b for bins in test["reliability"].values() for b in bins]
    top = min(1.0, 0.05 + max(max(b["high"], b["predicted"]) for b in points))
    panels = (("model", palette.blue), ("statsbomb", palette.orange))
    for column, (name, colour) in zip(st.columns(2), panels, strict=True):
        with column:
            st.markdown(f"**{NAMES[name]}**")
            st.altair_chart(reliability_chart(name, colour, top), width="stretch")
    st.caption(
        "Each dot is a tenth of the shots, ordered by xG; the vertical line is the 95% CI. Dashed "
        "line: xG equals the actual goal rate. A dot above it: the model's estimate is too low. "
        "Diamond: the baseline, which has a single value and so a single point."
    )
    with st.expander("Chart data (calibration)"):
        bins = pd.DataFrame(
            {"name": NAMES[name]} | b for name in NAMES for b in test["reliability"][name]
        )
        bins["ci"] = [interval(b.low, b.high, 3) for b in bins.itertuples()]
        columns = {
            "name": "Prediction",
            "shots": "Shots",
            "goals": "Goals",
            "predicted": "Average xG",
            "observed": "Actual goal rate",
            "ci": "95% CI",
        }
        show_table(bins, columns, decimals=3)

    st.subheader("Ranking shots (ROC curve)")
    st.altair_chart(roc_chart(), width="stretch")
    st.caption(
        "The closer the line is to the top left, the higher goals rank above other shots. "
        "Dashed line: the baseline, which gives every shot the same xG and so cannot rank them "
        "(AUC 0.5)."
    )

    st.subheader("Where the model is wrong")
    groups = pd.DataFrame(test["groups"])
    dimensions = {
        "distance": "Distance to goal",
        "angle": "Shot angle (radians)",
        "body_part": "Body part",
        "shot_type": "Shot type",
    }
    groups["dimension"] = groups["dimension"].map(dimensions)
    groups["note"] = groups["small"].map({True: "Small sample", False: ""})
    show_table(
        groups,
        {
            "dimension": "Split by",
            "group": "Group",
            "shots": "Shots",
            "goals": "Actual goals",
            "xg": "Model xG",
            "statsbomb_xg": BENCHMARK_XG,
            "log_loss": "Log loss",
            "note": "Note",
        },
    )
    st.caption(
        "Compare actual goals with model xG. Distances are in StatsBomb pitch units (the pitch is "
        "120 long and 80 wide). In a group with few shots, a gap of a few goals is normal."
    )


def show_penalties() -> None:
    st.subheader("Penalties")
    p = metrics["penalties"]
    low, high = p["interval"]
    st.markdown(
        f"The model does not score penalties. Each one gets the goal rate of the training period: "
        f"{p['goals']}/{p['shots']} = **{p['goals'] / p['shots']:.3f}** "
        f"(95% CI: {interval(low, high, 3)}), a small sample."
    )
    # Only the seasons the model learned from: it is not measured on the others.
    seasons = loaded_seasons()
    seasons = seasons[in_scope(seasons, model["training_scope"])]
    if source == version and not seasons.empty:
        used = next(read(repository.penalties, model["training_scope"]).itertuples())
        names = ", ".join(season_names(seasons))
        penalties = "1 penalty" if used.shots == 1 else f"{used.shots} penalties"
        goals = "1 goal" if used.goals == 1 else f"{used.goals} goals"
        st.markdown(
            f"In {names}, {penalties} got {used.xg:.1f} xG and brought {goals}, so G − xG with "
            f"penalties is off by {used.goals - used.xg:+.1f} because of this rate alone. npxG and "
            "non-penalty G − xG are not affected."
        )


def show_training() -> None:
    st.subheader("How the model was trained")
    partitions = metrics["partitions"] | ({"test": test["partition"]} if test else {})
    names = {
        "train": "Train (learning)",
        "validation": "Validation (choosing features)",
        "test": "Test (final result)",
    }
    table = pd.DataFrame({"name": names[name]} | p for name, p in partitions.items())
    losses = {name: metrics[name]["model"]["log_loss"] for name in ("train", "validation")}
    if test:
        losses["test"] = test["metrics"]["model"]["log_loss"]
    table["log_loss"] = [f"{losses[name]:.4f}" for name in partitions]
    show_table(
        table,
        {
            "name": "Part",
            "first": "First match",
            "last": "Last match",
            "matches": "Matches",
            "shots": "Shots",
            "goals": "Goals",
            "log_loss": "Log loss of the model",
        },
    )
    st.markdown(
        f"- Data: {', '.join(trained_on)}. "
        "Split by match date; no match is cut in two.\n"
        f"- Features: {', '.join(f'`{f}`' for f in model['feature_list'])}.\n"
        f"- Trained at {model['trained_at']:%Y-%m-%d %H:%M %Z}, version `{version}`."
    )
    if test:
        uses = [
            f"{e['at'][:16].replace('T', ' ')} UTC, commit `{e['commit'][:12]}`"
            + (
                f", after the test set had been used for {', '.join(e['test_already_seen_by'])}"
                if e["test_already_seen_by"]
                else ""
            )
            for e in test["evaluations"]
        ]
        times = "once" if len(uses) == 1 else f"{len(uses)} times"
        st.markdown(f"- The test set was opened {times} for this model: {'; '.join(uses)}.")


if test:
    show_test()
else:
    st.warning(
        "This model was not evaluated on the test set, so it cannot be activated yet. "
        f"Run `uv run goallens model evaluate {version}`."
    )
show_penalties()
show_training()
st.caption(
    f"The other pages use this xG: {xg_label(source) if source in (None, 'statsbomb') else source}."
)
