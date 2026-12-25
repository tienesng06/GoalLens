"""Shot map and shot table. StatsBomb pitch: 120 × 80, every team shoots at x = 120.

The map shows the attacking half with the goal at the top, so y runs left to right. It fills its
column, and one pitch unit has the same length on both axes.
"""

import math

import altair as alt
import pandas as pd
import streamlit as st

from components.common import BENCHMARK_XG, show_table, xg_label
from components.theme import colours

UNIT = 5.5  # largest number of pixels per pitch unit
LEGENDS = 185  # pixels of height for the two legends and the padding
GOAL, NO_GOAL = "Goal", "No goal"
SITUATIONS = {
    "open_play": "Open play",
    "set_piece": "Set piece",
    "penalty": "Penalty",
}
SITUATION_NOTE = (
    "Set piece: the move began with a corner or a free kick, even when the shot came a few passes "
    "later. Penalties are a group of their own. Throw-ins count as open play."
)
OUTCOMES = {"Off T": "Off target", "Wayward": "Off target"}  # StatsBomb's other names are clear


def _arc(x: float, y: float, start: float, end: float) -> list[tuple[float, float]]:
    """Points of a circle of radius 10 around (x, y); 0 degrees is towards the goal."""
    steps = [math.radians(start + (end - start) * i / 40) for i in range(41)]
    return [(x + 10 * math.cos(a), y + 10 * math.sin(a)) for a in steps]


def _pitch_lines() -> pd.DataFrame:
    edge = math.degrees(math.acos(-0.6))  # where the "D" meets the box: 6 units behind the spot
    lines = [
        [(0, 0), (120, 0), (120, 80), (0, 80), (0, 0)],
        [(60, 0), (60, 80)],
        [(120, 18), (102, 18), (102, 62), (120, 62)],
        [(120, 30), (114, 30), (114, 50), (120, 50)],
        [(120, 36), (122, 36), (122, 44), (120, 44)],
        _arc(60, 40, 0, 360),
        _arc(108, 40, edge, 360 - edge),
    ]
    points = [(i, n, x, y) for i, line in enumerate(lines) for n, (x, y) in enumerate(line)]
    return pd.DataFrame(points, columns=["line", "order", "x", "y"])


def shot_map(shots: pd.DataFrame, xg_name: str) -> alt.LayerChart:
    """Draw the shots with a valid location; the view grows for a shot from the own half."""
    palette = colours()
    shown = shots[shots["has_valid_location"]].sort_values("is_goal")
    shown = shown.assign(
        result=shown["is_goal"].map({True: GOAL, False: NO_GOAL}),
        situation=shown["situation"].map(SITUATIONS),
        time=shown["minute"].astype(str) + "'",
        outcome=shown["outcome_name"].replace(OUTCOMES),
    )
    bottom = min(60, shown["x"].min() - 2) if len(shown) else 60
    # The size of the plot is known only in the browser, once the legends have taken their part. A
    # narrow column shows more of the pitch below the shots, a wide one leaves room on the right.
    unit = f"min(width / 82, height / {123 - bottom})"
    right, low = alt.ExprRef(f"width / {unit} - 1"), alt.ExprRef(f"123 - height / {unit}")
    across = alt.X("y:Q", scale=alt.Scale(domain=[-1, right], nice=False), axis=None)
    along = alt.Y("x:Q", scale=alt.Scale(domain=[low, 123], nice=False), axis=None)
    pitch = (
        alt.Chart(_pitch_lines())
        .mark_line(color=palette.grid, strokeWidth=1.5, clip=True)
        .encode(across, along, detail="line:N", order="order:Q")
    )
    results = [GOAL, NO_GOAL]
    points = (
        alt.Chart(shown)
        .mark_point(strokeWidth=1.5, opacity=0.9)
        .encode(
            across,
            along,
            # A filled dot or a hollow ring: the result does not depend on colour alone.
            fill=alt.Fill(
                "result:N",
                title="Result",
                scale=alt.Scale(domain=results, range=[palette.green, "transparent"]),
                legend=alt.Legend(orient="top"),
            ),
            stroke=alt.Stroke(
                "result:N",
                title="Result",
                scale=alt.Scale(domain=results, range=[palette.green, palette.grey]),
                legend=alt.Legend(orient="top"),
            ),
            size=alt.Size(
                "xg:Q",
                title="xG",
                scale=alt.Scale(domain=[0, 1], range=[30, 600]),
                legend=alt.Legend(
                    orient="bottom",
                    values=[0.05, 0.3, 0.8],
                    format=".2f",
                    # Black by default, which disappears on the dark background.
                    symbolFillColor=palette.ink,
                    symbolStrokeColor=palette.ink,
                ),
            ),
            tooltip=[
                alt.Tooltip("player_name:N", title="Player"),
                alt.Tooltip("team_name:N", title="Team"),
                alt.Tooltip("opponent_name:N", title="Opponent"),
                alt.Tooltip("time:N", title="Min"),
                alt.Tooltip("xg:Q", title=xg_name, format=".2f"),
                alt.Tooltip("outcome:N", title="Result"),
                alt.Tooltip("situation:N", title="Situation"),
            ],
        )
    )
    return (
        (pitch + points)
        .properties(height=(123 - bottom) * UNIT + LEGENDS)
        .configure_view(stroke=None)
        .configure_legend(labelColor=palette.grey, titleColor=palette.grey)
    )


def show_shot_map(shots: pd.DataFrame, source: str | None, title: str) -> None:
    st.markdown(f"**{title}**")
    if shots.empty:
        st.info("No shots.")
        return
    st.altair_chart(shot_map(shots, xg_label(source)), width="stretch")
    outside = shots[~shots["has_valid_location"]]
    if len(outside):
        places = ", ".join(f"({x:g}; {y:g})" for x, y in zip(outside.x, outside.y, strict=True))
        st.caption(
            f"Shots located off the pitch, not drawn but counted in goals and xG: {len(outside)} "
            f"at {places}."
        )


def show_shot_table(shots: pd.DataFrame, source: str | None, links: tuple[str, ...] = ()) -> None:
    table = shots.assign(
        situation=shots["situation"].map(SITUATIONS),
        time=shots["minute"].astype(str) + ":" + shots["second"].astype(str).str.zfill(2),
        outcome=shots["outcome_name"].replace(OUTCOMES),
    )
    columns = {
        "match_date": "Date",
        "time": "Min",
        "team_name": "Team",
        "player_name": "Player",
        "xg": xg_label(source),
        "outcome": "Result",
        "situation": "Situation",
        "shot_type": "Shot type",
    }
    if source != "statsbomb":
        columns["statsbomb_xg"] = BENCHMARK_XG
    show_table(table, columns, links=links)
    st.caption(SITUATION_NOTE)
