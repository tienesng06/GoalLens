"""Matches: the score, the scorers and the shots of one match."""

import pandas as pd
import streamlit as st

from components.choices import pick_club, pick_match, pick_season
from components.common import BENCHMARK_XG, loaded_seasons, read, xg_label, xg_note
from components.header import show_match_header, show_versus, title_row
from components.pitch import (
    pick_situations,
    show_biggest_chances,
    show_shot_map,
    show_shots,
    xg_columns,
)
from goallens.db import repository

BOTH = "Both teams"
WHOSE = {"team_name": "Team", "player_name": "Player"}

league_box, club_box, match_box = title_row("Matches", 3)
seasons = loaded_seasons()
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
match = matches.set_index("match_id").loc[match_id]
summary = read(repository.match_summary, match_id)
shots = read(repository.match_shots, match_id)
source = read(repository.xg_source)

show_match_header(
    f"{season.competition_name} · {match.match_date:%-d %B %Y} · Matchweek {match.match_week}",
    summary,
    shots,
)
figures = [(xg_label(source), "xg", ".2f"), ("npxG", "npxg", ".2f"), ("Shots", "shots", "d")]
if source != "statsbomb":
    figures.append((BENCHMARK_XG, "statsbomb_xg", ".2f"))
st.space("small")
show_versus([(label, *summary[column], number) for label, column, number in figures])
if source != "statsbomb":
    st.caption(
        "xG models disagree on single shots: GoalLens does not see the goalkeeper or the defenders."
    )
st.caption(
    "Goals include the own goals in the team's favour, which have no xG. npxG is xG without "
    "penalties."
)
xg_note(source, pd.DataFrame([season]))

show_biggest_chances(shots, 3, WHOSE, xg_columns(source))

st.subheader("Shot map")
team_box, situation_box = st.columns([1, 2])
team = team_box.selectbox("Team", [BOTH, *summary["team_name"]])
with situation_box:
    shots = pick_situations(shots, "the score and the figures above")
if team != BOTH:
    shots = shots[shots["team_name"] == team]
teams = [t for t in summary["team_name"] if team in (BOTH, t)]
for column, name in zip(st.columns(2), teams, strict=False):
    with column:
        show_shot_map(shots[shots["team_name"] == name], source, name)

st.subheader(f"All shots ({len(shots)})")
show_shots(shots, source, WHOSE, links=tuple(WHOSE))
