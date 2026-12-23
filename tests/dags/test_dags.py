"""The DAGs as Airflow reads them. Run by `make test-dags`, which installs Airflow for it (M5)."""

from pathlib import Path

import pytest
from airflow.dag_processing.dagbag import DagBag

DAGS = Path(__file__).parents[2] / "airflow" / "dags"

# task: (command, retries), in the order they run
PIPELINE = {
    "extract": ("goallens extract", 2),
    "load_raw": ("goallens load --trigger airflow", 0),
    "transform": ("goallens transform", 0),
    "score_shots": ("goallens score", 0),
    "build_marts": ("goallens marts", 0),
}
TRAIN = {"train": ("goallens train", 0)}


@pytest.fixture(scope="module")
def dagbag():
    return DagBag(dag_folder=DAGS)


def test_the_dags_import_and_there_are_no_others(dagbag):
    assert dagbag.import_errors == {}
    assert set(dagbag.dags) == {"goallens_pipeline", "goallens_train"}


@pytest.mark.parametrize(
    ("dag_id", "expected"), [("goallens_pipeline", PIPELINE), ("goallens_train", TRAIN)]
)
def test_the_tasks_call_the_cli_one_after_another(dagbag, dag_id, expected):
    """Nothing evaluates or activates a model: every command is listed above."""
    dag = dagbag.dags[dag_id]
    assert {t.task_id: (t.bash_command, t.retries) for t in dag.tasks} == expected
    order = list(expected)
    downstream = {t.task_id: t.downstream_task_ids for t in dag.tasks}
    assert downstream == {task: set(order[i + 1 : i + 2]) for i, task in enumerate(order)}


def test_the_dags_run_by_hand_and_one_at_a_time(dagbag):
    for dag in dagbag.dags.values():
        assert dag.schedule is None
        assert dag.max_active_runs == 1
