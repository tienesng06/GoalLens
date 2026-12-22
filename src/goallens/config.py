"""Application settings, read from environment variables or a local .env file."""

from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class CompetitionSeason(NamedTuple):
    """Natural key of a season. StatsBomb reuses season_id across competitions."""

    competition_id: int
    season_id: int


def parse_scope(value: str) -> tuple[CompetitionSeason, ...]:
    """Parse '2:27,11:27' into competition-season pairs, dropping duplicates."""
    pairs = []
    for item in value.split(","):
        try:
            competition, season = item.split(":")
            pairs.append(CompetitionSeason(int(competition), int(season)))
        except ValueError:
            raise ValueError(
                f"invalid scope item {item!r}; expected competition_id:season_id, e.g. 2:27"
            ) from None
    return tuple(dict.fromkeys(pairs))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "goallens"
    postgres_user: str = "goallens"
    postgres_password: SecretStr  # No default: a missing password must fail loudly.

    statsbomb_base_url: str = "https://raw.githubusercontent.com/statsbomb/open-data"
    # A full SHA, never a branch name: branches move, so runs would not be reproducible.
    statsbomb_commit_sha: str = Field(
        default="4b73468fc5b0f1950f9f66fada70ad3a4f9327cb", pattern=r"^[0-9a-f]{40}$"
    )
    scope: str = "2:27"
    # What goallens train and experiment learn from. Apart from scope, because it is part of the
    # model version: loading another league must not rename the model.
    train_scope: str = "2:27"

    data_root: Path = Path("data")
    model_dir: Path = Path("models")
    random_seed: int = 42

    @field_validator("scope", "train_scope")
    @classmethod
    def _scope_is_valid(cls, value: str) -> str:
        parse_scope(value)
        return value

    @property
    def competition_seasons(self) -> tuple[CompetitionSeason, ...]:
        return parse_scope(self.scope)

    @property
    def training_seasons(self) -> tuple[CompetitionSeason, ...]:
        return parse_scope(self.train_scope)

    @property
    def database_url(self) -> URL:
        # URL.create escapes special characters in the password.
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
