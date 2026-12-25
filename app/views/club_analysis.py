"""Clubs: one club's season. The marts hold only the clubs SPEC §3.5 allows."""

import altair as alt
import pandas as pd
import streamlit as st

from components.choices import pick_club, pick_season
from components.common import (
    read,
    show_missing_matches,
    show_table,
    show_unavailable,
    xg_label,
    xg_note,
)
from components.pitch import SITUATION_NOTE, show_shot_map
from components.theme import colours
from goallens.db import repository

st.title("Clubs")
seasons = read(repository.club_seasons)
if seasons.empty:
    st.info("No season has enough matches for club analysis yet.")
    show_unavailable(seasons)
    st.stop()

league_box, club_box, _ = st.columns(3)
with league_box:
    season = pick_season(seasons)
keys = int(season.competition_id), int(season.season_id)
clubs = read(repository.clubs, *keys)
with club_box:
    team_id = pick_club(clubs)
club = clubs.set_index("team_id").loc[team_id]
source = read(repository.xg_source)
show_missing_matches(*keys)

top = st.columns(4)
top[0].metric("Pts", club.points)
top[1].metric("W – D – L", f"{club.wins} – {club.draws} – {club.losses}")
top[2].metric("GF – GA", f"{club.goals_for:.0f} – {club.goals_against:.0f}")
top[3].metric("xGD", f"{club.xg_difference:+.1f}")

st.subheader("Attack & defence")
sides = pd.DataFrame(
    {
        "side": ["Attack", "Defence (shots conceded)"],
        "shots": [club.shots_for, club.shots_against],
        "goals": [club.shot_goals_for, club.shot_goals_against],
        "own_goals": [club.own_goals_for, club.own_goals_against],
        "xg": [club.xg_for, club.xg_against],
        "npxg": [club.npxg_for, club.npxg_against],
        "gap": [club.goals_minus_xg, club.goals_against_minus_xga],
        "xg_per_shot": [club.xg_per_shot_for, club.xg_per_shot_against],
        "meaning": ["positive is good", "positive is bad"],
    }
)
show_table(
    sides,
    {
        "side": "",
        "shots": "Shots",
        "goals": "Goals from shots",
        "own_goals": "Own goals",
        "xg": xg_label(source),
        "npxg": "npxG",
        "gap": "G − xG",
        "meaning": "How to read",
        "xg_per_shot": "xG per shot",
    },
)
st.caption(
    "G − xG over one season is mostly luck. Own goals excluded.",
    help="Own goals have no xG. Attack, positive: scored more than the chances were worth. "
    "Defence, positive: conceded more than the opponents' chances were worth. Over one season the "
    "gap mixes finishing, goalkeeping and luck, and proves nothing by itself.",
)
xg_note(source, pd.DataFrame([season]))

st.subheader("xGD trend (5-match average)")
trend = read(repository.club_trend, *keys, team_id)
base = alt.Chart(trend.dropna(subset=["rolling5_xg_difference"])).encode(
    alt.X("match_number:Q", title="Match no.", axis=alt.Axis(grid=False, tickMinStep=1)),
    alt.Y("rolling5_xg_difference:Q", title="xGD per match"),
    tooltip=[
        alt.Tooltip("match_number:Q", title="Match no."),
        alt.Tooltip("match_date:T", title="Date", format="%Y-%m-%d"),
        alt.Tooltip("opponent_name:N", title="Opponent"),
        alt.Tooltip("rolling5_xg_difference:Q", title="5-match average", format="+.2f"),
        alt.Tooltip("xg_difference:Q", title="This match", format="+.2f"),
        alt.Tooltip("cumulative_points:Q", title="Cumulative pts"),
    ],
)
if len(trend) < 5:
    st.info("The trend needs at least 5 matches.")
else:
    palette = colours()
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=palette.grey).encode(y="y:Q")
    line = base.mark_line(color=palette.blue, strokeWidth=2)
    line += base.mark_circle(color=palette.blue, size=64)
    st.altair_chart((zero + line).properties(height=280), width="stretch")
with st.expander("Results"):
    show_table(
        trend,
        {
            "match_number": "Match no.",
            "match_date": "Date",
            "opponent_name": "Opponent",
            "is_home": "Home",
            "goals": "GF",
            "goals_against": "GA",
            "cumulative_points": "Cumulative pts",
            "xg_for": "xG",
            "xg_against": "xGA",
            "rolling5_xg_difference": "xGD, 5-match average",
        },
        links=("match_date", "opponent_name"),
    )

left, right = st.columns(2)
with left:
    st.subheader("Home & away")
    venues = pd.DataFrame(
        [
            {"venue": name}
            | {
                m: club[f"{venue}_{m}"]
                for m in ("matches", "points", "goals_for", "goals_against", "xg_for", "xg_against")
            }
            for venue, name in (("home", "Home"), ("away", "Away"))
        ]
    )
    show_table(
        venues,
        {
            "venue": "",
            "matches": "Pl",
            "points": "Pts",
            "goals_for": "GF",
            "goals_against": "GA",
            "xg_for": "xG",
            "xg_against": "xGA",
        },
    )
with right:
    st.subheader("Set pieces")
    set_pieces = pd.DataFrame(
        [
            {"side": name} | {m: club[f"set_piece_{m}_{side}"] for m in ("shots", "goals", "xg")}
            for side, name in (("for", "Attack"), ("against", "Defence"))
        ]
    )
    show_table(
        set_pieces,
        {"side": "", "shots": "Shots", "goals": "Goals", "xg": "xG"},
    )
    st.caption(SITUATION_NOTE)

st.subheader("Season shot map")
shots = read(repository.club_shots, *keys, team_id)
left, right = st.columns(2)
with left:
    show_shot_map(shots[shots["team_id"] == team_id], source, f"Shots for {club.team_name}")
with right:
    show_shot_map(shots[shots["team_id"] != team_id], source, "Shots conceded")

st.subheader("Most shots")
players = read(repository.players, *keys)
shooters = players[players["team_id"] == team_id].nlargest(10, "shots")
show_table(
    shooters,
    {
        "player_name": "Player",
        "minutes_played": "Minutes",
        "shots": "Shots",
        "goals": "Goals",
        "xg": "xG",
        "npxg": "npxG",
        "goals_minus_xg": "G − xG",
        "small_sample": "Small sample",
    },
    links=("player_name",),
)
