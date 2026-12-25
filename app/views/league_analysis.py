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
from components.header import show_header, title_row
from components.theme import colours, is_phone
from goallens.db import repository

NAMED = 6  # clubs with a name in the scatter plot
TIEBREAKS = {
    "goal_difference": "goal difference, then goals scored",
    "head_to_head": "points, then goal difference in the matches between those teams, then overall "
    "goal difference, then goals scored",
}

palette = colours()
league_box, *_ = title_row("Leagues", 1)
seasons = read(repository.league_seasons)
if seasons.empty:
    st.info("No season has enough matches for league analysis yet.")
    show_unavailable(seasons)
    st.stop()

with league_box:
    season = pick_season(seasons)
keys = int(season.competition_id), int(season.season_id)
table = read(repository.league_table, *keys)
source = read(repository.xg_source)
show_header(
    season.competition_name,
    f"{season.season_name} · {season.matches} matches",
    [
        ("Goals per match", f"{season.goals_per_match:.2f}", "own goals included"),
        ("Shots per match", f"{season.shots_per_match:.1f}", "both teams"),
        (f"{xg_label(source)} per match", f"{season.xg_per_match:.2f}", "both teams"),
    ],
)
show_missing_matches(*keys)


def show_season_table() -> None:
    state = st.session_state
    # The points must be in sight on a phone. A choice stays when the screen is turned.
    state["_columns"] = state.get("columns", "Short" if is_phone() else "Full")
    size = st.segmented_control(
        "Columns",
        ["Short", "Full"],
        required=True,
        label_visibility="collapsed",
        key="_columns",
        on_change=lambda: state.update(columns=state["_columns"]),
    )
    short = {
        "rank": "Pos",
        "team_name": "Team",
        "played": "Pl",
        "won": "W",
        "goal_difference": "GD",
        "points": "Pts",
    }
    full = {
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
        "last_5": "Last 5",
        "xg_difference": "xGD",
        "rank_xg_difference": "xG rank",
        "rank_gap": "vs xG",
    }
    columns = short if size == "Short" else full
    show_table(table, columns, decimals=1, links=("team_name",), bold=("points",))
    tiebreak = TIEBREAKS[table["tiebreak"].iloc[0]]
    st.caption(
        "Last 5: the oldest match first, the latest on the right. xG rank: position by xGD. "
        "vs xG: places higher (▲) or lower (▼) in the table than on xG. "
        f"Teams level on points are separated by {tiebreak}."
    )
    xg_note(source, pd.DataFrame([season]))

    # Each box is as wide as its text and wraps to the next line, so nothing is cut off.
    averages = st.container(horizontal=True, gap="large", key="numbers_league")
    averages.metric(
        "Shot conversion",
        f"{season.conversion_rate:.1%}",
        help="Goals from shots / shots.",
        width="content",
    )
    averages.metric(
        "Home win – draw – away win, %",
        " – ".join(
            f"{100 * rate:.0f}"
            for rate in (season.home_win_rate, season.draw_rate, season.away_win_rate)
        ),
        width="content",
    )
    averages.metric(
        "Home advantage (pts per match)",
        f"{season.home_advantage:+.2f}",
        help="Points per match at home minus away.",
        width="content",
    )
    averages.metric("xG per shot", f"{season.xg_per_shot:.3f}", width="content")
    averages.metric("Gap, first to last", f"{season.points_spread:.0f} pts", width="content")


def show_scatter() -> None:
    st.subheader("xG for and against")
    means = table[["xg_for", "xg_against"]].mean()
    # Every name at once overlaps in the middle of the table: only the clubs at the edge get one.
    away = (table[["xg_for", "xg_against"]] - means) / table[["xg_for", "xg_against"]].std()
    edge = table.loc[(away**2).sum(axis=1).nlargest(NAMED).index]
    x = alt.X("xg_for:Q", title="xG", scale=alt.Scale(zero=False, padding=30))
    y = alt.Y(
        "xg_against:Q",
        title="xGA (fewer at the top)",
        scale=alt.Scale(zero=False, reverse=True, padding=20),
    )
    tooltip = [
        alt.Tooltip("team_name:N", title="Team"),
        alt.Tooltip("rank:Q", title="Pos"),
        alt.Tooltip("xg_for:Q", title="xG", format=".1f"),
        alt.Tooltip("xg_against:Q", title="xGA", format=".1f"),
    ]
    rule = alt.Chart(means.to_frame().T).mark_rule(
        color=palette.grey, strokeWidth=1.5, strokeDash=[6, 4]
    )
    st.altair_chart(
        (
            rule.encode(x="xg_for:Q")
            + rule.encode(y="xg_against:Q")
            + alt.Chart(table)
            .mark_circle(color=palette.blue, size=90, opacity=1)
            .encode(x, y, tooltip=tooltip)
            + alt.Chart(edge)
            .mark_text(align="left", dx=8, color=palette.ink, fontSize=11)
            .encode(x, y, text="team_name:N")
        ).properties(height=520),
        width="stretch",
    )
    st.caption(
        f"Top right: many chances created, few allowed. Dashed lines: league average "
        f"({means['xg_for']:.1f}). Named: the {NAMED} clubs farthest from it; point at a dot for "
        "the others."
    )


