"""The pickers of the football pages: league, then club, then player or match.

A choice lives in st.session_state under "league", "club", "player" or "match", so every page opens
with it, and in the address, so a link opens the same page. Both hold ids, never names: some players
of one league share their usual name.
"""

import unicodedata
from collections.abc import Callable

import pandas as pd
import streamlit as st

from components.common import player_key, season_names

ALL_CLUBS = "all"

# Letters that Unicode does not split into a plain letter and an accent.
_PLAIN = str.maketrans(
    {"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ð": "d", "\u0131": "i"}
    | {"ß": "ss", "æ": "ae", "þ": "th", "Þ": "Th"}
)


def plain(name: str) -> str:
    """The name without accents, as most people type it: Özil -> Ozil."""
    split = unicodedata.normalize("NFKD", name.translate(_PLAIN))
    return "".join(c for c in split if not unicodedata.combining(c))


def aliases(shown: str, *names: str) -> str:
    """The other spellings to find `names` by, in brackets, when `shown` does not contain them: the
    picker searches only the text on screen."""
    spellings = [spelling for name in names for spelling in (name, plain(name))]
    missing = dict.fromkeys(s for s in spellings if s not in shown)
    return f" ({', '.join(missing)})" if missing else ""


def choose(label: str, key: str, options: dict[str, str]) -> str:
    """Pick one of {id: text}. An unknown or missing id shows the first option, but is not replaced
    by it: going back to a page or a league where it exists finds it again."""
    state, widget = st.session_state, f"_{key}"
    address = st.query_params.get(key)
    if address not in (None, state.get("_written", {}).get(key)):  # a link, or the Back button
        state[key] = address
    wanted = state.get(key)
    state[widget] = wanted if wanted in options else next(iter(options))

    def changed() -> None:
        # The browser may send an address older than the last one written; the click wins.
        state.update({key: state[widget], "_written": st.query_params.to_dict()})

    value = st.selectbox(
        label,
        list(options),
        format_func=options.get,
        key=widget,
        filter_mode="contains",
        on_change=changed,
    )
    state["_shown"][key] = value
    return value


def run_page(run: Callable[[], None]) -> None:
    """Run a page, then put what its pickers show in the address. All at once: every write adds an
    entry to the browser's history, and Back would stop at each half-written address."""
    shown = st.session_state["_shown"] = {}
    run()
    if shown:
        st.query_params.from_dict(shown)
        st.session_state["_written"] = shown


def pick_season(seasons: pd.DataFrame) -> pd.Series:
    """The chosen row of a table with competition_name and season_name."""
    keys = seasons["competition_id"].astype(str) + "-" + seasons["season_id"].astype(str)
    chosen = choose("League", "league", dict(zip(keys, season_names(seasons), strict=True)))
    return seasons[keys == chosen].iloc[0]


def pick_club(teams: pd.DataFrame, all_clubs: bool = False) -> int | None:
    """The team_id of one of `teams` (team_id, team_name), or None for all of them."""
    options = {ALL_CLUBS: "All clubs"} if all_clubs else {}
    for team in teams.drop_duplicates("team_id").sort_values("team_name").itertuples():
        options[str(team.team_id)] = team.team_name + aliases(team.team_name, team.team_name)
    chosen = choose("Club", "club", options)
    return None if chosen == ALL_CLUBS else int(chosen)


def pick_player(players: pd.DataFrame, team_id: int | None) -> pd.Series:
    """One row of repository.players: one player's season for one team."""
    if team_id is not None:
        players = players[players["team_id"] == team_id]
    # Stable: players level on goals keep the order of the query, most minutes first.
    players = players.sort_values("goals", ascending=False, kind="stable")
    options = {}
    for player in players.itertuples():
        club = f" — {player.team_name}" if team_id is None else ""
        other_names = aliases(player.player_name, player.player_name, player.full_name)
        options[player_key(player)] = f"{player.player_name}{club}{other_names}"
    chosen = choose("Player (most goals first)", "player", options)
    return players.iloc[list(options).index(chosen)]


def pick_match(matches: pd.DataFrame, team_id: int | None) -> int:
    """The match_id of one row of repository.matches."""
    if team_id is not None:
        matches = matches[(matches["home_id"] == team_id) | (matches["away_id"] == team_id)]
    options = {}
    for m in matches.itertuples():
        name = f"{m.match_date:%-d %b %Y} · {m.home} {m.home_goals}–{m.away_goals} {m.away}"
        options[str(m.match_id)] = name + aliases(name, m.home, m.away)
    return int(choose("Match", "match", options))
