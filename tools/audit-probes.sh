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
#   hidden      (con cuentas) ficha y fotos públicas del bien de prueba frente a un identificador inexistente
#   owned       (con cuentas) recursos ajenos: conversación, mensajes, lectura y fotos de un bien, con A, B, C y anónimo
#   limits      (con cuentas) límites de la cuenta A: lecturas y envíos de mensajes
#   session-closed  (con cuentas) la cookie de una sesión cerrada con logout ya no vale
#   session-save    (con cuentas) entra con C y guarda su cookie en PROBE_KEEP (un fichero fuera del repositorio)
#   session-check   usa la cookie guardada, ya borrada la cuenta de C: debe dar 401 en toda ruta que exige sesión
# Con cuentas: A_EMAIL, A_PASSWORD, B_EMAIL, B_PASSWORD, C_EMAIL, C_PASSWORD, ASSET_ID, PHOTO_ID y PROBE_PHOTO_FILE en el entorno
# Cada línea es OK o DIFIERE, la medida, lo esperado y lo obtenido
# Topes: 200 peticiones por sonda y 61 segundos de espera entre pruebas del mismo contador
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
  asset=$(fetch "$base/" | grep -o '/assets/[^"]*\.js' | head -n 1)
  if [ -n "$asset" ]; then headers_of "fichero real $asset (200)" "$base$asset"; else row "fichero real de /assets/" "encontrado" "no-encontrado"; fi
  headers_of "registro cerrado (503)" "$api/auth/register/"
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
  i=0
  while [ "$i" -lt "$total" ]; do
    printf 'url = "%s"\noutput = "/dev/null"\n' "$url" >> "$work/args"
    i=$((i + 1))
  done
  # shellcheck disable=SC2086
  began=$(date +%s.%N)
  curl -s -g --max-time 120 ${PROBE_CURL_OPTS:-} -X "$method" "$@" -w '%{http_code} %{content_type}\n' -K "$work/args" > "$work/codes"
  ended=$(date +%s.%N)
  first=$(grep -n '^429 ' "$work/codes" | head -n 1 | cut -d: -f1)
  first=${first:-ninguno}
  count=$(grep -c '^429 ' "$work/codes")
  answered=$(grep -c '^[0-9][0-9][0-9] ' "$work/codes")
  speed=$(awk -v n="$answered" -v a="$began" -v b="$ended" 'BEGIN {printf "%.1f", n / (b - a)}')
  giver=$(grep '^429 ' "$work/codes" | head -n 1 | cut -d' ' -f2)
}

probe_api_burst() {
  burst GET "$api/auth/session/" 200
  echo "# $answered respuestas a $speed peticiones por segundo: 429 en $count, el primero en la peticion $first (tipo $giver)"
  # El límite es una media de 15 por segundo más 100 de ráfaga: por debajo de esa velocidad no hay 429 que esperar
  if [ "$first" = ninguno ]; then
    echo "SIN-DATO ruta de sesion: sin 429 a $speed peticiones por segundo (hace falta superar 15 para llegar al limite)"
  elif [ "$first" -ge 101 ] && [ "$first" -le 140 ]; then
    row "primer 429 de la ruta de sesion (sin limite propio)" entre-101-y-140 entre-101-y-140
  else
    row "primer 429 de la ruta de sesion (sin limite propio)" entre-101-y-140 "$first"
  fi
}

