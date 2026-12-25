# Contexto: la raíz del repositorio (git archive del commit): docker build -f deploy/proxy/Dockerfile .
FROM node:26.15.0-slim@sha256:d1bc497dd8ceb2b022365a924f667bca16d1cfe64079911ede70f426a8346818 AS build

WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts
COPY frontend/ ./
# Solo el paquete: la comprobación de tipos de los tests lee ficheros del backend y ya es parte de la puerta de cada commit
RUN npx vite build

FROM nginx:1.31.0-alpine@sha256:2f07d83bf561b506400dc183b1b2003803e39efbd22451f848adaba14d28c7c7

# La configuración de ejemplo de la imagen escucha en el 80 y chocaría con la nuestra; su página de error no es de la compilación
RUN rm /etc/nginx/conf.d/default.conf \
    && rm -rf /usr/share/nginx/html/* \
    && mkdir -p /var/log/rentradar /var/www/acme \
    && chown nginx:nginx /var/log/rentradar

COPY deploy/proxy/nginx.conf /etc/nginx/nginx.conf
COPY deploy/proxy/snippets/ /etc/nginx/snippets/
# La imagen sustituye las variables PROXY_ de la plantilla al arrancar
COPY deploy/proxy/templates/ /etc/nginx/templates/
COPY --from=build /src/dist /usr/share/nginx/html
