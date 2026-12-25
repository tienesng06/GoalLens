"""The pickers and the table links, without a database (UI-A)."""

import re
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from components import common
from components.choices import aliases, plain
from components.theme import PALETTES
from tests.unit.test_dashboard_components import contrast

ROOT = Path(__file__).parents[2]


@pytest.mark.parametrize(
    ("name", "typed"),
    [
        ("Mesut Özil", "Mesut Ozil"),
        ("Łukasz Bjørn Đoković", "Lukasz Bjorn Dokovic"),
        ("Kane", "Kane"),
    ],
)
def test_plain_removes_accents_and_special_letters(name, typed):
    assert plain(name) == typed


def test_aliases_give_every_other_spelling_once():
    assert aliases("Jamie Vardy", "Jamie Vardy", "Jamie Vardy") == ""
    assert aliases("Mesut Özil", "Mesut Özil") == " (Mesut Ozil)"
    found = aliases("Sergio Agüero", "Sergio Agüero", "Sergio Leonel Agüero")
    assert found == " (Sergio Aguero, Sergio Leonel Agüero, Sergio Leonel Aguero)"


@pytest.fixture
def clicked(monkeypatch):
    """A page that shows league 2-27 and club 22, where only clubs 22 and 1 have a club page."""
    state, toasts = {"_shown": {"league": "2-27", "club": "22"}}, []
    monkeypatch.setattr(common.st, "session_state", state)
    monkeypatch.setattr(common.st, "toast", toasts.append)
    monkeypatch.setattr(common, "read", lambda *_: pd.DataFrame({"team_id": [22, 1]}))
    return SimpleNamespace(state=state, toasts=toasts)


ROW = pd.Series(
    {
        "team_id": 1,
        "team_name": "Arsenal",
        "opponent_team_id": 41,
        "opponent_name": "Sunderland",
        "player_id": 7,
        "match_id": 99,
    }
)


@pytest.mark.parametrize(
    ("column", "page", "choice"),
    [
        ("team_name", "club_analysis", {"club": "1"}),
        ("player_name", "player_analysis", {"club": "1", "player": "7-1"}),
        ("match_date", "match_explorer", {"club": "22", "match": "99"}),
    ],
)
def test_a_click_opens_the_page_of_what_the_cell_names(clicked, column, page, choice):
    common.open_link(column, ROW)
    chosen = {"league": "2-27"} | choice
    assert clicked.state["_open"] == (page, chosen)
    # Also as the choice itself, or one kept from another league would win over a default on screen.
    assert {key: clicked.state.get(key) for key in chosen} == chosen
    assert not clicked.toasts


def test_a_click_on_a_club_without_a_page_stays_and_says_why(clicked):
    common.open_link("opponent_name", ROW)
    assert "_open" not in clicked.state
    assert "Sunderland has no club page" in clicked.toasts[0]


def test_no_vietnamese_is_left_in_the_app():
    """Only letters that Vietnamese does not share with the names of players."""
    vietnamese = re.compile("[ăơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]", re.IGNORECASE)
    for path in (ROOT / "app").rglob("*.py"):
        assert not vietnamese.search(path.read_text()), path


@pytest.mark.parametrize("name", PALETTES)
def test_the_theme_file_matches_the_palette(name):
    config = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text())
    options, palette = config["theme"][name], PALETTES[name]
    assert (options["primaryColor"], options["linkColor"]) == (palette.green, palette.green_text)
    assert config["client"]["toolbarMode"] == "viewer"
    # Text on the pickers and the sidebar, which have a background of their own in the light theme.
    for background in {options.get("secondaryBackgroundColor", palette.surface), palette.surface}:
        for text in (palette.ink, palette.grey, palette.green_text):
            assert contrast(text, background) >= 4.5
