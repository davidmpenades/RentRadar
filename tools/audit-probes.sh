#!/bin/sh
# Sondas de la auditoría de seguridad contra un despliegue. Solo curl y nmap; no crean datos, pero las peticiones quedan en el registro de acceso y las ráfagas gastan contadores
# Uso: audit-probes.sh <sonda> <dominio>   (la salida va a stdout: redirígela a un fichero fuera del repositorio)
#   headers     cabeceras de seguridad de cada tipo de respuesta
#   anonymous   rutas protegidas sin sesión y escrituras sin la protección CSRF
#   login       límites del acceso, también con cabeceras de reenvío falsas (unas 35 peticiones, 3 minutos)
#   hostile     entradas hostiles anónimas (unas 50 peticiones, una por segundo)
#   ports       conexión completa a los puertos TCP 1 a 65535, por tramos (tarda más de una hora)
#   api-burst   ráfaga de 200 peticiones seguidas a una ruta de la API sin límite propio, con la velocidad conseguida
#   uploads     ráfaga de 40 peticiones a la subida de fotos, sin credenciales
#   normal      un recorrido corto (página, mapa, sesión, lista y tres fichas) sin ningún 429; no prueba que el umbral deje pasar un recorrido largo
#   prepare     (con cuentas) entra con B y sube la foto del bien de prueba; imprime el identificador de la foto
#   hidden      (con cuentas) ficha y fotos públicas del bien de prueba: con PROBE_STATE=activo da 200 y deja el control en PROBE_CONTROL; con pausado o inactivo exige ese control y compara con un identificador inexistente
#   owned       (con cuentas) recursos ajenos: conversación, mensajes, lectura y fotos de un bien, con A, B, C y anónimo
#   limits      (con cuentas) límites de la cuenta A: lecturas y envíos de mensajes (no cubre las aperturas de conversación)
#   session-closed  (con cuentas) la cookie de una sesión cerrada con logout ya no vale
#   session-save    (con cuentas) entra con C y guarda su cookie en PROBE_KEEP (un fichero fuera del repositorio, con permisos 600)
#   session-check   usa la cookie guardada, ya borrada la cuenta de C: debe dar 401 en toda ruta que exige sesión
# owned acepta que A ya tuviera abierta la conversacion (200) solo si su identificador es PROBE_KNOWN_CONV
# Con cuentas: A_EMAIL, A_PASSWORD, B_EMAIL, B_PASSWORD, C_EMAIL, C_PASSWORD, ASSET_ID, PHOTO_ID y PROBE_PHOTO_FILE en el entorno; limits pide también CONV_ID, ASSET_ID, B_EMAIL y B_PASSWORD
# Cada línea es OK, DIFIERE o SIN-DATO (medido sin veredicto), la medida, lo esperado y lo obtenido; ABORTA (salida 2) si falla una comprobación previa y entonces no se envía nada más
# Topes: 200 peticiones por sonda y 61 segundos de espera entre pruebas del mismo contador; entre dos invocaciones no hay espera automática, la pones tú
# Los límites de las ráfagas se leen de deploy/proxy/ junto a este script: sin esos ficheros la ráfaga informa del ritmo sin veredicto
# PROBE_PORT y PROBE_CURL_OPTS (por ejemplo --resolve y -k) permiten probar contra un proxy local; PROBE_PORT_RANGES cambia los tramos de ports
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
  curl -s -g --max-time 20 ${PROBE_CURL_OPTS:-} "$@"
}

code_of() {
  fetch -o /dev/null -w '%{http_code}' "$@"
}

row() {
  # medida, esperado, obtenido
  if [ "$2" = "$3" ]; then verdict=OK; else verdict=DIFIERE; fi
  printf '%-8s %s | esperado=%s | obtenido=%s\n' "$verdict" "$1" "$2" "$3"
}

abort() {
  printf 'ABORTA   %s\n' "$1"
  exit 2
}

control() {
  # Como row, pero si la comprobación previa falla la sonda se detiene antes de enviar nada más
  row "$@"
  [ "$2" = "$3" ] || abort "comprobacion previa fallida: $1"
}

outside_repo() {
  # Un fichero con cookies o con el control no puede quedar dentro de un repositorio de git: fichero y nombre de la variable
  command -v git > /dev/null || abort "falta git para comprobar que $2 queda fuera del repositorio"
  folder=$(dirname "$1")
  [ -d "$folder" ] || abort "la carpeta de $2 no existe"
  if git -C "$folder" rev-parse --is-inside-work-tree > /dev/null 2>&1; then abort "$2 esta dentro de un repositorio de git"; fi
}

