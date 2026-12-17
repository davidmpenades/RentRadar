# Plan 011 — Despliegue en producción
Spec: specs/011-deployment/spec.md (aprobada el 16-12-2026)

## Resumen
Un único servidor con Docker Compose de producción y seis servicios. El proxy (nginx oficial) es el único que escucha en internet. Las imágenes propias se construyen en el equipo a partir del commit y se envían por SSH. Los ajustes de producción quedan endurecidos: HTTPS, proxy de confianza, claves obligatorias, Redis con contraseña para los límites y el canal, y orígenes del canal separados del host del túnel. La demo es un catálogo de 30 anuncios cargado con un comando propio. `/privacy` gana el titular, el lugar de los datos y el plazo de las copias. Hay un script de despliegue con comprobación posterior y vuelta atrás, y tareas programadas en el cron del host.

- **Una dependencia nueva, aprobada expresamente:** gunicorn, con lock con hashes y solo ruedas; entra en `pin-check` y `python-audit`.
- **Sin migraciones y sin cambios de contrato de la API.** El registro cerrado lo resuelve el proxy (DP-6).
- **Variables nuevas, solo de producción** (`UNLISTED_VARIABLES`; `.env.example` no se toca): `REDIS_PASSWORD` y `DJANGO_HSTS_SECONDS`. `RESEND_API_KEY` pasa a ser obligatoria en producción.

Hechos del código comprobados para este plan:
- [cierto] Los límites usan dos alias de caché, ambos `LocMemCache`.
  - `login`: `LoginIpThrottle` y `LoginFailureLimit`.
  - `default`: todos los demás, que son `public_assets`, `public_asset_detail`, `own_assets` (`me/assets/`, 60/min; la spec no lo nombra), `public_photos`, `municipality_suggestions`, `register`, `display_name_saves` y `messaging_reads`.
  - `UserRateThrottle` fija `cache` al importar.
  - Los límites de envío de mensajes (20/min, 10 al día) y de subidas de fotos (30/h) viven en la BD.
- [cierto] Con gunicorn síncrono de un hilo, `DecodeSlots(2)` admite en la práctica una sola descodificación por proceso.
- [cierto] `config/asgi.py` solo lo citan `test_entrypoints.py`, `test_env_reader.py` y `docs/architecture.md`.
- [cierto] Solo `config/env.py` puede leer el entorno; un test lo vigila en todo `backend/`.
- [cierto] Las rutas que suben fotos son `POST assets/<id>/photos/` y `POST assets/<id>/photo-preview/`. `DELETE .../photos/<id>/` y el GET público también llevan `limits_request_body`, pero no necesitan cuerpo grande.
- [cierto] La entrada usa `login()` de Django, que guarda `last_login`. El texto de «Qué datos tratamos» lo incluye.
- [cierto] `delete_account` exige `actor_id`, que es una clave ajena a una cuenta existente.
- [cierto] `create_user` rechaza una contraseña vacía.
- [cierto] `DEMO_ASSETS` tiene 25 bienes y uno está pausado («Piscina infantil con toldo»).
- [cierto] `demoPhotoCredits.test.ts` fija 6 entradas, solo de Pexels; tras el cambio 1 quedan 2 (las de las fotos que siguen en el catálogo).
- [cierto] `LegalPages.test.ts` prohíbe enlaces y las palabras «RGPD», «Reglamento», «Ley» y «artículo» en `/privacy`.
- [cierto] `check-pins.sh` exige etiqueta y digest en cada `image:` de cualquier fichero `docker-compose*.yml`.
- [cierto] El pytest del contenedor solo ve `backend/` y el `.env.example` montado. vitest ya lee ficheros del backend con `?raw`.

## Arquitectura de producción
| Servicio | Imagen | Proceso | Redes | Puertos publicados | Volúmenes | Usuario | Límite inicial | Salud |
|---|---|---|---|---|---|---|---|---|
| proxy | `rentradar-proxy:<commit>` (nginx oficial por digest más la compilación) | nginx | edge (dirección fija IPv4 e IPv6) | 80, 443 y el túnel solo en el bucle local | certs (ro), acme, admin-static (ro), proxy-logs | el de la imagen | 128 MB | TCP 443 |
| api | `rentradar-backend:<commit>` (etapa `runtime`) | gunicorn sync, N workers de un hilo | data, edge | ninguno | photos-data, admin-static | 10001 | N × fórmula | TCP 8000 |
| realtime | `rentradar-backend:<commit>` | Uvicorn, un proceso | data, edge | ninguno | — | 10001 | 256 MB | TCP 8001 |
| db | postgis 18-3.6 por digest | postgres | data (`internal: true`) | ninguno | db-data | el de la imagen | 640 MB | `pg_isready` |
| redis | redis 8 por digest | `redis-server` con contraseña, sin persistencia, `maxmemory` 64 MB y `noeviction` | data | ninguno | — | redis | 128 MB | `redis-cli ping` con `REDISCLI_AUTH` |
| certbot | certbot oficial por digest, perfil `tools` | puntual | edge | solo en la primera emisión, el 80 | certs, acme | el de la imagen | — | — |

