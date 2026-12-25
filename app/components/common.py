"""What every page shares: database reads, the frame with its messages, labels and tables."""

from collections.abc import Callable
from functools import partial
from pathlib import Path

import pandas as pd
import streamlit as st
from psycopg.errors import UndefinedTable
from sqlalchemy import Engine
from sqlalchemy.exc import OperationalError, ProgrammingError
from streamlit.delta_generator import DeltaGenerator

from components.phone import TWO_LINES, fit_columns
from components.theme import (
    colours,
    current_theme,
    follow_browser,
    is_phone,
    logo_path,
    page_style,
)
from goallens.db import repository
from goallens.db.engine import make_engine

LOGO = Path(__file__).parents[1] / "assets" / "statsbomb_logo.png"
SOURCE_URL = "https://github.com/statsbomb/open-data"

# StatsBomb's xG where it stands next to the model's. The xG in use is named by xg_label.
BENCHMARK_XG = "xG (StatsBomb)"

# The commands that bring the marts up to date after a load.
BUILD = "make transform score marts"

UNAVAILABLE = {
    "single_club": "only one club's matches are loaded",
    "sparse": "too few matches of the season are loaded",
}
COVERAGE = {
    "full": "Full season",
    "single_club": "One club only",
    "sparse": "A few matches",
}


# Reading


@st.cache_resource
def get_engine() -> Engine:
    return make_engine()


@st.cache_data(show_spinner=False, max_entries=500)
def _cached(query_name: str, version: tuple, *args: object):
    return getattr(repository, query_name)(get_engine(), *args)


def read(query: Callable, *args: object):
    """Run a repository query, cached until the next load or transform."""
    # Streamlit cannot hash a function, so its name is the key.
    return _cached(query.__name__, repository.data_version(get_engine()), *args)


# Frame


def build_problems(build: pd.DataFrame) -> list[str]:
    """What one failed build did to the tables, in words; empty when it succeeded."""
    bad = build[build["status"].isin(["fail", "error", "skipped"])]
    if (bad["resource_type"] == "invocation").any():
        return [
            "dbt stopped without writing its results, so it is not known which tables changed. "
            f"Details: {bad['message'].iloc[0]}"
        ]
    failed = bad[bad["status"] != "skipped"]
    tests = failed[failed["resource_type"] == "test"]
    kept = bad[bad["resource_type"].isin(["model", "seed"])]
    problems = []
    if one_table := sorted(set(tests["model"].dropna())):
        problems.append(f"Replaced by data that failed a test: {', '.join(one_table)}.")
    if several := sorted(tests.loc[tests["model"].isna(), "node_name"]):
        problems.append(
            "Tests over several tables failed, and those tables were replaced: "
            f"{', '.join(several)}."
        )
    if unit_tests := sorted(failed.loc[failed["resource_type"] == "unit_test", "node_name"]):
        names = ", ".join(unit_tests)
        problems.append(f"Unit tests failed, so their models were not built: {names}.")
    if old := sorted(kept["node_name"]):
        problems.append(
            f"Not rebuilt, still the old tables (if they existed): {', '.join(old)}. "
            "Their numbers may not match the new tables."
        )
    return problems


def _attribution() -> DeltaGenerator:
    """The source of the data, and an empty line under it for the xG in use."""
    st.divider()
    st.image(str(LOGO), width=180)
    st.markdown(f"Data: [StatsBomb Open Data]({SOURCE_URL})")
    return st.empty()


def _warnings(xg_line: DeltaGenerator) -> None:
    for step, build in read(repository.latest_build).groupby("step"):
        if problems := build_problems(build):
            when = build["executed_at"].max()
            st.error(
                f"**The latest {step} build ({when:%Y-%m-%d %H:%M %Z}) failed.** "
                "See the Data quality page.\n\n" + "\n".join(f"- {p}" for p in problems)
            )
    if read(repository.marts_behind):
        st.warning(
            "The marts were not rebuilt after the latest transform, so the numbers here may be "
            f"older than core. Run `{BUILD}`."
        )
    freshness = read(repository.freshness)
    if not freshness.empty and freshness["not_built"].item():
        st.warning(f"A load is newer than the latest build. Run `{BUILD}` to update the numbers.")
    try:
        source = read(repository.xg_source)
    except ProgrammingError:
        return  # no marts yet: the page says so, and Data Quality still shows why
    if source:
        xg_line.caption(xg_source_text(source))
    models = read(repository.models)
    active = next(iter(models.loc[models["is_active"], "model_version"]), "statsbomb")
    if source not in (None, active):
        st.warning(
            f"The active model is `{active}`, but the numbers still use `{source}`. "
            "Run `make score marts`."
        )


