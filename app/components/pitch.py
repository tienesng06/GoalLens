"""Shot map and shot table. StatsBomb pitch: 120 × 80, every team shoots at x = 120.

The map shows the attacking half with the goal at the top, so y runs left to right. It shows the
same part of the pitch at every width, and one pitch unit has the same length on both axes.
"""

import math

import altair as alt
import pandas as pd
import streamlit as st

from components.common import BENCHMARK_XG, show_table, xg_label
from components.theme import colours, is_phone

UNIT, PHONE_UNIT = 5.5, 4.25  # largest number of pixels per pitch unit; the width of a phone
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


# The match minute at which each period ends; what comes after it is added time.
PERIOD_ENDS = {1: 45, 2: 90, 3: 105, 4: 120}


def minute_text(period: int, minute: int) -> str:
    """The minute as football writes it. StatsBomb counts from 0: its 65 is the 66th minute."""
    end = PERIOD_ENDS[period]
    return f"{minute + 1}'" if minute < end else f"{end}+{minute + 1 - end}'"


def labelled(shots: pd.DataFrame) -> pd.DataFrame:
    """The shots with the minute, outcome and situation that maps, tables and tooltips show."""
    times = [minute_text(*when) for when in zip(shots["period"], shots["minute"], strict=True)]
    return shots.assign(
        time=times,
        outcome=shots["outcome_name"].replace(OUTCOMES),
        situation=shots["situation"].map(SITUATIONS),
    )


def _arc(x: float, y: float, start: float, end: float) -> list[tuple[float, float]]:
    """Points of a circle of radius 10 around (x, y); 0 degrees is towards the goal."""
    steps = [math.radians(start + (end - start) * i / 40) for i in range(41)]
    return [(x + 10 * math.cos(a), y + 10 * math.sin(a)) for a in steps]


def _pitch_lines(bottom: float) -> pd.DataFrame:
    """The lines of the pitch from x = bottom, at or below the halfway line, up to the goal."""
    start = max(bottom, 0)
    edge = math.degrees(math.acos(-0.6))  # where the "D" meets the box: 6 units behind the spot
    circle = math.degrees(math.acos(max((start - 60) / 10, -1)))  # the part of it above the start
    lines = [
        [(start, 0), (120, 0), (120, 80), (start, 80)],
        [(60, 0), (60, 80)],
        [(120, 18), (102, 18), (102, 62), (120, 62)],
        [(120, 30), (114, 30), (114, 50), (120, 50)],
        [(120, 36), (122, 36), (122, 44), (120, 44)],
        _arc(60, 40, -circle, circle),
        _arc(108, 40, edge, 360 - edge),
    ]
    points = [(i, n, x, y) for i, line in enumerate(lines) for n, (x, y) in enumerate(line)]
    return pd.DataFrame(points, columns=["line", "order", "x", "y"])


def shot_map(shots: pd.DataFrame, xg_name: str) -> alt.LayerChart:
    """Draw the shots with a valid location; the view grows for a shot from the own half."""
    palette = colours()
    shown = labelled(shots[shots["has_valid_location"]].sort_values("is_goal"))
    shown = shown.assign(result=shown["is_goal"].map({True: GOAL, False: NO_GOAL}))
    bottom = min(60, shown["x"].min() - 2) if len(shown) else 60
    # The size of the plot is known only in the browser, once the legends have taken their part. A
    # narrow column leaves room below the pitch, a wide one on the right.
    unit = f"min(width / 82, height / {123 - bottom})"
    right, low = alt.ExprRef(f"width / {unit} - 1"), alt.ExprRef(f"123 - height / {unit}")
    across = alt.X("y:Q", scale=alt.Scale(domain=[-1, right], nice=False), axis=None)
    along = alt.Y("x:Q", scale=alt.Scale(domain=[low, 123], nice=False), axis=None)
    pitch = (
        alt.Chart(_pitch_lines(bottom))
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
        .properties(height=(123 - bottom) * (PHONE_UNIT if is_phone() else UNIT) + LEGENDS)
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


def pick_situations(shots: pd.DataFrame, totals: str) -> pd.DataFrame:
    """The shots of the chosen situations. `totals` names what the choice does not change."""
    chosen = st.segmented_control(
        "Situation (none chosen: all shots)", SITUATIONS.values(), selection_mode="multi"
    )
    st.caption(
        f"Filters change the shot map and the list of shots only, not {totals}. {SITUATION_NOTE}"
    )
    return shots[shots["situation"].map(SITUATIONS).isin(chosen)] if chosen else shots


def xg_columns(source: str | None) -> dict[str, str]:
    """The xG in use, and StatsBomb's next to it when that is another one."""
    own = {"xg": xg_label(source)}
    return own if source == "statsbomb" else own | {"statsbomb_xg": BENCHMARK_XG}


def show_shots(
    shots: pd.DataFrame, source: str | None, about: dict[str, str], links: tuple[str, ...]
) -> None:
    """A table of shots. `about` are its first columns: whose shots they are, or against whom."""
    columns = about | {"time": "Min"} | xg_columns(source)
    columns |= {"outcome": "Result", "situation": "Situation", "shot_type": "Shot type"}
    show_table(labelled(shots), columns, links=links)


def show_biggest_chances(
    shots: pd.DataFrame, count: int, about: dict[str, str], xg: dict[str, str]
) -> None:
    """The shots with the highest xG, scored or not, whatever the filters."""
    st.subheader("Biggest chances")
    columns = about | {"time": "Min", "outcome": "Result"} | xg
    show_table(labelled(shots.nlargest(count, "xg")), columns, links=tuple(about))
