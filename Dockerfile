FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 SQL_DIR=/app/sql DATA_DIR=/app/data
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
COPY sql ./sql
RUN useradd --uid 10001 app && mkdir data && chown app data
USER app
CMD ["anomaly-pipeline", "run"]
