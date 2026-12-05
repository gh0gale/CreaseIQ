# CreaseIQ API (M9.2: Render Free, Docker runtime, one instance, one worker, no persistent disk).
# Dataset: the pinned build is not in git. It is installed at build time from the published archive
#   docker build --build-arg DATASET_URL=<https URL of cricsheet-2026-12-03.s3.zip> -t creaseiq-api backend
# (Render passes the service's environment variables to the Docker build as build arguments), or mounted read-only
# at /data (the folder holding cricket.duckdb and build_info.json). The build fails unless the archive and the
# database match dataset.artifact.json; the container verifies the database again before serving.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app \
    CRICKET_DB_PATH=/data/cricket.duckdb AI_STATE_PATH=/state/ai_state.sqlite3 PORT=8000
WORKDIR /app
RUN pip install --no-cache-dir uv==0.11.*
COPY pyproject.toml uv.lock ./
RUN uv export --frozen --no-dev --no-hashes -o requirements.txt && pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY features ./features
COPY shared ./shared
COPY f0_data ./f0_data
COPY tools ./tools
COPY dataset.lock.json dataset.artifact.json ai_prepared.json ./

RUN mkdir -p /data /state && useradd --system --uid 10001 app && chown app /state
ARG DATASET_URL=""
RUN if [ -n "$DATASET_URL" ]; then python -m tools.package_dataset install --url "$DATASET_URL" --dest /data; fi
USER app
EXPOSE 8000
# Request headers are trusted only through TRUSTED_PROXIES (app/protection.py); uvicorn does not rewrite the client.
CMD ["sh", "-c", "python -m tools.package_dataset verify --db \"$CRICKET_DB_PATH\" && exec uvicorn app.main:app --host 0.0.0.0 --port \"$PORT\" --no-proxy-headers --workers 1"]
