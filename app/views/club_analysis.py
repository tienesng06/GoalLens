"""Club Analysis: one club's season. The marts hold only the clubs SPEC §3.5 allows."""

import altair as alt
import pandas as pd
import streamlit as st

from components.common import (
    pick_season,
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

st.title("Club Analysis")
seasons = read(repository.club_seasons)
if seasons.empty:
    st.info("Chưa có mùa nào đủ trận để phân tích câu lạc bộ.")
    show_unavailable(seasons)
    st.stop()

season = pick_season(seasons)
keys = int(season.competition_id), int(season.season_id)
clubs = read(repository.clubs, *keys).set_index("team_id")
team_id = int(st.selectbox("Câu lạc bộ", clubs.index, format_func=clubs["team_name"].get))
club = clubs.loc[team_id]
source = read(repository.xg_source)
show_missing_matches(*keys)

top = st.columns(4)
top[0].metric("Điểm", club.points)
top[1].metric("Thắng – hòa – thua", f"{club.wins} – {club.draws} – {club.losses}")
top[2].metric("Bàn thắng – bàn thua", f"{club.goals_for:.0f} – {club.goals_against:.0f}")
top[3].metric("Hiệu số xG", f"{club.xg_difference:+.1f}")

st.subheader("Tấn công và phòng ngự")
sides = pd.DataFrame(
    {
        "side": ["Tấn công", "Phòng ngự (đối thủ sút)"],
        "shots": [club.shots_for, club.shots_against],
        "goals": [club.shot_goals_for, club.shot_goals_against],
        "own_goals": [club.own_goals_for, club.own_goals_against],
        "xg": [club.xg_for, club.xg_against],
        "npxg": [club.npxg_for, club.npxg_against],
        "gap": [club.goals_minus_xg, club.goals_against_minus_xga],
        "xg_per_shot": [club.xg_per_shot_for, club.xg_per_shot_against],
        "meaning": ["dương là tốt", "dương là xấu"],
    }
)
show_table(
    sides,
    {
        "side": "",
        "shots": "Cú sút",
        "goals": "Bàn từ cú sút",
        "own_goals": "Phản lưới",
        "xg": xg_label(source),
        "npxg": "npxG",
        "gap": "Bàn − xG",
        "meaning": "Cách đọc",
        "xg_per_shot": "xG mỗi cú sút",
    },
)
st.caption(
    "Bàn − xG không tính phản lưới, vì phản lưới không có xG. Tấn công dương: ghi nhiều hơn chất "
    "lượng cơ hội. Phòng ngự dương: thủng lưới nhiều hơn chất lượng cơ hội của đối thủ. Trong một "
    "mùa, chênh lệch này gồm cả dứt điểm, thủ môn và may rủi, không tự chứng minh điều gì."
)
xg_note(source, pd.DataFrame([season]))

st.subheader("Xu hướng: hiệu số xG trung bình 5 trận")
trend = read(repository.club_trend, *keys, team_id)
base = alt.Chart(trend.dropna(subset=["rolling5_xg_difference"])).encode(
    alt.X("match_number:Q", title="Trận thứ", axis=alt.Axis(grid=False, tickMinStep=1)),
    alt.Y("rolling5_xg_difference:Q", title="Hiệu số xG mỗi trận"),
    tooltip=[
        alt.Tooltip("match_number:Q", title="Trận thứ"),
        alt.Tooltip("match_date:T", title="Ngày", format="%Y-%m-%d"),
        alt.Tooltip("opponent_name:N", title="Đối thủ"),
        alt.Tooltip("rolling5_xg_difference:Q", title="Trung bình 5 trận", format="+.2f"),
        alt.Tooltip("xg_difference:Q", title="Riêng trận này", format="+.2f"),
        alt.Tooltip("cumulative_points:Q", title="Điểm tích lũy"),
    ],
)
if len(trend) < 5:
    st.info("Cần ít nhất 5 trận để tính xu hướng.")
else:
    palette = colours()
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=palette.grey).encode(y="y:Q")
    line = base.mark_line(color=palette.blue, strokeWidth=2)
    line += base.mark_circle(color=palette.blue, size=64)
    st.altair_chart((zero + line).properties(height=280), width="stretch")
with st.expander("Bảng từng trận"):
    show_table(
        trend,
        {
            "match_number": "Trận thứ",
            "match_date": "Ngày",
            "opponent_name": "Đối thủ",
            "is_home": "Sân nhà",
            "goals": "Bàn thắng",
            "goals_against": "Bàn thua",
            "cumulative_points": "Điểm tích lũy",
            "xg_for": "xG",
            "xg_against": "xG đối thủ",
            "rolling5_xg_difference": "Hiệu số xG, 5 trận",
        },
    )

left, right = st.columns(2)
with left:
    st.subheader("Sân nhà và sân khách")
    venues = pd.DataFrame(
        [
            {"venue": name}
            | {
                m: club[f"{venue}_{m}"]
                for m in ("matches", "points", "goals_for", "goals_against", "xg_for", "xg_against")
            }
            for venue, name in (("home", "Sân nhà"), ("away", "Sân khách"))
        ]
    )
    show_table(
        venues,
        {
            "venue": "",
            "matches": "Trận",
            "points": "Điểm",
            "goals_for": "Bàn thắng",
            "goals_against": "Bàn thua",
            "xg_for": "xG",
            "xg_against": "xG đối thủ",
        },
    )
with right:
    st.subheader("Tình huống cố định")
    set_pieces = pd.DataFrame(
        [
            {"side": name} | {m: club[f"set_piece_{m}_{side}"] for m in ("shots", "goals", "xg")}
            for side, name in (("for", "Tấn công"), ("against", "Phòng ngự"))
        ]
    )
    show_table(
        set_pieces,
        {"side": "", "shots": "Cú sút", "goals": "Bàn", "xg": "xG"},
    )
    st.caption(SITUATION_NOTE)

st.subheader("Shot map cả mùa")
shots = read(repository.club_shots, *keys, team_id)
left, right = st.columns(2)
with left:
    show_shot_map(shots[shots["team_id"] == team_id], source, f"{club.team_name} sút")
with right:
    show_shot_map(shots[shots["team_id"] != team_id], source, "Đối thủ sút")

st.subheader("Cầu thủ sút nhiều nhất")
players = read(repository.players, *keys)
shooters = players[players["team_id"] == team_id].nlargest(10, "shots")
show_table(
    shooters,
    {
        "player_name": "Cầu thủ",
        "minutes_played": "Số phút",
        "shots": "Cú sút",
        "goals": "Bàn",
        "xg": "xG",
        "npxg": "npxG",
        "goals_minus_xg": "Bàn − xG",
        "small_sample": "Mẫu nhỏ",
    },
)
