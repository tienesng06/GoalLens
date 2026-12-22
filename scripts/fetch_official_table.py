"""Write the official final league table to dbt/goallens/seeds/official_league_tables.csv.

Run by hand, never by make: uv run python scripts/fetch_official_table.py. Needs the matches file
landed by `make extract`, for the team ids. The Wikipedia page is pinned to one revision, so the
result does not change; the CSV is committed and tests need no network.
"""

import csv
import html
import json
import re
import urllib.request
from pathlib import Path

from goallens.config import get_settings
from goallens.extract import landing_dir

COMPETITION_ID, SEASON_ID = 2, 27
REVISION = 1391275729  # "2015-16 Premier League"
URL = f"https://en.wikipedia.org/w/api.php?action=parse&oldid={REVISION}&prop=text&format=json&formatversion=2"
ALIASES = {"Bournemouth": "AFC Bournemouth"}  # Wikipedia name -> StatsBomb name
SEED = Path(__file__).parents[1] / "dbt" / "goallens" / "seeds" / "official_league_tables.csv"
HEADER = ["Pos", "Team", "Pld", "W", "D", "L", "GF", "GA", "GD", "Pts"]
COLUMNS = ["competition_id", "season_id", "team_id", "team_name", "rank", "played", "won", "drawn"]
COLUMNS += ["lost", "goals_for", "goals_against", "points"]


def table_rows(page: str) -> list[list[str]]:
    """The text cells of the first table whose header is HEADER, header excluded."""
    for table in re.findall(r"<table[^>]*wikitable[^>]*>(.*?)</table>", page, re.S):
        rows = [
            [
                html.unescape(re.sub(r"<[^>]+>", "", cell)).strip()
                for cell in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)
            ]
            for row in re.findall(r"<tr[^>]*>(.*?)</tr>", table, re.S)
        ]
        if rows and rows[0][: len(HEADER)] == HEADER:
            return rows[1:]
    raise SystemExit("league table not found: the page layout differs from the pinned revision")


def main() -> None:
    request = urllib.request.Request(URL, headers={"User-Agent": "fetch-official-table/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        page = json.load(response)["parse"]["text"]

    path = landing_dir(get_settings()) / "matches" / str(COMPETITION_ID) / f"{SEASON_ID}.json"
    team_ids = {
        m["home_team"]["home_team_name"]: m["home_team"]["home_team_id"]
        for m in json.loads(path.read_text())
    }
    found = []
    for rank, name, played, won, drawn, lost, gf, ga, _, points, *_ in table_rows(page):
        name = re.sub(r"\s*\([A-Z]\)$", "", name)  # "(C)" champions, "(R)" relegated
        name = ALIASES.get(name, name)
        row = [COMPETITION_ID, SEASON_ID, team_ids.pop(name), name]  # KeyError: add an alias
        found.append(row + [int(v) for v in (rank, played, won, drawn, lost, gf, ga, points)])
    if team_ids:
        raise SystemExit(f"teams missing from the official table: {sorted(team_ids)}")

    with SEED.open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(found)
    print(f"wrote {len(found)} rows to {SEED}")


if __name__ == "__main__":
    main()
