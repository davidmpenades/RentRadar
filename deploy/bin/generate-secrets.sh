#!/bin/sh
# En el servidor: crea los ficheros de entorno con secretos nuevos. Uso: generate-secrets.sh <dominio>
# No imprime ningún valor y no sobrescribe nada que exista
set -eu

domain=${1:?uso: generate-secrets.sh <dominio>}
env_dir=${RENTRADAR_ENV_DIR:-/etc/rentradar}
# Mientras no se ponga la clave real de Resend, el registro sigue cerrado en el proxy
mail_marker=pendiente-de-poner-la-clave-real-de-resend

case $domain in
  *[!a-z0-9.-]* | .* | *. | *..* | '') echo "Dominio no válido." >&2; exit 2 ;;
  *.*) ;;
  *) echo "Dominio no válido." >&2; exit 2 ;;
esac

umask 077
install -d -m 0700 "$env_dir"
for name in app db redis compose; do
  if [ -e "$env_dir/$name.env" ]; then
    echo "Ya existe $env_dir/$name.env: no se sobrescribe. Bórralo a mano si quieres rotar sus secretos." >&2
    exit 1
  fi
done

# Solo dígitos hexadecimales: sirven en un fichero de entorno y en una URL sin escapes
random_hex() {
  LC_ALL=C tr -dc 'a-f0-9' < /dev/urandom | head -c "$1"
}

secret_key=$(random_hex 64)
db_password=$(random_hex 48)
redis_password=$(random_hex 48)

cat > "$env_dir/app.env" <<APP
DJANGO_SECRET_KEY=$secret_key
DB_NAME=rentradar
DB_USER=rentradar
DB_PASSWORD=$db_password
REDIS_PASSWORD=$redis_password
RESEND_API_KEY=$mail_marker
APP
cat > "$env_dir/db.env" <<DB
POSTGRES_DB=rentradar
POSTGRES_USER=rentradar
POSTGRES_PASSWORD=$db_password
DB
cat > "$env_dir/redis.env" <<REDIS
REDIS_PASSWORD=$redis_password
REDISCLI_AUTH=$redis_password
REDIS
# Este no lleva secretos: etiqueta de la imagen, dominio y los ajustes que se cambian a mano
cat > "$env_dir/compose.env" <<COMPOSE
IMAGE_TAG=sin-desplegar
PUBLIC_HOST=$domain
HSTS_SECONDS=86400
REGISTRATION_OPEN=false
API_MEM_LIMIT=1472m
COMPOSE

echo "Creados en $env_dir: app.env db.env redis.env compose.env (0600)."
echo "Falta la clave de Resend: sustituye RESEND_API_KEY en app.env con sudoedit antes de abrir el registro."