probe_uploads() {
  burst POST "$api/assets/$nil/photos/" 40 -H 'Content-Type: application/json' -d '{}'
  echo "# $answered respuestas a $speed peticiones por segundo: 429 en $count, el primero en la peticion $first (tipo $giver)"
  if [ "$first" = ninguno ]; then
    echo "SIN-DATO subida de fotos: sin 429 a $speed peticiones por segundo (hace falta superar 0,5 para llegar al limite)"
  elif [ "$first" -ge 17 ] && [ "$first" -le 30 ]; then
    row "primer 429 de la subida de fotos" entre-17-y-30 entre-17-y-30
  else
    row "primer 429 de la subida de fotos" entre-17-y-30 "$first"
  fi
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

req() {
  # cuenta (A, B, C o anon), método, ruta y el resto de argumentos de curl: deja el código en status y el cuerpo en out
  who=$1
  method=$2
  path=$3
  shift 3
  if [ "$who" = anon ]; then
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
  row "B entra" 200 "$login_status"
  req B POST "assets/$ASSET_ID/photos/" -F "file=@$PROBE_PHOTO_FILE" -F crop_left=0 -F crop_top=0 -F crop_width=800 -F crop_height=600
  row "B sube la foto de su bien" 201 "$status"
  echo "# PHOTO_ID=$(grep -o '"id":"[^"]*"' "$work/out" | head -n 1 | cut -d'"' -f4)"
}

probe_hidden() {
  : "${ASSET_ID:?falta ASSET_ID}" "${PHOTO_ID:?falta PHOTO_ID}"
  state=${PROBE_STATE:-pausado}
  same_as_missing "ficha publica del bien ($state)" 404 anon GET "public/assets/$ASSET_ID/" "public/assets/$nil/"
  for size in large thumb; do
    same_as_missing "foto $size del bien ($state)" 404 anon GET "public/assets/$ASSET_ID/photos/$PHOTO_ID/$size/" "public/assets/$nil/photos/$nil/$size/"
  done
}

id_of() {
  # Primer identificador del cuerpo guardado en out
  grep -o '"id":"[^"]*"' "$work/out" | head -n 1 | cut -d'"' -f4
}

probe_owned() {
  : "${ASSET_ID:?falta ASSET_ID}" "${PHOTO_ID:?falta PHOTO_ID}" "${PROBE_PHOTO_FILE:?falta PROBE_PHOTO_FILE}"
  for who in A B C; do
    login_as "$who"
    row "$who entra" 200 "$login_status"
  done
  req A POST conversations/ -H "$json" -d "{\"asset_id\":\"$ASSET_ID\"}"
  # Si ya existía (otra pasada), la respuesta es 200 y vale lo mismo
  row "A abre una conversacion sobre el bien de B" 201 "$([ "$status" = 200 ] && echo 201 || echo "$status")"
  conv=$(id_of)
  req A POST "conversations/$conv/messages/" -H "$json" -d '{"client_id":"00000000-0000-4000-8000-0000000000a1","text":"mensaje de prueba 034"}'
  row "A envia un mensaje" 201 "$([ "$status" = 200 ] && echo 201 || echo "$status")"
  # Lo que ven A y B antes de que C lo intente todo
  req A GET "conversations/$conv/"
  cp "$work/out" "$work/before-conv"
  req B GET "conversations/$conv/messages/"
  row "B (la otra parte) lee los mensajes" 200 "$status"
  cp "$work/out" "$work/before-messages"
  req B GET me/assets/
  cp "$work/out" "$work/before-assets"
  req B GET me/profile/
  cp "$work/out" "$work/before-profile"
  missing_conv="$nil"
  for who in C anon; do
    # Sin sesión una lectura da 401 y una escritura sin la cabecera de protección da 403 antes de mirar la sesión
    if [ "$who" = anon ]; then wanted=401; wanted_write=403; else wanted=404; wanted_write=404; fi
    same_as_missing "$who: GET conversacion ajena" $wanted "$who" GET "conversations/$conv/" "conversations/$missing_conv/"
    same_as_missing "$who: GET mensajes de conversacion ajena" $wanted "$who" GET "conversations/$conv/messages/" "conversations/$missing_conv/messages/"
    same_as_missing "$who: POST mensaje en conversacion ajena" $wanted_write "$who" POST "conversations/$conv/messages/" "conversations/$missing_conv/messages/" \
      -H "$json" -d '{"client_id":"00000000-0000-4000-8000-0000000000c1","text":"intruso"}'
    same_as_missing "$who: POST lectura de conversacion ajena" $wanted_write "$who" POST "conversations/$conv/read/" "conversations/$missing_conv/read/" -H "$json" -d '{}'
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
  row "anonimo: subir una foto (sin la cabecera de proteccion)" 403 "$status"
  req A POST "assets/$nil/photos/" -F "file=@$PROBE_PHOTO_FILE" -F crop_left=0 -F crop_top=0 -F crop_width=800 -F crop_height=600
  row "A: subir una foto a un bien inexistente" 404 "$status"
  # El perfil y los datos propios: lo de una cuenta no se lee ni se cambia desde otra
  req A GET me/profile/
  row "el perfil de A no contiene el correo de B" no "$(grep -qF "$B_EMAIL" "$work/out" && echo si || echo no)"
  req A PUT me/profile/ -H "$json" -d '{"display_name":"Prueba A"}'
  echo "# A modifica su perfil: $status"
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
  req B GET me/profile/
  cmp -s "$work/out" "$work/before-profile" && same=identico || same=distinto
  row "el perfil de B no cambio" identico "$same"
  echo "# CONV_ID=$conv"
}

probe_limits() {
  : "${CONV_ID:?falta CONV_ID}"
  login_as A
  row "A entra" 200 "$login_status"
  echo "# espera de $pause s para que se vacien los contadores de A"
  sleep "$pause"
  first=ninguno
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
  login_as B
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
  for path in me/assets/ me/profile/ conversations/ "conversations/$nil/" "conversations/$nil/messages/" me/unread-conversations/; do
    req "$who" GET "$path"
    row "$label: GET $path" 401 "$status"
  done
  for spec in "POST conversations/" "POST conversations/$nil/messages/" "POST conversations/$nil/read/" "PUT me/profile/" \
    "POST assets/$nil/photos/" "DELETE assets/$nil/photos/$nil/"; do
    req "$who" "${spec%% *}" "${spec#* }" -H "$json" -d '{}'
    row "$label: ${spec%% *} ${spec#* }" 401 "$status"
  done
}

probe_session_closed() {
  login_as A
  row "A entra" 200 "$login_status"
  req A GET me/assets/
  row "con la sesion abierta, GET me/assets/" 200 "$status"
  req A POST auth/logout/ -H "$json" -d '{}'
  row "A cierra la sesion" 204 "$status"
  label="sesion cerrada"
  protected_routes A
}

probe_session_save() {
  : "${PROBE_KEEP:?falta PROBE_KEEP}"
  login_as C
  row "C entra" 200 "$login_status"
  cp "$work/jar-C" "$PROBE_KEEP"
  req C GET me/assets/
  row "con la sesion abierta, GET me/assets/" 200 "$status"
}

probe_session_check() {
  : "${PROBE_KEEP:?falta PROBE_KEEP}"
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
