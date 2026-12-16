#!/bin/sh
# Falla si algo externo queda sin fijar. Uso: sh tools/check-pins.sh <raíz del repositorio>
set -eu

root=${1:?uso: check-pins.sh <raíz del repositorio>}
root=${root%/}
fail=0
checked=0

# Una línea «fichero:línea: motivo» por infracción
flag() {
  [ -n "$2" ] || return 0
  printf '%s\n' "$2" | cut -d: -f1,2 | sed "s|\$|: $1|"
  fail=1
}

prune='( -name node_modules -o -name .git ) -prune -o'
# shellcheck disable=SC2086
workflows=$(find "$root/.github/workflows" -type f \( -name '*.yml' -o -name '*.yaml' \) 2>/dev/null | sort)
dockerfiles=$(find "$root" $prune -type f \( -name 'Dockerfile' -o -name 'Dockerfile.*' \) -print | sort)
composes=$(find "$root" $prune -type f \( -name 'docker-compose*.yml' -o -name 'docker-compose*.yaml' -o -name 'compose*.yml' -o -name 'compose*.yaml' \) -print | sort)
recipes=$(ls "$root"/backend/requirements*.in "$root"/tools/pip-audit/requirements.in 2>/dev/null | sort || true)

# Una raíz equivocada no puede dar verde
[ -n "$workflows" ] || { echo "No hay flujos que comprobar en $root." >&2; exit 1; }
[ -n "$dockerfiles" ] || { echo "No hay Dockerfiles que comprobar en $root." >&2; exit 1; }
[ -n "$composes" ] || { echo "No hay ficheros de Compose que comprobar en $root." >&2; exit 1; }

digest='@sha256:[0-9a-f]{64}'

# Acciones: SHA completo y la versión legible en un comentario de la misma línea.
# Se buscan en cualquier posición de la línea, también en estilo de flujo, y la forma buena va anclada al prefijo.
key='(^|[^A-Za-z0-9_-])'
prefix='^[^:]+:[0-9]+:[[:space:]]*(-[[:space:]]+)?'
for f in $workflows; do
  uses=$(grep -HnE "${key}[\"']?uses[\"']?[[:space:]]*:" "$f" | grep -vE '^[^:]+:[0-9]+:[[:space:]]*#' || true)
  checked=$((checked + $(printf '%s' "$uses" | grep -c . || true)))
  bad=$(printf '%s\n' "$uses" |
    grep -vE "^\$|${prefix}uses:[[:space:]]+([A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}[[:space:]]+#[[:space:]]*v[0-9]+\.[0-9]+\.[0-9]+|\./)" || true)
  flag "acción sin SHA completo y versión en comentario" "$bad"
done

# Imágenes de Dockerfile: etiqueta y digest; las etapas internas no cuentan
for f in $dockerfiles; do
  checked=$((checked + $(grep -ciE '^[[:space:]]*FROM[[:space:]]' "$f" || true)))
  bad=$(awk '
    toupper($1) == "FROM" {
      i = 2
      if ($2 ~ /^--platform/) i = 3
      img = tolower($i)
      if (!(img in stages) && img != "scratch" && $i !~ /:[^@\/]+@sha256:[0-9a-f]{64}$/) print FILENAME ":" FNR ":"
      for (j = i + 1; j < NF; j++) if (toupper($j) == "AS") stages[tolower($(j + 1))] = 1
    }' "$f")
  flag "imagen sin etiqueta y digest" "$bad"
done

# Las imágenes propias del despliegue se construyen en el equipo y se cargan sin registro: no tienen digest que fijar
# La excepción vale solo en deploy/ y solo para estos dos nombres con la etiqueta del commit
own='rentradar-(backend|proxy):[$][{]IMAGE_TAG([:][?][^}]*)?[}]'

# Imágenes de la orquestación y de los flujos, con el mismo criterio
for f in $composes $workflows; do
  images=$(grep -HnE "${key}[\"']?image[\"']?[[:space:]]*:" "$f" | grep -vE '^[^:]+:[0-9]+:[[:space:]]*#' || true)
  checked=$((checked + $(printf '%s' "$images" | grep -c . || true)))
  bad=$(printf '%s\n' "$images" |
    grep -vE "^\$|${prefix}image:[[:space:]]+[^[:space:]]+:[^@[:space:]]+$digest[[:space:]]*(#.*)?\$" || true)
  case "$f" in
    "$root"/deploy/*) bad=$(printf '%s\n' "$bad" | grep -vE "^\$|${prefix}image:[[:space:]]+${own}[[:space:]]*(#.*)?\$" || true) ;;
  esac
  flag "imagen sin etiqueta y digest" "$bad"
done

# Imagen con la que se regeneran los locks: la que sigue a «-w /src» en la orden de la primera línea
for f in $recipes; do
  checked=$((checked + 1))
  line=$(sed -n 1p "$f")
  if ! printf '%s' "$line" | grep -qE "docker run .* -w /src [a-z0-9./_-]+:[^@ ]+$digest sh -c"; then
    flag "imagen de regeneración sin etiqueta y digest" "$f:1:"
  fi
done

# Una configuración propia del analizador viajaría en el cambio que debe detener
# shellcheck disable=SC2086
own=$(find "$root" $prune -type f \( -name '.gitleaks.toml' -o -name '.gitleaks.yml' \) -print | sed 's|$|:1:|')
flag "configuración propia del analizador de secretos" "$own"

if [ "$fail" -ne 0 ]; then
  exit 1
fi
echo "Referencias comprobadas: $checked. Todo lo externo está fijado."