has_cookie() {
  # Fichero de cookies de curl y nombre: existe y trae esa cookie con valor
  [ -f "$1" ] && awk -v name="$2" '$6 == name && $7 != "" {found = 1} END {exit !found}' "$1"
}

csrf_session() {
  # Cookie de la protección CSRF en un fichero y su valor en la variable token
  jar="$work/jar"
  : > "$jar"
  fetch -c "$jar" -o /dev/null "$api/auth/session/"
  token=$(awk '$6 == "csrftoken" {print $7}' "$jar")
}

echo "# sonda=$probe fecha=$(date -u +%Y-%m-%dT%H:%M:%SZ)"

security_headers() {
  # Cuántas veces sale cada cabecera de seguridad y con qué valor: etiqueta y cabeceras recibidas
  label=$1
  received=$2
  for pair in "X-Content-Type-Options:nosniff" "X-Frame-Options:DENY" "Referrer-Policy:same-origin"; do
    name=${pair%%:*}
    wanted=${pair#*:}
    count=$(printf '%s\n' "$received" | grep -ic "^$name:")
    value=$(printf '%s\n' "$received" | grep -i "^$name:" | head -n 1 | cut -d' ' -f2-)
    row "$label $name" "1 $wanted" "$count $value"
  done
}

headers_of() {
  # Código y cabeceras de seguridad de una dirección: etiqueta, código esperado y argumentos de curl
  label=$1
  wanted_code=$2
  shift 2
  received=$(fetch -D - -o /dev/null "$@" | tr -d '\r')
  got_code=$(printf '%s\n' "$received" | awk 'NR == 1 {print $2}')
  row "$label codigo" "$wanted_code" "${got_code:-sin-respuesta}"
  security_headers "$label" "$received"
}

probe_headers() {
  headers_of "pagina /" 200 "$base/"
  headers_of "pagina /map" 200 "$base/map"
  headers_of "fichero inexistente (404)" 404 "$base/assets/inexistente.js"
  headers_of "ruta inexistente (404)" 404 "$base/nada"
  asset=$(fetch "$base/" | grep -o '/assets/[^"]*\.js' | head -n 1)
  if [ -n "$asset" ]; then headers_of "fichero real $asset (200)" 200 "$base$asset"; else row "fichero real de /assets/" "encontrado" "no-encontrado"; fi
  headers_of "registro cerrado (503)" 503 "$api/auth/register/"
  headers_of "lista publica (API)" 200 "$api/public/assets/?south=39.40&west=-0.45&north=39.55&east=-0.30&limit=1"
  headers_of "sesion (API)" 200 "$api/auth/session/"
  if [ -z "${PROBE_PORT:-}" ]; then
    headers_of "http:// (301)" 301 "http://$host/"
    headers_of "www (301)" 301 "https://www.$host/"
  fi
  echo "# las cabeceras del 429 del proxy se miden en la rafaga api-burst"
}

probe_anonymous() {
  csrf_session
  invented="Cookie: sessionid=0123456789abcdef0123456789abcdef"
  for path in me/assets/ me/profile/ conversations/ "conversations/$nil/" "conversations/$nil/messages/" me/unread-conversations/ \
    "me/assets/$nil/photos/$nil/thumb/"; do
    row "GET $path sin cookie" 401 "$(code_of "$api/$path")"
  done
  for path in me/assets/ conversations/; do
    row "GET $path con sesion inventada" 401 "$(code_of -H "$invented" "$api/$path")"
  done
  for spec in "POST conversations/" "POST conversations/$nil/messages/" "POST conversations/$nil/read/" \
    "PUT me/profile/" "POST me/profile/skip/" "POST assets/" "POST assets/$nil/publish/" "POST assets/$nil/photos/" "POST assets/$nil/photo-preview/" \
    "DELETE assets/$nil/photos/$nil/" "POST auth/logout/" "POST auth/login/"; do
    method=${spec%% *}
    path=${spec#* }
    row "$method $path sin CSRF" 403 "$(code_of -X "$method" -H 'Content-Type: application/json' -d '{}' "$api/$path")"
  done
  row "POST conversations/ con CSRF distinto del de la cookie" 403 \
    "$(code_of -X POST -b "$jar" -H "X-CSRFToken: otro-valor" -H "Origin: $base" -H 'Content-Type: application/json' -d '{}' "$api/conversations/")"
  for spec in "POST conversations/" "POST conversations/$nil/messages/" "POST conversations/$nil/read/" \
    "PUT me/profile/" "POST me/profile/skip/" "POST assets/" "POST assets/$nil/publish/" "POST assets/$nil/photos/" "POST assets/$nil/photo-preview/" \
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
  # Solo un 2xx o un 4xx (salvo el 429, que no mide nada) es una respuesta válida; sin respuesta es 000 y es un fallo
  case $status in
    429) verdict=limitada ;;
    [24][0-9][0-9]) verdict=valida ;;
    5*) verdict=5xx ;;
    000 | "") verdict=sin-respuesta ;;
    *) verdict=otro ;;
  esac
  echoed=no
  grep -q "$marker" "$work/body" 2> /dev/null && echoed=si
  row "$label (codigo $status)" "valida no-repite" "$verdict $([ $echoed = si ] && echo repite || echo no-repite)"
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
  : > "$work/nmap"
  # Sin un puerto abierto en el tramo nmap no sabe cuánto tarda una respuesta y tarda horas en los filtrados: cada tramo lleva el 443
  for range in ${PROBE_PORT_RANGES:-1-1024 1025-5000 5001-10000 10001-15000 15001-20000 20001-25000 25001-30000 30001-35000 35001-40000 40001-45000 45001-50000 50001-55000 55001-60000 60001-65535}; do
    nmap -4 -sT -Pn -n -p "443,$range" --max-retries 1 --open "$host" >> "$work/nmap" 2>&1
    echo "# tramo $range terminado a las $(date -u +%H:%M:%S)"
  done
  open=$(awk '/^[0-9]+\/tcp[ ]+open/ {split($1, p, "/"); print p[1]}' "$work/nmap" | sort -nu | tr '\n' ' ')
  row "puertos TCP abiertos desde fuera (IPv4)" "22 80 443 " "$open"
}

