"""Shot map and shot table. StatsBomb pitch: 120 × 80, every team shoots at x = 120.

The map shows the attacking half with the goal at the top, so y runs left to right.
"""

import math

import altair as alt
import pandas as pd
import streamlit as st

from components.common import BLUE, GREY, GRID, show_table, xg_label

UNIT = 5.5  # pixels per pitch unit, the same on both axes
GOAL, NO_GOAL = "Bàn thắng", "Không thành bàn"
SITUATIONS = {
    "open_play": "Bóng sống",
    "set_piece": "Tình huống cố định",
    "penalty": "Penalty",
}
SITUATION_NOTE = (
    "Tình huống cố định: pha bóng bắt đầu từ phạt góc hoặc đá phạt, kể cả khi cú sút đến sau vài "
    "đường chuyền. Penalty là nhóm riêng. Ném biên thuộc bóng sống."
)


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
    shown = shots[shots["has_valid_location"]].sort_values("is_goal")
    shown = shown.assign(
        result=shown["is_goal"].map({True: GOAL, False: NO_GOAL}),
        situation=shown["situation"].map(SITUATIONS),
        time=shown["minute"].astype(str) + "'",
    )
    bottom = min(60, shown["x"].min() - 2) if len(shown) else 60
    across = alt.X("y:Q", scale=alt.Scale(domain=[-1, 81], nice=False), axis=None)
    along = alt.Y("x:Q", scale=alt.Scale(domain=[bottom, 123], nice=False), axis=None)
    pitch = (
        alt.Chart(_pitch_lines())
        .mark_line(color=GRID, strokeWidth=1.5, clip=True)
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
                title="Kết quả",
                scale=alt.Scale(domain=results, range=[BLUE, "transparent"]),
            ),
            stroke=alt.Stroke(
                "result:N", title="Kết quả", scale=alt.Scale(domain=results, range=[BLUE, GREY])
            ),
            size=alt.Size(
                "xg:Q",
                title="xG",
                scale=alt.Scale(domain=[0, 1], range=[30, 600]),
                legend=alt.Legend(values=[0.05, 0.3, 0.8], symbolStrokeColor=GREY),
            ),
            tooltip=[
                alt.Tooltip("player_name:N", title="Cầu thủ"),
                alt.Tooltip("team_name:N", title="Đội"),
                alt.Tooltip("opponent_name:N", title="Đối thủ"),
                alt.Tooltip("time:N", title="Phút"),
                alt.Tooltip("xg:Q", title=xg_name, format=".2f"),
                alt.Tooltip("outcome_name:N", title="Kết quả"),
                alt.Tooltip("situation:N", title="Tình huống"),
            ],
        )
    )
    return (
        (pitch + points)
        .properties(width=82 * UNIT, height=(123 - bottom) * UNIT)
        .configure_view(stroke=None)
        .configure_legend(orient="bottom", labelColor=GREY, titleColor=GREY)
    )


def show_shot_map(shots: pd.DataFrame, source: str | None, title: str) -> None:
    st.markdown(f"**{title}**")
    if shots.empty:
        st.info("Không có cú sút nào.")
        return
    st.altair_chart(shot_map(shots, xg_label(source)), width="content")
    outside = shots[~shots["has_valid_location"]]
    if len(outside):
        places = ", ".join(f"({x:g}; {y:g})" for x, y in zip(outside.x, outside.y, strict=True))
        st.caption(
            f"{len(outside)} cú sút có tọa độ ngoài sân {places} không được vẽ; vẫn tính vào bàn "
            "thắng và xG."
        )


def show_shot_table(shots: pd.DataFrame, source: str | None) -> None:
    table = shots.assign(
        situation=shots["situation"].map(SITUATIONS),
        time=shots["minute"].astype(str) + ":" + shots["second"].astype(str).str.zfill(2),
    )
    columns = {
        "match_date": "Ngày",
        "period": "Hiệp",
        "time": "Phút",
        "team_name": "Đội",
        "player_name": "Cầu thủ",
        "situation": "Tình huống",
        "shot_type": "Loại cú sút",
        "outcome_name": "Kết quả",
        "xg": xg_label(source),
    }
    if source != "statsbomb":
        columns["statsbomb_xg"] = "xG (StatsBomb)"
    show_table(table, columns | {"has_valid_location": "Tọa độ hợp lệ"})
    st.caption(SITUATION_NOTE)
