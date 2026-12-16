#!/bin/sh
# Envoltorio de las tareas programadas: deja su estado para que la comprobación posterior lo vea
# Uso: run-job.sh <nombre> <orden> [argumentos...]
set -eu

name=${1:?uso: run-job.sh <nombre> <orden> [argumentos...]}
shift
case $name in
  *[!a-z0-9-]* | '') echo "Nombre de tarea no válido." >&2; exit 2 ;;
esac
[ $# -gt 0 ] || { echo "Falta la orden." >&2; exit 2; }

state_dir=${RENTRADAR_STATE_DIR:-/var/lib/rentradar-jobs}
umask 077
mkdir -p "$state_dir"

now=$(date -u +%Y-%m-%dT%H:%M:%SZ)
if "$@" > "$state_dir/$name.log" 2>&1; then
  echo "ok $now" > "$state_dir/$name.status"
else
  code=$?
  echo "fail $now $code" > "$state_dir/$name.status"
  if command -v logger > /dev/null 2>&1; then
    logger -p user.err -t rentradar "la tarea $name falló con el código $code"
  fi
  exit "$code"
fi