def gap_chart(column: str, title: str, other: str) -> alt.Chart:
    """Bars on both sides of zero, one colour for each."""
    sides = [f"More than {other}", f"Fewer than {other}"]
    return (
        alt.Chart(table.assign(side=table[column].gt(0).map({True: sides[0], False: sides[1]})))
        .mark_bar(height={"band": 0.65}, cornerRadiusEnd=4)
        .encode(
            alt.X(f"{column}:Q", title=title),
            alt.Y(
                "team_name:N",
                title=None,
                sort="-x",
                axis=alt.Axis(labelLimit=200, labelOverlap=False),
            ),
            color=alt.Color(
                "side:N",
                title=None,
                scale=alt.Scale(domain=sides, range=[palette.blue, palette.orange]),
                legend=alt.Legend(orient="top"),
            ),
            tooltip=[
                alt.Tooltip("team_name:N", title="Team"),
                alt.Tooltip(f"{column}:Q", title=title, format="+.1f"),
            ],
        )
        .properties(height=490)
    )


def show_gaps() -> None:
    st.subheader("Goals vs xG")
    left, right = st.columns(2)
    with left:
        st.markdown("**Scored more / fewer than xG**")
        st.altair_chart(gap_chart("goals_minus_xg", "G − xG", "xG"), width="stretch")
    with right:
        st.markdown("**Conceded more / fewer than xGA**")
        st.altair_chart(gap_chart("goals_against_minus_xga", "GA − xGA", "xGA"), width="stretch")
    with st.expander("Chart data"):
        show_table(
            table,
            {
                "team_name": "Team",
                "goals_minus_xg": "Attack: G − xG",
                "goals_against_minus_xga": "Defence: GA − xGA",
                "xg_for": "xG",
                "xg_against": "xGA",
            },
            links=("team_name",),
        )
    st.caption(
        "Own goals excluded. Goals minus xG over one season is mostly luck.",
        help="The gap mixes finishing, goalkeeping and luck. By itself it does not prove that a "
        "team is good or lucky.",
    )


def show_leagues() -> None:
    rates = ["conversion_rate", "home_win_rate", "draw_rate", "away_win_rate"]
    figures = {
        "goals": "Goals",
        "goals_per_match": "Goals / match",
        "shots_per_match": "Shots / match",
        "conversion_rate": "Shot conversion %",
        "home_win_rate": "Home win %",
        "draw_rate": "Draw %",
        "away_win_rate": "Away win %",
        "home_advantage": "Home adv.",
        "points_spread": "Gap",
    }
    names = {"competition_name": "League", "season_name": "Season", "matches": "Pl"}
    show_table(
        seasons.assign(**{rate: 100 * seasons[rate] for rate in rates}),
        names | figures,
        highest=tuple(figures),
    )
    st.caption(
        "Bold: the highest of each column. Home adv.: points per match at home minus away. "
        "Gap: points from first to last. Goals include own goals; shot conversion does not. "
        "No xG here: the model is not validated for every league, so there is no basis for "
        "comparing their xG."
    )


names = ["Table", "xG analysis"] + (["Compare leagues"] if len(seasons) > 1 else [])
# The key keeps the open tab when the next league has a warning above the tabs, or has none.
tabs = st.tabs(names, key="league_tabs")
with tabs[0]:
    show_season_table()
with tabs[1]:
    show_scatter()
    show_gaps()
if len(seasons) > 1:
    with tabs[2]:
        show_leagues()
show_unavailable(seasons)
