"""The parsing half of scripts/fetch_official_table.py, on a table in Wikipedia's shape."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / "scripts" / "fetch_official_table.py"
spec = importlib.util.spec_from_file_location("fetch_official_table", SCRIPT)
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)

PAGE = """
<table class="wikitable"><tr><th>Pos</th><th>Other</th></tr></table>
<table class="wikitable">
<tr><th>Pos</th><th>Team</th><th>Pld</th><th>W</th><th>D</th><th>L</th><th>GF</th><th>GA</th>
<th>GD</th><th>Pts</th><th>Qualification</th></tr>
<tr><td>1</td><th><a href="#">Roma</a> (C)</th><td>2</td><td>1</td><td>1</td><td>0</td><td>3</td>
<td>1</td><td>+2</td><td>4<sup>&#91;a&#93;</sup></td><td>Cup</td></tr>
<tr><td>2</td><th>Napoli</th><td>2</td><td>0</td><td>1</td><td>1</td><td>1</td><td>3</td>
<td>\u22122</td><td>1</td></tr>
</table>
"""
LEAGUE = script.League(12, 27, 1, {"Roma": "AS Roma"})


def test_marks_and_footnotes_are_not_part_of_names_and_numbers():
    assert script.league_rows(PAGE, LEAGUE, {"AS Roma": 7, "Napoli": 8}) == [
        [12, 27, 7, "AS Roma", 1, 2, 1, 1, 0, 3, 1, 4],
        [12, 27, 8, "Napoli", 2, 2, 0, 1, 1, 1, 3, 1],
    ]


@pytest.mark.parametrize(
    ("teams", "message"),
    [
        ({"AS Roma": 7}, "'Napoli' is not a team of the source"),
        ({"AS Roma": 7, "Napoli": 8, "Lazio": 9}, "missing from the official table: .'Lazio'"),
    ],
)
def test_a_team_without_a_partner_stops_the_script(teams, message):
    with pytest.raises(SystemExit, match=message):
        script.league_rows(PAGE, LEAGUE, teams)