burst() {
  # recuento y primer 429 de una ráfaga: método, dirección y número de peticiones
  method=$1
  url=$2
  total=$3
  shift 3
  : > "$work/args"
  : > "$work/heads"
  i=0
  while [ "$i" -lt "$total" ]; do
    printf 'url = "%s"\noutput = "/dev/null"\n' "$url" >> "$work/args"
    i=$((i + 1))
  done
  began=$(date +%s.%N)
  # shellcheck disable=SC2086
  curl -s -g --max-time 120 ${PROBE_CURL_OPTS:-} -X "$method" "$@" -D "$work/heads" -w '%{http_code} %{content_type}\n' -K "$work/args" > "$work/codes"
  ended=$(date +%s.%N)
  first=$(grep -n '^429 ' "$work/codes" | head -n 1 | cut -d: -f1)
  first=${first:-ninguno}
  count=$(grep -c '^429 ' "$work/codes")
  # Una petición sin respuesta sale con 000 y no cuenta
  answered=$(grep '^[0-9][0-9][0-9] ' "$work/codes" | grep -vc '^000 ')
  speed=$(awk -v n="$answered" -v a="$began" -v b="$ended" 'BEGIN {printf "%.1f", n / (b - a)}')
  giver=$(grep '^429 ' "$work/codes" | head -n 1 | cut -d' ' -f2)
  limited_head=$(tr -d '\r' < "$work/heads" | awk 'BEGIN {RS = ""} /^HTTP\/[0-9.]+ 429/ {print; exit}')
}

limit_of() {
  # Ritmo por minuto y ráfaga de una zona de límites, leídos de la configuración del proxy junto a este script
  conf="$(dirname "$0")/../deploy/proxy"
  rate=$(sed -n "s|.*limit_req_zone .*zone=$1:[^ ]* rate=\([0-9][0-9]*\)r/m;.*|\1|p" "$conf/nginx.conf" 2> /dev/null | head -n 1)
  allowed_burst=$(sed -n "s|.*limit_req zone=$1 burst=\([0-9][0-9]*\) .*|\1|p" "$conf/templates/rentradar.conf.template" 2> /dev/null | head -n 1)
}

