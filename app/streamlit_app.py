"""Dashboard entry point: make app. Runs before every page and wraps it in the shared frame.

The page files are in views/, not pages/: next to an entry point, Streamlit takes pages/ for its old
multipage layout and serves those files without running this one until a session has opened "/".
"""

import streamlit as st

from components.common import page_frame

st.set_page_config(page_title="GoalLens", page_icon="⚽", layout="wide")
page = st.navigation(
    [
        st.Page("views/overview.py", title="Overview", default=True),
        st.Page("views/match_explorer.py", title="Match Explorer"),
        st.Page("views/player_analysis.py", title="Player Analysis"),
        st.Page("views/club_analysis.py", title="Club Analysis"),
        st.Page("views/league_analysis.py", title="League Analysis"),
        st.Page("views/model_evaluation.py", title="Model Evaluation"),
        st.Page("views/data_quality.py", title="Data Quality"),
    ]
)
page_frame(page.run)
