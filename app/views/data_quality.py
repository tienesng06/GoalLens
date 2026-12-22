"""Data Quality: load runs, dbt results, rejected records, schema drift and flagged rows."""

import streamlit as st

from components.common import BUILD, read, show_table
from goallens.db import repository

SEVERAL = "nhiều model"

st.title("Data Quality")

st.subheader("Các lần load gần nhất")
show_table(
    read(repository.latest_runs),
    {
        "started_at": "Bắt đầu",
        "finished_at": "Kết thúc",
        "status": "Trạng thái",
        "trigger": "Nguồn chạy",
        "commit_sha": "Commit của StatsBomb",
        "run_id": "Run",
    },
)

st.subheader("Kết quả build gần nhất của mỗi bước")
build = read(repository.latest_build)
if build.empty:
    st.info(f"Chưa có build nào. Chạy `{BUILD}`.")
else:
    counts = build["status"].value_counts()
    for column, (status, count) in zip(st.columns(len(counts)), counts.items(), strict=True):
        column.metric(status, count)
    # A test that reads several models has no single model: name it so, never drop the row.
    build["model"] = build["model"].fillna(SEVERAL)
    only_problems = st.checkbox("Chỉ hiện warn, fail, error và skipped")
    if only_problems:
        build = build[~build["status"].isin(["pass", "success"])]
    show_table(
        build,
        {
            "step": "Bước",
            "resource_type": "Loại",
            "node_name": "Tên",
            "model": "Model",
            "status": "Trạng thái",
            "failures": "Số dòng vi phạm",
            "message": "Thông báo",
        },
        decimals=0,
    )

st.subheader("Bản ghi bị loại khi nạp")
rejected = read(repository.rejected_by_reason)
if rejected.empty:
    st.success("Không có bản ghi nào bị loại.")
else:
    show_table(
        rejected,
        {
            "stage": "Giai đoạn",
            "reason_code": "Lý do",
            "records": "Số bản ghi",
            "latest": "Gần nhất",
        },
    )

st.subheader("Thay đổi cấu trúc JSON (schema drift)")
drift = read(repository.schema_drift)
if drift.empty:
    st.success("Không có khóa JSON mới hoặc bị thiếu.")
else:
    show_table(
        drift,
        {
            "entity": "Loại file",
            "key_path": "Khóa",
            "change": "Thay đổi",
            "files": "Số file",
            "latest": "Gần nhất",
        },
    )

st.subheader("Số dòng và dòng bị gắn cờ")
coverage = read(repository.coverage)
show_table(
    coverage[coverage["matches_loaded"] > 0],
    {
        "competition_name": "Giải",
        "season_name": "Mùa",
        "matches_loaded": "Trận",
        "events": "Sự kiện",
        "shots": "Cú sút",
        "goals": "Bàn thắng",
        "invalid_location_shots": "Cú sút ngoài sân",
        "invalid_location_events": "Sự kiện ngoài sân",
        "shootout_shots": "Cú sút luân lưu",
    },
)
st.caption("Dòng bị gắn cờ vẫn được giữ trong core và liệt kê ở `core.flagged_events`.")
