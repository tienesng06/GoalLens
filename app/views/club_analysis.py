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
from components.header import show_header, title_row, versus_expected
from components.pitch import SITUATION_NOTE, show_shot_map
from components.theme import colours
from goallens.db import repository

league_box, club_box, _ = title_row("Clubs", 3)
seasons = read(repository.club_seasons)
if seasons.empty:
    st.info("No season has enough matches for club analysis yet.")
    show_unavailable(seasons)
    st.stop()

with league_box:
    season = pick_season(seasons)
keys = int(season.competition_id), int(season.season_id)
clubs = read(repository.clubs, *keys)
with club_box:
    team_id = pick_club(clubs)
club = clubs.set_index("team_id").loc[team_id]
source = read(repository.xg_source)
table = read(repository.league_table, *keys).set_index("team_id")
# A season with one club has no table, so its club has no position.
position = f"Position {table['rank'][team_id]} of {len(table)}" if len(table) else "No league table"
show_header(
    club.team_name,
    f"{season.competition_name} {season.season_name} · {position} · {club.matches} matches",
    [
        ("Pts", str(club.points), ""),
        ("W – D – L", f"{club.wins} – {club.draws} – {club.losses}", ""),
        ("GF – GA", f"{club.goals_for:.0f} – {club.goals_against:.0f}", "own goals included"),
        ("xGD", f"{club.xg_difference:+.1f}", "xG minus the opponents' xG"),
    ],
)
show_missing_matches(*keys)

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
        "xg_per_shot": "xG per shot",
    },
)
st.markdown(
    f"**Attack:** {versus_expected('scored', club.goals_minus_xg)}  \n"
    f"**Defence:** {versus_expected('conceded', club.goals_against_minus_xga)}"
)
st.caption(
    "G − xG over one season is mostly luck. Own goals excluded.",
    help="Own goals have no xG. Expected: what the chances were worth, by xG. Over one season the "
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

st.subheader("Results")
show_table(
    trend.assign(
        venue=trend["is_home"].map({True: "H", False: "A"}),
        score=[f"{m.goals}–{m.goals_against}" for m in trend.itertuples()],
        result=trend["points"].map({3: "W", 1: "D", 0: "L"}),
    ),
    {
        "match_number": "Match no.",
        "match_date": "Date",
        "venue": "H/A",
        "opponent_name": "Opponent",
        "result": "Result",
        "score": "Score",
        "xg_for": "xG",
        "xg_against": "xGA",
        "rolling5_xg_difference": "xGD, 5-match average",
        "cumulative_points": "Cumulative pts",
    },
    links=("match_date", "opponent_name", "score"),
    bold=("result",),
)
st.caption(f"Score: {club.team_name} first, at home (H) and away (A).")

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
if not st.toggle("Show shots without a goal"):
    shots = shots[shots["is_goal"]]
    st.caption("Goals only.")
left, right = st.columns(2)
with left:
    show_shot_map(shots[shots["team_id"] == team_id], source, f"Shots for {club.team_name}")
with right:
    show_shot_map(shots[shots["team_id"] != team_id], source, "Shots conceded")

st.subheader("Most shots")
players = read(repository.players, *keys)
shooters = players[players["team_id"] == team_id].nlargest(10, "shots")
show_table(
    shooters.assign(note=shooters["small_sample"].map({True: "Small sample", False: None})),
    {
        "player_name": "Player",
        "minutes_played": "Minutes",
        "shots": "Shots",
        "goals": "Goals",
        "xg": "xG",
        "npxg": "npxG",
        "goals_minus_xg": "G − xG",
        "note": "Note",
    },
    links=("player_name",),
)
