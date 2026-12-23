"""Overview: what is loaded, how fresh it is and where the xG comes from."""

import streamlit as st

from components.common import loaded_seasons, read, show_table, xg_label, xg_note
from goallens.db import repository

st.title("GoalLens")
seasons = loaded_seasons()
source = read(repository.xg_source)

st.info(
    f"Nguồn xG đang dùng: **{xg_label(source)}**. xG là xác suất thành bàn do mô hình ước lượng "
    "cho từng cú sút, không phải số đo."
    + (" GoalLens chưa kích hoạt mô hình nào của mình." if source == "statsbomb" else "")
)
models = read(repository.models)
active = models[models["is_active"]]
if not active.empty:
    model = active.iloc[0]
    results = model["metrics"]["test"]["metrics"]
    st.markdown(f"**Mô hình đang active: `{model['model_version']}`**, đo trên tập test:")
    boxes = st.container(horizontal=True, gap="large")
    for key, name in (("log_loss", "Log loss"), ("brier", "Brier"), ("roc_auc", "ROC-AUC")):
        boxes.metric(name, f"{results['model'][key]:.3f}", width="content")
    st.caption(
        "Để so sánh: log loss của baseline là "
        f"{results['baseline']['log_loss']:.3f}, của StatsBomb là "
        f"{results['statsbomb']['log_loss']:.3f} (thấp hơn là tốt hơn). Chi tiết ở trang "
        "Model Evaluation."
    )
xg_note(source, seasons)

matches, goals = seasons["matches_loaded"].sum(), seasons["goals"].sum()
columns = st.columns(5)
columns[0].metric("Trận", f"{matches:,}")
columns[1].metric("Sự kiện", f"{seasons['events'].sum():,}")
columns[2].metric("Cú sút", f"{seasons['shots'].sum():,}")
columns[3].metric("Bàn thắng", f"{goals:,}", help="Gồm cả phản lưới, không gồm luân lưu.")
columns[4].metric("Bàn mỗi trận", f"{goals / matches:.2f}")

st.subheader("Độ phủ dữ liệu")
show_table(
    seasons,
    {
        "competition_name": "Giải",
        "season_name": "Mùa",
        "coverage_class": "Độ phủ",
        "matches_loaded": "Trận đã nạp",
        "expected_matches": "Trận dự kiến",
        "missing_matches": "Trận thiếu",
        "shots": "Cú sút",
        "goals": "Bàn thắng",
        "goals_per_match": "Bàn mỗi trận",
    },
)
partial = seasons[seasons["coverage_class"] != "full"]
for season in partial.itertuples():
    # Bold, or Markdown reads "1. Bundesliga" as a numbered list.
    st.warning(
        f"**{season.competition_name} {season.season_name}** không đủ trận "
        f"(`{season.coverage_class}`): không có phân tích giải đấu."
    )
not_loaded = len(read(repository.coverage)) - len(seasons)
st.caption(
    "`full`: đủ trận để phân tích câu lạc bộ và giải. `single_club`: chỉ đủ cho một câu lạc bộ. "
    f"`sparse`: chỉ xem từng trận và shot map. Còn {not_loaded} mùa có trong nguồn nhưng chưa nạp."
)

st.subheader("Độ mới")
build = read(repository.latest_build)
freshness = read(repository.freshness)
left, right = st.columns(2)
if freshness.empty:
    left.metric("Lần load thành công gần nhất", "Chưa có")
else:
    loaded_at = freshness["loaded_at"].item()
    left.metric("Lần load thành công gần nhất", f"{loaded_at:%Y-%m-%d %H:%M %Z}")
if build.empty:
    right.metric("Build gần nhất", "Chưa có")
else:
    failed = build["status"].isin(["fail", "error"]).sum()
    right.metric(
        "Build gần nhất",
        f"{build['executed_at'].max():%Y-%m-%d %H:%M %Z}",
        f"{failed} lỗi" if failed else "Thành công",
        delta_color="inverse" if failed else "normal",
        delta_arrow="off",
    )