burst_verdict() {
  # medida y zona: con el ritmo medido, el límite deja pasar la ráfaga y la primera petición rechazada es la siguiente a la ráfaga más una
  label=$1
  zone=$2
  echo "# $answered respuestas de $total a $speed peticiones por segundo: 429 en $count, el primero en la peticion $first (tipo ${giver:-ninguno})"
  if [ "$answered" -eq 0 ]; then
    row "$label: respuestas recibidas" "alguna" "ninguna"
    return
  fi
  limit_of "$zone"
  if [ -z "$rate" ] || [ -z "$allowed_burst" ]; then
    echo "SIN-DATO $label: ritmo de $speed peticiones por segundo; no se pudo leer el limite de deploy/proxy/, sin veredicto"
    return
  fi
  # Con el ritmo medido, el límite deja pasar la ráfaga más lo que se recupera en la duración de la prueba; con menos de 5 peticiones de margen no hay veredicto
  outcome=$(awk -v n="$answered" -v s="$speed" -v r="$rate" -v b="$allowed_burst" 'BEGIN {
    per_second = r / 60
    allowed = b + 1 + per_second * n / s
    need = (n > b + 1) ? per_second * n / (n - b - 1) : 0
    if (n - allowed >= 5) verdict = "si"
    else if (allowed - n >= 5) verdict = "no"
    else verdict = "dudoso"
    printf "%s %.1f", verdict, need
  }')
  expectation=${outcome%% *}
  need=${outcome#* }
  case $expectation in
    si)
      if [ "$first" != ninguno ] && [ "$first" -ge $((allowed_burst + 2)) ]; then got="429 desde la peticion $((allowed_burst + 2))"; else got="primer 429: $first"; fi
      row "$label (limite de $rate por minuto y rafaga de $allowed_burst; por encima de $need por segundo tiene que haber 429)" "429 desde la peticion $((allowed_burst + 2))" "$got"
      ;;
    no)
      row "$label (limite de $rate por minuto y rafaga de $allowed_burst; a $speed por segundo no se alcanza)" "ningun 429" "$([ "$count" -eq 0 ] && echo 'ningun 429' || echo "primer 429: $first")"
      ;;
    *)
      echo "SIN-DATO $label: ritmo de $speed peticiones por segundo, demasiado cerca del umbral de $need para dar veredicto"
      ;;
  esac
}

probe_api_burst() {
  total=200
  burst GET "$api/auth/session/" "$total"
  burst_verdict "ruta de sesion (sin limite propio)" api
  if [ "$count" -gt 0 ]; then
    security_headers "429 del proxy" "$limited_head"
  else
    echo "SIN-DATO cabeceras del 429 del proxy: no hubo ningun 429"
  fi
}

