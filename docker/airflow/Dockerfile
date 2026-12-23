# Airflow with the goallens CLI and dbt, each in an environment of its own (SPEC §9.1).
# Built by `make airflow-up` from `git archive HEAD`, never from the working directory: .env, data/ and
# uncommitted code cannot get in.
FROM apache/airflow:slim-3.4.1-python3.12

# The slim image has no PostgreSQL driver. The version comes from Airflow's own constraints.
RUN pip install --no-cache-dir "psycopg[binary]" \
    --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-3.12.txt

USER root
ENV UV_PYTHON=/usr/python/bin/python3.12 UV_COMPILE_BYTECODE=1 UV_NO_CACHE=1
WORKDIR /opt/goallens

# Dependencies first: they change less often than the code. Airflow's constraints pin another
# scikit-learn than uv.lock, and the model's version includes scikit-learn's.
COPY pyproject.toml uv.lock README.md ./
RUN UV_PROJECT_ENVIRONMENT=/opt/venvs/dbt uv sync --locked --only-group dbt \
 && UV_PROJECT_ENVIRONMENT=/opt/venvs/goallens \
    uv sync --locked --no-default-groups --group ml --no-install-project

# The same layout as the repository, installed editable: transform.py finds dbt/ next to src/.
COPY . .
RUN UV_PROJECT_ENVIRONMENT=/opt/venvs/goallens \
    uv sync --locked --no-default-groups --group ml \
 && ln -s /opt/venvs/goallens/bin/goallens /opt/venvs/dbt/bin/dbt /usr/local/bin/ \
 && mkdir -p data models dbt/goallens/target dbt/goallens/logs \
 && chmod g+w dbt/goallens/target dbt/goallens/logs

# The code stays owned by root: a task can write only dbt's output and the mounted data/ and models/.
USER 50000
