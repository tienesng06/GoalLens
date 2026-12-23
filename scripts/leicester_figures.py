# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["matplotlib>=3.10", "psycopg[binary]>=3.2", "pillow>=11"]
# ///
"""Draw the two figures of docs/articles/leicester_2015_16.md. Run by hand:

uv run --env-file .env scripts/leicester_figures.py
"""

import os
from pathlib import Path

import matplotlib.pyplot as plt
import psycopg
from matplotlib.figure import Figure
from PIL import Image

ROOT = Path(__file__).parents[1]
LOGO = ROOT / "app/assets/statsbomb_logo.png"
BLUE, INK, GREY, LIGHT = "#257de0", "#191919", "#666666", "#b0b0b0"
CLUB = "Leicester City"

DEFENCE = """
select opponent_name,
    count(*) filter (where is_goal) - sum(statsbomb_xg),
    count(*) filter (where is_goal) - sum(xg)
from marts.mart_match_shots
where competition_id = 2 and season_id = 27
group by opponent_name
order by 2 desc
"""
TABLE = """
select team_name, goal_difference, points
from marts.mart_league_table
where competition_id = 2 and season_id = 27
"""
LINE = """
select regr_slope(points, goal_difference), regr_intercept(points, goal_difference)
from marts.mart_league_table
where competition_id = 2 and season_id = 27 and team_name <> %s
"""


def save(figure: Figure, name: str) -> None:
    """Add the credit and the unchanged StatsBomb logo (User Agreement 1.4), then write the file."""
    figure.text(0.02, 0.025, "Data: StatsBomb Open Data. Analysis: GoalLens.", color=GREY)
    box = figure.add_axes((0.72, 0.015, 0.26, 0.045))
    box.imshow(Image.open(LOGO).resize((1177, 189), Image.Resampling.LANCZOS))
    box.axis("off")
    figure.savefig(
        ROOT / "docs/img" / name, dpi=150, facecolor="white", metadata={"Software": None}
    )


def tidy(axes: plt.Axes) -> None:
    axes.spines[["top", "right", "left"]].set_visible(False)
    axes.tick_params(length=0, colors=INK)
    axes.grid(axis="x", color="#e6e6e6", linewidth=0.8)
    axes.set_axisbelow(True)


def defence(rows: list[tuple]) -> None:
    figure, axes = plt.subplots(figsize=(9, 7.4))
    figure.subplots_adjust(left=0.22, right=0.97, top=0.86, bottom=0.15)
    for y, (club, statsbomb, goallens) in enumerate(rows):
        colour = BLUE if club == CLUB else GREY
        axes.plot([statsbomb, goallens], [y, y], color=colour, linewidth=1.5, zorder=2)
        axes.scatter(statsbomb, y, s=60, color=colour, zorder=3)
        axes.scatter(
            goallens, y, s=60, facecolor="white", edgecolor=colour, linewidth=1.8, zorder=3
        )
    axes.scatter([], [], s=60, color=GREY, label="StatsBomb xG")
    axes.scatter(
        [], [], s=60, facecolor="white", edgecolor=GREY, linewidth=1.8, label="GoalLens xG"
    )
    axes.legend(frameon=False, loc="upper right")
    axes.axvline(0, color=INK, linewidth=1)
    axes.set_yticks(range(len(rows)), [row[0] for row in rows])
    axes.get_yticklabels()[[row[0] for row in rows].index(CLUB)].set(color=BLUE, weight="bold")
    tidy(axes)
    axes.set_xlabel(
        "Goals conceded from shots minus xG faced (left: fewer than expected)", color=INK
    )
    figure.text(
        0.02,
        0.93,
        "Leicester conceded the fewest goals relative to chances faced",
        size=15,
        color=INK,
    )
    figure.text(0.02, 0.89, "Premier League 2015/16, all 20 clubs, penalties included", color=GREY)
    save(figure, "leicester_defence.png")


def points(rows: list[tuple], slope: float, intercept: float) -> None:
    figure, axes = plt.subplots(figsize=(9, 6.4))
    figure.subplots_adjust(left=0.08, right=0.97, top=0.85, bottom=0.17)
    ends = [min(row[1] for row in rows) - 2, max(row[1] for row in rows) + 2]
    axes.plot(ends, [intercept + slope * x for x in ends], color=LIGHT, linewidth=2, zorder=1)
    # Offset and side of each label, chosen so that none covers a point or another label.
    labels = {
        CLUB: (-10, 0, "right"),
        "Arsenal": (-10, 6, "right"),
        "Tottenham Hotspur": (10, 0, "left"),
        "Manchester City": (10, 0, "left"),
    }
    for club, difference, total in rows:
        colour = BLUE if club == CLUB else GREY
        axes.scatter(difference, total, s=70, color=colour, edgecolor="white", zorder=3)
        if club in labels:
            x, y, side = labels[club]
            axes.annotate(
                f"{club}, {total}", (difference, total), (x, y), textcoords="offset points",
                ha=side, va="center", color=INK, weight="bold" if club == CLUB else "normal",
            )  # fmt: skip
    tidy(axes)
    axes.grid(axis="y", color="#e6e6e6", linewidth=0.8)
    axes.set_xlim(right=62)
    axes.set_xlabel("Goal difference", color=INK)
    axes.set_ylabel("Points", color=INK)
    figure.text(
        0.02,
        0.93,
        "Leicester took about ten points more than their goals suggest",
        size=15,
        color=INK,
    )
    figure.text(
        0.02, 0.885, "Premier League 2015/16. Line fitted to the other 19 clubs", color=GREY
    )
    save(figure, "leicester_points.png")


def main() -> None:
    with psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    ) as conn:
        conn.read_only = True
        defence(conn.execute(DEFENCE).fetchall())
        points(conn.execute(TABLE).fetchall(), *conn.execute(LINE, (CLUB,)).fetchone())


if __name__ == "__main__":
    main()