def page_frame(run: Callable[[], None]) -> None:
    """Show the warnings, the page and the attribution; turn database errors into advice."""
    if link := st.session_state.pop("_open", None):  # a click in a table, see open_link
        page, choice = link
        st.switch_page(f"views/{page}.py", query_params=choice)
    follow_browser()
    st.html(page_style())
    st.logo(str(logo_path(current_theme())), size=52)
    body = st.container()
    # Drawn before the page runs: neither an error nor st.stop() may hide where the data is from.
    xg_line = _attribution()
    try:
        with body:
            _warnings(xg_line)
            run()
    except OperationalError:
        body.error("Cannot connect to the database. Run `make up`, then reload the page.")
    except ProgrammingError as error:
        if not isinstance(error.orig, UndefinedTable):
            raise
        body.warning(
            f"No data to show yet. Run `{BUILD}` "
            f"(the first time: `make migrate extract load`, then `{BUILD}`)."
        )


# Labels and tables


def xg_label(source: str | None) -> str:
    """The name of the xG in use, from mart_match_shots.xg_source. Never write it by hand."""
    return "xG (StatsBomb, temporary)" if source in (None, "statsbomb") else "xG"


def xg_source_text(source: str) -> str:
    """Which model the plain name "xG" stands for."""
    return f"xG model: {'StatsBomb' if source == 'statsbomb' else f'GoalLens · {source}'}"


def season_names(seasons: pd.DataFrame) -> list[str]:
    return (seasons["competition_name"] + " " + seasons["season_name"]).tolist()


def in_scope(seasons: pd.DataFrame, scope: list[str]) -> pd.Series:
    """Which of the seasons are in a model's training scope, e.g. ["2:27"]."""
    keys = seasons["competition_id"].astype(str) + ":" + seasons["season_id"].astype(str)
    return keys.isin(scope)


def xg_note_text(
    learned: list[str], unseen: list[str], on_model_page: bool = False
) -> tuple[str, str]:
    """The limit of our own xG for the seasons the model learned from, and for the others: the short
    text that always shows, and the explanation for its tooltip. It leads to the page of the model,
    except on that page itself."""
    short, long = [], ["The xG here is estimated by the GoalLens model."]
    if learned:
        names = ", ".join(learned)
        short.append(f"xG includes matches the model was trained on ({names}).")
        long.append(
            f"The model learned from about 70% of the matches of {names}, and those matches are "
            "part of these numbers, so total xG close to total goals is not proof of a good model."
        )
        if not on_model_page:
            long.append("See the xG model page for its results on matches it has not seen.")
    if unseen:
        names = ", ".join(unseen)
        short.append(f"xG not validated for {names}.")
        long.append(
            f"The model has not seen any match of {names}, and its quality there has not been "
            "measured."
        )
    return " ".join(short), " ".join(long)


def xg_note(source: str | None, seasons: pd.DataFrame, on_model_page: bool = False) -> None:
    """That limit, on every page that shows our xG next to goals. Compares the seasons shown with
    the training scope of the model the marts use, which need not be the active one."""
    if source in (None, "statsbomb"):
        return
    models = read(repository.models).set_index("model_version")
    learned = in_scope(seasons, models.loc[source, "training_scope"])
    names = season_names(seasons[learned]), season_names(seasons[~learned])
    short, long = xg_note_text(*names, on_model_page)
    st.caption(short, help=long)


def show_missing_matches(competition_id: int, season_id: int) -> None:
    """Name the matches the source lacks, which explain a table unlike the official one."""
    missing = read(repository.missing_matches, competition_id, season_id)
    if not missing.empty:
        games = [f"{m.home} {m.home_score}–{m.away_score} {m.away}" for m in missing.itertuples()]
        matches = "1 match" if len(games) == 1 else f"{len(games)} matches"
        st.warning(
            f"{matches} missing from the source: {'; '.join(games)}. Only loaded matches count "
            "here, so points and positions may differ from the official table."
        )


def loaded_seasons() -> pd.DataFrame:
    """Seasons with matches; stops the page when there is none."""
    seasons = read(repository.coverage)
    seasons = seasons[seasons["matches_loaded"] > 0]
    if seasons.empty:
        st.info(f"No match is loaded yet. Run `make extract load`, then `{BUILD}`.")
        st.stop()
    return seasons


def show_unavailable(available: pd.DataFrame) -> None:
    """List the loaded seasons that are not in `available`, with the reason."""
    keys = set(zip(available["competition_id"], available["season_id"], strict=True))
    for season in loaded_seasons().itertuples():
        if (season.competition_id, season.season_id) not in keys:
            # Bold, or Markdown reads "1. Bundesliga" as a numbered list.
            st.info(
                f"**{season.competition_name} {season.season_name}** is not available: "
                f"{UNAVAILABLE[season.coverage_class]} ({season.matches_loaded} matches)."
            )


def player_key(row: object) -> str:
    """A player's figures are per team, so the choice of a player names both."""
    return f"{row.player_id}-{row.team_id}"


# The page a click on a column opens, and what is chosen there next to the league and club on screen
# (see components/choices.py).
LINKS = {
    "team_name": ("club_analysis", lambda row: {"club": str(row.team_id)}),
    "opponent_name": ("club_analysis", lambda row: {"club": str(row.opponent_team_id)}),
    "player_name": (
        "player_analysis",
        lambda row: {"club": str(row.team_id), "player": player_key(row)},
    ),
    "match_date": ("match_explorer", lambda row: {"match": str(row.match_id)}),
    "score": ("match_explorer", lambda row: {"match": str(row.match_id)}),
}


