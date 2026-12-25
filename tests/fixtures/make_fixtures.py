"""Generate the synthetic StatsBomb-shaped fixtures in tests/fixtures/statsbomb.

Run: uv run python tests/fixtures/make_fixtures.py. The output is committed; rerun after editing.

Two Premier League 2015/16 matches between Home FC (101) and Away FC (102), built to contain the
data traps measured on the real season (docs/plans/m2.md, section 7). Each team has 11
starters, 3 substitutes who come on and 2 who do not. Expected minutes are worked out by hand in
tests/integration/test_transform.py.

Match 1 (2-1): period 1 ends at 47:30 (away team's Half End at 47:29.5), period 2 at 48:00.
  Home: half-time substitution, two more in period 2; player 1009 gets a red card after being
  substituted, unused substitute 1015 gets one on the bench: neither changes minutes. Goals: open
  play by 1010, own goal by the away keeper.
  Away: 2004 off with a Second Yellow (foul_committed), 2006 off with a Red Card (bad_behaviour)
  timed after the period 1 Half End; 2016 comes on. Penalty goal by 2013. A pass at [120.9, 2.8].
  Lineups keep "Final Whistle" for the sent-off players. Player 1003 is spelled "O'Name"; 2013 has
  a nickname, "Özil".
Match 2 (1-1): period 1 ends at 46:10, period 2 at 45:30.
  Home: corner kick scored directly from [120.2, 1.0]; 2016 now plays for home; 1006 has a
  position spell whose periods are inverted; 1003 is spelled "O''Name", and
  as the later match wins the tie, only the repair in staging gives the right name; 1004's
  country differs from match 1. 2016 has a shot here and none for away in match 1.
  Away: temporary Player Off/On for 2005; half-time substitution; goal by 2012.
  A shootout (period 5), a shot without flags and an unknown key ("mystery_key").
Every shot has its own xG, so a wrong join or filter changes the hand-calculated sums.
"""

import json
from pathlib import Path

OUT = Path(__file__).parent / "statsbomb"
TEAMS = {101: "Home FC", 102: "Away FC"}
REGULAR = {"id": 1, "name": "Regular Play"}
FREE_KICK = {"id": 3, "name": "From Free Kick"}
THROW_IN = {"id": 4, "name": "From Throw In"}


def ts(seconds: float) -> str:
    whole = int(seconds)
    return f"00:{whole // 60:02d}:{whole % 60:02d}.{round((seconds - whole) * 1000):03d}"


class Match:
    def __init__(self, number: int):
        self.number = number
        self.events: list[dict] = []

    def event(self, type_name: str, period: int, seconds: float, team: int, **extra) -> dict:
        index = len(self.events) + 1
        clock = {1: 0, 2: 45, 3: 90, 4: 105, 5: 120}[period] + int(seconds) // 60
        event = {
            "id": f"00000000-0000-4000-8000-{self.number:04d}{index:08d}",
            "index": index,
            "period": period,
            "timestamp": ts(seconds),
            "minute": clock,
            "second": int(seconds) % 60,
            "type": {"id": 0, "name": type_name},
            "possession": index,
            "possession_team": {"id": team, "name": TEAMS[team]},
            "play_pattern": extra.pop("play_pattern", REGULAR),
            "team": {"id": team, "name": TEAMS[team]},
            "duration": 0.0,
        }
        player = extra.pop("player", None)
        if player is not None:
            event["player"] = {"id": player, "name": f"Player {player}"}
        event.update(extra)
        self.events.append(event)
        return event

    def starting_xi(self, team: int, players: list[int]) -> None:
        lineup = [
            {
                "player": {"id": p, "name": f"Player {p}"},
                "position": {"id": 1, "name": "Any"},
                "jersey_number": p % 100,
            }
            for p in players
        ]
        self.event("Starting XI", 1, 0, team, tactics={"formation": 442, "lineup": lineup})

    def start_half(self, period: int) -> None:
        for team in TEAMS:
            self.event("Half Start", period, 0, team)

    def end_half(self, period: int, ends: dict[int, float]) -> None:
        """Half End for each team at its own time; the period lasts until the latest."""
        for team, seconds in ends.items():
            self.event("Half End", period, seconds, team)

    def sub(self, period: int, seconds: float, team: int, off: int, on: int) -> None:
        self.event(
            "Substitution",
            period,
            seconds,
            team,
            player=off,
            substitution={
                "outcome": {"id": 103, "name": "Tactical"},
                "replacement": {"id": on, "name": f"Player {on}"},
            },
        )

    def shot(
        self,
        period,
        seconds,
        team,
        player,
        location,
        outcome,
        xg,
        shot_type="Open Play",
        flags=None,
        **extra,
    ) -> None:
        shot = {
            "statsbomb_xg": xg,
            "end_location": [120.0, 40.0, 1.0],
            "outcome": {"id": 0, "name": outcome},
            "type": {"id": 0, "name": shot_type},
            "body_part": {"id": 40, "name": "Right Foot"},
            "technique": {"id": 93, "name": "Normal"},
        } | (flags or {})
        self.event(
            "Shot", period, seconds, team, player=player, location=location, shot=shot, **extra
        )


