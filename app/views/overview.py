"""Home: what GoalLens is, the best of one league, and what is loaded."""

import pandas as pd
import streamlit as st

from components.choices import pick_season
from components.common import (
    COVERAGE,
    MISSING,
    loaded_seasons,
    read,
    show_table,
    xg_label,
    xg_note,
)
from components.header import show_header
from components.theme import is_phone
from goallens.db import repository

st.title("GoalLens")
seasons = loaded_seasons()
source = read(repository.xg_source)

matches, goals = seasons["matches_loaded"].sum(), seasons["goals"].sum()
show_header(
    "GoalLens shows how good every chance was, not only who scored.",
    " · ".join([*seasons["competition_name"].unique(), *seasons["season_name"].unique()]),
    [
        ("Matches", f"{matches:,}", f"{seasons['events'].sum():,} events"),
        ("Shots", f"{seasons['shots'].sum():,}", "shootouts left out"),
        ("Goals", f"{goals:,}", f"{goals / matches:.2f} per match, own goals included"),
    ],
)
st.info(
    "xG is a model's estimate of the chance that a shot becomes a goal, not a measurement. "
    f"Model in use: **{xg_label(source) if source in (None, 'statsbomb') else source}**."
    + (" GoalLens has not activated a model of its own yet." if source == "statsbomb" else "")
)
st.page_link(
    "views/model_evaluation.py", label="How good is the xG model?", icon=":material/arrow_forward:"
)
xg_note(source, seasons)

st.subheader("Best of the season")
with st.columns(3)[0]:
    season = pick_season(seasons)
if season.coverage_class != "full":
    st.warning(f"Covers only the {season.matches_loaded} loaded matches, not the whole season.")
keys = int(season.competition_id), int(season.season_id)
# Not three in one row: with the names of Ligue 1 the last columns would not fit.
scorers_box, xgd_box = st.columns([3, 2])
with scorers_box:
    st.markdown("**Top scorers**")
    if season.coverage_class == "sparse":
        st.info("Too few matches for season figures.")
    else:
        # Stable: level on goals, the order of the query stays, most minutes first.
        players = read(repository.players, *keys)
        show_table(
            players.sort_values("goals", ascending=False, kind="stable").head(),
            {"player_name": "Player", "team_name": "Team", "goals": "Goals"},
            links=("player_name", "team_name"),
            bold=("goals",),
        )
        st.caption("Goals for one team. Level on goals: most minutes first.")
with xgd_box:
    st.markdown("**Best xGD**")
    if season.coverage_class == "full":
        table = read(repository.league_table, *keys)
        show_table(
            table.sort_values("rank_xg_difference", kind="stable").head(),
            {"team_name": "Team", "xg_difference": "xGD", "rank": "Pos"},
            decimals=1,
            links=("team_name",),
        )
        st.caption("xGD: xG minus the opponents' xG. Pos: position in the league table.")
    else:
        st.info("Needs a full season, to compare every club.")
st.markdown("**Biggest wins**")
results = read(repository.matches, *keys)
results = results.assign(
    margin=(results["home_goals"] - results["away_goals"]).abs(),
    total=results["home_goals"] + results["away_goals"],
    score=[f"{m.home} {m.home_goals}–{m.away_goals} {m.away}" for m in results.itertuples()],
)
show_table(
    results[results["margin"] > 0]
    .sort_values(["margin", "total"], ascending=False, kind="stable")
    .head(),
    {"score": "Match", "match_date": "Date"},
    links=("score", "match_date"),
)
st.caption("Same margin: more goals first, then the earlier match.")

st.subheader("Data coverage")
coverage = seasons["coverage_class"].map(COVERAGE)
for row in seasons[seasons["coverage_class"] == "single_club"].itertuples():
    club = read(repository.clubs, int(row.competition_id), int(row.season_id))["team_name"]
    coverage[row.Index] += f" ({club.iloc[0]})"
if is_phone():

    def whole(number: float) -> str:
        return MISSING if pd.isna(number) else f"{number:.0f}"

    # Nine columns do not fit on a phone: the same figures as a list.
    for row in seasons.assign(coverage=coverage).itertuples():
        st.markdown(
            f"**{row.competition_name} {row.season_name}** · {row.coverage}  \n"
            f"Matches: {row.matches_loaded} loaded, {whole(row.expected_matches)} expected, "
            f"{whole(row.missing_matches)} missing  \n"
            f"Shots: {row.shots} · Goals: {row.goals}, {row.goals_per_match:.2f} per match"
        )
else:
    show_table(
        seasons.assign(coverage=coverage),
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
for row in partial.itertuples():
    # Bold, or Markdown reads "1. Bundesliga" as a numbered list.
    st.warning(
        f"**{row.competition_name} {row.season_name}** is incomplete "
        f"({COVERAGE[row.coverage_class].lower()}): no league analysis."
    )
not_loaded = len(read(repository.coverage)) - len(seasons)
build = read(repository.latest_build)
updated = "not recorded" if build.empty else f"{build['executed_at'].max():%Y-%m-%d %H:%M %Z}"
st.caption(
    "Full season: enough matches to analyse clubs and the league. One club only: enough for one "
    "club. A few matches: single matches and shot maps only. "
    f"The source has {not_loaded} more seasons that are not loaded. Data updated: {updated}."
)
