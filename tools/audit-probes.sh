#!/bin/sh
# Sondas de la auditoría de seguridad contra un despliegue. Solo curl y nmap; ninguna escribe nada en el servidor
# Uso: audit-probes.sh <sonda> <dominio>   (la salida va a stdout: redirígela a un fichero fuera del repositorio)
#   headers     cabeceras de seguridad de cada tipo de respuesta
#   anonymous   rutas protegidas sin sesión y escrituras sin la protección CSRF
#   login       límites del acceso, también con cabeceras de reenvío falsas (unas 35 peticiones, 3 minutos)
#   hostile     entradas hostiles anónimas (unas 50 peticiones, una por segundo)
#   ports       conexión completa a los puertos TCP 1 a 65535 (tarda)
#   api-burst   ráfaga de 200 peticiones a una ruta de la API sin límite propio
#   uploads     ráfaga de 40 peticiones a la subida de fotos, sin credenciales
#   normal      un recorrido normal (mapa, ficha, fotos) que no debe recibir ningún 429
# Cada línea es OK o DIFIERE, la medida, lo esperado y lo obtenido
# Topes: 200 peticiones por sonda y 61 segundos de espera entre pruebas del mismo contador
# PROBE_PORT y PROBE_CURL_OPTS (por ejemplo --resolve y -k) permiten probar contra un proxy local
set -u

probe=${1:?uso: audit-probes.sh <sonda> <dominio>}
host=${2:?uso: audit-probes.sh <sonda> <dominio>}
base="https://$host${PROBE_PORT:+:$PROBE_PORT}"
api="$base/api/v1"
nil=00000000-0000-4000-8000-000000000000
marker=AUD034M
pause=${PROBE_PAUSE:-61}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

fetch() {
  # shellcheck disable=SC2086
  curl -s --max-time 20 ${PROBE_CURL_OPTS:-} "$@"
}

code_of() {
  fetch -o /dev/null -w '%{http_code}' "$@"
}

row() {
  # medida, esperado, obtenido
  if [ "$2" = "$3" ]; then verdict=OK; else verdict=DIFIERE; fi
  printf '%-8s %s | esperado=%s | obtenido=%s\n' "$verdict" "$1" "$2" "$3"
}

csrf_session() {
  # Cookie de la protección CSRF en un fichero y su valor en la variable token
  jar="$work/jar"
  : > "$jar"
  fetch -c "$jar" -o /dev/null "$api/auth/session/"
  token=$(awk '$6 == "csrftoken" {print $7}' "$jar")
}

echo "# sonda=$probe fecha=$(date -u +%Y-%m-%dT%H:%M:%SZ)"

