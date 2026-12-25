"""Matches: one match's shots."""

import pandas as pd
import streamlit as st

from components.choices import pick_club, pick_match, pick_season
from components.common import BENCHMARK_XG, loaded_seasons, read, show_table, xg_label, xg_note
from components.pitch import show_shot_map, show_shot_table
from goallens.db import repository

BOTH = "Both teams"

st.title("Matches")
seasons = loaded_seasons()
league_box, club_box, match_box = st.columns(3)
with league_box:
    season = pick_season(seasons)
matches = read(repository.matches, int(season.competition_id), int(season.season_id))
with club_box:
    # Every club has a home match except in a single_club season, so both sides are needed.
    sides = [
        matches[[f"{side}_id", side]].set_axis(["team_id", "team_name"], axis=1)
        for side in ("home", "away")
    ]
    club_id = pick_club(pd.concat(sides), all_clubs=True)
with match_box:
    match_id = pick_match(matches, club_id)
summary = read(repository.match_summary, match_id)
shots = read(repository.match_shots, match_id)
source = read(repository.xg_source)

left, right = st.columns(2)
team = left.selectbox("Team", [BOTH, *summary["team_name"]])
shot_types = right.multiselect("Shot type", sorted(shots["shot_type"].unique()), placeholder="All")
if team != BOTH:
    shots = shots[shots["team_name"] == team]
if shot_types:
    shots = shots[shots["shot_type"].isin(shot_types)]

columns = {
    "team_name": "Team",
    "goals": "Goals",
    "own_goals_for": "Own goals",
    "shots": "Shots",
    "xg": xg_label(source),
    "npxg": "npxG",
}
if source != "statsbomb":
    columns["statsbomb_xg"] = BENCHMARK_XG
show_table(summary, columns, links=("team_name",))
st.caption(
    "The table covers the whole match, whatever the filters. Goals include the own goals in the "
    "team's favour, which have no xG. npxG is xG without penalties."
)
xg_note(source, pd.DataFrame([season]))

teams = [t for t in summary["team_name"] if team in (BOTH, t)]
for column, name in zip(st.columns(2), teams, strict=False):
    with column:
        show_shot_map(shots[shots["team_name"] == name], source, name)

st.subheader(f"All shots ({len(shots)})")
show_shot_table(shots, source, links=("team_name", "player_name"))
