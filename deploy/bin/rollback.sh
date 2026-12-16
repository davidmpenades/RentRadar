#!/bin/sh
# Desde el equipo: vuelve a la versión anterior y repite la comprobación. Uso: rollback.sh <usuario@servidor>
set -eu

target=${1:-${RENTRADAR_DEPLOY_TARGET:-}}
[ -n "$target" ] || { echo "Falta el destino: rollback.sh <usuario@servidor>" >&2; exit 2; }
host=${RENTRADAR_HOST:-rentradar.es}
here=$(cd "$(dirname "$0")" && pwd)

# shellcheck disable=SC2086
ssh ${RENTRADAR_SSH_OPTS:-} "$target" 'sudo sh /opt/rentradar/bin/server-deploy.sh --rollback'
echo "Las migraciones no se deshacen solas: si el esquema nuevo no lo admite la versión anterior, restaura la copia previa."
RENTRADAR_SSH=$target sh "$here/post-check.sh" "$host"
