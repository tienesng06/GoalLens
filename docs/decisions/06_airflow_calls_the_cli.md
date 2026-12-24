# 06. Airflow only calls the command line

**Status:** accepted (M0), built in M5

## Context
The pipeline must run with and without Airflow, which adds about 0.9 GB of memory (measured in M5: a peak of
1,353 MB against 459 MB with Make). Logic written in a DAG would exist twice, or only where Airflow runs.

## Decision
Each task runs one `goallens` command, the same one `make pipeline` runs. A DAG holds the order, the retries
and nothing else. Airflow, the project and dbt each have their own Python environment in the image.

## Consequences
- Both ways give the same tables: after `make pipeline` and after the DAG, every table had the same checksum
  (M5).
- Airflow and the project can pin different versions of scikit-learn, which is part of the model version.
- Airflow sees one task where dbt ran many tests. The details are in `meta.dq_results` and on the Data
  Quality page.
- Only `extract` is retried, because only it depends on the network. Evaluating and activating a model stay
  manual.

See SPEC [§9](../../SPEC.md#9-orchestration-apache-airflow) and [plans/m5.md](../plans/m5.md).
