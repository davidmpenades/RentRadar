#!/bin/sh
# docker compose con los ficheros de producción; el resto de scripts lo usan así
set -eu

home=${RENTRADAR_HOME:-/opt/rentradar}
env_dir=${RENTRADAR_ENV_DIR:-/etc/rentradar}

ENV_DIR=$env_dir
export ENV_DIR
exec docker compose --env-file "$env_dir/compose.env" -f "$home/docker-compose.prod.yml" "$@"
