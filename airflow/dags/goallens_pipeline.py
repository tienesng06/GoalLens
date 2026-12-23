"""The full pipeline, the same commands as `make pipeline` (SPEC §9.2).

Run by hand: the source commit is pinned, so a schedule would never find anything new. The seasons
come from SCOPE, as for Make.
"""

from datetime import timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG, chain

with DAG(dag_id="goallens_pipeline", schedule=None, max_active_runs=1, doc_md=__doc__):
    chain(
        # Only extract is retried: it is the one task that depends on the network.
        BashOperator(
            task_id="extract",
            bash_command="goallens extract",
            retries=2,
            retry_delay=timedelta(seconds=30),
        ),
        BashOperator(task_id="load_raw", bash_command="goallens load --trigger airflow", retries=0),
        BashOperator(task_id="transform", bash_command="goallens transform", retries=0),
        BashOperator(task_id="score_shots", bash_command="goallens score", retries=0),
        BashOperator(task_id="build_marts", bash_command="goallens marts", retries=0),
    )
