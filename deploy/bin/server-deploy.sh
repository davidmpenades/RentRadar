#!/bin/sh
# En el servidor y como root: lo lanza deploy.sh, no se usa a mano
# Uso: server-deploy.sh <etiqueta> [--first] [--allow-db-recreate] | --rollback
set -eu

here=$(cd "$(dirname "$0")" && pwd)
env_dir=${RENTRADAR_ENV_DIR:-/etc/rentradar}
state_dir=${RENTRADAR_STATE_DIR:-/var/lib/rentradar-jobs}
tags_file=$state_dir/tags
# Imágenes de cada nombre que se conservan para volver atrás
KEPT_TAGS=3

compose() {
  sh "$here/compose.sh" "$@"
}

fail() {
  echo "$1" >&2
  exit 1
}

current_tag() {
  tail -n 1 "$tags_file" 2> /dev/null || true
}

set_tag() {
  # Se escribe en un fichero nuevo y se mueve: no queda a medias si se corta
  tmp=$env_dir/.compose.env.new
  grep -v '^IMAGE_TAG=' "$env_dir/compose.env" > "$tmp" || true
  echo "IMAGE_TAG=$1" >> "$tmp"
  chmod 0600 "$tmp"
  mv "$tmp" "$env_dir/compose.env"
}

require_images() {
  for name in rentradar-backend rentradar-proxy; do
    docker image inspect "$name:$1" > /dev/null 2>&1 || fail "Falta la imagen $name:$1 en el servidor."
  done
}

# Se borran por nombre las imágenes propias que ya no son de las últimas; nunca un «prune»
remove_old_images() {
  keep=$(tail -n "$KEPT_TAGS" "$tags_file")
  docker image ls --format '{{.Repository}}:{{.Tag}}' | grep -E '^rentradar-(backend|proxy):' | while read -r image; do
    tag=${image#*:}
    case " $(echo $keep) " in
      *" $tag "*) ;;
      *) docker rmi "$image" > /dev/null 2>&1 || true ;;
    esac
  done
}

migrations_warning() {
  echo "AVISO: las migraciones no se deshacen solas. Si la versión anterior no admite el esquema nuevo, hay que restaurar la copia previa (docs/deployment.md)."
}

# Si algo falla con la API parada, se vuelve a arrancar la versión que había
back_to_previous() {
  previous=$1
  echo "Ha fallado: se vuelve a arrancar la versión anterior ($previous)." >&2
  set_tag "$previous"
  compose up -d || true
}

first_time() {
  tag=$1
  require_images "$tag"
  set_tag "$tag"
  compose up -d --wait db redis
  compose run --rm api python manage.py migrate --noinput
  compose run --rm api python manage.py collectstatic --noinput
  compose run --rm api python manage.py load_municipalities apps/places/data/municipalities_ngmep_2026.csv
  mkdir -p "$state_dir"
  echo "$tag" >> "$tags_file"
  echo "Primera puesta lista: base creada y municipios cargados. Faltan el catálogo, el certificado y arrancar la API, el canal y el proxy."
}

deploy() {
  tag=$1
  allow_db=$2
  require_images "$tag"
  previous=$(current_tag)
  [ -n "$previous" ] || fail "No hay una versión anterior: es la primera puesta (--first)."
  # La copia va antes de tocar nada
  sh "$here/backup.sh" run
  # Una imagen de PostGIS que aún no está aquí significa que la base se recrearía con otra versión
  db_image=$(compose config --images | grep -i postgis | head -n 1)
  if ! docker image inspect "$db_image" > /dev/null 2>&1 && [ "$allow_db" != yes ]; then
    fail "La imagen de la base cambia: se recrearía. La copia ya está hecha; repite con --allow-db-recreate."
  fi
  echo "Parando la API y el canal (sin tráfico mientras se migra)."
  compose stop api realtime
  set_tag "$tag"
  migrations_warning
  compose run --rm api python manage.py migrate --noinput || { back_to_previous "$previous"; exit 1; }
  compose run --rm api python manage.py collectstatic --noinput || { back_to_previous "$previous"; exit 1; }
  compose up -d
  # Repetir el mismo commit no añade otra línea: la vuelta atrás tiene que cambiar de versión
  [ "$tag" = "$previous" ] || echo "$tag" >> "$tags_file"
  remove_old_images
  echo "Desplegada la versión $tag (la anterior era $previous)."
}

rollback() {
  [ -s "$tags_file" ] || fail "No hay historial de versiones."
  [ "$(wc -l < "$tags_file")" -ge 2 ] || fail "No hay una versión anterior a la actual."
  bad=$(current_tag)
  # Sin la mala en el historial, la anterior pasa a ser la vigente
  head -n -1 "$tags_file" > "$tags_file.new" && mv "$tags_file.new" "$tags_file"
  previous=$(current_tag)
  require_images "$previous"
  migrations_warning
  set_tag "$previous"
  compose up -d
  remove_old_images
  echo "Vuelta a la versión $previous (se deja la $bad)."
}

tag=
first=no
allow_db=no
mode=deploy
for argument in "$@"; do
  case $argument in
    --first) first=yes ;;
    --allow-db-recreate) allow_db=yes ;;
    --rollback) mode=rollback ;;
    -*) fail "Opción desconocida: $argument" ;;
    *) tag=$argument ;;
  esac
done

if [ "$mode" = rollback ]; then
  rollback
  exit 0
fi
case $tag in
  '' | *[!0-9a-f]*) fail "Falta la etiqueta (el commit) o no es válida." ;;
esac
if [ "$first" = yes ]; then
  first_time "$tag"
else
  deploy "$tag" "$allow_db"
fi