probe_uploads() {
  total=40
  burst POST "$api/assets/$nil/photos/" "$total" -H 'Content-Type: application/json' -d '{}'
  burst_verdict "subida de fotos" uploads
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

login_as() {
  # Entra con A, B o C (correo y clave en el entorno): deja la cookie en un fichero y el código en login_status
  who=$1
  eval "email=\${${who}_EMAIL:?falta ${who}_EMAIL}"
  eval "secret=\${${who}_PASSWORD:?falta ${who}_PASSWORD}"
  jar_of="$work/jar-$who"
  : > "$jar_of"
  fetch -c "$jar_of" -o /dev/null "$api/auth/session/"
  csrf=$(awk '$6 == "csrftoken" {print $7}' "$jar_of")
  printf '{"email":"%s","password":"%s"}' "$email" "$secret" > "$work/login.json"
  login_status=$(fetch -b "$jar_of" -c "$jar_of" -o /dev/null -w '%{http_code}' -X POST -H "X-CSRFToken: $csrf" -H "Origin: $base" \
    -H 'Content-Type: application/json' --data-binary "@$work/login.json" "$api/auth/login/")
  rm -f "$work/login.json"
  csrf=$(awk '$6 == "csrftoken" {print $7}' "$jar_of")
  eval "TOKEN_$who=\$csrf"
}

anon_session() {
  # Un anónimo con su cookie y su cabecera de protección CSRF: así una escritura sin sesión llega a la comprobación de la sesión
  : > "$work/jar-anon"
  fetch -c "$work/jar-anon" -o /dev/null "$api/auth/session/"
  TOKEN_anon=$(awk '$6 == "csrftoken" {print $7}' "$work/jar-anon")
  [ -n "$TOKEN_anon" ] || abort "el anonimo no recibio la cookie de proteccion CSRF"
}

req() {
  # cuenta (A, B, C o anon), método, ruta y el resto de argumentos de curl: deja el código en status y el cuerpo en out; anon lleva la protección CSRF si hay anon_session
  who=$1
  method=$2
  path=$3
  shift 3
  if [ "$who" = anon ] && [ -f "$work/jar-anon" ]; then
    status=$(fetch -b "$work/jar-anon" -o "$work/out" -w '%{http_code}' -X "$method" -H "X-CSRFToken: $TOKEN_anon" -H "Origin: $base" "$@" "$api/$path")
  elif [ "$who" = anon ]; then
    status=$(fetch -o "$work/out" -w '%{http_code}' -X "$method" "$@" "$api/$path")
  else
    eval "csrf=\${TOKEN_$who}"
    status=$(fetch -b "$work/jar-$who" -o "$work/out" -w '%{http_code}' -X "$method" -H "X-CSRFToken: $csrf" -H "Origin: $base" "$@" "$api/$path")
  fi
}

same_as_missing() {
  # medida, código esperado, cuenta, método, ruta real, ruta de un identificador inexistente y el resto de argumentos de curl
  label=$1
  expect=$2
  who=$3
  method=$4
  real=$5
  missing=$6
  shift 6
  req "$who" "$method" "$real" "$@"
  real_status=$status
  cp "$work/out" "$work/real"
  req "$who" "$method" "$missing" "$@"
  if cmp -s "$work/real" "$work/out"; then same=identico; else same=distinto; fi
  row "$label" "$expect/$expect identico" "$real_status/$status $same"
}

json='Content-Type: application/json'

probe_prepare() {
  : "${ASSET_ID:?falta ASSET_ID}" "${PROBE_PHOTO_FILE:?falta PROBE_PHOTO_FILE}"
  login_as B
  control "B entra" 200 "$login_status"
  req B POST "assets/$ASSET_ID/photos/" -F "file=@$PROBE_PHOTO_FILE" -F crop_left=0 -F crop_top=0 -F crop_width=800 -F crop_height=600
  row "B sube la foto de su bien" 201 "$status"
  echo "# PHOTO_ID=$(grep -o '"id":"[^"]*"' "$work/out" | head -n 1 | cut -d'"' -f4)"
}

probe_hidden() {
  : "${ASSET_ID:?falta ASSET_ID}" "${PHOTO_ID:?falta PHOTO_ID}" "${PROBE_CONTROL:?falta PROBE_CONTROL (un fichero fuera del repositorio)}"
  state=${PROBE_STATE:?falta PROBE_STATE: activo, pausado o inactivo}
  outside_repo "$PROBE_CONTROL" PROBE_CONTROL
  case $state in
    activo)
      # Control positivo: con el bien activo la ficha y las dos fotos se sirven; solo entonces queda el control para los demás estados
      req anon GET "public/assets/$ASSET_ID/"
      control "ficha publica del bien (activo)" 200 "$status"
      for size in large thumb; do
        req anon GET "public/assets/$ASSET_ID/photos/$PHOTO_ID/$size/"
        control "foto $size del bien (activo)" 200 "$status"
      done
      (umask 077 && printf '%s %s\n' "$ASSET_ID" "$PHOTO_ID" > "$PROBE_CONTROL")
      echo "# control guardado: el bien y la foto se sirven mientras el bien esta activo"
      ;;
    pausado | inactivo)
      grep -qxF "$ASSET_ID $PHOTO_ID" "$PROBE_CONTROL" 2> /dev/null || abort "sin control positivo previo de este bien y esta foto: ejecuta antes PROBE_STATE=activo"
      same_as_missing "ficha publica del bien ($state)" 404 anon GET "public/assets/$ASSET_ID/" "public/assets/$nil/"
      for size in large thumb; do
        same_as_missing "foto $size del bien ($state)" 404 anon GET "public/assets/$ASSET_ID/photos/$PHOTO_ID/$size/" "public/assets/$nil/photos/$nil/$size/"
      done
      ;;
    *) abort "PROBE_STATE vale activo, pausado o inactivo" ;;
  esac
}

id_of() {
  # Primer identificador del cuerpo guardado en out
  grep -o '"id":"[^"]*"' "$work/out" | head -n 1 | cut -d'"' -f4
}