- Todos los servicios llevan `restart: unless-stopped`, registros `json-file` de 10 MB × 3, `cap_drop: ALL` (salvo lo que nginx y postgres necesiten), `no-new-privileges` y `PYTHONFAULTHANDLER=1` en api y realtime.
- `edge` tiene IPv6 propia para que Docker conserve la dirección del cliente IPv6 (DP-3).
- El código no se monta y no hay recarga.
- **En el servidor:**
  - `/opt/rentradar`: Compose, `bin/` y cron, propiedad de root.
  - `/etc/rentradar`: directorio 0700 con `app.env`, `db.env` y `redis.env` (secretos, 0600) y `compose.env` (no secretos: etiqueta, HSTS, registro abierto).
  - `/var/backups/rentradar` (0700): copias propias.
  - `/var/lib/rentradar-jobs`: estado de las tareas programadas.
- **Memoria (RNF-1).**
  - Límite de la API = N × (B + D) × 1,15, redondeado a 64 MB. B es el pico de memoria (VmHWM) de un worker tras calentar con datos y fotos reales. D es el pico de una descodificación medido en el servidor (referencia: 700 MB, de la 010). Los 1 355 MB solo aplican con hilos.
  - Total: API + 640 + 128 + 256 + 128 + H ≤ 0,9 × 4 096 MB. H es el sistema anfitrión medido con `free -m` y debe incluir un contenedor puntual.
  - N es el mayor entero que cumple el total, mínimo 1. Si con N = 1 no cabe, se sube de plan (C-1).
  - Valores iniciales: N = 2 y API = 2 048 MB.
  - **Cuándo se mide:**
    1. H, tras instalar Docker;
    2. en reposo, tras el primer arranque;
    3. B, tras el calentamiento (lista, 30 fichas y todas las fotos);
    4. D, en un contenedor puntual con el peor PNG RGBA generado allí mismo;
    5. dos descodificaciones a la vez bajo el límite de la API (OD-5), con `memory.events` `oom_kill` = 0;
    6. otra vez tras reiniciar.

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| backend/requirements.in, requirements.txt | M | gunicorn con hashes | RF-2 |
| backend/config/gunicorn.conf.py | C | sync, 1 hilo, N workers, sin registro de acceso, `max_requests`, `/dev/shm`; constantes, sin leer el entorno | RF-2, RNF-1, RNF-4 |
| backend/config/asgi.py | Borra | Sin entrada HTTP ASGI | RF-2 |
| backend/config/env.py | M | `REDIS_PASSWORD`, `RESEND_API_KEY` y `DJANGO_HSTS_SECONDS` obligatorias en producción, validadas y sin valores en los mensajes | RF-2, RF-4, RF-7, RNF-3 |
| backend/config/settings/base.py | M | Alias `messaging_reads` y `display_name` (LocMem propios); constructores de cachés y capa de canales con contraseña | RF-4 |
| backend/config/settings/production.py | M | Ajustes `SECURE_*`, HSTS, `NUM_PROXIES` 1 (copia del dict), hosts con el del túnel, orígenes del canal desde los hosts públicos, `CSRF_TRUSTED_ORIGINS`, `STATIC_ROOT`, Redis para cachés y canal, SMTP siempre, redacción con la contraseña de Redis, W005 y W021 silenciados | RF-3, RF-4, RF-7 |
| backend/apps/messaging/views.py, apps/users/throttling.py | M | La propiedad `cache` apunta al alias propio | RF-4 |
| backend/apps/users/services.py | M | `create_user_with_unusable_password` | RF-6 |
| backend/apps/assets/demo_catalog.py | C (M en el cambio 1: textos y fotos de dos entradas) | Diez ciudades con su centro, 30 entradas (25 reubicadas desde `DEMO_ASSETS` por título y 5 nuevas) y la lista de fotos | RF-6 |
| backend/apps/assets/management/commands/load_demo_catalog.py | C | Cuenta demo con contraseña inutilizable, 30 bienes con `create_asset`/`update_asset` y fotos desde una carpeta; idempotente; admitido en producción | RF-6 |
| backend/Dockerfile | M | Directorio de estáticos del panel, del UID 10001 y 0755 | RF-4 |
| backend/config/tests/*, apps/assets/tests/*, apps/users/tests/* | C/M | Ver «Estrategia de tests» | todos |
| deploy/docker-compose.prod.yml | C | Servicios, redes, volúmenes, límites, salud, registros, comando del canal | RF-1, RF-2 |
| deploy/proxy/Dockerfile | C | Dos etapas: Node por digest compila y nginx por digest sirve | RF-3, RF-5 |
| deploy/proxy/nginx.conf, deploy/proxy/templates/rentradar.conf.template | C | Servidores 80/443/www/por defecto/túnel, rutas, topes, límites, `map` /64, formato de registro, HSTS y cierre del registro por variable | RF-3, RNF-4 |
| deploy/bin/*.sh, deploy/cron/rentradar | C | Despliegue, despliegue en el servidor, vuelta atrás, comprobación posterior, secretos, copia, restauración de prueba y envoltorio de tareas | RF-9, RF-10, RNF-3 |
| docker-compose.yml | M | Monta `./deploy:/deploy:ro` en el backend de desarrollo para que pytest lea la configuración (DP-18) | RF-2, RF-3 |
| tools/check-pins.sh, docs/supply-chain.md | M | Excepción acotada para las imágenes propias (DP-19) | RF-2 |
| .github/dependabot.yml | M | Directorios de `deploy/` y, en commit propio, `ignore` de la versión mayor de redis | — |
| frontend/index.html, public/robots.txt, public/og-image.jpg | M/C | `og:url`, `og:image` absoluta y robots `Disallow: /` | RF-5 |
| frontend/src/i18n/es.ts, pages/PrivacyPage.tsx | M | Q-4, RF-8 y el titular | RF-8 |
| frontend/src/legal/demoPhotoCredits.json (y su test) | M | Créditos de las fotos del catálogo (cambio 1: se quitan los de las cuatro que salen) | RF-6 |
| frontend/src/pages/LegalPage.tsx, i18n/es.ts, pages/PrivacyPage.tsx | M | Cambio 1: «Titular» remite a `/privacy` con enlace; se quitan «Condiciones de uso» y el texto «Pendiente del responsable»; ancla en «Quién trata tus datos». Solo se actualizan los tests que se rompen | RF-11 |
| frontend/src/app/proxyRoutes.test.ts, app/siteMetadata.test.ts | C | Rutas del proxy frente a `route.ts`; metadatos y robots | RF-3, RF-5 |
| docs/deployment.md | C | Primera puesta, despliegue, vuelta atrás, restauración, rotación de claves, túnel, abrir el registro y subir HSTS | RF-9 |
| docs/security.md, docs/architecture.md | M | El despliegue deja de figurar como pendiente; anotan lo que queda | — |

**No se toca:** AGENTS.md, los ficheros de instrucciones y configuración del asistente, `.env*` y `.env.example`.

## Modelo de datos y migraciones
Ninguna migración. Ni el catálogo ni la cuenta de prueba cambian el esquema.

## Contrato de API
Sin cambios. Mientras el registro está cerrado, `POST /api/v1/auth/register/` recibe un 503 del proxy, no de la aplicación. El cliente lo muestra como error inesperado.

## Lógica
- `env.py`: validación de producción, que reúne todos los problemas sin valores. `DJANGO_HSTS_SECONDS` es un entero entre 86 400 y 31 536 000.
- Constructores puros en `base.py` para las cachés y la capa de canales.
- `demo_catalog.py` es un dato puro. Sus reglas (distancia al centro, coherencia de categoría y ciudad, ninguna otra ciudad en los textos) se comprueban en tests.
- Rotación de copias (`backup.sh rotate <dir> <fecha>`; 7 diarias y 3 semanales) con la fecha como parámetro.
- `run-job.sh` registra el estado de cada tarea.
- `post-check.sh` falla con la lista de comprobaciones que no pasan.

## Interfaz
Solo textos:
- `/privacy`: Q-4 redactado desde el código, RF-8 y titular.
- Créditos en `/legal`.
- Metadatos.

Se verifica en el navegador a 375 × 667 y 1280 × 800, sin errores en consola ni contenido mixto.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| DP-1 IP real en DRF | a) `NUM_PROXIES=1` y nginx que **sobrescribe** `X-Forwarded-For` con `$remote_addr`; b) igual pero añadiendo (`$proxy_add_x_forwarded_for`); c) middleware propio | a | Que el cliente aporte un valor: la cabecera solo lleva uno; sin código propio | Con un segundo proxy (CDN) cambian los dos |
| DP-2 IP real en Uvicorn | a) `--proxy-headers --forwarded-allow-ips` con la IPv4 y la IPv6 fijas del proxy; b) `*`; c) sin cabeceras | a | Que otro contenedor falsee la dirección; que todos compartan un cubo | Subred fija en `edge`; un test compara las direcciones con las de Compose |
| DP-3 IPv6 tras Docker | a) `edge` con IPv6 propia (Docker traduce y conserva el origen); b) nginx en la red del host; c) sin AAAA | a | Que el contenedor vea la pasarela de Docker y todo IPv6 comparta cubo | Verificarlo en real (sin verificar) |
| DP-4 Agrupar IPv6 en /64 en nginx | a) `map` con expresiones sobre la forma comprimida de `$remote_addr`; b) njs; c) no agrupar | a | Saltarse los límites rotando direcciones de un /64; un módulo más | Un test traduce el `map` y lo compara con `ip_bucket` en direcciones de muestra |
| DP-5 Caché compartida | a) `RedisCache` de Django (`redis` ya está en el lock); b) django-redis (dependencia nueva); c) contadores en la BD | a | Una dependencia nueva; carga en la BD | Contraseña en `OPTIONS`, no en `LOCATION`; 1 s de espera de conexión y de operación. Si Redis cae, los endpoints con límite dan 500 genérico (falla cerrado). `noeviction`: nada se expulsa y, si se llena, las escrituras fallan. Los alias propios (`KEY_PREFIX`) separan nombres; la protección frente a la expulsión la da `noeviction` |
| DP-6 Arranque con clave y validación con el registro cerrado | 1) Resend completo antes del arranque; 2) clave real antes del arranque; 3) **valor marcador no secreto en `app.env` hasta que se ponga la clave real**, con el registro cerrado en el proxy; 4) arranque que no sea de producción | **3** (la guarda del código no se toca; el marcador solo existe en el servidor y la parada lo sustituye por la clave real antes de abrir el registro) | 4 invalida `check --deploy` y RNF-1; esperar a Resend bloquearía toda la validación del servidor | Hasta la parada, el aviso de cada registro falla al enviar (el registro está cerrado: no hay registros); un `map` y un `if … return 503` en nginx con un test; abrir el registro es cambiar `REGISTRATION_OPEN` y recrear el proxy (corte de un segundo) |
| DP-7 Certificado | a) certbot oficial por digest: primera emisión `--standalone` antes de que exista nginx, renovación `--webroot` dos veces al día desde el cron del host y `nginx -s reload`; b) certbot del sistema (fuera de `pin-check`); c) contenedor en bucle con recarga periódica | a | Cortar el servicio al renovar; herramientas sin fijar | Se verifica con `renew --dry-run --webroot` |
| DP-8 HSTS escalonado | a) Una variable `HSTS_SECONDS` en `compose.env` que llega a Django (`DJANGO_HSTS_SECONDS`) y a nginx (todas las respuestas HTTPS; se oculta la de la API para no duplicarla); b) solo Django; c) solo nginx | a | Que el SPA salga sin HSTS (b); el aviso W004 (c) | W005 y W021 se silencian con su motivo (D-7). Subir a 1 año: cambiar la variable y recrear api y proxy |
| DP-9 Tope del cuerpo en nginx | 64 KiB en todo; 15 376 KiB (15 MiB + 16 KiB) solo en `^/api/v1/assets/[^/]+/(photos\|photo-preview)/$` | — | Temporales en disco por un multipart a una ruta cualquiera; cuerpos troceados (nginx guarda el cuerpo y lo envía con longitud) | 64 KiB supera más del doble el mayor JSON legítimo (un mensaje de 2 000 caracteres a 12 bytes escapados son 24 KB) |
| DP-10 Límites en el borde | `limit_conn` 20 por cubo en `/ws/` (como el registro del canal), `limit_req` en `/ws/` y en entrada y registro, holgado por encima de la aplicación, con estado 429 | — | Ráfagas que lleguen a la aplicación y conexiones sin autenticar | Una IP compartida (NAT) puede notarlo |
| DP-11 `q` fuera de los registros | Formato de acceso propio con `$uri` (sin `$request`, `$args`, `$request_uri`, referer ni agente); `error_log` en `crit`; gunicorn sin registro de acceso; Uvicorn con `--no-access-log` | — | Que la línea de petición (con `q`) salga en los errores, en los rechazos de `limit_req` y en los 502 | Menos diagnóstico en nginx: los 502 se ven en los registros de la api |
| DP-12 Duración de los registros de acceso | a) fichero diario en un volumen y borrado de los de más de 7 días; b) `json-file` solo por tamaño; c) sin registro de acceso | a (OD-3) | Que con poco tráfico los registros duren meses | Una tarea programada más |
| DP-13 Tareas programadas | a) cron del host con `run-job.sh` (estado de la última ejecución más `logger`); b) contenedor con cron; c) timers de systemd | a | Una imagen nueva; más piezas | Las lee la comprobación posterior por SSH |
| DP-14 Vuelta atrás | Imágenes etiquetadas con el commit; se conservan las 3 últimas (borradas por nombre, nunca `prune`) | — | Reconstruir para volver | Las migraciones no se deshacen; el script lo avisa y antes hace copia |
| DP-15 Construcción | Desde `git archive` del commit, con el árbol limpio | — | Que la imagen lleve ficheros sin versionar (por ejemplo un `.env` local) | Hay que hacer commit antes de desplegar |
| DP-16 Catálogo demo | a) volcado de solo lectura de desarrollo; b) **comando propio** | **b** | a obliga a escribir en la BD de desarrollo o a transformar el SQL para reubicar 22 y añadir 5; b no puede arrastrar cuentas, sesiones ni conversaciones y se prueba | Un comando y un módulo de datos (los textos de los 25 se reutilizan por título) |
| DP-17 Memoria de la API | gunicorn sync, 1 hilo, N por la fórmula, `max_requests` 500 con variación aleatoria de 50 | — | El pico de los hilos (1 355 MB); que un worker se quede con la memoria del pico | Concurrencia igual a N |
| DP-18 Dónde se prueban Compose y nginx | a) montar `deploy/` de solo lectura en el Compose de desarrollo (precedente: `.env.example`); b) ficheros dentro de `backend/`; c) script en CI | a | Mutaciones sin test que las detecte (c); mezclar el despliegue con el contexto de la imagen (b) | Recrear el contenedor de desarrollo una vez (con permiso) |
| DP-19 Imágenes propias y `pin-check` | a) excepción en `check-pins.sh` solo para `rentradar-(backend\|proxy):${IMAGE_TAG…}` en `deploy/`, con `pull_policy: never`; b) registro | a | El registro que D-1 descarta | Se documenta en supply-chain.md y se prueba en manual con una imagen ajena sin digest |
| DP-20 Túnel al panel | Puerto del proxy solo en `127.0.0.1`, `Host: localhost` fijo y `X-Forwarded-Proto: https`; `ALLOWED_HOSTS` = públicos + `localhost`; `CSRF_TRUSTED_ORIGINS` = públicos + `http://localhost:<puerto>`; orígenes del canal solo desde los hosts públicos | — | La redirección a https del panel; que el host del túnel sea un origen del canal | Hay que entrar por `http://localhost:<puerto>`; Safari no guarda cookies seguras en http |
| DP-21 Secretos | Un fichero 0600 por servicio en `/etc/rentradar`, generados en el servidor por un script que no imprime y no sobrescribe; la clave de Resend la añade el responsable | — | Secretos en el repositorio, el equipo o los registros; que la base vea la clave de Django | La contraseña de la base está en dos ficheros (la escribe el mismo script) |
| DP-22 Órdenes puntuales | `docker compose run --rm` (contenedor propio con su límite), nunca `exec` en la api | — | Que una carga o limpieza sume memoria a la de gunicorn y el sistema mate un worker | Un contenedor transitorio (entra en H) |

## Secuencia de la primera puesta
| # | Paso | Parada |
|---|---|---|
| 1 | Servidor: Docker desde su repositorio oficial y UFW (SSH, 80 y 443 abiertos **antes** de activar; segunda conexión SSH de prueba antes de cerrar la primera). Revisar unattended-upgrades y fail2ban solo para SSH. Medir H | — |
| 2 | `generate-secrets.sh` en el servidor (con el marcador en lugar de la clave de Resend); `compose.env` con `REGISTRATION_OPEN=false` y `HSTS_SECONDS=86400` | — |
| 3 | `deploy.sh --first`: construir, enviar, `up -d db redis`, `migrate`, `collectstatic` y `load_municipalities` | — |
| 4 | Fotos a una carpeta temporal del servidor; `run --rm` del catálogo con la medición de su pico; borrar la carpeta | — |
| 5 | Copia propia y `restore-check.sh` | — |
| 6 | `certbot certonly --standalone` (www y apex) | — |
| 7 | `up -d api realtime proxy`; comprobación posterior; `renew --dry-run --webroot` | — |
| 8 | Limpieza en seco con el volumen real; revisar e instalar el cron | — |
| 9 | Mediciones RNF-1, comprobación wss con t11-a (DP-23), registros sin `q` | **PA-2** superusuario, **PA-3** contraseña de la demo, **PA-4** túnel y borrado de t11-a, **PA-5** recorrido con dos cuentas |
| 10 | Reinicio del servidor (RNF-2) y comprobación posterior | OK del responsable en el momento |
| 11 | Abrir el registro: `REGISTRATION_OPEN=true`, `up -d proxy` y comprobación | Solo con PA-1 a PA-5, la restauración probada y Q-4 desplegado |

DP-23, comprobación wss: un único proceso en un contenedor puntual del servidor (con `websockets`, que ya está en la imagen) crea la sesión de t11-a, abre `wss://` con el Origin real, comprueba que acepta, abre otra con un origen ajeno (4403) y otra sin cookie (4401), borra su sesión y solo imprime códigos. La clave de sesión no sale de memoria.

## Despliegue repetible y vuelta atrás
`deploy.sh <destino SSH>` (el destino entra por argumento o por variable, nunca en el repositorio):
1. Comprueba que el árbol está limpio y construye las dos imágenes desde `git archive`.
2. Las envía con `docker save | gzip | ssh … docker load` y copia `deploy/` a `/opt/rentradar`.
3. En el servidor:
   1. hace la copia propia;
   2. si el digest de PostGIS cambia, exige `--allow-db-recreate` (la copia ya está hecha);
   3. `stop api realtime` (sin tráfico);
   4. `run --rm api migrate`;
   5. `collectstatic`;
   6. `up -d` con la etiqueta nueva;
   7. anota la etiqueta anterior y conserva 3.
4. Comprobación posterior desde fuera.
5. Avisa de que los canales abiertos se cortan, las pestañas antiguas dan «respuesta inválida» hasta recargar y las sesiones siguen.

`rollback.sh` vuelve a la etiqueta anterior y repite la comprobación. Avisa de que las migraciones no se deshacen; si el esquema nuevo no lo admite, se restaura la copia previa (docs/deployment.md).

## Blast radius
- **Tests que cambian a sabiendas:**
  - `test_entrypoints.py` y `test_env_reader.py` (`asgi`);
  - `test_env_template.py` (`UNLISTED`);
  - `test_email_settings.py` (producción sin clave ya no va a la consola);
  - `test_cache_settings.py` (alias);
  - `test_api_settings.py` (producción copia el dict; base sigue con 0);
  - `test_settings.py` (orígenes; producción declara capa de canales);
  - `test_production.py` y `conftest.py` (`VALID_ENVIRON`);
  - `test_http_hardening.py` (cookies en producción);
  - `LegalPages.test.ts` (secciones, 4 terceros, número de enlaces);
  - `demoPhotoCredits.test.ts`.
- **Código:** `production.py`, `env.py`, `base.py`, dos clases de límites, `users/services.py`, el Compose de desarrollo (montaje), `check-pins.sh`, `dependabot.yml`, `index.html`, `es.ts` y `PrivacyPage.tsx`.

## Riesgos
| Riesgo | Mitigación |
|---|---|
| Docker no conserva la dirección IPv6 | Verificación desde el propio servidor con `curl -6` y búsqueda de su dirección en el registro de acceso; remedio: nginx en la red del host |
| Redis caído o lleno: 500 en los endpoints con límite | Reinicio automático, salud, `noeviction` con 64 MB vigilados en la medición; aceptado y documentado |
| La renovación por webroot falla tras la emisión standalone | `renew --dry-run --webroot` en la primera puesta; si falla, `certonly --webroot --force-renewal` con nginx ya arriba |
| Cabeceras de nginx perdidas al heredar (`add_header` en una location anula las del servidor) | Un `include` común y `curl -sI` en `/`, `/assets/…` y la API |
| `max_requests` corta una subida | La comprobación en navegador y los registros de la api lo dirían |
| El comprobador de commits y el titular | OD-7 |
| El texto de las copias inexacto | OD-1 |

## Estrategia de tests
| RF/RNF | Test automático | Verificación real (comando) | Navegador |
|---|---|---|---|
| RF-1 | pytest Compose: db y redis sin `ports`; solo el proxy publica 80 y 443, y el túnel en `127.0.0.1` | `ufw status verbose` (deny incoming; 22, 80 y 443 en v4 y v6); `fail2ban-client status` (solo `sshd`); `apt-config dump \| grep Unattended`; `post-check.sh`: `ss -ltnH` del servidor sin escuchas públicas fuera de 22/80/443 y `nc -z` desde fuera a 5432, 6379, 8000, 8001, el túnel y cada escucha encontrada | — |
| RF-2 | pytest Compose: sin montajes de código ni recarga; realtime con 1 proceso y `--ws-max-size 1024` y latidos iguales a `dev-start.sh`; reinicio, salud, `json-file` 10m/3, límites, `PYTHONFAULTHANDLER`, red `internal`. pytest `gunicorn.conf.py`. pytest de entorno: cada variable obligatoria que falta o no vale rechaza sin valores. `pin-check` | `docker compose ps` (sano); `stat` del volumen de fotos (0700/0600, 10001); `gunicorn --check-config` en la imagen | — |
| RF-3 | pytest nginx: `X-Forwarded-For $remote_addr` en cada `proxy_pass`; tope grande solo en las dos rutas y su número igual a `PHOTO_REQUEST_MAX_BYTES`; `map` /64 igual a `ip_bucket`; límites en `/ws/` y en la entrada y el registro; registro cerrado por defecto; sin `/backoffice/` en los servidores públicos; túnel solo en el bucle local; HSTS desde la variable. vitest: las rutas del proxy coinciden con `resolveRoute`. pytest de la dirección del cliente (`NUM_PROXIES`) | `post-check.sh`: `http://` → 301 https; `www` → 301 apex; `/backoffice/` y una ruta desconocida dan 404; las rutas de la SPA con y sin barra dan 200; sondas de rodeo (`/backoffice/../api/…`, `/%62ackoffice/…`) sin el panel; certificado de más de 14 días. Además: `renew --dry-run --webroot`; ráfaga a la entrada → 429 de nginx; 429 de municipios desde el equipo mientras una petición desde el servidor da 200 (dirección real) | `/` y `/map`: cabeceras, gzip y caché larga solo en `/assets/` |
| RF-4 | pytest de producción: redirección SSL, HSTS, cabecera de proxy, `CSRF_TRUSTED_ORIGINS`, orígenes del canal sin el túnel, `STATIC_ROOT`, capa de canales con contraseña, cachés Redis por alias y `check --deploy` en subproceso sin avisos. pytest de límites compartidos: recorre las subclases de `BaseThrottle` tras cargar las URL y `LoginFailureLimit` | `run --rm api python manage.py check --deploy` sin avisos; comprobación wss (DP-23) | Canal conectado (PA-5) |
| RF-5 | vitest: `og:url` y `og:image` absolutas con su fichero en `public/`; robots exacto; sin sitemap ni preconnect | — | Cookies (solo `sessionid` y `csrftoken`), almacenamiento vacío, caché y servidores de terceros (solo OpenFreeMap) en la compilación de producción; anotar si `/map` repite las dos tandas de imágenes |
| RF-6 | pytest del catálogo: 30 entradas, 3 por ciudad, a menos de 2 km del centro, ninguna otra ciudad nombrada, categoría coherente con la ciudad, títulos únicos, los 25 conservados. pytest del comando: idempotente, contraseña inutilizable, solo crea la cuenta demo, admitido en producción, valida todas las fotos antes de escribir. vitest de los créditos | `restore-check.sh` (8 132 municipios, 30 bienes, solo demo y superusuario); `SHOW server_encoding` = UTF8; segunda carga sin escrituras | Tres anuncios por ciudad en el mapa; cambio 1: la ficha y la tarjeta de los dos anuncios a 375 y 1280, y la corrección única en producción (copia, borrado de las cuatro fotos con el servicio, título y descripción, limpieza en seco en 0, conversaciones intactas) |
| RF-11 | Solo los tests de `LegalPages` que se rompen (secciones y recuento de enlaces) | — | `/legal` a 375 y 1280: sin «Pendiente del responsable», el enlace de «Titular» lleva a «Quién trata tus datos» |
| RF-7 | pytest: sin clave no arranca; SMTP siempre en producción | `run --rm api python manage.py sendtestemail admin@rentradar.es` llega al buzón (PA-1); dominio verificado en el panel de Resend | — |
| RF-8 | vitest de `/privacy`: OVHcloud, Reino Unido, la decisión C(2025) 8771 y el 27-12-2031 como texto, «hasta 7 días», «hasta 28 días», el proveedor entre los terceros, la frase del titular (tras T7), las secciones de mensajes y derechos y el correo desde Irlanda (cambio 2) | — | `/privacy` a 375 y 1280, sin ninguna frase «Pendiente del responsable» |
| RF-9 | pytest de `post-check.sh` con `curl`, `nc`, `openssl` y `ssh` sustitutos en el PATH: un fallo da salida distinta de 0 y nombra la comprobación | Primera puesta, un segundo despliegue igual, vuelta atrás y despliegue de nuevo | — |
| RF-10 | pytest de la rotación (fecha como parámetro; tope en días) y del estado de `run-job.sh` | Limpieza en seco revisada; copia 0600; `restore-check.sh`; una tarea forzada a fallar sale en `post-check.sh` y deja de salir tras una ejecución buena | — |
| RNF-1 | — | Mediciones de la fórmula con `docker stats --no-stream`, `VmHWM` y `memory.peak` y `memory.events` | — |
| RNF-2 | — | `reboot`; `post-check.sh` en verde; el mismo número de serie del certificado | — |
| RNF-3 | pytest: redacción con la contraseña de Redis y la clave de correo; mensajes de rechazo sin valores; `generate-secrets.sh` no imprime y no sobrescribe | `stat` (0600 root, directorio 0700); recuento de coincidencias de cada secreto en `docker compose logs`, que imprime solo el número (0) | — |
| RNF-4 | pytest: formato de registro sin `$request`, `$args`, `$request_uri` ni referer; `error_log crit`; gunicorn sin registro de acceso; Uvicorn con `--no-access-log` | Marca única en `q` de municipios y de la lista (con y sin barra, que provoca el 301); `grep -c` de la marca en los registros del proxy y en `docker compose logs` de todos los servicios = 0; ficheros diarios y su purga | — |

Navegador en producción: `/`, `/map`, una ficha y `/privacy` a 375 × 667 y 1280 × 800 (667 × 375 donde la barra cambia), sin errores en consola ni contenido mixto.

**Mutaciones** (sobre copia fuera del repositorio, en la carpeta que indique el responsable; sha256 del test y del fichero mutado antes y después; una cada vez; suite tras cada una):

| # | Mutación | Test que debe fallar |
|---|---|---|
| M1 | Un alias de producción (por ejemplo `messaging_reads`) vuelve a `LocMemCache`, o su límite usa `default` | test_shared_limits |
| M2 | `NUM_PROXIES` 0 en producción | test_client_address |
| M3a | `NUM_PROXIES` None (se acepta la cabecera de cualquier cliente) | test_client_address |
| M3b | nginx con `$proxy_add_x_forwarded_for` | test_deploy_proxy |
| M3c | `--forwarded-allow-ips '*'` | test_deploy_compose |
| M4a / M4b | Sin exigir `RESEND_API_KEY` / `REDIS_PASSWORD` | test_production_secrets |
| M5a / M5b / M5c | Sin `SECURE_SSL_REDIRECT` / sin HSTS / `DEBUG = True` | test_production_https / test_production |
| M6 | Orígenes del canal derivados de `ALLOWED_HOSTS` con el host del túnel | test_production_https |
| M7 (opcional) | Tope grande en todo el servidor | test_deploy_proxy |
| M8 (opcional) | Registro abierto por defecto | test_deploy_proxy |

## Choques con la spec y puntos que no se pueden cumplir tal como están escritos
1. spec.md dice «borrador» y conserva textos rechazados:
   - la CSP en RF-3 (P-2 fuera);
   - DMARC en RF-7 (P-3 fuera);
   - la «copia fuera del servidor» en RF-10 (D-4);
   - los puntos del «volcado» en RF-6 (con DP-16 se sustituyen por «el comando solo crea la cuenta demo y sus anuncios»);
   - (resuelto con el commit de sincronización de la spec, previo a T1)
   - P-4 y P-5 (robots parcial frente a `Disallow: /` de Q-5).

   Además, RF-4 no nombra el límite de `me/assets/`, que pasa a Redis igual. **Propuesta:** commit `docs(011): sync the spec with the approved decisions` antes de T1.
2. «`check --deploy` sin avisos» frente a D-7: W005 y W021 aparecen con HSTS sin subdominios ni precarga. Se silencian con su motivo y un test fija la lista exacta.
3. No existe ningún interruptor del registro (abierto desde la 027): DP-6 lo pone en el proxy.
4. **D-5 incompleto:** los volcados viven en el disco que copia el proveedor, así que un dato borrado puede durar hasta unos 28 + 7 días; el texto de `/privacy` lo dice (OD-1).
5. Un bien demo está pausado: su ciudad mostraría 2 (OD-2).
6. El navegador «con entrada y dos cuentas» no se puede hacer con t11-a, que tiene contraseña inutilizable y es una sola cuenta (OD-4).
7. Borrar t11-a con el servicio exige un `actor_id` existente (OD-6).
8. La subida simultánea real necesita un bien propio de una cuenta autorizada (OD-5).
9. La dirección real en el canal no se puede observar con un solo cliente: queda cubierta por los tests de configuración.
10. «Registros que duran días»: `json-file` rota por tamaño, no por tiempo (OD-3). Los registros de los contenedores (sin IP ni `q`) pueden durar más; se anota.
11. `pin-check` exige digest en toda `image:` (DP-19).
12. El commit del titular contiene el nombre de usuario del equipo, que el comprobador prohíbe; está autorizado como única excepción (OD-7).

## Decisiones tomadas en la aprobación
| # | Decisión | Resolución |
|---|---|---|
| OD-1 | Retención propia y plazo de `/privacy` | Se mantiene lo aprobado: 7 diarias y 3 semanales (cada copia propia dura hasta 28 días). El texto de `/privacy` dice «hasta 7 días» para las del proveedor y «hasta 28 días» para las propias, y añade que la copia del proveedor puede contener a su vez una copia propia, de modo que en el peor caso un dato borrado puede seguir hasta unos 35 días |
| OD-2 | Bien pausado | Se activa y se quita «pausada mientras…» de su descripción, para que cada ciudad muestre tres anuncios |
| OD-3 | Registro de acceso | Diario, borrado a los 7 días (DP-12) |
| OD-4 | Entrada y mensajería con dos cuentas en el navegador | Solo se usa t11-a: el recorrido con dos cuentas queda en una parada del responsable (PA-5) |
| OD-5 | Prueba de dos subidas a la vez | Dos descodificaciones en un contenedor puntual con el límite de la api |
| OD-6 | Borrado de t11-a | Con el servicio de borrado si el servicio lo permite; si exige un superusuario que el agente no puede usar, desde el panel en PA-4 |
| OD-7 | Commit del titular | Autorizado de forma expresa con el texto exacto; es la única excepción del comprobador de commits (solo el acierto del nombre) |
| OD-8 | Clave de correo | DP-6, opción 3 |

## Afirmaciones no verificadas
(Context7 no estaba disponible en la planificación.)

| Afirmación | Cómo se comprueba |
|---|---|
| `RedisCache` pasa `OPTIONS` (`password`, `socket_timeout`, `socket_connect_timeout`) al pool de redis-py | Context7 de Django 5.2; test que lee `caches[alias]._cache._pool_options` |
| channels-redis 4.3 admite `{"address": …, "password": …}` en `hosts` | Context7; comprobación wss real |
| gunicorn no rechaza `X-Forwarded-Proto` de una dirección que no está en `forwarded_allow_ips` | `curl` real tras el proxy; si lo rechaza, se fijan las direcciones del proxy en la configuración |
| Uvicorn admite IPv6 en `--forwarded-allow-ips` | Context7 de uvicorn 0.56 |
| La imagen oficial de nginx procesa `templates/*.template` con envsubst y alpine trae una herramienta para la salud TCP | `docker run` local de la imagen |
| nginx reenvía la URI normalizada cuando `proxy_pass` lleva URI | Sondas de rodeo en `post-check.sh` |
| Los mensajes `crit` de nginx no llevan la línea de petición de `/api/` | `grep` de la marca (RNF-4) |
| Docker 27 o superior conserva el origen IPv6 con `enable_ipv6` | `curl -6` desde el servidor y el registro de acceso |
| Resend da la clave antes de verificar el dominio | PA-1 |
| certbot `renew --webroot` en la línea de órdenes anula el autenticador standalone guardado | `renew --dry-run` |

## Paradas previstas (el registro no se abre hasta completarlas)
| Parada | Qué hace el responsable |
|---|---|
| PA-1 | Crea la cuenta de Resend y la clave, sustituye el marcador de `/etc/rentradar/app.env` con `sudoedit`, recrea la api y añade los registros DNS del servicio hasta ver el dominio verificado. Confirma la llegada de `sendtestemail` a admin@rentradar.es |
| PA-2 | `createsuperuser` interactivo (admin@rentradar.es) por SSH |
| PA-3 | `changepassword demo@rentradar.es` en el servidor |
| PA-4 | Túnel `ssh -L <puerto>:127.0.0.1:<puerto>`, entrada en `http://localhost:<puerto>/backoffice/` y borrado de t11-a con la acción del panel |
| PA-5 | Recorrido de entrada, mensajería entre dos cuentas y canal conectado en el navegador (OD-4) |
| Permisos en el momento | Reiniciar el servidor (RNF-2) y abrir el registro; el reinicio y la apertura quedan para después de las paradas |

## Skills que aplican
sdd, django-drf.
