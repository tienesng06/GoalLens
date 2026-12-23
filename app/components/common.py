"""What every page shares: database reads, the frame with its messages, labels and pickers."""

from collections.abc import Callable
from pathlib import Path

import pandas as pd
import streamlit as st
from psycopg.errors import UndefinedTable
from sqlalchemy import Engine
from sqlalchemy.exc import OperationalError, ProgrammingError

from goallens.db import repository
from goallens.db.engine import make_engine

LOGO = Path(__file__).parents[1] / "assets" / "statsbomb_logo.png"
SOURCE_URL = "https://github.com/statsbomb/open-data"

# Chart colours, for the light theme set in .streamlit/config.toml.
BLUE, ORANGE, INK, GREY, GRID = "#257de0", "#c2570c", "#191919", "#666666", "#c2c2c2"

# StatsBomb's xG where it stands next to the model's. The xG in use is named by xg_label.
BENCHMARK_XG = "xG (StatsBomb)"

# The commands that bring the marts up to date after a load.
BUILD = "make transform score marts"

UNAVAILABLE = {
    "single_club": "chỉ có các trận của một câu lạc bộ",
    "sparse": "quá ít trận so với cả mùa",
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
            "dbt dừng mà không ghi kết quả, nên không biết bảng nào đã đổi và bảng nào chưa. "
            f"Chi tiết: {bad['message'].iloc[0]}"
        ]
    failed = bad[bad["status"] != "skipped"]
    tests = failed[failed["resource_type"] == "test"]
    kept = bad[bad["resource_type"].isin(["model", "seed"])]
    problems = []
    if one_table := sorted(set(tests["model"].dropna())):
        problems.append(f"Đã bị thay bằng dữ liệu không qua được test: {', '.join(one_table)}.")
    if several := sorted(tests.loc[tests["model"].isna(), "node_name"]):
        problems.append(
            f"Test đọc nhiều bảng bị fail, các bảng đó đã bị thay: {', '.join(several)}."
        )
    if unit_tests := sorted(failed.loc[failed["resource_type"] == "unit_test", "node_name"]):
        names = ", ".join(unit_tests)
        problems.append(f"Unit test bị fail, model của nó không được build: {names}.")
    if old := sorted(kept["node_name"]):
        problems.append(
            f"Không được build lại, vẫn là bảng cũ (nếu đã có): {', '.join(old)}. "
            "Số liệu có thể lệch với các bảng mới."
        )
    return problems


def _attribution() -> None:
    with st.sidebar:
        if LOGO.exists():
            st.image(str(LOGO))
        st.markdown(f"Data: [StatsBomb Open Data]({SOURCE_URL})")
        if not LOGO.exists():
            st.warning("Thiếu logo StatsBomb (app/assets/statsbomb_logo.png), xem SPEC §3.2.")


def _warnings() -> None:
    for step, build in read(repository.latest_build).groupby("step"):
        if problems := build_problems(build):
            when = build["executed_at"].max()
            st.error(
                f"**Build {step} gần nhất ({when:%Y-%m-%d %H:%M %Z}) thất bại.** "
                "Xem trang Data Quality.\n\n" + "\n".join(f"- {p}" for p in problems)
            )
    if read(repository.marts_behind):
        st.warning(
            "Marts chưa được build lại sau lần transform gần nhất, nên số liệu trên trang có thể "
            f"cũ hơn core. Chạy `{BUILD}`."
        )
    freshness = read(repository.freshness)
    if not freshness.empty and freshness["not_built"].item():
        st.warning(f"Có lần load mới hơn build gần nhất. Chạy `{BUILD}` để cập nhật số liệu.")
    try:
        source = read(repository.xg_source)
    except ProgrammingError:
        return  # no marts yet: the page says so, and Data Quality still shows why
    models = read(repository.models)
    active = next(iter(models.loc[models["is_active"], "model_version"]), "statsbomb")
    if source not in (None, active):
        st.warning(
            f"Mô hình đang active là `{active}`, nhưng số liệu vẫn dùng `{source}`. "
            "Chạy `make score marts`."
        )


def page_frame(run: Callable[[], None]) -> None:
    """Show the attribution and warnings, then the page; turn database errors into advice."""
    _attribution()
    try:
        _warnings()
        run()
    except OperationalError:
        st.error("Không kết nối được database. Chạy `make up` rồi tải lại trang.")
    except ProgrammingError as error:
        if not isinstance(error.orig, UndefinedTable):
            raise
        st.warning(
            f"Chưa có dữ liệu để hiển thị. Chạy `{BUILD}` "
            f"(lần đầu: `make migrate extract load`, rồi `{BUILD}`)."
        )


