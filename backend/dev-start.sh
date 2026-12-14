#!/bin/sh
# Dos procesos en un contenedor: la API en el 8000 y el canal en tiempo real en el 8001
set -u

python manage.py runserver 0.0.0.0:8000 &
api=$!
uvicorn config.realtime_asgi:application --host 0.0.0.0 --port 8001 \
    --ws websockets-sansio --ws-max-size 1024 --ws-ping-interval 20 --ws-ping-timeout 20 \
    --no-proxy-headers --no-server-header --lifespan off --reload &
realtime=$!

stopping=0
trap 'stopping=1' TERM INT

# dash no tiene «wait -n»: se sondea cada segundo si siguen vivos
while [ "$stopping" -eq 0 ] && kill -0 "$api" 2>/dev/null && kill -0 "$realtime" 2>/dev/null; do
    sleep 1
done

kill "$api" "$realtime" 2>/dev/null
wait "$api" "$realtime" 2>/dev/null

# Una parada pedida sale bien; si murió uno solo, el contenedor cae para que se vea
[ "$stopping" -eq 1 ]
