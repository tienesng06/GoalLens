"""Data quality: load runs, dbt results, rejected records, schema drift and flagged rows."""

import streamlit as st

from components.checks import build_status, warning_texts
from components.common import BUILD, read, show_table
from goallens.db import repository

SEVERAL = "several models"

st.title("Data quality")

build = read(repository.latest_build)
freshness = read(repository.freshness)
loaded_later = not freshness.empty and freshness["not_built"].item()
kind, line = build_status(build, not (loaded_later or read(repository.marts_behind)))
getattr(st, kind)(line)
if warnings := warning_texts(build):
    st.markdown("\n".join(["**Warnings**", "", *(f"- {text}" for text in warnings)]))

st.subheader("Data freshness")
left, right = st.container(key="numbers_freshness").columns(2)
if freshness.empty:
    left.metric("Last load", "None yet")
else:
    loaded_at = freshness["loaded_at"].item()
    left.metric("Last load", f"{loaded_at:%Y-%m-%d %H:%M %Z}", help="The last successful one.")
if build.empty:
    right.metric("Last build", "None yet")
else:
    failed = build["status"].isin(["fail", "error"]).sum()
    right.metric(
        "Last build",
        f"{build['executed_at'].max():%Y-%m-%d %H:%M %Z}",
        f"{failed} failed" if failed else "Success",
        delta_color="inverse" if failed else "normal",
        delta_arrow="off",
    )

st.subheader("Recent loads")
show_table(
    read(repository.latest_runs),
    {
        "started_at": "Started",
        "finished_at": "Finished",
        "status": "Status",
        "trigger": "Triggered by",
        "commit_sha": "StatsBomb commit",
        "run_id": "Run ID",
    },
)

st.subheader("Latest build results")
if build.empty:
    st.info(f"No build yet. Run `{BUILD}`.")
else:
    counts = build["status"].value_counts()
    boxes = st.container(key="numbers_build").columns(len(counts))
    for column, (status, count) in zip(boxes, counts.items(), strict=True):
        column.metric(status, count)
    # A test that reads several models has no single model: name it so, never drop the row.
    build["model"] = build["model"].fillna(SEVERAL)
    only_problems = st.checkbox(
        "Show problems only", help="Tests and models with warn, fail, error or skipped."
    )
    if only_problems:
        build = build[~build["status"].isin(["pass", "success"])]
    show_table(
        build,
        {
            "step": "Step",
            "resource_type": "Type",
            "node_name": "Name",
            "model": "Model",
            "status": "Status",
            "failures": "Failing rows",
            "message": "Message",
        },
        decimals=0,
    )

st.subheader("Rejected records")
rejected = read(repository.rejected_by_reason)
if rejected.empty:
    st.success("No record was rejected.")
else:
    show_table(
        rejected,
        {
            "stage": "Stage",
            "reason_code": "Reason",
            "records": "Records",
            "latest": "Last seen",
        },
    )

st.subheader("Schema changes")
drift = read(repository.schema_drift)
if drift.empty:
    st.success("No new or missing JSON key.")
else:
    show_table(
        drift,
        {
            "entity": "File type",
            "key_path": "Key",
            "change": "Change",
            "files": "Files",
            "latest": "Last seen",
        },
    )

st.subheader("Row counts and flagged rows")
coverage = read(repository.coverage)
show_table(
    coverage[coverage["matches_loaded"] > 0],
    {
        "competition_name": "League",
        "season_name": "Season",
        "matches_loaded": "Matches",
        "events": "Events",
        "shots": "Shots",
        "goals": "Goals",
        "invalid_location_shots": "Shots off the pitch",
        "invalid_location_events": "Events off the pitch",
        "shootout_shots": "Shootout shots",
    },
)
st.caption(
    "Off the pitch: the recorded location is outside it. Flagged rows stay in core and are listed "
    "in `core.flagged_events`."
)