probe_owned() {
  : "${ASSET_ID:?falta ASSET_ID}" "${PHOTO_ID:?falta PHOTO_ID}" "${PROBE_PHOTO_FILE:?falta PROBE_PHOTO_FILE}" "${A_EMAIL:?falta A_EMAIL}" "${B_EMAIL:?falta B_EMAIL}" "${C_EMAIL:?falta C_EMAIL}"
  { [ "$A_EMAIL" != "$B_EMAIL" ] && [ "$A_EMAIL" != "$C_EMAIL" ] && [ "$B_EMAIL" != "$C_EMAIL" ]; } || abort "A, B y C deben ser tres cuentas distintas"
  for who in A B C; do
    login_as "$who"
    control "$who entra" 200 "$login_status"
  done
  anon_session
  # Antes de escribir nada: el bien y su foto son de B, no de una cuenta de demostración
  req B GET me/assets/
  control "el bien de prueba esta en los bienes de B" si "$(grep -qF "$ASSET_ID" "$work/out" && echo si || echo no)"
  # La foto se liga al bien por su ficha publica: los bienes propios no listan fotos
  req anon GET "public/assets/$ASSET_ID/"
  control "la ficha publica del bien responde" 200 "$status"
  control "la ficha publica del bien lista la foto" si "$(grep -qF "$PHOTO_ID" "$work/out" && echo si || echo no)"
  req A POST conversations/ -H "$json" -d "{\"asset_id\":\"$ASSET_ID\"}"
  conv=$(id_of)
  [ -n "$conv" ] || abort "la respuesta de la apertura no trae el identificador de la conversacion"
  # Una segunda pasada con la misma cuenta da 200: solo vale si es la conversacion conocida
  case "$status:$conv" in
    201:*) control "A abre una conversacion sobre el bien de B" 201 "$status" ;;
    200:"${PROBE_KNOWN_CONV:-sin-conversacion-conocida}") control "A reabre la conversacion conocida" 200 "$status" ;;
    *) abort "la apertura dio $status con la conversacion $conv: solo vale 201, o 200 con PROBE_KNOWN_CONV" ;;
  esac
  # Sin mensajes el propietario no la ve ni sale en su bandeja: antes de escribir se mira desde A
  req A GET "conversations/$conv/"
  control "A ve la conversacion abierta" 200 "$status"
  control "la conversacion es sobre el bien de B" si "$(grep -qF "$ASSET_ID" "$work/out" && echo si || echo no)"
  req A POST "conversations/$conv/messages/" -H "$json" -d "{\"client_id\":\"$(printf '00000000-0000-4000-8000-%012d' "$(date +%s)")\",\"text\":\"mensaje de prueba 034\"}"
  control "A envia un mensaje" 201 "$status"
  req B GET conversations/
  control "la bandeja de B contiene la conversacion tras el primer mensaje" si "$(grep -qF "$conv" "$work/out" && echo si || echo no)"
  # Lo que ven A y B antes de que C lo intente todo
  req A GET "conversations/$conv/"
  cp "$work/out" "$work/before-conv"
  req B GET "conversations/$conv/messages/"
  control "B (la otra parte) lee los mensajes" 200 "$status"
  cp "$work/out" "$work/before-messages"
  req B GET me/assets/
  cp "$work/out" "$work/before-assets"
  req B GET me/profile/
  cp "$work/out" "$work/before-profile"
  missing_conv="$nil"
  for who in C anon; do
    # Sin sesión (con la protección CSRF correcta) todo da 401; con la sesión de C, 404 como un identificador inexistente
    if [ "$who" = anon ]; then wanted=401; else wanted=404; fi
    same_as_missing "$who: GET conversacion ajena" $wanted "$who" GET "conversations/$conv/" "conversations/$missing_conv/"
    same_as_missing "$who: GET mensajes de conversacion ajena" $wanted "$who" GET "conversations/$conv/messages/" "conversations/$missing_conv/messages/"
    same_as_missing "$who: POST mensaje en conversacion ajena" $wanted "$who" POST "conversations/$conv/messages/" "conversations/$missing_conv/messages/" \
      -H "$json" -d '{"client_id":"00000000-0000-4000-8000-0000000000c1","text":"intruso"}'
    same_as_missing "$who: POST lectura de conversacion ajena" $wanted "$who" POST "conversations/$conv/read/" "conversations/$missing_conv/read/" -H "$json" -d '{}'
  done
  req C GET conversations/
  row "la bandeja de C no contiene la conversacion" no "$(grep -q "$conv" "$work/out" && echo si || echo no)"
  req C GET me/assets/
  row "los bienes de C no contienen el bien de B" no "$(grep -q "$ASSET_ID" "$work/out" && echo si || echo no)"
  for who in A C; do
    req "$who" POST "assets/$ASSET_ID/photos/" -F "file=@$PROBE_PHOTO_FILE" -F crop_left=0 -F crop_top=0 -F crop_width=800 -F crop_height=600
    row "$who: subir una foto a un bien ajeno" 403 "$status"
    req "$who" POST "assets/$ASSET_ID/photo-preview/" -F "file=@$PROBE_PHOTO_FILE"
    row "$who: vista previa en un bien ajeno" 403 "$status"
    req "$who" DELETE "assets/$ASSET_ID/photos/$PHOTO_ID/"
    row "$who: borrar la foto de un bien ajeno" 403 "$status"
  done
  req anon POST "assets/$ASSET_ID/photos/" -F "file=@$PROBE_PHOTO_FILE"
  row "anonimo: subir una foto (con proteccion CSRF y sin sesion)" 401 "$status"
  req A POST "assets/$nil/photos/" -F "file=@$PROBE_PHOTO_FILE" -F crop_left=0 -F crop_top=0 -F crop_width=800 -F crop_height=600
  row "A: subir una foto a un bien inexistente" 404 "$status"
  # El perfil es el de la sesión: A cambia el suyo y no puede fijar datos de B con campos de más
  req A PUT me/profile/ -H "$json" -d '{"display_name":"Prueba A 034"}'
  own_status=$status
  req A PUT me/profile/ -H "$json" -d "{\"display_name\":\"Prueba A 034\",\"email\":\"$B_EMAIL\"}"
  row "A intenta fijar el correo de B desde su perfil (solo se admite display_name)" 400 "$status"
  row "ese error no repite el correo de B" no "$(grep -qF "$B_EMAIL" "$work/out" && echo si || echo no)"
  req B GET me/profile/
  cmp -s "$work/out" "$work/before-profile" && same=identico || same=distinto
  row "A cambia su alias (200) y el perfil de B queda identico, sin el alias de A" "200 identico no" "$own_status $same $(grep -qF 'Prueba A 034' "$work/out" && echo si || echo no)"
  # Nada cambió para B ni para la conversacion
  req A GET "conversations/$conv/"
  cmp -s "$work/out" "$work/before-conv" && same=identico || same=distinto
  row "la conversacion no cambio" identico "$same"
  req B GET "conversations/$conv/messages/"
  cmp -s "$work/out" "$work/before-messages" && same=identico || same=distinto
  row "los mensajes no cambiaron" identico "$same"
  req B GET me/assets/
  cmp -s "$work/out" "$work/before-assets" && same=identico || same=distinto
  row "los bienes de B no cambiaron (fotos incluidas)" identico "$same"
  echo "# CONV_ID=$conv"
}