# Columns whose sign matters, in the colours of (above zero, below zero). More goals than xG is not
# called good, nor fewer bad: one season of it is mostly luck.
SIGNED = dict.fromkeys(
    ("goal_difference", "xg_difference", "rolling5_xg_difference"), ("win", "loss")
) | dict.fromkeys(
    ("goals_minus_xg", "goals_against_minus_xga", "gap", "rank_gap"), ("blue_text", "orange_text")
)
RESULTS = {"W": "win", "D": "draw", "L": "loss"}
MISSING = "–"


def _arrow(gap: float) -> str:
    return f"{'▲' if gap > 0 else '▼'}{abs(gap):.0f}" if gap else "0"


def _style(column: str, value: object) -> str:
    """The colour of a cell with a sign or a result."""
    if column == "result":
        name = RESULTS[value]
    elif pd.isna(value) or value == 0:
        return ""
    else:
        name = SIGNED[column][value < 0]
    return f"color: {getattr(colours(), name)}"


def _shown(values: pd.Series, how: object) -> list[str]:
    """The values as the table writes them."""
    write = how if callable(how) else str if how is None else how.format
    return [MISSING if pd.isna(value) else write(value) for value in values]


def open_link(column: str, row: pd.Series) -> None:
    """Choose what the clicked cell names; page_frame then opens its page."""
    page, choice = LINKS[column]
    shown = st.session_state["_shown"]
    chosen = {key: shown[key] for key in ("league", "club") if key in shown} | choice(row)
    if page == "club_analysis":
        clubs = read(repository.clubs, *map(int, chosen["league"].split("-")))
        if int(chosen["club"]) not in clubs["team_id"].tolist():
            st.toast(f"{row[column]} has no club page: too few of its matches are loaded.")
            return
    st.session_state.update(chosen, _open=(page, chosen))


def show_table(
    data: pd.DataFrame,
    columns: dict[str, str],
    decimals: int = 2,
    links: tuple[str, ...] = (),
    bold: tuple[str, ...] = (),
    highest: tuple[str, ...] = (),
) -> None:
    """Show the given columns under their display names; numbers are rounded only here. A click on a
    cell of a column in `links` opens the page of what it names. The `bold` columns are in bold, and
    so is the highest value of each `highest` column."""
    table = data[list(columns)].rename(columns=columns)
    formats = {}
    for column, name in columns.items():
        values = table[name]
        if column == "rank_gap":
            formats[name] = _arrow
        elif pd.api.types.is_float_dtype(values) or column in SIGNED:
            # Counts arrive as floats when SQL sums them or some are missing.
            whole = (values.dropna() % 1 == 0).all()
            formats[name] = f"{{:{'+' * (column in SIGNED)}.{0 if whole else decimals}f}}"
        elif isinstance(values.dtype, pd.DatetimeTZDtype):
            formats[name] = "{:%Y-%m-%d %H:%M:%S}"
    style = table.style.format(formats, na_rep=MISSING)
    for column in columns.keys() & {*SIGNED, "result"}:
        style = style.map(partial(_style, column), subset=[columns[column]])
    strong = "font-weight: 700"
    style = style.map(lambda _: strong, subset=[columns[column] for column in bold])
    style = style.highlight_max(subset=[columns[column] for column in highest], props=strong)
    options = {
        "hide_index": True,
        "width": "stretch",
        "height": "content" if len(table) <= 20 else "auto",
        "placeholder": MISSING,
        # Streamlit fits a column to its first rows only, which cuts a longer name further down.
        # In Chrome a letter takes 7.5 pixels at most in all but the shortest names.
        "column_config": {
            columns[column]: st.column_config.Column(
                width=round(7.5 * table[columns[column]].str.len().max() + 24)
            )
            for column in ("team_name", "opponent_name", "player_name")
            if column in columns and len(table)
        },
    }
    texts = {name: _shown(table[name], formats.get(name)) for name in table} if is_phone() else {}
    if texts and (fit := fit_columns(texts)):
        widths, two_lines = fit
        options["column_config"] = {n: st.column_config.Column(width=w) for n, w in widths.items()}
        if two_lines:
            options["row_height"] = TWO_LINES
    if not links:
        st.dataframe(style, **options)
        return

    # The choice is part of the key, so that another club's table starts with no cell selected.
    key = "|".join(["table", *columns, *st.session_state["_shown"].values()])
    fields = {columns[link]: link for link in links}

    def clicked() -> None:
        for row, name in st.session_state[key].selection.cells:
            if name in fields:
                open_link(fields[name], data.iloc[row])

    green = f"color: {colours().green_text}"
    st.dataframe(
        style.map(lambda _: green, subset=list(fields)),
        key=key,
        on_select=clicked,
        selection_mode="single-cell",
        **options,
    )
    st.caption(f"Click a green {' or '.join(name.lower() for name in fields)} to open its page.")