headers_of() {
  # Cabeceras de seguridad de una dirección: cuántas veces sale cada una y con qué valor
  label=$1
  shift
  received=$(fetch -D - -o /dev/null "$@" | tr -d '\r')
  for pair in "X-Content-Type-Options:nosniff" "X-Frame-Options:DENY" "Referrer-Policy:same-origin"; do
    name=${pair%%:*}
    wanted=${pair#*:}
    count=$(printf '%s\n' "$received" | grep -ic "^$name:")
    value=$(printf '%s\n' "$received" | grep -i "^$name:" | head -n 1 | cut -d' ' -f2-)
    row "$label $name" "1 $wanted" "$count $value"
  done
}

probe_headers() {
  headers_of "pagina /" "$base/"
  headers_of "pagina /map" "$base/map"
  headers_of "fichero inexistente (404)" "$base/assets/inexistente.js"
  headers_of "ruta inexistente (404)" "$base/nada"
  headers_of "lista publica (API)" "$api/public/assets/?south=39.40&west=-0.45&north=39.55&east=-0.30&limit=1"
  headers_of "sesion (API)" "$api/auth/session/"
  if [ -z "${PROBE_PORT:-}" ]; then
    headers_of "http:// (301)" "http://$host/"
    headers_of "www (301)" "https://www.$host/"
  fi
}

probe_anonymous() {
  csrf_session
  invented="Cookie: sessionid=0123456789abcdef0123456789abcdef"
  for path in me/assets/ me/profile/ conversations/ "conversations/$nil/" "conversations/$nil/messages/" me/unread-conversations/; do
    row "GET $path sin cookie" 401 "$(code_of "$api/$path")"
  done
  for path in me/assets/ conversations/; do
    row "GET $path con sesion inventada" 401 "$(code_of -H "$invented" "$api/$path")"
  done
  for spec in "POST conversations/" "POST conversations/$nil/messages/" "POST conversations/$nil/read/" \
    "PUT me/profile/" "POST me/profile/skip/" "POST assets/$nil/photos/" "POST assets/$nil/photo-preview/" \
    "DELETE assets/$nil/photos/$nil/" "POST auth/logout/" "POST auth/login/"; do
    method=${spec%% *}
    path=${spec#* }
    row "$method $path sin CSRF" 403 "$(code_of -X "$method" -H 'Content-Type: application/json' -d '{}' "$api/$path")"
  done
  row "POST conversations/ con CSRF distinto del de la cookie" 403 \
    "$(code_of -X POST -b "$jar" -H "X-CSRFToken: otro-valor" -H "Origin: $base" -H 'Content-Type: application/json' -d '{}' "$api/conversations/")"
  for spec in "POST conversations/" "POST conversations/$nil/messages/" "POST conversations/$nil/read/" \
    "PUT me/profile/" "POST me/profile/skip/" "POST assets/$nil/photos/" "POST assets/$nil/photo-preview/" \
    "DELETE assets/$nil/photos/$nil/"; do
    method=${spec%% *}
    path=${spec#* }
    row "$method $path con CSRF y sin sesion" 401 \
      "$(code_of -X "$method" -b "$jar" -H "X-CSRFToken: $token" -H "Origin: $base" -H 'Content-Type: application/json' -d '{}' "$api/$path")"
  done
  row "POST auth/logout/ con CSRF y sin sesion (sin efecto)" 204 \
    "$(code_of -X POST -b "$jar" -H "X-CSRFToken: $token" -H "Origin: $base" -H 'Content-Type: application/json' -d '{}' "$api/auth/logout/")"
}

login_attempt() {
  # Devuelve el código y, aparte, el tipo de contenido y el tiempo de espera de la respuesta
  email=$1
  shift
  fetch -b "$jar" -D "$work/head" -o "$work/body" -w '%{http_code}' -X POST \
    -H "X-CSRFToken: $token" -H "Origin: $base" -H 'Content-Type: application/json' "$@" \
    -d "{\"email\":\"$email\",\"password\":\"incorrecta-$marker\"}" "$api/auth/login/"
}

probe_login() {
  csrf_session
  codes=""
  i=0
  while [ "$i" -lt 7 ]; do
    codes="$codes $(login_attempt "audit034-pareja-$$@example.com")"
    i=$((i + 1))
  done
  row "7 intentos con la misma pareja direccion-correo (el sexto es el primer 429)" "400 400 400 400 400 429 429" "${codes# }"
  echo "# espera de $pause s para que se vacie el contador de la direccion"
  sleep "$pause"
  first=none
  kind=none
  retry=none
  i=1
  while [ "$i" -le 25 ]; do
    status=$(login_attempt "audit034-$i@example.com" -H "X-Forwarded-For: 203.0.113.$i")
    if [ "$status" = 429 ] && [ "$first" = none ]; then
      first=$i
      if grep -qi '^content-type: application/json' "$work/head"; then kind=aplicacion; else kind=proxy; fi
      retry=$(grep -i '^retry-after:' "$work/head" | tr -d '\r' | cut -d' ' -f2)
    fi
    i=$((i + 1))
  done
  row "primer 429 con una cabecera de reenvio distinta en cada peticion" 21 "$first"
  row "quien da ese 429" aplicacion "$kind"
  row "el 429 trae Retry-After" si "$([ "$retry" != none ] && [ -n "$retry" ] && echo si || echo no)"
  echo "# espera de $pause s para comprobar que vuelve a aceptar"
  sleep "$pause"
  row "tras la espera, un intento vuelve a dar 400" 400 "$(login_attempt "audit034-final@example.com")"
}

hostile_case() {
  # etiqueta, método, dirección y el resto de argumentos de curl; una por segundo para no gastar los límites
  label=$1
  method=$2
  url=$3
  shift 3
  status=$(fetch -o "$work/body" -w '%{http_code}' -X "$method" "$@" "$url")
  case $status in 5*) verdict=5xx ;; *) verdict=sin-5xx ;; esac
  echoed=no
  grep -q "$marker" "$work/body" 2> /dev/null && echoed=si
  row "$label (codigo $status)" "sin-5xx no-repite" "$verdict $([ $echoed = si ] && echo repite || echo no-repite)"
  sleep 1
}

hostile_login() {
  hostile_case "$1" POST "$api/auth/login/" -b "$jar" -H "X-CSRFToken: $token" -H "Origin: $base" -H 'Content-Type: application/json' -d "$2"
}

probe_hostile() {
  zone="south=39.40&west=-0.45&north=39.55&east=-0.30"
  list="$api/public/assets/?$zone"
  long=$(head -c 2000 /dev/zero | tr '\0' 'a')
  # Más de 1000 parámetros y menos de 4094 bytes (el tope de la línea de petición de gunicorn): que decida la aplicación
  many=$(i=0; while [ $i -lt 1100 ]; do printf 'a&'; i=$((i + 1)); done)
  hostile_case "lista q comilla" GET "$list&q=$marker%27"
  hostile_case "lista q OR 1=1" GET "$list&q=$marker%27%20OR%201%3D1--"
  hostile_case "lista q UNION" GET "$list&q=$marker%27%20UNION%20SELECT%20NULL--"
  hostile_case "lista q NUL" GET "$list&q=$marker%00"
  hostile_case "lista q U+202E" GET "$list&q=$marker%E2%80%AE"
  hostile_case "lista q U+2028" GET "$list&q=$marker%E2%80%A8"
  hostile_case "lista q comodines" GET "$list&q=%25%25_%5C"
  hostile_case "lista q de 2000 caracteres" GET "$list&q=$marker$long"
  hostile_case "lista q repetida" GET "$list&q=$marker&q=otro"
  hostile_case "lista q como matriz" GET "$list&q[]=$marker"
  hostile_case "lista categoria comilla" GET "$list&category=$marker%27"
  hostile_case "lista limit negativo" GET "$list&limit=-1"
  hostile_case "lista limit enorme" GET "$list&limit=99999999999999999999"
  hostile_case "lista limit exponente" GET "$list&limit=1e3"
  hostile_case "lista zona con nan" GET "$api/public/assets/?south=nan&west=-0.45&north=39.55&east=-0.30"
  hostile_case "lista zona con exponente" GET "$api/public/assets/?south=1e999&west=-0.45&north=39.55&east=-0.30"
  hostile_case "lista zona fuera de rango" GET "$api/public/assets/?south=-91&west=-0.45&north=39.55&east=-0.30"
  hostile_case "lista zona con comilla" GET "$api/public/assets/?south=$marker%27&west=-0.45&north=39.55&east=-0.30"
  hostile_case "lista con 1100 parametros" GET "$list&${many}z"
  hostile_case "municipios q comilla" GET "$api/public/municipalities/?q=$marker%27"
  hostile_case "municipios q OR 1=1" GET "$api/public/municipalities/?q=$marker%27%20OR%201%3D1--"
  hostile_case "municipios q NUL" GET "$api/public/municipalities/?q=$marker%00"
  hostile_case "municipios q de 70 caracteres" GET "$api/public/municipalities/?q=$marker$(head -c 70 /dev/zero | tr '\0' 'b')"
  hostile_case "municipios q U+202E" GET "$api/public/municipalities/?q=$marker%E2%80%AE"
  hostile_case "municipios q repetida" GET "$api/public/municipalities/?q=$marker&q=otro"
  hostile_case "ficha con comilla" GET "$api/public/assets/$marker%27/"
  hostile_case "ficha con NUL" GET "$api/public/assets/$marker%00/"
  hostile_case "ficha con ruta relativa" GET "$api/public/assets/../../auth/session/" --path-as-is
  hostile_case "ficha con identificador de 1000 caracteres" GET "$api/public/assets/$marker$(head -c 1000 /dev/zero | tr '\0' 'c')/"
  hostile_case "ficha con identificador en mayusculas" GET "$api/public/assets/00000000-0000-4000-8000-00000000000A/"
  hostile_case "foto con tamano comilla" GET "$api/public/assets/$nil/photos/$nil/$marker%27/"
  hostile_case "foto con tamano NUL" GET "$api/public/assets/$nil/photos/$nil/%00/"
  csrf_session
  hostile_login "acceso con JSON roto" "{$marker"
  hostile_login "acceso con una lista" "[\"$marker\"]"
  hostile_login "acceso con null" "null"
  hostile_login "acceso con correo de tipo numerico" "{\"email\":1,\"password\":\"$marker\"}"
  hostile_login "acceso con correo con NUL" "{\"email\":\"a\\u0000$marker@example.com\",\"password\":\"x\"}"
  hostile_login "acceso con contrasena de 5000 caracteres" "{\"email\":\"a@example.com\",\"password\":\"$(head -c 5000 /dev/zero | tr '\0' 'd')$marker\"}"
  hostile_case "acceso con tipo de contenido distinto" POST "$api/auth/login/" -b "$jar" -H "X-CSRFToken: $token" -H "Origin: $base" -H 'Content-Type: text/plain' -d "$marker"
  hostile_case "acceso con metodo no admitido" PATCH "$api/auth/login/" -b "$jar" -H "X-CSRFToken: $token" -H "Origin: $base" -H 'Content-Type: application/json' -d '{}'
}

probe_ports() {
  command -v nmap > /dev/null || { echo "Falta nmap"; exit 2; }
  echo "# inicio $(date -u +%H:%M:%S)"
  nmap -4 -sT -Pn -n -p 1-65535 --max-retries 1 --open "$host" > "$work/nmap" 2>&1
  echo "# fin $(date -u +%H:%M:%S)"
  open=$(awk '/^[0-9]+\/tcp[ ]+open/ {split($1, p, "/"); print p[1]}' "$work/nmap" | sort -n | tr '\n' ' ')
  row "puertos TCP abiertos desde fuera (IPv4)" "22 80 443 " "$open"
  grep -E '^(Nmap done|Host is)' "$work/nmap"
}

burst() {
  # recuento y primer 429 de una ráfaga: método, dirección y número de peticiones
  method=$1
  url=$2
  total=$3
  shift 3
  : > "$work/args"
  i=0
  while [ "$i" -lt "$total" ]; do
    printf 'url = "%s"\noutput = "/dev/null"\n' "$url" >> "$work/args"
    i=$((i + 1))
  done
  # shellcheck disable=SC2086
  curl -s --max-time 60 ${PROBE_CURL_OPTS:-} -X "$method" "$@" -w '%{http_code}\n' -K "$work/args" > "$work/codes"
  first=$(grep -n '^429$' "$work/codes" | head -n 1 | cut -d: -f1)
  first=${first:-ninguno}
  count=$(grep -c '^429$' "$work/codes")
}

probe_api_burst() {
  burst GET "$api/auth/session/" 200
  echo "# 200 peticiones: 429 en $count, el primero en la peticion $first"
  case $first in
    ninguno) obtained=ninguno ;;
    *) if [ "$first" -ge 101 ] && [ "$first" -le 140 ]; then obtained=entre-101-y-140; else obtained=$first; fi ;;
  esac
  row "primer 429 de la ruta de sesion (sin limite propio)" entre-101-y-140 "$obtained"
  body=$(fetch -o /dev/null -w '%{content_type}' "$api/auth/session/")
  echo "# tipo de contenido de la siguiente respuesta: $body"
}

