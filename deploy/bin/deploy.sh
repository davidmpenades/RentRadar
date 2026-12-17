#!/bin/sh
# Desde el equipo, con el árbol limpio: construye las dos imágenes del commit actual, las envía por SSH,
# aplica el despliegue en el servidor y comprueba el resultado desde fuera
# Uso: deploy.sh <usuario@servidor> [--first] [--allow-db-recreate]
# El destino y las opciones de SSH (RENTRADAR_SSH_OPTS, por ejemplo -i <clave>) no viven en el repositorio
set -eu

target=
case ${1:-} in
  '' | -*) target=${RENTRADAR_DEPLOY_TARGET:-} ;;
  *) target=$1; shift ;;
esac
[ -n "$target" ] || { echo "Falta el destino: deploy.sh <usuario@servidor> [--first] [--allow-db-recreate]" >&2; exit 2; }
host=${RENTRADAR_HOST:-rentradar.es}
flags=$*
first=no
case " $flags " in *" --first "*) first=yes ;; esac

here=$(cd "$(dirname "$0")" && pwd)
root=$(git -C "$here" rev-parse --show-toplevel)
if [ -n "$(git -C "$root" status --porcelain)" ]; then
  echo "El árbol tiene cambios sin commit: la imagen no sería del commit. Haz commit o descártalos." >&2
  exit 1
fi
tag=$(git -C "$root" rev-parse --short=12 HEAD)

# shellcheck disable=SC2086
remote() { ssh ${RENTRADAR_SSH_OPTS:-} "$target" "$@"; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
# Del commit, no del directorio de trabajo: ningún fichero sin versionar entra en la imagen
git -C "$root" archive HEAD | tar -x -C "$work"
echo "Construyendo las imágenes del commit $tag"
docker build --quiet --target runtime -t "rentradar-backend:$tag" "$work/backend"
docker build --quiet -f "$work/deploy/proxy/Dockerfile" -t "rentradar-proxy:$tag" "$work"

echo "Enviando las imágenes y la configuración"
docker save "rentradar-backend:$tag" "rentradar-proxy:$tag" | gzip | remote 'gunzip | sudo docker load'
remote 'sudo install -d -m 0755 /opt/rentradar'
tar -C "$work/deploy" -c . | remote 'sudo tar -x -C /opt/rentradar --no-same-owner && sudo chmod -R go-w /opt/rentradar'

if [ "$first" = yes ]; then
  # Sin imprimir ningún valor y sin sobrescribir: si ya existen, no hace nada
  remote "sudo test -e /etc/rentradar/compose.env || sudo sh /opt/rentradar/bin/generate-secrets.sh $host"
fi

remote "sudo sh /opt/rentradar/bin/server-deploy.sh $tag $flags"

if [ "$first" = yes ]; then
  echo "Primera puesta hecha. Sigue docs/deployment.md: catálogo, certificado y arranque; la comprobación posterior va después."
  exit 0
fi
echo "Los canales abiertos se han cortado y se reconectan solos; una pestaña con el frontend anterior dará «respuesta inválida» hasta recargar. Las sesiones siguen."
RENTRADAR_SSH=$target sh "$here/post-check.sh" "$host"
