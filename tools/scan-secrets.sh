#!/bin/sh
# Análisis de secretos con la imagen fijada por digest, sin red y con el repositorio de solo lectura.
# Uso: sh tools/scan-secrets.sh staged | range <base> <cabeza> | image
set -eu

fail() {
  echo "$1" >&2
  exit 1
}

here=$(cd "$(dirname "$0")" && pwd)
root=$(git -C "$here" rev-parse --show-toplevel 2>/dev/null) || fail "Fuera de un repositorio git: no hay nada que analizar."

# Una sola línea FROM con etiqueta y digest: es la única fuente de la imagen
dockerfile="$here/gitleaks/Dockerfile"
[ "$(grep -c . "$dockerfile")" -eq 1 ] || fail "tools/gitleaks/Dockerfile debe tener una sola línea."
image=$(sed -n -E 's/^FROM ([^[:space:]]+:[^@[:space:]]+@sha256:[0-9a-f]{64})$/\1/p' "$dockerfile")
[ -n "$image" ] || fail "tools/gitleaks/Dockerfile debe fijar la imagen con etiqueta y digest."

mode=${1:-}
if [ "$mode" = image ]; then
  echo "$image"
  exit 0
fi

# Las reglas por defecto no pueden viajar en el cambio: ni configuración propia ni huellas a medias
for config in .gitleaks.toml .gitleaks.yml; do
  [ ! -e "$root/$config" ] || fail "Configuración propia del analizador no admitida: $config."
done
[ -f "$root/.gitleaksignore" ] || fail "Falta .gitleaksignore en la raíz."
bad=$(grep -nvE '^[0-9a-f]{40}:[^:]+:[a-z0-9-]+:[0-9]+$' "$root/.gitleaksignore" | head -n 1 | cut -d: -f1 || true)
[ -z "$bad" ] || fail ".gitleaksignore: la línea $bad no es una huella completa (commit:fichero:regla:línea)."
[ -d "$root/.git" ] || fail "El análisis no funciona en un worktree: usa el clon principal."

docker info >/dev/null 2>&1 || fail "Docker no responde: arráncalo y repite (no uses --no-verify)."
docker image inspect "$image" >/dev/null 2>&1 || fail "Falta la imagen del analizador: ejecuta docker pull $image"

# Con «git commit <ruta>» o «-a» git usa un índice temporal y lo anuncia en GIT_INDEX_FILE: se analiza ese
staged_index() {
  [ -n "${GIT_INDEX_FILE:-}" ] || return 0
  case $GIT_INDEX_FILE in
    /*) index=$GIT_INDEX_FILE ;;
    *) index=$PWD/$GIT_INDEX_FILE ;;
  esac
  [ -f "$index" ] || fail "No se puede leer el índice de este commit: prepara con git add y repite sin rutas."
  index="$(cd "$(dirname "$index")" && pwd -P)/$(basename "$index")"
  case $index in
    "$root"/.git/*) GIT_INDEX_FILE="/repo/${index#"$root"/}" ;;
    *) fail "El índice de este commit está fuera del repositorio: prepara con git add y repite sin rutas." ;;
  esac
}

scan() {
  docker run --rm --pull never --network none --read-only --tmpfs /tmp --cap-drop ALL \
    --security-opt no-new-privileges --user "$(id -u):$(id -g)" -e HOME=/tmp -e GIT_INDEX_FILE \
    -v "$root:/repo:ro" "$image" \
    git --redact --no-banner --no-color --ignore-gitleaks-allow -v \
    --gitleaks-ignore-path /repo/.gitleaksignore "$@" /repo
}

case $mode in
  staged)
    staged_index
    scan --pre-commit --staged || fail "Commit rechazado: el análisis de secretos no ha pasado."
    ;;
  range)
    unset GIT_INDEX_FILE
    base=${2:?falta la base del rango}
    head=${3:?falta la cabeza del rango}
    case $base$head in
      *[!A-Za-z0-9._/^~-]*) fail "Rango no válido." ;;
    esac
    case $base in -*) fail "Rango no válido." ;; esac
    case $head in -*) fail "Rango no válido." ;; esac
    count=$(git -C "$root" rev-list --count "$base..$head" 2>/dev/null) ||
      fail "El rango $base..$head no se puede resolver: falta historial o una referencia."
    # Una huella del propio cambio podría tapar un secreto del mismo cambio: solo valen las de commits anteriores a la base
    while IFS= read -r fingerprint || [ -n "$fingerprint" ]; do
      git -C "$root" merge-base --is-ancestor "${fingerprint%%:*}" "$base" 2>/dev/null ||
        fail "Huella de un commit que no es anterior a la base del rango: $fingerprint"
    done <"$root/.gitleaksignore"
    echo "Commits analizados: $count"
    [ "$count" -gt 0 ] || fail "El rango $base..$head está vacío: no hay nada que analizar."
    scan --log-opts="$base..$head" || fail "El análisis de secretos no ha pasado."
    ;;
  *)
    echo "Uso: sh tools/scan-secrets.sh staged | range <base> <cabeza> | image" >&2
    exit 2
    ;;
esac
