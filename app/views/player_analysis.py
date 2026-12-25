"""Players: one player's season for one team."""

import pandas as pd
import streamlit as st

from components.choices import pick_club, pick_player, pick_season
from components.common import COVERAGE, loaded_seasons, read, show_table, xg_label, xg_note
from components.pitch import show_shot_map, show_shot_table
from goallens.db import repository

st.title("Players")
seasons = loaded_seasons()
league_box, club_box, player_box = st.columns(3)
with league_box:
    season = pick_season(seasons)
keys = int(season.competition_id), int(season.season_id)
players = read(repository.players, *keys)
with club_box:
    club_id = pick_club(players[["team_id", "team_name"]], all_clubs=True)
with player_box:
    player = pick_player(players, club_id)
source = read(repository.xg_source)

if season.coverage_class != "full":
    st.warning(
        f"Covers only the {season.matches_loaded} loaded matches, not the whole season "
        f"({COVERAGE[season.coverage_class].lower()})."
    )

if season.coverage_class == "sparse":
    st.info("Too few matches for season and per 90 figures. Only the shot map is shown.")
else:
    # Each box is as wide as its text, so nothing is cut off.
    top = st.container(horizontal=True, gap="large")
    top.metric(
        "Minutes", f"{player.minutes_played:,.0f}", help="Includes stoppage time.", width="content"
    )
    top.metric("Shots", player.shots, width="content")
    top.metric("Apps (starts)", f"{player.appearances} ({player.starts})", width="content")
    top.metric("Goals (non-penalty)", f"{player.goals} ({player.np_goals})", width="content")
    if player.small_sample:
        st.warning(
            "Small sample: too few minutes. Per 90 figures vary a lot and should not be compared."
        )

    bottom = st.container(horizontal=True, gap="large")
    bottom.metric(xg_label(source), f"{player.xg:.2f}", width="content")
    bottom.metric("npxG", f"{player.npxg:.2f}", help="xG without penalties.", width="content")
    bottom.metric("G − xG", f"{player.goals_minus_xg:+.2f}", width="content")
    bottom.metric("Non-penalty G − xG", f"{player.np_goals_minus_npxg:+.2f}", width="content")
    st.caption("G − xG over one season is mostly luck. It does not prove finishing skill.")
    xg_note(source, pd.DataFrame([season]))

    season_rows = players[players["player_id"] == player.player_id]
    if player.teams_in_season > 1:
        others = season_rows.loc[season_rows["team_id"] != player.team_id, "team_name"]
        st.info(f"Also played for {', '.join(others)} this season. One row per team, not added up.")
    st.subheader("Per 90")
    show_table(
        season_rows,
        {
            "team_name": "Team",
            "minutes_played": "Minutes",
            "shots": "Shots",
            "shots_p90": "Shots per 90",
            "goals_p90": "Goals per 90",
            "np_goals_p90": "Non-penalty goals per 90",
            "xg_p90": "xG per 90",
            "npxg_p90": "npxG per 90",
            "xg_per_shot": "xG per shot",
        },
        links=("team_name",),
    )
    st.caption(
        "Per 90 uses real time played, including stoppage time.",
        help="About 7% lower than on sites that count 90 minutes per match.",
    )

shots = read(repository.player_shots, *keys, int(player.player_id), int(player.team_id))
show_shot_map(shots, source, f"Shots for {player.team_name}")
if len(shots):
    show_shot_table(shots, source, links=("match_date", "team_name"))