def spell(start, end, from_period, to_period, start_reason, end_reason):
    return {
        "position_id": 1,
        "position": "Any",
        "from": start,
        "to": end,
        "from_period": from_period,
        "to_period": to_period,
        "start_reason": start_reason,
        "end_reason": end_reason,
    }


def lineup(team: int, starters, used, unused, names=None, countries=None, special=None) -> dict:
    """Positions are plausible but rough: the models never read them for minutes."""
    names, countries, special = names or {}, countries or {}, special or {}
    players = []
    for p in starters + used + unused:
        if p in special:
            positions = special[p]
        elif p in starters:
            positions = [spell("00:00", None, 1, None, "Starting XI", "Final Whistle")]
        elif p in used:
            positions = [
                spell("60:00", None, 2, None, "Substitution - On (Tactical)", "Final Whistle")
            ]
        else:
            positions = []
        players.append(
            {
                "player_id": p,
                "player_name": names.get(p, f"Player {p}"),
                "player_nickname": "Özil" if p == 2013 else None,
                "jersey_number": p % 100,
                "country": {"id": 68, "name": countries.get(p, "England")},
                "cards": [],
                "positions": positions,
            }
        )
    return {"team_id": team, "team_name": TEAMS[team], "lineup": players}


HOME_XI = list(range(1001, 1012))
AWAY_XI = list(range(2001, 2012))


def match_1() -> tuple[list, list]:
    m = Match(1)
    m.starting_xi(101, HOME_XI)
    m.starting_xi(102, AWAY_XI)
    m.start_half(1)
    key_pass = m.event(
        "Pass", 1, 600, 101, player=1002, location=[60.0, 40.0], **{"pass": {"length": 20.0}}
    )
    m.shot(
        1,
        600,
        101,
        1010,
        [108.0, 40.0],
        "Goal",
        0.45,
        under_pressure=True,
        flags={"first_time": True, "one_on_one": True, "key_pass_id": key_pass["id"]},
    )
    m.event("Pass", 1, 1200, 102, player=2003, location=[120.9, 2.8], **{"pass": {}})
    m.shot(1, 1500, 102, 2010, [100.0, 30.0], "Blocked", 0.07, play_pattern=FREE_KICK)  # no flags
    m.event(
        "Foul Committed",
        1,
        2100,
        102,
        player=2004,
        foul_committed={"card": {"id": 7, "name": "Yellow Card"}},
    )
    m.event("Own Goal Against", 1, 2400, 102, player=2001, location=[2.0, 40.0])
    m.event("Own Goal For", 1, 2400, 101, location=[118.0, 40.0])
    m.end_half(1, {101: 2850.0, 102: 2849.5})
    # Card timed after the period's Half End: clamped to the end of period 1.
    m.event(
        "Bad Behaviour",
        1,
        2865,
        102,
        player=2006,
        bad_behaviour={"card": {"id": 5, "name": "Red Card"}},
    )
    m.start_half(2)
    m.sub(2, 0.5, 101, 1011, 1012)
    m.event(
        "Foul Committed",
        2,
        600,
        102,
        player=2004,
        foul_committed={"card": {"id": 6, "name": "Second Yellow"}},
    )
    m.sub(2, 900, 102, 2011, 2012)
    m.sub(2, 1200, 101, 1009, 1013)
    m.event(
        "Bad Behaviour",
        2,
        1500,
        101,
        player=1009,  # already substituted
        bad_behaviour={"card": {"id": 5, "name": "Red Card"}},
    )
    m.sub(2, 1500, 102, 2010, 2013)
    m.sub(2, 1800, 101, 1008, 1014)
    m.event(
        "Bad Behaviour",
        2,
        2100,
        101,
        player=1015,  # unused substitute
        bad_behaviour={"card": {"id": 5, "name": "Red Card"}},
    )
    m.sub(2, 2100, 102, 2009, 2016)
    m.shot(
        2,
        2400,
        102,
        2013,
        [108.0, 40.0],
        "Goal",
        0.78,
        shot_type="Penalty",
        play_pattern={"id": 9, "name": "Other"},
    )
    m.end_half(2, {101: 2880.0, 102: 2880.0})
    lineups = [
        lineup(101, HOME_XI, [1012, 1013, 1014], [1015, 1016], names={1003: "Jack O'Name"}),
        lineup(102, AWAY_XI, [2012, 2013, 2016], [2014, 2015]),
    ]
    return m.events, lineups


