FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencias mínimas del sistema (fuentes UTF-8 para ReportLab en fases posteriores)
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Usuario no root para ejecutar la aplicación web
RUN groupadd --gid 1000 auditpro \
    && useradd --uid 1000 --gid 1000 --create-home --shell /bin/bash auditpro \
    && mkdir -p /app /var/lib/auditpro/private \
    && chown -R auditpro:auditpro /app /var/lib/auditpro

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY --chown=auditpro:auditpro . /app

USER auditpro

EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
