#!/bin/sh
# Restaura la última copia en una base temporal, cuenta lo que debe haber y la borra
# Uso: restore-check.sh   (EXPECT_MUNICIPALITIES, EXPECT_ASSETS y MAX_USERS cambian lo esperado)
set -eu

here=$(cd "$(dirname "$0")" && pwd)
backup_dir=${RENTRADAR_BACKUP_DIR:-/var/backups/rentradar}
expect_municipalities=${EXPECT_MUNICIPALITIES:-8132}
expect_assets=${EXPECT_ASSETS:-30}
max_users=${MAX_USERS:-2}

dump=$(sh "$here/backup.sh" latest "$backup_dir")
temp=rr_restore_check_$$

in_db() {
  sh "$here/compose.sh" exec -T db "$@"
}

in_db sh -c "createdb -U \"\$POSTGRES_USER\" $temp"
trap 'in_db sh -c "dropdb -U \"\$POSTGRES_USER\" --if-exists $temp" > /dev/null 2>&1 || true' EXIT

in_db sh -c "pg_restore -U \"\$POSTGRES_USER\" -d $temp --no-owner --exit-on-error" < "$dump"

count() {
  in_db sh -c "psql -U \"\$POSTGRES_USER\" -d $temp -At -c \"SELECT count(*) FROM $1\"" | tr -d '\r '
}

municipalities=$(count places_municipality)
assets=$(count assets_asset)
users=$(count users_user)
encoding=$(in_db sh -c "psql -U \"\$POSTGRES_USER\" -d $temp -At -c 'SHOW server_encoding'" | tr -d '\r ')

echo "Copia restaurada: $(basename "$dump")"
echo "municipios=$municipalities bienes=$assets cuentas=$users codificación=$encoding"

failed=0
[ "$municipalities" = "$expect_municipalities" ] || { echo "FALLA municipios: se esperaban $expect_municipalities" >&2; failed=1; }
[ "$assets" = "$expect_assets" ] || { echo "FALLA bienes: se esperaban $expect_assets" >&2; failed=1; }
[ "$users" -le "$max_users" ] || { echo "FALLA cuentas: más de $max_users" >&2; failed=1; }
[ "$encoding" = "UTF8" ] || { echo "FALLA codificación: no es UTF8" >&2; failed=1; }
exit "$failed"