def match_2() -> tuple[list, list]:
    m = Match(2)
    m.starting_xi(101, HOME_XI)
    m.starting_xi(102, AWAY_XI)
    m.start_half(1)
    m.event("Player Off", 1, 1200, 102, player=2005)
    m.event("Player On", 1, 1410, 102, player=2005)
    m.shot(
        1,
        1800,
        101,
        1007,
        [120.2, 1.0],
        "Goal",
        0.02,
        shot_type="Corner",
        play_pattern={"id": 2, "name": "From Corner"},
    )
    m.end_half(1, {101: 2770.0, 102: 2770.0})
    m.start_half(2)
    m.sub(2, 0, 102, 2011, 2012)
    m.sub(2, 600, 101, 1011, 2016)
    m.shot(2, 900, 102, 2012, [100.0, 35.0], "Goal", 0.31, mystery_key=1)
    m.sub(2, 1200, 101, 1010, 1012)
    m.sub(2, 1500, 102, 2010, 2013)
    m.sub(2, 1800, 101, 1009, 1013)
    aerial = {"aerial_won": True}
    m.shot(2, 2000, 101, 2016, [95.0, 45.0], "Off T", 0.05, flags=aerial, play_pattern=THROW_IN)
    m.sub(2, 2400, 102, 2009, 2014)
    m.end_half(2, {101: 2730.0, 102: 2730.0})
    m.shot(5, 0, 101, 1002, [108.0, 40.0], "Goal", 0.78, shot_type="Penalty")
    m.shot(5, 60, 102, 2002, [108.0, 40.0], "Saved", 0.78, shot_type="Penalty")
    inverted = [  # as for three players in real match 3754217
        spell("00:00", "45:12", 1, 2, "Starting XI", "Tactical Shift"),
        spell("45:12", "47:40", 2, 1, "Tactical Shift", "Tactical Shift"),
        spell("47:40", None, 1, None, "Tactical Shift", "Final Whistle"),
    ]
    lineups = [
        lineup(
            101,
            HOME_XI,
            [1012, 1013, 2016],
            [1014, 1015],
            names={1003: "Jack O''Name"},
            countries={1004: "Wales"},
            special={1006: inverted},
        ),
        lineup(102, AWAY_XI, [2012, 2013, 2014], [2015, 2017]),
    ]
    return m.events, lineups


def match_record(match_id: int, date: str, week: int, home_score: int, away_score: int) -> dict:
    england = {"id": 68, "name": "England"}

    def side(prefix: str, team: int) -> dict:
        return {
            f"{prefix}_team_id": team,
            f"{prefix}_team_name": TEAMS[team],
            f"{prefix}_team_gender": "male",
            f"{prefix}_team_group": None,
            "country": england,
            "managers": [],
        }

    return {
        "match_id": match_id,
        "match_date": date,
        "kick_off": "15:00:00.000",
        "competition": {
            "competition_id": 2,
            "country_name": "England",
            "competition_name": "Premier League",
        },
        "season": {"season_id": 27, "season_name": "2015/2016"},
        "home_team": side("home", 101),
        "away_team": side("away", 102),
        "home_score": home_score,
        "away_score": away_score,
        "match_status": "available",
        "match_status_360": "unscheduled",
        "last_updated": "2020-08-31T20:40:28.969",
        "last_updated_360": None,
        "metadata": {
            "data_version": "1.1.0",
            "shot_fidelity_version": "2",
            "xy_fidelity_version": "2",
        },
        "match_week": week,
        "competition_stage": {"id": 1, "name": "Regular Season"},
        "stadium": {"id": 1, "name": "Test Ground", "country": england},
        "referee": {"id": 1, "name": "Test Referee", "country": england},
    }


def competition(competition_id: int, country: str, name: str) -> dict:
    return {
        "competition_id": competition_id,
        "season_id": 27,
        "country_name": country,
        "competition_name": name,
        "competition_gender": "male",
        "competition_youth": False,
        "competition_international": False,
        "season_name": "2015/2016",
        "match_updated": "2020-08-31T20:40:28.969",
        "match_updated_360": None,
        "match_available_360": None,
        "match_available": "2020-08-31T20:40:28.969",
    }


def write(relative: str, data: object) -> None:
    path = OUT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def main() -> None:
    write(
        "competitions.json",
        [competition(2, "England", "Premier League"), competition(11, "Spain", "La Liga")],
    )
    write(
        "matches/2/27.json",
        [
            match_record(9000001, "2015-08-08", 1, 2, 1),
            match_record(9000002, "2015-08-15", 2, 1, 1),
        ],
    )
    for match_id, build in [(9000001, match_1), (9000002, match_2)]:
        events, lineups = build()
        write(f"events/{match_id}.json", events)
        write(f"lineups/{match_id}.json", lineups)


if __name__ == "__main__":
    main()
