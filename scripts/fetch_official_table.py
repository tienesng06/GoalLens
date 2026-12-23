"""Write the official final league tables to dbt/goallens/seeds/official_league_tables.csv.

Run by hand, never by make: uv run python scripts/fetch_official_table.py. Needs the matches files
landed by `make extract`, for the team ids. Each Wikipedia page is pinned to one revision, so the
result does not change; the CSV is committed and tests need no network. To add a league, add it to
LEAGUES: a missing alias stops the script with the team's name.
"""

import csv
import html
import json
import re
import urllib.request
from pathlib import Path
from typing import NamedTuple

from goallens.config import get_settings
from goallens.extract import landing_dir


class League(NamedTuple):
    competition_id: int
    season_id: int
    revision: int
    aliases: dict[str, str]  # Wikipedia name -> StatsBomb name


LEAGUES = [
    League(2, 27, 1391275729, {"Bournemouth": "AFC Bournemouth"}),  # 2015-16 Premier League
    League(  # 2015-16 La Liga
        11,
        27,
        1391274440,
        {
            "Athletic Bilbao": "Athletic Club",
            "Deportivo La Coruña": "RC Deportivo La Coruña",
            "Levante": "Levante UD",
        },
    ),
    League(  # 2015-16 Serie A
        12,
        27,
        1391276415,
        {"Internazionale": "Inter Milan", "Milan": "AC Milan", "Roma": "AS Roma"},
    ),
    League(  # 2015-16 Ligue 1
        7,
        27,
        1391276413,
        {
            "Caen": "Stade Malherbe Caen",
            "Marseille": "Olympique de Marseille",
            "Monaco": "AS Monaco",
            "Nice": "OGC Nice",
            "Reims": "Stade de Reims",
        },
    ),
]
URL = (
    "https://en.wikipedia.org/w/api.php?action=parse&oldid={}&prop=text&format=json&formatversion=2"
)
SEED = Path(__file__).parents[1] / "dbt" / "goallens" / "seeds" / "official_league_tables.csv"
HEADER = ["Pos", "Team", "Pld", "W", "D", "L", "GF", "GA", "GD", "Pts"]
COLUMNS = ["competition_id", "season_id", "team_id", "team_name", "rank", "played", "won", "drawn"]
COLUMNS += ["lost", "goals_for", "goals_against", "points"]


def _text(cell: str) -> str:
    """A cell without its tags and footnote marks: '48[c]' -> '48'."""
    return re.sub(r"\[\w+\]", "", html.unescape(re.sub(r"<[^>]+>", "", cell))).strip()


def table_rows(page: str) -> list[list[str]]:
    """The text cells of the first table whose header is HEADER, header excluded."""
    for table in re.findall(r"<table[^>]*wikitable[^>]*>(.*?)</table>", page, re.S):
        rows = [
            [_text(cell) for cell in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)]
            for row in re.findall(r"<tr[^>]*>(.*?)</tr>", table, re.S)
        ]
        if rows and rows[0][: len(HEADER)] == HEADER:
            return rows[1:]
    raise SystemExit("league table not found: the page layout differs from the pinned revision")


def league_rows(page: str, league: League, team_ids: dict[str, int]) -> list[list]:
    """The league's seed rows; stops if the table and the source do not hold the same teams."""
    left = dict(team_ids)
    found = []
    for rank, name, played, won, drawn, lost, gf, ga, _, points, *_ in table_rows(page):
        name = re.sub(r"\s*\([A-Z]\)$", "", name)  # "(C)" champions, "(R)" relegated
        name = league.aliases.get(name, name)
        if name not in left:
            raise SystemExit(f"{name!r} is not a team of the source: add an alias")
        row = [league.competition_id, league.season_id, left.pop(name), name]
        found.append(row + [int(v) for v in (rank, played, won, drawn, lost, gf, ga, points)])
    if left:
        raise SystemExit(f"teams missing from the official table: {sorted(left)}")
    return found


def fetch(league: League) -> list[list]:
    request = urllib.request.Request(
        URL.format(league.revision), headers={"User-Agent": "fetch-official-table/1.0"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        page = json.load(response)["parse"]["text"]
    matches = landing_dir(get_settings()) / "matches"
    path = matches / str(league.competition_id) / f"{league.season_id}.json"
    team_ids = {
        m["home_team"]["home_team_name"]: m["home_team"]["home_team_id"]
        for m in json.loads(path.read_text())
    }
    return league_rows(page, league, team_ids)


def main() -> None:
    found = [row for league in LEAGUES for row in fetch(league)]
    with SEED.open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(found)
    print(f"wrote {len(found)} rows to {SEED}")


if __name__ == "__main__":
    main()
