"""Train a model on TRAIN_SCOPE and register it, inactive (SPEC §9.3).

Evaluating and activating it stay with a person, on a machine with the git repository:
`goallens model evaluate <version>`, then `goallens model activate <version>`.
"""

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

with DAG(dag_id="goallens_train", schedule=None, max_active_runs=1, doc_md=__doc__):
    BashOperator(task_id="train", bash_command="goallens train", retries=0)
