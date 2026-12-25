"""Home: what is loaded, how fresh it is and where the xG comes from."""

import streamlit as st

from components.common import COVERAGE, loaded_seasons, read, show_table, xg_label, xg_note
from goallens.db import repository

st.title("GoalLens")
seasons = loaded_seasons()
source = read(repository.xg_source)

st.info(
    f"xG model in use: **{xg_label(source) if source in (None, 'statsbomb') else source}**. "
    "xG is a model's estimate of the chance that a shot becomes a goal, not a measurement."
    + (" GoalLens has not activated a model of its own yet." if source == "statsbomb" else "")
)
models = read(repository.models)
active = models[models["is_active"]]
if not active.empty:
    model = active.iloc[0]
    results = model["metrics"]["test"]["metrics"]
    st.markdown(f"**Active model: `{model['model_version']}`**, test-set results:")
    boxes = st.container(horizontal=True, gap="large")
    for key, name, reading in (
        ("log_loss", "Log loss", "Lower is better."),
        ("brier", "Brier", "Lower is better."),
        ("roc_auc", "ROC-AUC", "Higher is better; 0.5 is guessing."),
    ):
        boxes.metric(name, f"{results['model'][key]:.3f}", help=reading, width="content")
    st.caption(
        f"For comparison: the baseline's log loss is {results['baseline']['log_loss']:.3f} and "
        f"StatsBomb's is {results['statsbomb']['log_loss']:.3f} (lower is better). Details are on "
        "the xG model page."
    )
xg_note(source, seasons)

matches, goals = seasons["matches_loaded"].sum(), seasons["goals"].sum()
columns = st.columns(5)
columns[0].metric("Matches", f"{matches:,}")
columns[1].metric("Events", f"{seasons['events'].sum():,}")
columns[2].metric("Shots", f"{seasons['shots'].sum():,}")
columns[3].metric("Goals", f"{goals:,}", help="Own goals included, shootout goals left out.")
columns[4].metric("Goals per match", f"{goals / matches:.2f}")

st.subheader("Data coverage")
show_table(
    seasons.assign(coverage=seasons["coverage_class"].map(COVERAGE)),
    {
        "competition_name": "League",
        "season_name": "Season",
        "coverage": "Coverage",
        "matches_loaded": "Loaded",
        "expected_matches": "Expected",
        "missing_matches": "Missing",
        "shots": "Shots",
        "goals": "Goals",
        "goals_per_match": "Goals per match",
    },
)
partial = seasons[seasons["coverage_class"] != "full"]
for season in partial.itertuples():
    # Bold, or Markdown reads "1. Bundesliga" as a numbered list.
    st.warning(
        f"**{season.competition_name} {season.season_name}** is incomplete "
        f"({COVERAGE[season.coverage_class].lower()}): no league analysis."
    )
not_loaded = len(read(repository.coverage)) - len(seasons)
st.caption(
    "Full season: enough matches to analyse clubs and the league. One club only: enough for one "
    "club. A few matches: single matches and shot maps only. "
    f"The source has {not_loaded} more seasons that are not loaded."
)

st.subheader("Data freshness")
build = read(repository.latest_build)
freshness = read(repository.freshness)
left, right = st.columns(2)
if freshness.empty:
    left.metric("Last load", "None yet")
else:
    loaded_at = freshness["loaded_at"].item()
    left.metric("Last load", f"{loaded_at:%Y-%m-%d %H:%M %Z}", help="The last successful one.")
if build.empty:
    right.metric("Last build", "None yet")
else:
    failed = build["status"].isin(["fail", "error"]).sum()
    right.metric(
        "Last build",
        f"{build['executed_at'].max():%Y-%m-%d %H:%M %Z}",
        f"{failed} failed" if failed else "Success",
        delta_color="inverse" if failed else "normal",
        delta_arrow="off",
    )
