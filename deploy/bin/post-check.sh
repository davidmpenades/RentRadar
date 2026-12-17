#!/bin/sh
# Comprobación desde fuera del servidor. Uso: post-check.sh <dominio>
# Con RENTRADAR_SSH (destino) mira además las escuchas del servidor y el estado de las tareas;
# RENTRADAR_SSH_OPTS lleva las opciones de SSH (por ejemplo -i <clave>)
set -u

host=${1:?uso: post-check.sh <dominio>}
ssh_target=${RENTRADAR_SSH:-}
# Ninguno de estos puertos debe responder desde fuera
closed_ports="5432 6379 8000 8001 8081"
# Cerca de la fecha de caducidad el certificado ya se habría renovado
certificate_margin_seconds=1209600
# Una zona de València, donde el catálogo de demostración tiene fotos
zone="south=39.40&west=-0.45&north=39.55&east=-0.30"

failures=""
check() {
  label=$1
  shift
  if "$@"; then
    echo "OK    $label"
  else
    echo "FALLA $label"
    failures="$failures
  - $label"
  fi
}

code_of() {
  curl -s -o /dev/null -w '%{http_code}' --max-time 15 "$@"
}

answers() {
  [ "$(code_of "$2")" = "$1" ]
}

does_not_answer_200() {
  [ "$(code_of "$@")" != 200 ]
}

redirects_to() {
  # $1 destino esperado, $2 dirección pedida
  [ "$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' --max-time 15 "$2")" = "301 $1" ]
}

# El primer bien de la lista con foto y la dirección de su miniatura
photo_path() {
  curl -s --max-time 15 "https://$host/api/v1/public/assets/?$zone" | python3 -I -c '
import json, sys
for item in json.load(sys.stdin)["results"]:
    if item.get("photo_id"):
        print("/api/v1/public/assets/%s/photos/%s/thumb/" % (item["public_id"], item["photo_id"]))
        break
'
}

a_photo_answers() {
  path=$(photo_path) && [ -n "$path" ] && answers 200 "https://$host$path"
}

port_is_closed() {
  ! nc -z -w 3 "$host" "$1" > /dev/null 2>&1
}

certificate_is_valid() {
  echo | openssl s_client -connect "$host:443" -servername "$host" 2> /dev/null | openssl x509 -noout -checkend "$certificate_margin_seconds" > /dev/null
}

# Con la ruta tal cual, sin que curl la normalice: así llegan los rodeos que se prueban
detour_misses_the_panel() {
  does_not_answer_200 --path-as-is "https://$host$1"
}

remote() {
  # shellcheck disable=SC2086
  ssh ${RENTRADAR_SSH_OPTS:-} "$ssh_target" "$@"
}

check "https://$host/ responde 200" answers 200 "https://$host/"
check "/map responde 200" answers 200 "https://$host/map"
check "/privacy responde 200" answers 200 "https://$host/privacy"
check "/legal responde 200" answers 200 "https://$host/legal"
check "la lista pública de bienes responde 200" answers 200 "https://$host/api/v1/public/assets/?$zone"
check "una foto responde 200" a_photo_answers
check "/backoffice/ no responde 200" does_not_answer_200 "https://$host/backoffice/"
check "rodeo /api/../backoffice/ no llega al panel" detour_misses_the_panel "/api/../backoffice/login/"
check "rodeo /%62ackoffice/ no llega al panel" detour_misses_the_panel "/%62ackoffice/login/"
check "rodeo /api/v1/..%2f..%2fbackoffice/ no llega al panel" detour_misses_the_panel "/api/v1/..%2f..%2fbackoffice/login/"
check "http:// redirige a https://" redirects_to "https://$host/" "http://$host/"
check "www redirige al dominio sin www" redirects_to "https://$host/" "https://www.$host/"
for port in $closed_ports; do
  check "el puerto $port no responde desde fuera" port_is_closed "$port"
done
check "el certificado dura más de 14 días" certificate_is_valid

if [ -n "$ssh_target" ]; then
  # Escuchas del servidor que no son del bucle local ni las tres abiertas
  listening=$(remote "ss -ltnH" 2> /dev/null | awk '{print $4}' | grep -vE '^(127\.|\[::1\])' | sed 's/.*://' | sort -un | grep -vxE '22|80|443' || true)
  if [ -n "$listening" ]; then
    for port in $listening; do
      check "el servidor escucha en público en el puerto $port" false
    done
  else
    echo "OK    el servidor no escucha en público fuera de 22, 80 y 443"
  fi
  tasks=$(remote 'for f in /var/lib/rentradar-jobs/*.status; do [ -e "$f" ] && printf "%s %s\n" "$(basename "$f" .status)" "$(cat "$f")"; done' 2> /dev/null || true)
  failed_tasks=$(printf '%s\n' "$tasks" | awk '$2 == "fail" {print $1}')
  if [ -n "$failed_tasks" ]; then
    for task in $failed_tasks; do
      check "la última ejecución de la tarea $task" false
    done
  else
    echo "OK    la última ejecución de cada tarea programada"
  fi
fi

if [ -n "$failures" ]; then
  printf 'Comprobación posterior fallida:%s\n' "$failures"
  exit 1
fi
echo "Comprobación posterior correcta."
