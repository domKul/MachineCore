FROM python:3.13.13-slim-bookworm AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY . .
RUN addgroup --system --gid 10001 machinecore \
    && adduser --system --uid 10001 --ingroup machinecore machinecore \
    && mkdir -p /var/lib/machinecore/files \
    && chown -R machinecore:machinecore /var/lib/machinecore \
    && chown -R machinecore:machinecore /app

USER 10001:10001
EXPOSE 8000

FROM base AS development
USER root
COPY requirements-dev.txt ./
RUN python -m pip install --no-cache-dir -r requirements-dev.txt
USER 10001:10001
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

FROM base AS production
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-", "--error-logfile", "-"]
