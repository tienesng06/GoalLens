"""The band at the top of a football page, and the bars that compare two teams.

Both are HTML, which Streamlit does not escape: every text goes through html.escape here, because
the names of teams and players come from the source.
"""

from html import escape

import pandas as pd
import streamlit as st

from components.pitch import minute_text
from components.theme import colours


def title_row(title: str, pickers: int) -> list:
    """The title of the page with its pickers on the same row. Returns a place for each picker."""
    widths = [2, 3, 3, 4]  # the last picker holds the longest names
    title_box, *boxes = st.columns(widths, vertical_alignment="bottom")
    title_box.title(title)
    return boxes[:pickers]


def show_header(name: str, line: str, numbers: list[tuple[str, str, str]]) -> None:
    """The band: a name, one line about it, and the large numbers as (label, value, note)."""
    boxes = "".join(
        f"<div><span>{escape(label)}</span><b>{escape(value)}</b><small>{escape(note)}</small></div>"
        for label, value, note in numbers
    )
    boxes = f"<div class='numbers'>{boxes}</div>" if boxes else ""
    st.html(f"<div class='band'><h2>{escape(name)}</h2><p>{escape(line)}</p>{boxes}</div>")


def versus_expected(verb: str, gap: float) -> str:
    """Goals minus xG in words: scored 1.19 more than expected."""
    amount = f"{abs(gap):.2f}"
    if amount == "0.00":
        return f"{verb} as many as expected"
    return f"{verb} {amount} {'more' if gap > 0 else 'fewer'} than expected"


def scorers(goals: pd.DataFrame, own_goals: list[dict]) -> list[str]:
    """Who scored for one team and when, in order; the source does not name who scored an own goal.
    Together they are as many as the team's goals (dbt test assert_scorers_match_score)."""
    scored = [
        (
            (goal.period, goal.minute),
            (goal.player_id, goal.player_name),
            minute_text(goal.period, goal.minute)
            + (" (pen)" if goal.situation == "penalty" else ""),
        )
        for goal in goals.itertuples()
    ]
    scored += [
        ((own["period"], own["minute"]), (0, "Own goal"), minute_text(own["period"], own["minute"]))
        for own in own_goals
    ]
    times: dict[tuple[int, str], list[str]] = {}
    for _, player, when in sorted(scored, key=lambda goal: goal[0]):
        times.setdefault(player, []).append(when)
    return [f"{name} {', '.join(when)}" for (_, name), when in times.items()]


def show_match_header(line: str, summary: pd.DataFrame, shots: pd.DataFrame) -> None:
    """The score and the scorers, from repository.match_summary and all shots of the match."""
    sides = []
    for team in summary.itertuples():
        goals = shots[shots["is_goal"] & (shots["team_id"] == team.team_id)]
        names = "".join(f"<p>{escape(s)}</p>" for s in scorers(goals, team.own_goal_times_for))
        sides.append(f"<div><h2>{escape(team.team_name)}</h2>{names}</div>")
    score = " – ".join(str(goals) for goals in summary["goals"])
    st.html(
        f"<div class='band centre'><p>{escape(line)}</p>"
        f"<div class='match'>{sides[0]}<b>{score}</b>{sides[1]}</div></div>"
    )


def show_versus(rows: list[tuple[str, float, float, str]]) -> None:
    """Two bars for each (label, home, away, format), home on the left. The larger is green."""
    palette, html = colours(), ""
    for label, home, away, number in rows:
        bars = [
            f"<i style='width: {100 * value / (max(home, away) or 1):.0f}%; "
            f"background: {palette.green if value > other else palette.grey}'></i>"
            for value, other in ((home, away), (away, home))
        ]
        html += (
            f"<b>{home:{number}}</b>{bars[0]}<span>{escape(label)}</span>"
            f"{bars[1]}<b>{away:{number}}</b>"
        )
    st.html(f"<div class='versus'>{html}</div>")
