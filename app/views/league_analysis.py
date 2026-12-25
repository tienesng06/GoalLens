"""Leagues: full seasons only, which is all the league marts hold."""

import altair as alt
import pandas as pd
import streamlit as st

from components.choices import pick_season
from components.common import (
    read,
    show_missing_matches,
    show_table,
    show_unavailable,
    xg_label,
    xg_note,
)
from components.theme import colours
from goallens.db import repository

TIEBREAKS = {
    "goal_difference": "goal difference, then goals scored",
    "head_to_head": "points, then goal difference in the matches between those teams, then overall "
    "goal difference, then goals scored",
}

st.title("Leagues")
palette = colours()
seasons = read(repository.league_seasons)
if seasons.empty:
    st.info("No season has enough matches for league analysis yet.")
    show_unavailable(seasons)
    st.stop()

league_box, *_ = st.columns(3)
with league_box:
    season = pick_season(seasons)
keys = int(season.competition_id), int(season.season_id)
table = read(repository.league_table, *keys)
source = read(repository.xg_source)
xg = xg_label(source)
show_missing_matches(*keys)

top = st.container(horizontal=True, gap="large")
top.metric("Goals per match", f"{season.goals_per_match:.2f}", width="content")
top.metric("Shots per match", f"{season.shots_per_match:.1f}", width="content")
top.metric(f"{xg} per match", f"{season.xg_per_match:.2f}", width="content")
top.metric(
    "Shot conversion",
    f"{season.conversion_rate:.1%}",
    help="Goals from shots / shots.",
    width="content",
)
# Each box is as wide as its text and wraps to the next line, so nothing is cut off.
bottom = st.container(horizontal=True, gap="large")
bottom.metric(
    "Home win – draw – away win, %",
    " – ".join(
        f"{100 * rate:.0f}"
        for rate in (season.home_win_rate, season.draw_rate, season.away_win_rate)
    ),
    width="content",
)
bottom.metric(
    "Home advantage (pts per match)",
    f"{season.home_advantage:+.2f}",
    help="Points per match at home minus away.",
    width="content",
)
bottom.metric("xG per shot", f"{season.xg_per_shot:.3f}", width="content")
bottom.metric("Gap, first to last", f"{season.points_spread:.0f} pts", width="content")

st.subheader("Table")
show_table(
    table,
    {
        "rank": "Pos",
        "team_name": "Team",
        "played": "Pl",
        "won": "W",
        "drawn": "D",
        "lost": "L",
        "goals_for": "GF",
        "goals_against": "GA",
        "goal_difference": "GD",
        "points": "Pts",
        "xg_difference": "xGD",
        "rank_xg_difference": "xG rank",
        "rank_gap": "vs xG",
    },
    decimals=1,
    links=("team_name",),
)
st.caption(
    "xG rank: position by xGD. vs xG, positive: higher in the table than on xG. "
    f"Teams level on points are separated by {TIEBREAKS[table['tiebreak'].iloc[0]]}."
)
xg_note(source, pd.DataFrame([season]))

names = [
    alt.Tooltip("team_name:N", title="Team"),
    alt.Tooltip("rank:Q", title="Pos"),
    alt.Tooltip("xg_for:Q", title="xG", format=".1f"),
    alt.Tooltip("xg_against:Q", title="xGA", format=".1f"),
]
st.subheader("xG for and against")
points = alt.Chart(table).encode(
    alt.X("xg_for:Q", title="xG", scale=alt.Scale(zero=False, padding=30)),
    alt.Y(
        "xg_against:Q",
        title="xGA (fewer at the top)",
        scale=alt.Scale(zero=False, reverse=True, padding=20),
    ),
    tooltip=names,
)
means = pd.DataFrame({"xg_for": [table["xg_for"].mean()], "xg_against": [table.xg_against.mean()]})
rule = alt.Chart(means).mark_rule(color=palette.grey, strokeWidth=1.5, strokeDash=[6, 4])
st.altair_chart(
    (
        rule.encode(x="xg_for:Q")
        + rule.encode(y="xg_against:Q")
        + points.mark_circle(color=palette.blue, size=90, opacity=1)
        + points.mark_text(align="left", dx=8, color=palette.ink, fontSize=11).encode(
            text="team_name:N"
        )
    ).properties(height=520),
    width="stretch",
)
st.caption(
    f"Top right: many chances created, few allowed. Dashed lines: league average "
    f"({table['xg_for'].mean():.1f})."
)

st.subheader("Goals vs xG")


def gap_chart(column: str, title: str) -> alt.Chart:
    return (
        alt.Chart(table)
        .mark_bar(color=palette.blue, height={"band": 0.65}, cornerRadiusEnd=4)
        .encode(
            alt.X(f"{column}:Q", title=title),
            alt.Y(
                "team_name:N",
                title=None,
                sort="-x",
                axis=alt.Axis(labelLimit=200, labelOverlap=False),
            ),
            tooltip=[
                alt.Tooltip("team_name:N", title="Team"),
                alt.Tooltip(f"{column}:Q", title=title, format="+.1f"),
            ],
        )
        .properties(height=460)
    )


left, right = st.columns(2)
with left:
    st.markdown("**Attack** (positive is good)")
    st.altair_chart(gap_chart("goals_minus_xg", "G − xG"), width="stretch")
with right:
    st.markdown("**Defence** (positive is bad)")
    st.altair_chart(gap_chart("goals_against_minus_xga", "GA − xGA"), width="stretch")
show_table_columns = {
    "team_name": "Team",
    "goals_minus_xg": "Attack: G − xG",
    "goals_against_minus_xga": "Defence: GA − xGA",
    "xg_for": "xG",
    "xg_against": "xGA",
}
with st.expander("Chart data"):
    show_table(table, show_table_columns, links=("team_name",))
st.caption(
    "Own goals excluded. Goals minus xG over one season is mostly luck.",
    help="The gap mixes finishing, goalkeeping and luck. By itself it does not prove that a "
    "team is good or lucky.",
)

if len(seasons) > 1:
    st.subheader("Compare leagues")
    rates = ["conversion_rate", "home_win_rate", "draw_rate", "away_win_rate"]
    show_table(
        seasons.assign(**{rate: 100 * seasons[rate] for rate in rates}),
        {
            "competition_name": "League",
            "season_name": "Season",
            "matches": "Matches",
            "goals": "Goals",
            "goals_per_match": "Goals per match",
            "shots_per_match": "Shots per match",
            "conversion_rate": "Shot conversion %",
            "home_win_rate": "Home win %",
            "draw_rate": "Draw %",
            "away_win_rate": "Away win %",
            "home_advantage": "Home advantage (pts per match)",
            "points_spread": "Gap, first to last",
        },
    )
    st.caption(
        "Goals include own goals; shot conversion does not. No xG here: the model is not validated "
        "for every league, so there is no basis for comparing their xG."
    )
show_unavailable(seasons)