probe_uploads() {
  burst POST "$api/assets/$nil/photos/" 40 -H 'Content-Type: application/json' -d '{}'
  echo "# 40 peticiones: 429 en $count, el primero en la peticion $first"
  case $first in
    ninguno) obtained=ninguno ;;
    *) if [ "$first" -ge 17 ] && [ "$first" -le 30 ]; then obtained=entre-17-y-30; else obtained=$first; fi ;;
  esac
  row "primer 429 de la subida de fotos" entre-17-y-30 "$obtained"
}

probe_normal() {
  zone="south=39.40&west=-0.45&north=39.55&east=-0.30"
  statuses="$(code_of "$base/") $(code_of "$base/map") $(code_of "$api/auth/session/")"
  list=$(fetch "$api/public/assets/?$zone")
  if printf '%s' "$list" | grep -q '"public_id"'; then statuses="$statuses lista"; else statuses="$statuses sin-bienes"; fi
  ids=$(printf '%s' "$list" | grep -o '"public_id":"[^"]*"' | head -n 3 | cut -d'"' -f4)
  for id in $ids; do
    statuses="$statuses $(code_of "$api/public/assets/$id/")"
  done
  row "pagina, mapa, sesion, lista y fichas sin ningun 429" "200 200 200 lista 200 200 200" "$statuses"
}

case $probe in
  headers) probe_headers ;;
  anonymous) probe_anonymous ;;
  login) probe_login ;;
  hostile) probe_hostile ;;
  ports) probe_ports ;;
  api-burst) probe_api_burst ;;
  uploads) probe_uploads ;;
  normal) probe_normal ;;
  *) echo "Sonda desconocida: $probe" >&2; exit 2 ;;
esac
