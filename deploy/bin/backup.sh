#!/bin/sh
# Copias propias de la base de datos en el servidor
# Uso: backup.sh run | rotate <carpeta> <fecha AAAA-MM-DD> | latest <carpeta>
set -eu

here=$(cd "$(dirname "$0")" && pwd)
backup_dir=${RENTRADAR_BACKUP_DIR:-/var/backups/rentradar}

# Una por día los últimos 7 días y la más reciente de cada una de las 3 semanas anteriores
# Ninguna llega a 28 días: la política de privacidad promete «hasta 28 días»
DAILY_DAYS=7
WEEKLY_COPIES=3
MAX_AGE_DAYS=28

age_in_days() {
  echo $(( ($(date -u -d "$2" +%s) - $(date -u -d "$1" +%s)) / 86400 ))
}

rotate() {
  dir=$1
  today=$2
  date -u -d "$today" +%s > /dev/null 2>&1 || { echo "Fecha no válida: $today" >&2; exit 2; }
  kept_weeks=0
  seen_weeks=" "
  # Los nombres llevan la fecha ISO: el orden alfabético inverso es del más nuevo al más viejo
  for file in $(ls -1 "$dir" | sort -r); do
    case $file in
      rentradar-[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].dump) ;;
      *) continue ;;
    esac
    day=${file#rentradar-}
    day=${day%.dump}
    date -u -d "$day" +%s > /dev/null 2>&1 || continue
    age=$(age_in_days "$day" "$today")
    if [ "$age" -lt 0 ]; then
      echo "conserva $file (fecha futura)"
    elif [ "$age" -lt "$DAILY_DAYS" ]; then
      echo "conserva $file (diaria)"
    elif [ "$age" -lt "$MAX_AGE_DAYS" ]; then
      week=$(date -u -d "$day" +%G-%V)
      case $seen_weeks in
        *" $week "*) rm -f "$dir/$file"; echo "borra $file" ;;
        *)
          if [ "$kept_weeks" -lt "$WEEKLY_COPIES" ]; then
            kept_weeks=$((kept_weeks + 1))
            seen_weeks="$seen_weeks$week "
            echo "conserva $file (semanal)"
          else
            rm -f "$dir/$file"; echo "borra $file"
          fi
          ;;
      esac
    else
      rm -f "$dir/$file"; echo "borra $file"
    fi
  done
}

run_backup() {
  day=${BACKUP_DATE:-$(date -u +%F)}
  # La máscara deja la copia en 0600 sin un chmod aparte
  umask 077
  install -d -m 0700 "$backup_dir"
  partial="$backup_dir/.rentradar-$day.partial"
  trap 'rm -f "$partial"' EXIT
  # pg_dump y las credenciales están dentro del contenedor: nada de contraseñas por aquí
  sh "$here/compose.sh" exec -T db sh -c 'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' > "$partial"
  [ -s "$partial" ] || { echo "La copia salió vacía." >&2; exit 1; }
  mv "$partial" "$backup_dir/rentradar-$day.dump"
  echo "Copia hecha: rentradar-$day.dump"
  rotate "$backup_dir" "$day"
}

latest() {
  newest=$(ls -1 "$1" | grep -E '^rentradar-[0-9]{4}-[0-9]{2}-[0-9]{2}\.dump$' | sort | tail -n 1)
  [ -n "$newest" ] || { echo "No hay copias en $1." >&2; exit 1; }
  echo "$1/$newest"
}

case ${1:-} in
  run) run_backup ;;
  rotate) rotate "${2:?falta la carpeta}" "${3:?falta la fecha}" ;;
  latest) latest "${2:-$backup_dir}" ;;
  *) echo "Uso: backup.sh run | rotate <carpeta> <fecha> | latest <carpeta>" >&2; exit 2 ;;
esac
