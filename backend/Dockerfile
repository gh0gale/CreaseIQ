# CreaseIQ API (M9.1 deployment configuration; not deployed). Single instance.
# Dataset: the pinned build is not in git. Either bake it in at build time from the packaged archive
#   docker build --build-arg DATASET_URL=<url of cricsheet-2026-12-03.s3.zip> -t creaseiq-api backend
# or mount it read-only at /data (the folder holding cricket.duckdb and build_info.json).
# The container verifies the file against dataset.artifact.json before serving; a mismatch stops it.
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
RUN if [ -n "$DATASET_URL" ]; then \
      python -c "import sys,urllib.request,zipfile,io,json,hashlib; d=urllib.request.urlopen(sys.argv[1]).read(); z=zipfile.ZipFile(io.BytesIO(d)); [open('/data/'+n.split('/')[-1],'wb').write(z.read(n)) for n in z.namelist() if not n.endswith('/')]" "$DATASET_URL" ; \
    fi
USER app
EXPOSE 8000
# Request headers are trusted only through TRUSTED_PROXIES (app/protection.py); uvicorn does not rewrite the client.
CMD ["sh", "-c", "python -m tools.package_dataset verify --db \"$CRICKET_DB_PATH\" && exec uvicorn app.main:app --host 0.0.0.0 --port \"$PORT\" --no-proxy-headers --workers 1"]
