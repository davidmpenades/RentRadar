#!/bin/sh
# Audita los locks de Python: producción bloquea y desarrollo solo informa.
# Uso: AUDIT_TODAY=AAAA-MM-DD sh tools/audit-python.sh <raíz del repositorio>
set -eu

fail() {
  echo "$1" >&2
  exit 1
}

root=${1:?uso: audit-python.sh <raíz del repositorio>}
root=${root%/}

# La fecha entra como parámetro para poder probar el vencimiento
today=${AUDIT_TODAY:-}
[ -n "$today" ] || fail "Falta AUDIT_TODAY (AAAA-MM-DD)."
valid_date() {
  printf '%s' "$1" | grep -qE '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' && [ "$(date -u -d "$1" +%F 2>/dev/null)" = "$1" ]
}
valid_date "$today" || fail "AUDIT_TODAY no es una fecha válida: $today"

command -v pip-audit >/dev/null 2>&1 || fail "No se encuentra pip-audit en el PATH."
for lock in requirements.txt requirements-dev.txt; do
  [ -f "$root/backend/$lock" ] || fail "Falta backend/$lock."
done
exceptions="$root/tools/pip-audit/exceptions.txt"
[ -f "$exceptions" ] || fail "Falta tools/pip-audit/exceptions.txt."

set --
n=0
while IFS='|' read -r id until reason; do
  n=$((n + 1))
  case $id in '' | '#'*) continue ;; esac
  printf '%s' "$id" | grep -qE '^[A-Z]+-[A-Za-z0-9-]+$' &&
    valid_date "$until" && [ -n "$reason" ] ||
    fail "exceptions.txt:$n está mal formada (se espera ID|AAAA-MM-DD|motivo): $id"
  if expr "$until" '<' "$today" >/dev/null; then
    fail "exceptions.txt:$n: la excepción de $id venció el $until; revísala o retírala."
  fi
  set -- "$@" --ignore-vuln "$id"
done <"$exceptions"

# Caché vacía en cada ejecución: una respuesta guardada no puede dar por buena una auditoría sin red
cache=$(mktemp -d)
trap 'rm -rf "$cache"' EXIT

echo "== Producción (bloquea)"
pip-audit --require-hashes --disable-pip --strict --progress-spinner off --cache-dir "$cache" \
  -r "$root/backend/requirements.txt" "$@" || fail "Auditoría de producción fallida: avisos o auditoría incompleta."

echo "== Desarrollo (solo informa)"
pip-audit --require-hashes --disable-pip --strict --progress-spinner off --cache-dir "$cache" \
  -r "$root/backend/requirements-dev.txt" ||
  echo "Avisos o auditoría incompleta en las dependencias de desarrollo: se informa y no bloquea."
