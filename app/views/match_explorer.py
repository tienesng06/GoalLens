"""Match Explorer: one match's shots."""

import pandas as pd
import streamlit as st

from components.common import (
    BENCHMARK_XG,
    loaded_seasons,
    pick_season,
    read,
    show_table,
    xg_label,
    xg_note,
)
from components.pitch import show_shot_map, show_shot_table
from goallens.db import repository

BOTH = "Cả hai đội"

st.title("Match Explorer")
season = pick_season(loaded_seasons())
matches = read(repository.matches, int(season.competition_id), int(season.season_id))
matches = matches.set_index("match_id")


def match_name(match_id: int) -> str:
    m = matches.loc[match_id]
    return f"{m.match_date}: {m.home} {m.home_goals}–{m.away_goals} {m.away}"


match_id = st.selectbox("Trận", matches.index, format_func=match_name)
summary = read(repository.match_summary, int(match_id))
shots = read(repository.match_shots, int(match_id))
source = read(repository.xg_source)

left, right = st.columns(2)
team = left.selectbox("Đội", [BOTH, *summary["team_name"]])
shot_types = right.multiselect(
    "Loại cú sút", sorted(shots["shot_type"].unique()), placeholder="Tất cả"
)
if team != BOTH:
    shots = shots[shots["team_name"] == team]
if shot_types:
    shots = shots[shots["shot_type"].isin(shot_types)]

columns = {
    "team_name": "Đội",
    "goals": "Bàn thắng",
    "own_goals_for": "Trong đó phản lưới",
    "shots": "Cú sút",
    "xg": xg_label(source),
    "npxg": "npxG",
}
if source != "statsbomb":
    columns["statsbomb_xg"] = BENCHMARK_XG
show_table(summary, columns)
st.caption(
    "Bảng tính cho cả trận, không theo bộ lọc. npxG là xG không tính penalty. Phản lưới "
    "không có xG."
)
xg_note(source, pd.DataFrame([season]))

teams = [t for t in summary["team_name"] if team in (BOTH, t)]
for column, name in zip(st.columns(2), teams, strict=False):
    with column:
        show_shot_map(shots[shots["team_name"] == name], source, name)

st.subheader(f"Danh sách cú sút ({len(shots)})")
show_shot_table(shots, source)
