# ParcelProof API image — B03.
#
# The base image is pinned by digest (D-004). Nothing here reads a secret: every
# value arrives from the environment at run time, supplied by Compose from the
# git-ignored .env.
#
# Stages:
#   base  runtime dependencies + application, non-root, no compiler toolchain
#   test  base + pytest/httpx/ruff and the test suite (used by `npm run check`)

ARG PYTHON_IMAGE=python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f

FROM ${PYTHON_IMAGE} AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

# A fixed unprivileged identity. Port 8000 is unprivileged, so no capability is
# needed at run time (see cap_drop in compose.yaml).
RUN groupadd --gid 10001 app \
 && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin app

WORKDIR /app

# Dependency layer first so source edits do not re-resolve the wheel set.
COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir .

# Migration tooling. Copied after the dependency layer so editing a revision
# does not reinstall the wheel set.
COPY alembic.ini ./
COPY alembic ./alembic

USER 10001:10001

EXPOSE 8000

# Access logging is off: the application emits one structured line per request.
CMD ["python", "-m", "uvicorn", "app.main:create_app", "--factory", \
     "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

FROM base AS test

USER root

# The source tree is mounted read-only, so the tool caches go to /tmp.
ENV RUFF_CACHE_DIR=/tmp/ruff-cache

COPY pyproject.toml ./
RUN pip install --no-cache-dir ".[dev]"

COPY tests ./tests

USER 10001:10001

CMD ["python", "-m", "pytest"]
