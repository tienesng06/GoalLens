"""League Analysis: full seasons only, which is all the league marts hold."""

import altair as alt
import pandas as pd
import streamlit as st

from components.common import (
    BLUE,
    GREY,
    INK,
    pick_season,
    read,
    show_table,
    show_unavailable,
    xg_label,
    xg_note,
)
from goallens.db import repository

st.title("League Analysis")
seasons = read(repository.league_seasons)
if seasons.empty:
    st.info("Chưa có mùa nào đủ trận để phân tích giải đấu.")
    show_unavailable(seasons)
    st.stop()

season = pick_season(seasons)
table = read(repository.league_table, int(season.competition_id), int(season.season_id))
source = read(repository.xg_source)
xg = xg_label(source)

top = st.container(horizontal=True, gap="large")
top.metric("Bàn mỗi trận", f"{season.goals_per_match:.2f}", width="content")
top.metric("Cú sút mỗi trận", f"{season.shots_per_match:.1f}", width="content")
top.metric(f"{xg}, mỗi trận", f"{season.xg_per_match:.2f}", width="content")
top.metric(
    "Tỉ lệ chuyển hóa",
    f"{season.conversion_rate:.1%}",
    help="Bàn từ cú sút / cú sút.",
    width="content",
)
# Each box is as wide as its text and wraps to the next line, so nothing is cut off.
bottom = st.container(horizontal=True, gap="large")
bottom.metric(
    "% thắng nhà – hòa – thắng khách",
    " – ".join(
        f"{100 * rate:.0f}"
        for rate in (season.home_win_rate, season.draw_rate, season.away_win_rate)
    ),
    width="content",
)
bottom.metric(
    "Lợi thế sân nhà (điểm/trận)",
    f"{season.home_advantage:+.2f}",
    help="Điểm mỗi trận trên sân nhà trừ sân khách.",
    width="content",
)
bottom.metric("xG mỗi cú sút", f"{season.xg_per_shot:.3f}", width="content")
bottom.metric("Cách biệt nhất – bét", f"{season.points_spread:.0f} điểm", width="content")

st.subheader("Bảng xếp hạng và thứ hạng theo hiệu số xG")
show_table(
    table,
    {
        "rank": "Hạng",
        "team_name": "Câu lạc bộ",
        "played": "Trận",
        "won": "Thắng",
        "drawn": "Hòa",
        "lost": "Thua",
        "goals_for": "Bàn thắng",
        "goals_against": "Bàn thua",
        "goal_difference": "Hiệu số",
        "points": "Điểm",
        "xg_difference": "Hiệu số xG",
        "rank_xg_difference": "Hạng xG",
        "rank_gap": "Chênh hạng",
    },
    decimals=1,
)
st.caption(
    f"Nguồn: {xg}. Hạng xG: thứ hạng theo hiệu số xG. "
    "Chênh hạng dương: đội đứng cao hơn hạng xG. Bằng điểm thì xét hiệu số, rồi số bàn thắng."
)
xg_note(source)

names = [
    alt.Tooltip("team_name:N", title="Câu lạc bộ"),
    alt.Tooltip("rank:Q", title="Hạng"),
    alt.Tooltip("xg_for:Q", title="xG", format=".1f"),
    alt.Tooltip("xg_against:Q", title="xG đối thủ", format=".1f"),
]
st.subheader("Tấn công và phòng ngự theo xG")
points = alt.Chart(table).encode(
    alt.X("xg_for:Q", title="xG tạo ra", scale=alt.Scale(zero=False, padding=30)),
    alt.Y(
        "xg_against:Q",
        title="xG đối thủ (ít hơn ở trên)",
        scale=alt.Scale(zero=False, reverse=True, padding=20),
    ),
    tooltip=names,
)
means = pd.DataFrame({"xg_for": [table["xg_for"].mean()], "xg_against": [table.xg_against.mean()]})
rule = alt.Chart(means).mark_rule(color=GREY, strokeWidth=1.5, strokeDash=[6, 4])
st.altair_chart(
    (
        rule.encode(x="xg_for:Q")
        + rule.encode(y="xg_against:Q")
        + points.mark_circle(color=BLUE, size=90, opacity=1)
        + points.mark_text(align="left", dx=8, color=INK, fontSize=11).encode(text="team_name:N")
    ).properties(height=520),
    width="stretch",
)
st.caption(
    f"Góc trên bên phải: tạo nhiều và cho đối thủ ít cơ hội. Nét đứt: trung bình giải "
    f"({table['xg_for'].mean():.1f})."
)

st.subheader("Bàn thực tế so với xG")


def gap_chart(column: str, title: str) -> alt.Chart:
    return (
        alt.Chart(table)
        .mark_bar(color=BLUE, height={"band": 0.65}, cornerRadiusEnd=4)
        .encode(
            alt.X(f"{column}:Q", title=title),
            alt.Y(
                "team_name:N",
                title=None,
                sort="-x",
                axis=alt.Axis(labelLimit=200, labelOverlap=False),
            ),
            tooltip=[
                alt.Tooltip("team_name:N", title="Câu lạc bộ"),
                alt.Tooltip(f"{column}:Q", title=title, format="+.1f"),
            ],
        )
        .properties(height=460)
    )


left, right = st.columns(2)
with left:
    st.markdown("**Tấn công** (dương là tốt)")
    st.altair_chart(gap_chart("goals_minus_xg", "Bàn ghi được − xG"), width="stretch")
with right:
    st.markdown("**Phòng ngự** (dương là xấu)")
    st.altair_chart(
        gap_chart("goals_against_minus_xga", "Bàn thủng lưới − xG đối thủ"), width="stretch"
    )
show_table_columns = {
    "team_name": "Câu lạc bộ",
    "goals_minus_xg": "Tấn công: bàn − xG",
    "goals_against_minus_xga": "Phòng ngự: bàn thua − xG đối thủ",
    "xg_for": "xG",
    "xg_against": "xG đối thủ",
}
with st.expander("Bảng số liệu của các biểu đồ"):
    show_table(table, show_table_columns)
st.caption(
    "Không tính phản lưới. Chênh lệch trong một mùa gồm cả dứt điểm, thủ môn và may rủi, không tự "
    "chứng minh đội mạnh hay may mắn."
)
show_unavailable(seasons)