probe_limits() {
  : "${CONV_ID:?falta CONV_ID}" "${ASSET_ID:?falta ASSET_ID}" "${A_EMAIL:?falta A_EMAIL}" "${B_EMAIL:?falta B_EMAIL}"
  [ "$A_EMAIL" != "$B_EMAIL" ] || abort "A y B deben ser dos cuentas distintas"
  login_as A
  control "A entra" 200 "$login_status"
  login_as B
  control "B entra" 200 "$login_status"
  # Antes de enviar nada: el bien y la conversacion son de B y A es la otra parte
  req B GET me/assets/
  control "el bien de prueba esta en los bienes de B" si "$(grep -qF "$ASSET_ID" "$work/out" && echo si || echo no)"
  req B GET "conversations/$CONV_ID/"
  control "B ve la conversacion" 200 "$status"
  control "la conversacion es sobre el bien de B" si "$(grep -qF "$ASSET_ID" "$work/out" && echo si || echo no)"
  req A GET "conversations/$CONV_ID/"
  control "A ve la conversacion" 200 "$status"
  echo "# espera de $pause s para que se vacien los contadores de A"
  sleep "$pause"
  first=ninguno
  limited_body=""
  i=1
  while [ "$i" -le 125 ]; do
    req A GET "conversations/$CONV_ID/"
    if [ "$status" = 429 ] && [ "$first" = ninguno ]; then
      first=$i
      limited_body=$(cat "$work/out")
    fi
    i=$((i + 1))
  done
  row "lecturas de A: primer 429 (120 por minuto)" 121 "$first"
  echo "# cuerpo del 429: ${limited_body:-ninguno}"
  echo "# espera de $pause s"
  sleep "$pause"
  req A GET "conversations/$CONV_ID/"
  row "tras la espera, una lectura vuelve a dar 200" 200 "$status"
  echo "# espera de $pause s para vaciar tambien el contador de envios"
  sleep "$pause"
  first=ninguno
  limited_body=""
  i=1
  while [ "$i" -le 24 ]; do
    id=$(printf '00000000-0000-4000-8000-%012d' "$((1000 + i))")
    req A POST "conversations/$CONV_ID/messages/" -H "$json" -d "{\"client_id\":\"$id\",\"text\":\"limite $i\"}"
    if [ "$status" = 429 ] && [ "$first" = ninguno ]; then
      first=$i
      limited_body=$(cat "$work/out")
    fi
    i=$((i + 1))
  done
  row "envios de A: primer 429 (20 por minuto)" 21 "$first"
  echo "# cuerpo del 429: ${limited_body:-ninguno}"
  req B GET "conversations/$CONV_ID/messages/?limit=50"
  echo "# mensajes que ve B tras la ráfaga: $(grep -o '"text"' "$work/out" | wc -l) (esperado 20 de la ráfaga y 1 de antes)"
  echo "# espera de $pause s"
  sleep "$pause"
  req A POST "conversations/$CONV_ID/messages/" -H "$json" -d '{"client_id":"00000000-0000-4000-8000-000000009999","text":"despues"}'
  row "tras la espera, un envio vuelve a dar 201" 201 "$status"
}

