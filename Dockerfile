# Image slim, utilisateur non-root, dépendances épinglées via pyproject
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv/app

RUN groupadd --system app && useradd --system --gid app app

COPY pyproject.toml README.md ./
COPY app ./app
COPY scripts ./scripts

RUN pip install . && rm -rf /root/.cache

USER app

EXPOSE 8000

# L'utilisateur non-root + pas de shell inutile = surface d'attaque minimale
CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
