"""Players: one player's season for one team."""

import pandas as pd
import streamlit as st

from components.choices import pick_club, pick_player, pick_season
from components.common import (
    COVERAGE,
    MISSING,
    loaded_seasons,
    read,
    xg_label,
    xg_note,
)
from components.header import show_header, title_row
from components.pitch import pick_situations, show_biggest_chances, show_shot_map, show_shots
from goallens.db import repository

PER_90 = {
    "shots_p90": "Shots",
    "goals_p90": "Goals",
    "np_goals_p90": "Non-penalty goals",
    "xg_p90": "xG",
    "npxg_p90": "npxG",
}

league_box, club_box, player_box = title_row("Players", 3)
seasons = loaded_seasons()
with league_box:
    season = pick_season(seasons)
keys = int(season.competition_id), int(season.season_id)
players = read(repository.players, *keys)
with club_box:
    club_id = pick_club(players[["team_id", "team_name"]], all_clubs=True)
with player_box:
    player = pick_player(players, club_id)
source = read(repository.xg_source)
shots = read(repository.player_shots, *keys, int(player.player_id), int(player.team_id))
sparse = season.coverage_class == "sparse"

line, numbers = player.team_name, []
if not sparse:
    line += (
        f" · {player.appearances} apps ({player.starts} starts) · {player.minutes_played:,.0f} min "
        f"· {player.shots} shots"
    )
    numbers = [
        ("Goals", str(player.goals), f"{player.np_goals} non-penalty"),
        (xg_label(source), f"{player.xg:.2f}", f"npxG {player.npxg:.2f}, without penalties"),
        (
            "Non-penalty G − xG",
            f"{player.np_goals_minus_npxg:+.2f}",
            f"with penalties {player.goals_minus_xg:+.2f}",
        ),
    ]
show_header(player.player_name, line, numbers)
if player.team_id in read(repository.clubs, *keys)["team_id"].tolist():
    st.page_link(
        "views/club_analysis.py",
        label=player.team_name,
        icon=":material/arrow_forward:",
        query_params={"league": f"{keys[0]}-{keys[1]}", "club": str(player.team_id)},
    )

if season.coverage_class != "full":
    st.warning(
        f"Covers only the {season.matches_loaded} loaded matches, not the whole season "
        f"({COVERAGE[season.coverage_class].lower()})."
    )
season_rows = players[players["player_id"] == player.player_id]
if sparse:
    st.info("Too few matches for season and per 90 figures. Only the shots are shown.")
else:
    st.caption("G − xG over one season is mostly luck. It does not prove finishing skill.")
    xg_note(source, pd.DataFrame([season]))
    if player.small_sample:
        st.warning(
            "Small sample: too few minutes. Per 90 figures vary a lot and should not be compared."
        )
    if player.teams_in_season > 1:
        others = season_rows.loc[season_rows["team_id"] != player.team_id, "team_name"]
        st.info(
            f"Also played for {', '.join(others)} this season. One column per team, not added up."
        )

left, right = st.columns([3, 2], gap="large")
with right:
    if not sparse:
        st.subheader("Per 90")
        # One column per team, the chosen one first. The first two rows are totals.
        ordered = season_rows.sort_values(
            "team_id", key=lambda ids: ids != player.team_id, kind="stable"
        ).set_index("team_name")
        rows = {"minutes_played": "Minutes (total)", "shots": "Shots (total)"} | PER_90
        rows |= {"xg_per_shot": "xG per shot"}
        table = ordered[list(rows)].astype(float).rename(columns=rows).T
        style = table.style.format("{:.2f}")
        whole = pd.IndexSlice[["Minutes (total)", "Shots (total)"], :]
        st.dataframe(style.format("{:,.0f}", subset=whole), width="stretch", placeholder=MISSING)
        st.caption(
            "Per 90 uses real time played, including stoppage time.",
            help="About 7% lower than on sites that count 90 minutes per match.",
        )
    if len(shots):
        show_biggest_chances(shots, 5, {"opponent_name": "Opponent"}, {"xg": xg_label(source)})
with left:
    st.subheader("Shot map")
    chosen = pick_situations(shots, "the totals of the season")
    show_shot_map(chosen, source, f"Shots for {player.team_name}")
if len(chosen):
    st.subheader(f"All shots ({len(chosen)})")
    show_shots(
        chosen,
        source,
        {"match_date": "Date", "opponent_name": "Opponent"},
        links=("match_date", "opponent_name"),
    )
