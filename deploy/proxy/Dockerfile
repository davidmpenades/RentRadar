# Contexto: la raíz del repositorio (git archive del commit): docker build -f deploy/proxy/Dockerfile .
FROM node:22.24.0-slim@sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070 AS build

WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts
COPY frontend/ ./
# Solo el paquete: la comprobación de tipos de los tests lee ficheros del backend y ya es parte de la puerta de cada commit
RUN npx vite build

FROM nginx:1.30.9-alpine@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce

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
