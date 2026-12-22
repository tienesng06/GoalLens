import pytest
from pydantic import ValidationError

from goallens.config import CompetitionSeason, Settings, parse_scope


def make_settings(**overrides) -> Settings:
    return Settings(_env_file=None, **{"postgres_password": "secret", **overrides})


def test_scope_keeps_competition_and_season_together():
    assert parse_scope("2:27, 11:27,2:27") == (CompetitionSeason(2, 27), CompetitionSeason(11, 27))


@pytest.mark.parametrize("value", ["", "27", "2:27,", "a:b", "2:27:1"])
def test_invalid_scope_is_rejected(value):
    with pytest.raises(ValidationError, match="competition_id:season_id"):
        make_settings(scope=value)


@pytest.mark.parametrize("value", ["master", "4b73468"])
def test_commit_must_be_a_full_sha(value):
    with pytest.raises(ValidationError):
        make_settings(statsbomb_commit_sha=value)


def test_password_is_required(monkeypatch):
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    with pytest.raises(ValidationError, match="postgres_password"):
        Settings(_env_file=None)


def test_password_survives_special_characters_and_stays_out_of_repr():
    settings = make_settings(postgres_password="p@ss/w:rd")
    assert settings.database_url.password == "p@ss/w:rd"
    assert "p%40ss%2Fw%3Ard" in settings.database_url.render_as_string(hide_password=False)
    assert "p@ss" not in repr(settings)
