"""Dashboard entry point: make app. Runs before every page and wraps it in the shared frame.

The page files are in views/, not pages/: next to an entry point, Streamlit takes pages/ for its old
multipage layout and serves those files without running this one until a session has opened "/".
"""

import streamlit as st

from components.choices import run_page
from components.common import page_frame

st.set_page_config(page_title="GoalLens", page_icon="⚽", layout="wide")
page = st.navigation(
    {
        "Football": [
            st.Page("views/overview.py", title="Home", default=True),
            st.Page("views/league_analysis.py", title="Leagues"),
            st.Page("views/club_analysis.py", title="Clubs"),
            st.Page("views/player_analysis.py", title="Players"),
            st.Page("views/match_explorer.py", title="Matches"),
        ],
        "About the data": [
            st.Page("views/model_evaluation.py", title="xG model"),
            st.Page("views/data_quality.py", title="Data quality"),
        ],
    }
)
page_frame(lambda: run_page(page.run))
