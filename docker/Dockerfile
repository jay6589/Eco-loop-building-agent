# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base

ARG INSTALL_ENERGYPLUS=true
ARG ENERGYPLUS_VERSION=26.1.0
ARG ENERGYPLUS_BUILD=6f2e40d102
ARG ENERGYPLUS_SHA256=b651f4197bfc147a0f66dc92c58895d1748bdadb7a0288145fa9d50375edfbca

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/opt/eco-loop \
    ENERGYPLUS_HOME=/opt/EnergyPlus-26-1-0-Linux-Ubuntu24.04-x86_64 \
    ECO_LOOP_ENERGYPLUS_HOME=/opt/EnergyPlus-26-1-0-Linux-Ubuntu24.04-x86_64

WORKDIR /opt/eco-loop

RUN apt-get update && apt-get install --no-install-recommends -y \
        ca-certificates \
        libgl1 \
        libgomp1 \
        libx11-6 \
        wget \
    && if [ "$INSTALL_ENERGYPLUS" = "true" ]; then \
        wget -q -O /tmp/energyplus.tar.gz \
          "https://github.com/NREL/EnergyPlus/releases/download/v${ENERGYPLUS_VERSION}/EnergyPlus-${ENERGYPLUS_VERSION}-${ENERGYPLUS_BUILD}-Linux-Ubuntu24.04-x86_64.tar.gz" \
        && echo "${ENERGYPLUS_SHA256}  /tmp/energyplus.tar.gz" | sha256sum --check \
        && tar -xzf /tmp/energyplus.tar.gz -C /opt \
        && rm /tmp/energyplus.tar.gz; \
    fi \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --upgrade pip && pip install -r requirements.txt

RUN useradd --create-home --shell /usr/sbin/nologin eco \
    && mkdir -p data logs models \
    && chown -R eco:eco /opt/eco-loop

COPY --chown=eco:eco app ./app
COPY --chown=eco:eco agent ./agent
COPY --chown=eco:eco config ./config
COPY --chown=eco:eco dashboard ./dashboard
COPY --chown=eco:eco energyplus ./energyplus
COPY --chown=eco:eco models ./models

USER eco

FROM base AS api
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM base AS dashboard
EXPOSE 8501
CMD ["streamlit", "run", "dashboard/app.py", "--server.address", "0.0.0.0", "--server.port", "8501"]