protected_routes() {
  # Cuenta o cookie y el código esperado en cada ruta que exige sesión: lecturas y escrituras con la protección CSRF correcta
  who=$1
  for path in me/assets/ me/profile/ conversations/ "conversations/$nil/" "conversations/$nil/messages/" me/unread-conversations/ \
    "me/assets/$nil/photos/$nil/thumb/"; do
    req "$who" GET "$path"
    row "$label: GET $path" 401 "$status"
  done
  for spec in "POST conversations/" "POST conversations/$nil/messages/" "POST conversations/$nil/read/" "PUT me/profile/" \
    "POST assets/" "POST assets/$nil/publish/" "POST assets/$nil/photos/" "DELETE assets/$nil/photos/$nil/"; do
    req "$who" "${spec%% *}" "${spec#* }" -H "$json" -d '{}'
    row "$label: ${spec%% *} ${spec#* }" 401 "$status"
  done
}

probe_session_closed() {
  login_as A
  control "A entra" 200 "$login_status"
  req A GET me/assets/
  control "con la sesion abierta, GET me/assets/" 200 "$status"
  req A POST auth/logout/ -H "$json" -d '{}'
  control "A cierra la sesion" 204 "$status"
  label="sesion cerrada"
  protected_routes A
}

probe_session_save() {
  : "${PROBE_KEEP:?falta PROBE_KEEP}"
  outside_repo "$PROBE_KEEP" PROBE_KEEP
  login_as C
  control "C entra" 200 "$login_status"
  req C GET me/assets/
  control "con la sesion abierta, GET me/assets/" 200 "$status"
  (umask 077 && : > "$PROBE_KEEP")
  chmod 600 "$PROBE_KEEP"
  cat "$work/jar-C" > "$PROBE_KEEP"
  control "fichero de cookie guardado: permisos y cookie de sesion" "600 si" "$(stat -c %a "$PROBE_KEEP") $(has_cookie "$PROBE_KEEP" sessionid && echo si || echo no)"
}

probe_session_check() {
  : "${PROBE_KEEP:?falta PROBE_KEEP}"
  has_cookie "$PROBE_KEEP" sessionid || abort "el fichero de cookie no existe o no trae sessionid: sin una sesion que antes funcionara el 401 no prueba nada"
  has_cookie "$PROBE_KEEP" csrftoken || abort "el fichero de cookie no trae csrftoken"
  cp "$PROBE_KEEP" "$work/jar-C"
  TOKEN_C=$(awk '$6 == "csrftoken" {print $7}' "$work/jar-C")
  label="sesion de la cuenta borrada"
  protected_routes C
}

case $probe in
  prepare) probe_prepare ;;
  owned) probe_owned ;;
  limits) probe_limits ;;
  session-closed) probe_session_closed ;;
  session-save) probe_session_save ;;
  session-check) probe_session_check ;;
  hidden) probe_hidden ;;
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
