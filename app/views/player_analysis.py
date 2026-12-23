"""Player Analysis: one player's season for one team."""

import pandas as pd
import streamlit as st

from components.common import loaded_seasons, pick_season, read, show_table, xg_label, xg_note
from components.pitch import show_shot_map, show_shot_table
from goallens.db import repository

st.title("Player Analysis")
season = pick_season(loaded_seasons())
keys = int(season.competition_id), int(season.season_id)
players = read(repository.players, *keys)
names = players["player_name"] + " — " + players["team_name"]
player = players.loc[st.selectbox("Cầu thủ", players.index, format_func=names.get)]
source = read(repository.xg_source)
xg = xg_label(source)

if season.coverage_class != "full":
    st.warning(
        f"Chỉ gồm {season.matches_loaded} trận đã nạp, không phải tổng cả mùa "
        f"(độ phủ `{season.coverage_class}`)."
    )

if season.coverage_class == "sparse":
    st.info("Quá ít trận để tính số liệu mùa và per 90. Chỉ có shot map.")
else:
    # Each box is as wide as its text, so the long name of the xG is not cut off.
    top = st.container(horizontal=True, gap="large")
    top.metric("Số phút", f"{player.minutes_played:,.0f}", help="Tính cả bù giờ.", width="content")
    top.metric("Cú sút", player.shots, width="content")
    top.metric("Trận (đá chính)", f"{player.appearances} ({player.starts})", width="content")
    top.metric("Bàn (không tính penalty)", f"{player.goals} ({player.np_goals})", width="content")
    if player.small_sample:
        st.warning("Mẫu nhỏ: quá ít phút. Các chỉ số per 90 dao động mạnh, không nên so sánh.")

    bottom = st.container(horizontal=True, gap="large")
    bottom.metric(xg, f"{player.xg:.2f}", width="content")
    bottom.metric("npxG", f"{player.npxg:.2f}", help="xG không tính penalty.", width="content")
    bottom.metric("Bàn − xG", f"{player.goals_minus_xg:+.2f}", width="content")
    bottom.metric("Bàn − xG, không penalty", f"{player.np_goals_minus_npxg:+.2f}", width="content")
    st.caption("Bàn − xG trong một mùa phần lớn là may rủi, không chứng minh khả năng dứt điểm.")
    xg_note(source, pd.DataFrame([season]))

    season_rows = players[players["player_id"] == player.player_id]
    if player.teams_in_season > 1:
        others = season_rows.loc[season_rows["team_id"] != player.team_id, "team_name"]
        st.info(f"Mùa này cũng đá cho {', '.join(others)}. Mỗi đội một dòng, không cộng gộp.")
    st.subheader("Per 90 phút")
    show_table(
        season_rows,
        {
            "team_name": "Đội",
            "minutes_played": "Số phút",
            "shots": "Cú sút",
            "shots_p90": "Cú sút/90",
            "goals_p90": "Bàn/90",
            "np_goals_p90": "Bàn không penalty/90",
            "xg_p90": "xG/90",
            "npxg_p90": "npxG/90",
            "xg_per_shot": "xG mỗi cú sút",
        },
    )
    st.caption(
        "Tính trên thời gian thực tế trên sân, gồm cả bù giờ, nên thấp hơn khoảng 7% so với các "
        "trang tính 90 phút mỗi trận."
    )

shots = read(repository.player_shots, *keys, int(player.player_id), int(player.team_id))
show_shot_map(shots, source, f"Cú sút cho {player.team_name}")
if len(shots):
    show_shot_table(shots, source)
