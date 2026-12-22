"""Dashboard entry point: make app. Runs before every page and wraps it in the shared frame."""

import streamlit as st

from components.common import page_frame

st.set_page_config(page_title="GoalLens", page_icon="⚽", layout="wide")
page = st.navigation(
    [
        st.Page("pages/overview.py", title="Overview", default=True),
        st.Page("pages/match_explorer.py", title="Match Explorer"),
        st.Page("pages/player_analysis.py", title="Player Analysis"),
        st.Page("pages/club_analysis.py", title="Club Analysis"),
        st.Page("pages/league_analysis.py", title="League Analysis"),
        st.Page("pages/data_quality.py", title="Data Quality"),
    ]
)
page_frame(page.run)
