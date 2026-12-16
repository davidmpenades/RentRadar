FROM python:3.13-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Solo las bibliotecas compartidas que carga GeoDjango, sin -dev ni gdal-bin
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgdal36 libgeos-c1t64 libproj25 \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin app

# Las fotos subidas viven fuera de /app, que el proceso no puede escribir
# Los estáticos del panel los recoge collectstatic y los sirve el proxy, que los lee
RUN mkdir -p /var/lib/rentradar/photos /var/lib/rentradar/static \
    && chown 10001:10001 /var/lib/rentradar/photos /var/lib/rentradar/static \
    && chmod 0700 /var/lib/rentradar/photos \
    && chmod 0755 /var/lib/rentradar/static

WORKDIR /app

COPY requirements.txt /tmp/requirements.txt
# Solo ruedas: la imagen no lleva compilador y no debe compilar nada desde fuente
RUN pip install --require-hashes --only-binary=:all: -r /tmp/requirements.txt

# El código queda propiedad de root: el proceso no puede modificarlo
COPY . /app

USER 10001

# Se invoca con sh: no depende del bit de ejecución del script en un bind mount
ENTRYPOINT ["sh", "/app/docker-entrypoint.sh"]

FROM runtime AS dev

USER root

COPY requirements-dev.txt /tmp/requirements-dev.txt
RUN pip install --require-hashes --only-binary=:all: -r /tmp/requirements-dev.txt

USER 10001
