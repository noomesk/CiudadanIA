# API de CiudadanIA. El contexto de build es la RAÍZ del repo, porque la API lee data/:
#   docker build -f apps/api/Dockerfile -t ciudadania-api .

FROM ghcr.io/astral-sh/uv:0.12.22 AS uv

FROM python:3.12-slim AS deps
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never
WORKDIR /srv/apps/api
COPY apps/api/pyproject.toml apps/api/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PATH=/srv/apps/api/.venv/bin:$PATH PORT=8000
# Se conserva la estructura del repo: config.py ubica data/ y var/ a partir de su propia ruta.
WORKDIR /srv/apps/api
RUN useradd --system --uid 10001 app && mkdir -p /srv/var && chown app /srv/var
COPY --from=deps /srv/apps/api/.venv ./.venv
COPY data/json /srv/data/json
COPY data/entidades/*.json /srv/data/entidades/
COPY data/geo/salida/matriz_puntos_*.csv /srv/data/geo/salida/
COPY data/guia_respuesta.md data/prompt_clasificador.md /srv/data/
# Motor de ENTIAPP: regla de alcance y ruta con los datos del caso (app/pipeline/entiapp.py)
COPY data/entiapp/*.json data/entiapp/motor_entiapp.py /srv/data/entiapp/
COPY data/croma/tutelas_anclas.csv /srv/data/croma/
COPY apps/api/app ./app
USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=4 \
  CMD ["python", "-c", "import os,urllib.request as u; u.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=2)"]
# Un solo worker: sin REDIS_URL las sesiones y el límite de peticiones viven en memoria (app/api/security.py).
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1"]