# Labels and pickers


def xg_label(source: str | None) -> str:
    """The name of the xG in use, from mart_match_shots.xg_source. Never write it by hand."""
    if source in (None, "statsbomb"):
        return "xG (StatsBomb, tạm thời)"
    return f"xG (mô hình {source})"


def season_names(seasons: pd.DataFrame) -> list[str]:
    return (seasons["competition_name"] + " " + seasons["season_name"]).tolist()


def in_scope(seasons: pd.DataFrame, scope: list[str]) -> pd.Series:
    """Which of the seasons are in a model's training scope, e.g. ["2:27"]."""
    keys = seasons["competition_id"].astype(str) + ":" + seasons["season_id"].astype(str)
    return keys.isin(scope)


def xg_note_text(learned: list[str], unseen: list[str]) -> str:
    """The limit of our own xG for the seasons the model learned from, and for the others."""
    parts = ["xG ở đây do mô hình GoalLens ước lượng."]
    if learned:
        parts.append(
            f"Mô hình đã học từ khoảng 70% số trận của {', '.join(learned)}, và các trận đó cũng "
            "nằm trong số liệu này, nên tổng xG gần tổng bàn thắng không chứng minh mô hình tốt. "
            "Chất lượng đo trên các trận nó chưa thấy: xem trang Model Evaluation."
        )
    if unseen:
        parts.append(
            f"Mô hình chưa học trận nào của {', '.join(unseen)}, và chất lượng của nó ở đó chưa "
            "được đo."
        )
    return " ".join(parts)


def xg_note(source: str | None, seasons: pd.DataFrame) -> None:
    """That limit, on every page that shows our xG next to goals. Compares the seasons shown with
    the training scope of the model the marts use, which need not be the active one."""
    if source in (None, "statsbomb"):
        return
    models = read(repository.models).set_index("model_version")
    learned = in_scope(seasons, models.loc[source, "training_scope"])
    st.caption(xg_note_text(season_names(seasons[learned]), season_names(seasons[~learned])))


def show_missing_matches(competition_id: int, season_id: int) -> None:
    """Name the matches the source lacks, which explain a table unlike the official one."""
    missing = read(repository.missing_matches, competition_id, season_id)
    if not missing.empty:
        games = [f"{m.home} {m.home_score}–{m.away_score} {m.away}" for m in missing.itertuples()]
        st.warning(
            f"Nguồn dữ liệu thiếu {len(games)} trận của mùa này: {'; '.join(games)}. Mọi số liệu ở "
            "đây chỉ tính các trận đã nạp, nên điểm và thứ hạng có thể khác bảng chính thức."
        )


def pick_season(seasons: pd.DataFrame) -> pd.Series:
    """The chosen row of a table with competition_name and season_name."""
    labels = dict(zip(seasons.index, season_names(seasons), strict=True))
    chosen = st.selectbox("Mùa giải", seasons.index, format_func=labels.get)
    return seasons.loc[chosen]


def loaded_seasons() -> pd.DataFrame:
    """Seasons with matches; stops the page when there is none."""
    seasons = read(repository.coverage)
    seasons = seasons[seasons["matches_loaded"] > 0]
    if seasons.empty:
        st.info("Chưa có trận nào được nạp. Chạy `make extract load`, rồi `" + BUILD + "`.")
        st.stop()
    return seasons


def show_unavailable(available: pd.DataFrame) -> None:
    """List the loaded seasons that are not in `available`, with the reason."""
    keys = set(zip(available["competition_id"], available["season_id"], strict=True))
    for season in loaded_seasons().itertuples():
        if (season.competition_id, season.season_id) not in keys:
            # Bold, or Markdown reads "1. Bundesliga" as a numbered list.
            st.info(
                f"**{season.competition_name} {season.season_name}** không khả dụng: "
                f"{UNAVAILABLE[season.coverage_class]} ({season.matches_loaded} trận đã nạp)."
            )


def show_table(data: pd.DataFrame, columns: dict[str, str], decimals: int = 2) -> None:
    """Show the given columns under Vietnamese names; numbers are rounded only here."""
    table = data[list(columns)].rename(columns=columns)
    formats = {}
    for name in table.select_dtypes("float"):
        # Counts arrive as floats when SQL sums them or some are missing.
        whole = (table[name].dropna() % 1 == 0).all()
        formats[name] = st.column_config.NumberColumn(format="%d" if whole else f"%.{decimals}f")
    height = "content" if len(table) <= 20 else "auto"
    st.dataframe(table, hide_index=True, width="stretch", height=height, column_config=formats)
