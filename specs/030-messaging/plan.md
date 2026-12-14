# Plan 030 — Mensajería entre interesado y propietario
Spec: specs/030-messaging/spec.md (aprobada)

## Desviaciones propuestas
Respecto al briefing de la investigación, o decisiones que el briefing deja abiertas y que el responsable debe confirmar antes de T1.

| # | Briefing o punto abierto | Propuesta | Por qué |
|---|---|---|---|
| D-A | Tests del consumer con `django_db(transaction=True)` y `database_sync_to_async` | El consumer recibe como parámetros de `as_asgi()` un resolutor de sesión asíncrono, el registro de conexiones y el intervalo de revalidación. Sus tests usan resolutores falsos y no tocan la BD. El resolutor real es una función síncrona con su propio test `django_db` | El fixture `block_internet_sockets` bloquea toda conexión nueva a la BD (MEMORY.md), y `database_sync_to_async` llama a `close_old_connections`, que con `transaction=True` reabre la conexión. Así ningún test depende de una segunda conexión, y se cumple el principio 3 (lo externo entra como parámetro) |
| D-B | Grupo `s.<HMAC>` y publicación en `LogoutView` al salir | Fuera. La garantía es la revalidación cada 30 s, que cumple el máximo de 60 s de RF-12. `apps/users` no se toca | Menos superficie y ningún test de `test_logout_api.py` cambia. El cierre inmediato queda como mejora anotada en `docs/security.md` |
| D-C | El tope del cuerpo (413) se comprueba antes que el participante (404) | Orden: sesión → participante (404) → tope del cuerpo (413, comprobado antes de leerlo) → JSON y campos (400) → límites (429). CSRF (403) va antes de autenticar, como hoy | Es el orden literal de la spec (participante, validez de la entrada, límites). A quien no es participante se le responde 404 sin leer el cuerpo |
| D-D | `now` inyectado como valor | Los servicios reciben un reloj (`clock: Callable[[], datetime]`) que se lee dentro del bloqueo. Los mensajes se ordenan, se paginan y se marcan como leídos por el `id` interno; el `created_at` solo se muestra | Si la hora se tomara antes de esperar el bloqueo, dos envíos podrían quedar con las horas invertidas, y entonces «leído hasta X» y la paginación dejarían de ser monótonos. Los mensajes que recibe una persona los escribe un solo remitente, cuyas altas serializa el bloqueo, así que el orden del `id` es el de confirmación |
| D-E | Códigos de cierre 4400, 4401 y 4403 | Se añaden 4429 (demasiadas conexiones de la cuenta o de la dirección; la conexión más antigua cede ante la nueva) y 4000 (vida máxima: se reconecta enseguida). El cliente no reintenta ningún 4400–4499 | Si 4429 se reintentara, dos pestañas se echarían una a otra sin fin |
| D-F | Leído como un puntero «leído hasta X» por participante | `read_at` en cada mensaje (nulo = sin leer). Marcar es `UPDATE … SET read_at = now WHERE id <= X AND sender <> yo AND read_at IS NULL` | RF-14 dice que se guarda «cuándo lo leyó el destinatario»; con un puntero sin fecha ese texto sería falso |
| D-G | Códigos de error nuevos en `apps/core/api.py` | Ninguno. Se usan `invalid_fields`, `invalid_parameters`, `invalid_request`, `not_found`, `not_authenticated`, `payload_too_large` y `throttled`. Los motivos van en `params` (`text_empty`, `asset_is_own`, …) | `ERROR_CODES` y `core/tests/test_api.py:73` no cambian |
| D-H | Lock regenerado con la salida por stdout | `docker compose exec -u "$(id -u)" -e HOME=/tmp -e PYTHONUSERBASE=/tmp/pt backend sh -c "python -m pip install --user pip-tools==7.6.1 && /tmp/pt/bin/pip-compile --generate-hashes --strip-extras --pip-args '--only-binary=:all:' -o requirements.txt requirements.in"`, sin `--no-index` (lo dice la skill django-drf). La línea 1 de `requirements.in` no se toca, porque la lee `check-pins.sh`. Si escribir en el bind mount falla, se vuelve a la salida por stdout del briefing | Conserva la cabecera del lock y su orden habitual |
| D-I | Mutaciones con `docker compose run -v` (procedimiento de la 028) | Copia fuera del repositorio → `docker compose cp <copia>/backend backend:/tmp/m030` → `docker compose exec backend sh -c "cd /tmp/m030 && pytest -q <tests>"`. En el frontend, una copia con `node_modules` enlazado y `npx vitest run --fsModuleCache=false` | `docker compose run` ya no está entre los comandos permitidos |
| D-J | Producción | `production.py` no declara `CHANNEL_LAYERS` (el canal se despliega en la 011) y el publicador lo trata como «sin canal», sin error. Los orígenes permitidos se derivan de `ALLOWED_HOSTS`: `https://<host>` por cada host exacto; los que empiezan por punto nunca entran | Una variable de entorno con `https://…` no cabe en `READABLE_VALUE` (`test_env_template.py`), y exigir Redis en producción rompería `test_env.py` y `PRODUCTION_ENVIRON` |
| D-K | Contador del aviso | La campana no pinta el número que trae el aviso: cada aviso agenda una única petición REST del contador, que se agrupa con las que lleguen mientras está en curso | Los avisos pueden llegar desordenados (se calculan en `on_commit` de peticiones concurrentes). Así se cumple «pista y vía normal» de RF-8 |
| D-L | **Decide el responsable.** `es.home.demo.intro` dice «aquí no se alquila, no se paga ni se contacta con nadie», y `HomePage.test.ts:70` fija ese texto literal | Con la 030 deja de ser cierto. Opciones: a) `/sdd-change` de la 024 (quitar «ni se contacta con nadie»); b) dejarlo como riesgo aceptado en la validación. Recomiendo a), en un commit aparte | Ningún RF de la 030 lo cubre; no se cambia sin que lo decida el responsable |

Antes del `docker compose up` de T1, el responsable copia a su `.env` las dos líneas nuevas de `.env.example` (`REDIS_HOST=redis` y `REDIS_PORT=6379`). Compose las exige con `:?`, como las de la BD.

## Resumen
Spec vertical en diez tareas, con backend, canal en tiempo real y frontend.

**Dependencias nuevas** (aprobadas como grupo en D6; las versiones exactas salen del lock):
- Python: `channels` 4.3.x, `channels-redis`, `uvicorn` y `websockets`. Sus transitivas previstas son `redis`, `msgpack`, `h11` y `click`, y las confirma el lock.
- Fuera de Python: la imagen `redis:8-alpine@sha256:7c001f908c1ff6b7cb87fabf75dce17abea4de0f4a4a1e26d94a43a7c2a4ddb2`.
- Quedan fuera `daphne`, `uvicorn[standard]`, `hiredis` y `pytest-asyncio`.
- Ninguna dependencia nueva de npm.

**Una migración**, la app nueva `apps.messaging`, con dos tablas.

**Siete operaciones REST** bajo `/api/v1/`, publicadas en `openapi.json` y `schema.gen.ts`. Ninguna respuesta existente cambia.

**Un canal de solo avisos**, `ws(s)://<host>/ws/messaging/`:
- lo sirve Uvicorn en el puerto 8001 del mismo contenedor `backend`, junto a `runserver` (8000);
- `dev-start.sh` arranca los dos procesos;
- Vite hace de proxy de `/ws/`;
- el reparto de avisos va por Redis.

Ideas que sostienen el plan:
- **Un solo predicado de participante** (`participant_condition`), usado por las vistas y por el canal. El propietario solo ve una conversación si tiene mensajes (`last_message_at IS NOT NULL`).
- **El orden de las comprobaciones** es el de D-C. El límite de 120 por minuto de las lecturas se aplica dentro del manejador, tras comprobar el participante y la entrada y antes de la consulta pesada: un 404 o un 400 no lo consumen y un 429 no ha costado la consulta.
- **Contar y guardar en una sola operación:**
  - `pg_advisory_xact_lock` por cuenta dentro de `transaction.atomic(durable=True)`;
  - con la cuenta bloqueada: reintento por `client_id`, recuento en la ventana e inserción;
  - el reloj se lee dentro del bloqueo (D-D).
- **Avisos después de confirmar:**
  - `transaction.on_commit(..., robust=True)`;
  - el aviso no lleva texto;
  - un plazo de 1 s; si falla, solo se registran el tipo de error y el grupo.
- **El canal:**
  - el origen y el resto de rechazos se resuelven con aceptar y cerrar con un código 44xx (cerrar antes de aceptar se vería como 1006 en el navegador);
  - la sesión se revalida cada 30 s sin escribirla;
  - el registro de conexiones vive en la memoria del proceso.
- **El cliente:**
  - un WebSocket por pestaña, ligado a la sesión;
  - reconexión con espera exponencial y variación aleatoria completa; con la pestaña oculta no reintenta hasta que vuelve a verse;
  - cada aviso es una pista que se resuelve pidiendo por REST;
  - las respuestas se validan con Zod estricto;
  - la lógica va en `.ts` puros probados con vitest (`environment: "node"`).
- **Vuelta tras entrar** (cambio de la 015 aprobado por el responsable): la dirección de entrada admite `?next=<ruta>`; tras entrar se vuelve a ella si es una ruta relativa que empieza por una sola barra, sin esquema, host, barra invertida ni caracteres de control; si no, `/map` como hoy. Solo frontend: el backend no interviene.

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| `docker-compose.yml` | M (T1, T4) | T1: servicio `redis` (digest, sin puertos, sin volumen, `--save "" --appendonly no`, `user: redis`, `cap_drop: ALL`, `no-new-privileges`, healthcheck con `redis-cli ping`); `REDIS_HOST` y `REDIS_PORT` en `backend`; `depends_on: redis: service_healthy`. T4: `command: ["sh", "/app/dev-start.sh"]` y el puerto `127.0.0.1:8001:8001` | RF-8, RF-12 |
| `.env.example` | M (T1) | Bloque Backend: `REDIS_HOST=redis` y `REDIS_PORT=6379`, cada uno con su comentario | RF-8 |
| `backend/requirements.in`, `requirements.txt` y `requirements-dev.txt` | M (T1) | Las cuatro dependencias y los locks con hashes (D-H). La línea 1 de los `.in` no cambia | RF-8 |
| `backend/config/env.py` | M (T1) | `REDIS_HOST` y `REDIS_PORT` en `KNOWN_VARIABLES` | RF-8 |
| `backend/config/settings/base.py` | M (T1, T2) | T1: `build_channel_layers(host, port)` y `exact_https_origins(hosts)` (puras, como `build_database`). T2: `"apps.messaging"` en `INSTALLED_APPS` | RF-8, RF-12 |
| `backend/config/settings/development.py` | M (T1) | `require` de `REDIS_HOST` y `REDIS_PORT` (con `parse_port`); `CHANNEL_LAYERS` con Redis; `REALTIME_ALLOWED_ORIGINS = ("http://localhost:5173",)` | RF-8, RF-12 |
| `backend/config/settings/test.py` | M (T1) | `CHANNEL_LAYERS` con `InMemoryChannelLayer` y `REALTIME_ALLOWED_ORIGINS = ("http://testserver",)` | RF-8, RF-12 |
| `backend/config/settings/production.py` | M (T1) | `REALTIME_ALLOWED_ORIGINS = exact_https_origins(ALLOWED_HOSTS)`; sin `CHANNEL_LAYERS` (D-J) | RF-12 |
| `backend/config/tests/conftest.py` | M (T1) | `DEVELOPMENT_ENVIRON` con `REDIS_HOST` y `REDIS_PORT` | — |
| `backend/config/tests/test_settings.py` | M (T1) | Capa de canales por entorno; orígenes exactos; ningún `.dominio` ni comodín; producción sin capa | RF-8, RF-12 |
| `backend/config/realtime_asgi.py` | C (T4) | `configure_settings_module()` → `django.setup()` → `build_application()`. HTTP recibe siempre un 404 fijo; solo atiende `websocket`. No toca `config/asgi.py` | RF-8, RF-12 |
| `backend/config/tests/test_entrypoints.py` | M (T4) | `"realtime": [sys.executable, "-c", "import config.realtime_asgi"]` en `ENTRYPOINTS` | RF-12 |
| `backend/dev-start.sh` | C (T4) | Lanza `runserver 0.0.0.0:8000` y `uvicorn config.realtime_asgi:application --host 0.0.0.0 --port 8001 --ws websockets-sansio --ws-max-size 1024 --ws-ping-interval 20 --ws-ping-timeout 20 --no-proxy-headers --no-server-header --lifespan off --reload`. Reenvía TERM e INT, vigila los dos procesos con `kill -0` cada segundo y sale con código distinto de cero si muere uno | RF-8 |
| `backend/apps/messaging/__init__.py`, `apps.py` | C (T2) | App `messaging` | — |
| `backend/apps/messaging/models.py` y `migrations/0001_initial.py` | C (T2) | `Conversation` y `Message` (ver «Modelo de datos») | RF-1 a RF-6, RF-10, RF-11 |
| `backend/apps/messaging/text.py` | C (T2) | Reglas puras del texto: `normalize_message_text` y `message_text_error` | RF-2 |
| `backend/apps/messaging/rules.py` | C (T2) | Puras: ventanas y topes, `limit_wait`, `sender_lock_key`, `availability_for`, `parse_page_limit`, `encode_inbox_cursor` y `parse_inbox_cursor` | RF-4, RF-5, RF-10, RF-11 |
| `backend/apps/messaging/selectors.py` | C (T2, T3) | T2: `participant_condition`, `conversation_for_participant`, `recent_message_count` y `conversations_opened_since`. T3: `inbox_page`, `conversation_detail`, `messages_page` y `unread_conversation_count` | RF-3 a RF-7, RF-10 |
| `backend/apps/messaging/services.py` | C (T2), M (T4) | `open_conversation`, `send_message` y `mark_read`, con `clock` inyectado (T2); llamada a `announce_after_commit` (T4) | RF-1, RF-2, RF-6, RF-8, RF-11 |
| `backend/apps/messaging/errors.py` | C (T2) | `AssetNotOpenable`, `OwnAsset`, `ConversationNotFound`, `MessageInputError(field, code)`, `LimitReached(wait_seconds)` y `ReadMarkInvalid` | RF-1 a RF-3, RF-6, RF-11 |
| `backend/apps/assets/selectors.py` | M (T2) | `contactable_asset(*, public_id) -> dict | None` (`pk` y `owner_id` de un bien visible) y `owned_asset_exists(*, public_id, user_id) -> bool` | RF-1, RF-10 |
| `backend/apps/photos/selectors.py` | M (T3) | `first_photo_public_id(outer="pk")`: admite `"asset_id"` para anotar conversaciones | RF-4, RF-10 |
| `backend/apps/messaging/serializers.py` | C (T3) | Listas blancas: `ConversationAsset`, `Conversation`, `ConversationListItem`, `ConversationPage`, `Message`, `MessagePage`, `UnreadCount`; peticiones `OpenConversationRequest`, `SendMessageRequest` y `ReadRequest` (solo documentan) | RF-1 a RF-7, RF-10 |
| `backend/apps/messaging/views.py` | C (T3) | Siete vistas `APIView` con `CsrfEnforcedMixin` (ver «Contrato de API»); `ReadAllowance(UserRateThrottle)` y `spend_read_allowance` | RF-1 a RF-7, RF-11, RF-12 |
| `backend/apps/messaging/urls.py` y `backend/config/urls.py` | C/M (T3) | `path("api/v1/", include("apps.messaging.urls"))` sin `app_name` (`test_the_walk_skips_only_the_admin_resolver`) | RF-1 a RF-7 |
| `backend/openapi.json` y `frontend/src/api/schema.gen.ts` | M (T3) | Regenerados; el diff solo añade | RF-1 a RF-7 |
| `backend/apps/messaging/notifications.py` | C (T4) | `announce_after_commit(*, user_ids, conversation_public_id)`, `user_group(user_id)` y `publish(group, payload, *, get_layer, timeout)` | RF-8 |
| `backend/apps/messaging/realtime/__init__.py`, `origin.py` | C (T4) | `origin_allowed(headers, allowed)` (pura) y `OriginGuard` (ASGI: aceptar y cerrar con 4403 sin llamar a la app interior) | RF-12 |
| `backend/apps/messaging/realtime/session.py` | C (T4) | `session_user_id(session_key) -> int | None`: síncrona y sin escribir | RF-12 |
| `backend/apps/messaging/realtime/registry.py` | C (T4) | `ConnectionRegistry` puro: `admit`, `release`, tope por cuenta (la más antigua cede) y tope por dirección (`ip_bucket`) | RF-12 |
| `backend/apps/messaging/realtime/consumer.py` | C (T4) | `NoticeConsumer(AsyncWebsocketConsumer)` | RF-8, RF-12 |
| `backend/apps/messaging/realtime/routing.py` | C (T4) | `build_application()`: `OriginGuard(URLRouter([path("ws/messaging/", NoticeConsumer.as_asgi(...))]))` y 404 para `http` | RF-8, RF-12 |
| `backend/apps/messaging/tests/…` | C (T2–T4) | Ver «Estrategia de tests» | Todos los del backend |
| `frontend/vite.config.ts` | M (T4) | `"/ws": { target: "ws://localhost:8001", ws: true, changeOrigin: false }` | RF-8 |
| `frontend/src/api/messaging.ts` y `messaging.test.ts` | C (T5) | Cliente REST: esquemas Zod estrictos frente a `schema.gen.ts`, CSRF con un reintento y clasificación de fallos | RF-1 a RF-7, RF-10, RF-11 |
| `frontend/src/messaging/reconnect.ts` y su test | C (T5) | Puras: `reconnectDelay`, `closeAction(code)` y `shouldReconnectNow` | RF-9, RF-12 |
| `frontend/src/messaging/realtimeClient.ts` y su test | C (T5) | `createRealtimeClient({ createSocket, setTimer, clearTimer, random, isHidden, onNotice, onStatus, onRejected })`: estado `connecting`, `open`, `down`, `rejected` u `off`; valida el aviso con Zod | RF-8, RF-9, RF-12 |
| `frontend/src/app/route.ts` y `route.test.ts` | M (T5) | `messages`, `redirectToMessages`, `conversation`, `redirectToConversation`, `conversationIdOf` y `conversationPath`; `movesFocusToZone` no mueve el foco dentro de la mensajería | RF-3, RF-13 |
| `frontend/src/app/returnAfterLogin.ts` y su test | C (T5) | `validReturnPath(raw)` (regla del responsable) y `loginPathFor(path)` (construye `/login?next=…` codificado) | RF-1, RF-3 |
| `frontend/src/messaging/MessagingProvider.tsx` | C (T6) | Bajo `SessionProvider`: un socket con sesión, cerrado sin ella; contador agrupado (D-K); suscripción a avisos; estado del canal; al reconectar, refresca | RF-7 a RF-9, RF-12 |
| `frontend/src/messaging/unread.ts` y su test | C (T6) | `bellBadge(count)`, `bellLabel(count)`, `bellAnnouncement(prev, next)` y `createCoalescer(run)` | RF-7, RF-8 |
| `frontend/src/app/NotificationBell.tsx` y su test | C (T6) | Enlace a `/messages` de 44 × 44 con la insignia y su región `polite` | RF-7 |
| `frontend/src/app/ConnectionNotice.tsx` | C (T6) | Franja discreta en el flujo bajo la barra, `role="status"` | RF-9 |
| `frontend/src/app/TopBar.tsx` y `TopBar.test.ts` | M (T6) | Con sesión, la campana y el avatar en un grupo `flex items-center gap-2` | RF-7 |
| `frontend/src/main.tsx` | M (T6, T9) | `MessagingProvider` dentro de `SessionProvider` (T6); `createReturnHandoff()` pasado a `AppShell` (T9) | RF-1, RF-8 |
| `frontend/src/app/AppShell.tsx` | M (T6, T7, T9) | `ConnectionNotice` (T6); rutas de mensajería (T7); `leaveAfterLogin` lee `next` de la dirección de entrada (T9) | RF-1, RF-3, RF-9, RF-13 |
| `frontend/src/messaging/messagingAccess.ts` y su test | C (T7) | `messagingAccess(status)` (`wait`, `leave` o `show`) y `messagingLayout(route, wide)` | RF-3, RF-13 |
| `frontend/src/messaging/inboxState.ts` y su test | C (T7) | `inboxView(outcome)`, `mergeInboxPages`, `refreshFirstPage` y `inboxStatusText` | RF-4 |
| `frontend/src/messaging/time.ts` y su test | C (T7) | `formatInboxTime`, `dayKey`, `formatDayLabel` y `formatMessageTime`, con `Intl` y `timeZone: "Europe/Madrid"` | RF-4, RF-5 |
| `frontend/src/messaging/InboxView.tsx`, `InboxItem.tsx` y `InboxView.test.ts` | C (T7) | Marcado de la bandeja con sus estados | RF-4, RF-13 |
| `frontend/src/pages/MessagesPage.tsx` | C (T7), M (T8) | Acceso, disposición y carga de la bandeja (T7); conversación (T8) | RF-3, RF-4, RF-5, RF-13 |
| `frontend/src/messaging/conversationState.ts` y su test | C (T8) | `mergeMessages`, `groupByDay`, `scrollDecision`, `shouldMarkRead`, `assetStatusLabel(role, availability)` y `conversationStatusText` | RF-5, RF-6, RF-10 |
| `frontend/src/messaging/composer.ts` y su test | C (T8) | `composerReducer` (texto, `clientId`, enviando y error) y `composerKeyAction({ key, shiftKey, isComposing })` | RF-2, RF-11, RF-13 |
| `frontend/src/messaging/ConversationView.tsx`, `MessageComposer.tsx` y `ConversationView.test.ts` | C (T8) | Marcado de la conversación | RF-5, RF-10, RF-13 |
| `frontend/src/detail/contact.ts` y su test | C (T9) | `contactAction(status)` y `contactMessage(outcome)` | RF-1, RF-10, RF-11 |
| `frontend/src/detail/AssetDetailView.tsx`, su test, `AssetDetail.tsx` y `frontend/src/pages/MapPage.tsx` | M (T9) | Botón «Contactar» y paso de `onContact` | RF-1 |
| `frontend/src/pages/PrivacyPage.tsx` y `LegalPages.test.ts` | M (T10) | Sección «Mensajes entre usuarios» | RF-14 |
| `frontend/src/i18n/es.ts` | M (T5–T10) | `messaging.*`, `topBar.messages*`, `detail.contact*` y `privacy.messages*` | Todos los de interfaz |
| `docs/security.md`, `docs/architecture.md` y `AGENTS.md` | M (T10) | Ver T10 | Todos |

Si una tarea necesita otro fichero, para y avisa.

No se tocan:
- `config/asgi.py`;
- `apps/users/*`;
- `apps/core/api.py` (D-G);
- `apps/core/request_body.py`;
- `SessionProvider.tsx`;
- `sessionState.ts`;
- `session.ts`, salvo importar `readCsrfToken`.

## Modelo de datos y migraciones
App `messaging`. Todas las claves ajenas van con `on_delete=PROTECT` y `related_name="+"`. La del bien es por cadena (`"assets.Asset"`): `test_architecture.py` prohíbe importar el modelo.

**`Conversation`**
- `public_id`: `UUIDField(default=uuid4, unique=True, editable=False)`.
- `asset`: FK a `"assets.Asset"`.
- `interested`: FK al usuario.
- `owner`: FK al usuario. Copia del propietario del bien al abrir; el bien no cambia de dueño.
- `created_at`: `DateTimeField`.
- `last_message_at`: `DateTimeField(null=True)`. Nulo mientras no hay mensajes, y así el propietario no la ve.
- Restricciones:
  - `UniqueConstraint(asset, interested)`, `messaging_conversation_unique_pair`;
  - `CheckConstraint(~Q(interested=F("owner")))`, `messaging_conversation_not_self`.
- Índices:
  - `(interested, -created_at)`, `messaging_conv_interested_open`, para el límite diario;
  - `(owner, -last_message_at)`, `messaging_conv_owner_activity`.

**`Message`**
- `public_id`: UUID, único.
- `conversation`: FK a `Conversation`.
- `sender`: FK al usuario.
- `client_id`: `UUIDField`.
- `text`: `TextField`.
- `created_at`: `DateTimeField`.
- `read_at`: `DateTimeField(null=True)`.
- Restricciones:
  - `UniqueConstraint(conversation, sender, client_id)`, `messaging_message_unique_attempt` (nunca global);
  - `CheckConstraint(Range(Length("text"), (1, 2000)))`, `messaging_message_text_length`.
- Índices:
  - `(conversation, id)`, `messaging_msg_conversation_id`, para el historial y «leído hasta»;
  - `(sender, -created_at)`, `messaging_msg_sender_recent`, para el límite por minuto;
  - `(conversation)` con `condition=Q(read_at__isnull=True)`, `messaging_msg_unread`.

Notas:
- No hay copia de la vista previa: el último mensaje sale de una subconsulta.
- Ningún modelo se registra en el panel de administración (test).
- Comandos:
  - `docker compose exec -e DB_HOST=db-inexistente.invalid -u "$(id -u)" backend python manage.py makemigrations messaging` (no lee la BD de desarrollo);
  - `pytest -q config/tests/test_migrations.py` sin cambios pendientes;
  - SQL revisado con `sqlmigrate messaging 0001` sobre la BD de test (AGENTS.md).
- `migrate` sobre la BD de desarrollo solo con el OK expreso del responsable en ese momento. Hace falta antes de la petición de punta a punta de T3.

## Contrato de API
Comunes:
- Todas las vistas son `APIView` con `CsrfEnforcedMixin`, `csrf_before_authentication = True`, `authentication_classes = [SessionAfterCsrfAuthentication]` y `permission_classes = [IsAuthenticated]`, también las de solo lectura (`test_every_project_view_with_the_csrf_first_authentication_declares_it`).
- Esquema: `auth=[{"cookieAuth": []}]` y etiqueta `messaging`.
- Toda respuesta lleva `Cache-Control: no-store` y `Vary: Cookie`. Los errores ya llevan `no-store` por `api_exception_handler`.
- Visitante o cuenta desactivada: 401 `{"code":"not_authenticated"}` con `WWW-Authenticate: Session`, sin consultar las tablas de mensajería.
- Escrituras: 403 `{"code":"csrf_failed"}` sin el token.
- Los ids de conversación y de mensaje son el UUID canónico en minúsculas (`parse_public_id`). Un id mal formado recibe 404, igual que uno inexistente o ajeno.
- Límite de lecturas: `ReadAllowance(UserRateThrottle)`, `rate = "120/min"` y `scope = "messaging_reads"`. Lo gastan todas las operaciones salvo el envío. Se comprueba con `spend_read_allowance(request, view)` antes de la consulta pesada, y un 404 o un 400 no lo gastan. Responde 429 `{"code":"throttled","retry_after":n}` con `Retry-After`.

**1. `POST /api/v1/conversations/`** (`openConversation`): abrir o reabrir.
- Cuerpo: `{"asset_id": "<uuid>"}`. Máximo 1024 bytes (`OPEN_MAX_BYTES`) y `application/json`.
- 201: `Conversation` recién creada. 200: `Conversation` existente (reabierta, con el bien disponible o no).
- 400:
  - `invalid_request`: JSON o tipo mal formados;
  - `invalid_fields {"asset_id":["asset_id_invalid"]}`;
  - `invalid_fields {"asset_id":["asset_is_own"]}`.
- 404: el bien no existe, no es visible o no está disponible y no hay conversación previa. Mismos bytes en los tres casos.
- 413, 429:
  - 10 conversaciones nuevas en 24 h;
  - o el límite de lecturas.
- Orden:
  1. sesión;
  2. cuerpo;
  3. si ya hay conversación de la persona con ese bien, se devuelve 200 aunque se esté en el límite;
  4. bien propio → 400;
  5. bien no visible → 404;
  6. límite diario;
  7. creación.

**2. `GET /api/v1/conversations/?cursor=<opaco>`** (`listConversations`): bandeja.
- 200: `{"results": [ConversationListItem…], "next_cursor": "<str>" | null}`.
- Páginas de 30, ordenadas por actividad (`Coalesce(last_message_at, created_at)`) descendente y, a igual actividad, por `id` descendente.
- El cursor es `<microsegundos>.<uuid de la conversación>` (máximo 60 caracteres, `^\d{1,17}\.[0-9a-f-]{36}$`). El servidor resuelve el UUID entre las conversaciones de la persona y pagina por la tupla (actividad, `id`).
- 400: `invalid_parameters {"cursor":"cursor_invalid"}` si está mal formado, es de otra persona o no existe.

**3. `GET /api/v1/conversations/<str:conversation_id>/`** (`getConversation`)
- 200: `Conversation`.
- 404 uniforme.

**4. `GET /api/v1/conversations/<id>/messages/?before=<uuid>&limit=<n>`** (`listMessages`)
- 200: `{"results": [Message…], "has_more": bool}`. Página en orden ascendente: los `limit` mensajes con `id` menor que el de `before`, o los últimos si no hay `before`.
- `limit` por defecto 30, entre 1 y 50 y solo dígitos ASCII.
- 400:
  - `invalid_parameters {"limit":"limit_invalid"}`;
  - `invalid_parameters {"before":"cursor_invalid"}`: `before` mal formado, de otra conversación o de más de 36 caracteres.
- 404 uniforme. Va antes del 400 y del 429.

**5. `POST /api/v1/conversations/<id>/messages/`** (`sendMessage`)
- Cuerpo: `{"client_id":"<uuid>","text":"…"}`. Máximo `MESSAGE_MAX_BYTES = 24576`: 2000 puntos de código en el peor caso, `\uXXXX\uXXXX` por punto, son 24 000 bytes, más las claves.
- 201: `Message` nuevo. 200: `Message` ya guardado con ese `client_id` (reintento).
- 400:
  - `invalid_request`;
  - `invalid_fields` con `{"text":["text_empty"|"text_invisible"|"text_too_long"|"text_forbidden_character"]}` o `{"client_id":["client_id_invalid"|"client_id_reused"]}`. `client_id_reused` es un `client_id` ya usado con otro texto.
- 404 uniforme; 413; 429 con 20 mensajes en 60 s, sin guardar nada.

**6. `POST /api/v1/conversations/<id>/read/`** (`markConversationRead`)
- Cuerpo: `{"up_to":"<uuid de un mensaje de esta conversación>"}`. Máximo 1024 bytes.
- 200: `{"unread_conversations": n}`.
- 400: `invalid_fields {"up_to":["message_invalid"]}`: id mal formado, inexistente o de otra conversación.
- 404 uniforme; 413; 429.
- Idempotente.

**7. `GET /api/v1/me/unread-conversations/`** (`getUnreadConversationCount`)
- 200: `{"unread_conversations": n}`.

Formas. Todos los campos son obligatorios y van como `read_only` en los serializers de respuesta. Los opcionales de las peticiones no llevan `read_only`.
- `ConversationAsset`: `id` (UUID público del bien), `title`, `category_slug`, `photo_id` (UUID o null; null si el bien no es visible) y `availability` (`CharField` sin enum).
  - Interesado: `available` o `unavailable`. Pausado y propietario inactivo dan los mismos bytes.
  - Propietario: `active` o `paused`.
- `Conversation`: `id`, `role` (`interested` u `owner`, `CharField` sin enum) y `asset`.
- `ConversationListItem`: lo de `Conversation` más:
  - `activity_at` (ISO 8601);
  - `unread_count` (≥ 0);
  - `last_message`: `{"preview": "<máx. 120 puntos de código>", "created_at": …, "from_me": bool}`; nunca nulo, porque la bandeja solo lista conversaciones con mensajes.
- `Message`: `id`, `text`, `created_at` y `from_me`. Sin `read_at`: no hay «visto».
- Ninguna respuesta lleva correo, `pk`, `owner_id`, `sender_id`, `client_id` ni ubicación.

Regeneración, sin tocar la BD de desarrollo:
```
docker compose exec -e DB_HOST=db-inexistente.invalid -u "$(id -u)" backend python manage.py spectacular --format openapi-json --file openapi.json --validate --fail-on-warn --lang en
docker compose exec -e DB_HOST=db-inexistente.invalid backend sh -c "python manage.py spectacular --format openapi-json --file /tmp/openapi.json --validate --fail-on-warn --lang en && diff /tmp/openapi.json openapi.json"
```
Después, en `frontend/`: `npm run api:gen` y `npm run api:check`.

## Contrato del canal en tiempo real
- **Ruta.** `ws(s)://<host>/ws/messaging/`. La URL del cliente sale de `location.host`, con `wss:` si la página es `https:`. En desarrollo, Vite (5173) hace de proxy hacia Uvicorn (8001) y conserva `Origin` y `Host`.
- **Solo servidor → cliente.** Cualquier trama del cliente, de texto o binaria, se responde con un cierre 4400 sin analizarla. `--ws-max-size 1024` corta antes una trama grande.
- **Secuencia de conexión.** Cada rechazo acepta y cierra después, y no se envía nada más:
  1. `OriginGuard`: `Origin` ausente, `null` o fuera de `REALTIME_ALLOWED_ORIGINS` (comparación exacta de esquema, host y puerto, sin comodines) → 4403.
  2. Cookie `sessionid` ausente o mal formada (la valida `SessionStore`, sin consulta) → 4401.
  3. `session_user_id(key)` devuelve `None` (sesión inexistente o caducada, cuenta inactiva, hash distinto o backend desconocido) → 4401.
  4. `ConnectionRegistry.admit`:
     - más de 20 conexiones de la dirección (`ip_bucket(scope["client"][0])`) → la nueva se cierra con 4429;
     - más de 5 de la cuenta → la más antigua recibe `connection.replaced` y se cierra con 4429.
  5. `group_add("u.<id>")` y `accept()`.
  6. Tarea de revalidación cada `REVALIDATE_SECONDS = 30`. Recarga la sesión por su clave sin escribirla: `scope["session"]` es solo una foto. Si deja de valer → 4401.
  7. Vida máxima `MAX_LIFETIME_SECONDS = 3600` → 4000.
- **Desconexión.** Cancela la revalidación, sale del grupo y libera el registro. Tras un cierre, ignora los eventos que lleguen.
- **Aviso.** Tipo interno `conversation.changed`. Lo que se envía es un JSON construido a partir de una lista blanca, nunca el evento reenviado:
  ```json
  {"type": "conversation.changed", "conversation_id": "<uuid>", "unread_conversations": 3}
  ```
  Sin texto, sin remitente y sin datos del bien.
- **Grupos.** Uno por persona, `u.<id>` (ASCII, menos de 100 caracteres, solo dentro de Redis). Se publica:
  - al guardar un mensaje: al destinatario y al remitente (sus otras pestañas), cada uno con su contador;
  - al marcar como leído con cambios: a quien marca.
  - Abrir una conversación no publica nada.
- **Publicación.** `transaction.on_commit(partial(_announce, …), robust=True)`. Dentro:
  - una consulta con el contador de cada destinatario;
  - `async_to_sync` sobre `asyncio.wait_for(layer.group_send(...), 1.0)`;
  - `except Exception` registra `"realtime publish failed: %s %s"` con el tipo de error y el grupo, nunca el texto;
  - con `get_channel_layer()` nulo no hace nada.
- **Códigos de cierre y qué hace el cliente:**

  | Código | Motivo | Cliente |
  |---|---|---|
  | 4400 | Trama del cliente | No reintenta; comprueba la sesión |
  | 4401 | Sin sesión, sesión terminada o cuenta inactiva | No reintenta; comprueba la sesión y, si ha caducado, `session.expire()` |
  | 4403 | Origen no permitido | No reintenta; comprueba la sesión |
  | 4429 | Demasiadas conexiones (cuenta o dirección) | No reintenta |
  | 4000 | Vida máxima | Reconecta con la espera mínima |
  | Cualquier otro (1006, 1001, 1011…) | Caída | Reconecta con la espera creciente |

- **Topes** (desarrollo): 5 conexiones por cuenta, 20 por dirección, ping cada 20 s con 20 s de plazo (inactividad), trama de entrada de 1024 bytes como máximo, vida de 3600 s y revalidación cada 30 s.
- **Residuo hasta la 011.** El registro y el límite de lecturas valen por proceso.

## Lógica
**Backend.**
- **`text.py`** (puro).
  - `normalize_message_text(raw) -> str`: `\r\n` y `\r` pasan a `\n`, y después `strip()`.
  - `message_text_error(raw) -> str | None`, en este orden y sobre el texto con los finales de línea unificados (antes de recortar):
    1. cualquier `Cc` salvo `\n` (C0, DEL y C1; incluye NUL), cualquier `Cs` (reutiliza `contains_lone_surrogate` de `apps/core/text.py`) o U+061C, U+200E, U+200F, U+202A–U+202E o U+2066–U+2069 → `text_forbidden_character`;
    2. vacío tras recortar → `text_empty`;
    3. ningún carácter visible → `text_invisible`. No es visible un carácter de categoría `Zs`, `Zl`, `Zp`, `Cf`, `Mn` o `Me`, el `\n`, ni uno de los rellenos U+115F, U+1160, U+3164, U+FFA0 y U+2800;
    4. más de 2000 puntos de código → `text_too_long`.
  - U+200D y los selectores de variante están permitidos.
- **`rules.py`** (puro).
  - Constantes: `MESSAGES_PER_WINDOW = 20`, `MESSAGE_WINDOW = 60 s`, `CONVERSATIONS_PER_WINDOW = 10`, `CONVERSATION_WINDOW = 24 h`, `PAGE_DEFAULT = 30`, `PAGE_MAX = 50` e `INBOX_PAGE = 30`.
  - `limit_wait(oldest_in_window, count, now, window, maximum) -> int | None`: segundos hasta que sale el más antiguo, con un mínimo de 1.
  - `sender_lock_key(user_id) -> int`: `(MESSAGING_LOCK_NAMESPACE << 32) | user_id`; lanza `ValueError` si `user_id` no cabe en 31 bits.
  - `availability_for(role, *, status, owner_active) -> str`.
  - `parse_page_limit(values) -> int`: una lista, para que un parámetro repetido se vea.
  - `encode_inbox_cursor` y `parse_inbox_cursor`.
- **`selectors.py`.**
  - `participant_condition(user_id) -> Q`: `Q(interested_id=user_id) | Q(owner_id=user_id, last_message_at__isnull=False)`. Es el único predicado: lo usan las vistas, los servicios y la publicación.
  - `conversation_for_participant(*, public_id, user_id) -> dict | None`: `pk`, `role` y lo que pinta el contrato, en una consulta.
  - `inbox_page(*, user_id, cursor, limit) -> (rows, has_more)`, en una consulta:
    - anotaciones de actividad y rol;
    - último mensaje (texto recortado con `Substr(text, 1, 120)`, `created_at` y `sender_id` por subconsulta con `-id`);
    - `unread_count` (subconsulta `Count` sobre el índice parcial);
    - `photo_id` (`first_photo_public_id("asset_id")`, que ya filtra por visible);
    - `asset_status`, `asset_owner_active`, `asset__title`, `asset__category__slug` y `asset__public_id`.
  - `messages_page(*, conversation_id, before_id, limit)`: `limit + 1` filas por `-id` y se invierten.
  - `message_id_in(*, conversation_id, public_id) -> int | None`.
  - `unread_conversation_count(*, user_id)` y `unread_counts(*, user_ids) -> dict`: una consulta con `Exists` y una agregación.
  - `recent_message_count(*, sender_id, since)` y `conversations_opened_since(*, interested_id, since)`: devuelven el recuento y el más antiguo de la ventana.
- **`assets/selectors.py`.**
  - `contactable_asset(*, public_id)`: `filter(visible_asset_condition(), public_id=…).values("pk", "owner_id").first()`.
  - `owned_asset_exists(*, public_id, user_id)`.
- **`services.py`.** Funciones con argumentos por nombre. `clock` debe devolver una hora con zona (`ValueError("now_not_aware")`, como `count_upload`).
  - `open_conversation(*, user_id, asset_public_id, clock) -> (row, created)`:
    1. dentro de `atomic(durable=True)`, `SELECT pg_advisory_xact_lock(%s)` con `sender_lock_key`;
    2. conversación existente con (`asset__public_id`, `interested_id`) → `(row, False)`;
    3. `owned_asset_exists` → `OwnAsset`;
    4. `contactable_asset` nulo → `AssetNotOpenable`;
    5. `now = clock()`; límite diario → `LimitReached(wait)`;
    6. `create(owner_id=asset.owner_id, created_at=now)`;
    7. `(row, True)`.

    Los errores se lanzan fuera del `atomic` y fuera de cualquier `except`.
  - `send_message(*, user_id, conversation_public_id, client_id, raw_text, clock) -> (row, created)`:
    1. `conversation_for_participant` → `ConversationNotFound`;
    2. `message_text_error` y `client_id` → `MessageInputError`;
    3. en `atomic(durable=True)`: bloqueo; mensaje existente con (conversación, remitente, `client_id`) → mismo texto: `(row, False)`; otro texto: `client_id_reused`;
    4. `now = clock()`; recuento de 60 s → `LimitReached`;
    5. `create(...)` y `Conversation.objects.filter(pk=…).update(last_message_at=now)`;
    6. (T4) `announce_after_commit(user_ids={interested, owner}, …)`.

    Decorada con `@sensitive_variables("raw_text", "text")`.
  - `mark_read(*, user_id, conversation_public_id, up_to_public_id, clock) -> int`:
    1. `conversation_for_participant`;
    2. `message_id_in` → `ReadMarkInvalid`;
    3. `Message.objects.filter(conversation_id=…, id__lte=up_to, read_at__isnull=True).exclude(sender_id=user_id).update(read_at=clock())`;
    4. si cambió algo (T4), aviso a `user_id`;
    5. devuelve `unread_conversation_count`.
- **`views.py`.** Solo traduce:
  - lee el cuerpo con `read_json_object(http_request, max_bytes=…)` y `read_text_fields`;
  - llama al servicio con `clock=timezone.now`;
  - traduce los errores (`ConversationNotFound` y `AssetNotOpenable` → `NotFound()`; `LimitReached` → `Throttled(wait)`; `MessageInputError` → `ApiError("invalid_fields", …)`) y los lanza fuera del `except`;
  - después, gasta el límite de lecturas antes de la consulta pesada, serializa y aplica `no-store` y `Vary: Cookie`.
- **`realtime/session.py`.**
  - `session_user_id(key)`: `SessionStore(key).load()` no escribe. Con `_auth_user_id`, `_auth_user_backend` en `AUTHENTICATION_BACKENDS` y `_auth_user_hash`, obtiene el usuario con `backend.get_user` (`EmailPasswordBackend` solo devuelve cuentas activas) y compara el hash con `constant_time_compare(hash, user.get_session_auth_hash())`.
  - No usa `django.contrib.auth.get_user`, que haría `flush()` si el hash no coincide.
  - En producción el consumer recibe `database_sync_to_async(session_user_id)`; en los tests, una corrutina falsa (D-A).
- **`realtime/registry.py`** (puro). `admit(user_id, ip, channel) -> Admission(accepted, evict: list[str])` y `release(channel)`.

**Frontend.**
- **`api/messaging.ts`.**
  - Esquemas `z.strictObject`; `satisfies` contra `components["schemas"][…]`.
  - Campos:
    - `role` con `z.enum(["interested","owner"])`;
    - `availability` según el rol (`superRefine`);
    - `id` con `z.uuidv4()`;
    - `text` entre 1 y 2000;
    - `preview` hasta 120;
    - `unread_count` entero ≥ 0;
    - las listas con un máximo (30, 50) y sin ids repetidos.
  - Peticiones `same-origin`, plazo de 10 s con `runWithTimeout`, `X-CSRFToken` de `readCsrfToken(document.cookie)` y un reintento ante `csrf_failed` tras `sessionClient.whoAmI()`.
  - Resultados:
    - `loaded`, `created` o `reopened`;
    - `notFound` (404);
    - `expired` (401, sin leer el cuerpo);
    - `throttled{retryAfterSeconds}` (429 con `retry_after` válido);
    - `rejected{codes}` (400 `invalid_fields` con los códigos conocidos);
    - `failed{network|timeout|server|invalid}`.
  - Para el JSON usa `readJsonOrUndefined` de `http.ts` y convierte un `TypeError` en red.
- **`reconnect.ts`.**
  - `reconnectDelay(attempt, random)`: `Math.floor(random() * Math.min(30_000, 1_000 * 2 ** attempt))`, la variación aleatoria completa.
  - `closeAction(code)`: `"stop"` para 4400–4499, `"retryNow"` para 4000 y `"retry"` para el resto.
  - `shouldReconnectNow({ hidden, online })`: con la pestaña oculta no se programa ningún intento hasta `visibilitychange` a visible. El contador se reinicia tras 10 s abierto.
- **`realtimeClient.ts`.** Máquina de estados sobre un `createSocket(url)` inyectable.
  - `start()` y `stop()`. `stop` cierra con 1000 y no reintenta.
  - `onNotice(parsed)` solo con un aviso válido; uno inválido se ignora.
  - `onStatus("open"|"down"|"rejected"|"off")`.
  - `onReconnected()` dispara la recarga por REST.
- **`unread.ts`.**
  - `bellBadge(n)`: `null` si es 0 o desconocido, `"9+"` desde 10.
  - `bellLabel(n)`: «Mensajes», «Mensajes: 1 conversación con mensajes sin leer» o «Mensajes: {n} conversaciones con mensajes sin leer».
  - `bellAnnouncement(prev, next)`: vacío en la primera carga y si no cambia.
  - `createCoalescer(run)`: como mucho una en curso y una pendiente.
- **`inboxState.ts`.** `mergeInboxPages` añade sin repetir por `id`. `refreshFirstPage` sustituye la primera página, conserva las cargadas después que no estén en ella y ordena por `activity_at`, con desempate estable.
- **`conversationState.ts`.**
  - `mergeMessages`: fusiona por `id` y ordena por el orden del servidor.
  - `groupByDay(messages)`: separadores por `dayKey` de Madrid.
  - `scrollDecision({ atBottom, incoming })`: `"stick"` o `"offerJump"`.
  - `shouldMarkRead({ visible, atBottom, lastShownId, lastMarkedId })`.
  - `assetStatusLabel(role, availability)`: `null` si `active` o `available`; «Pausado» si `paused`; «No disponible» si `unavailable`.
- **`composer.ts`.**
  - `composerReducer`: el `clientId` se genera al primer envío de un texto (`crypto.randomUUID()` inyectado), se conserva en los reintentos de ese texto y cambia si se edita; ante un fallo conserva el texto; tras el éxito lo vacía.
  - `composerKeyAction`: Intro sin Mayús y sin `isComposing` → `"send"`; Mayús+Intro → `"newline"`.
- **`returnAfterLogin.ts`.**
  - `validReturnPath(raw)`: devuelve `raw` solo si es una cadena que empieza por una sola `/` (no `//`), no lleva `\`, esquema, host ni caracteres de control; si no, `null`. Casos de rechazo obligatorios: `//evil.example`, `https://evil.example`, `/\evil.example`, `javascript:alert(1)`.
  - `loginPathFor(path)`: `/login?next=<path codificado>`, o `/login` si `path` no es válido.

## Interfaz
**Rutas.**
- `/messages`: bandeja. `/messages/` redirige con `replaceState`.
- `/messages/<id>`: conversación. Cualquier segmento llega a la página; un id no válido muestra «no encontrada» sin pedir nada.
- `movesFocusToZone` no mueve el foco al pasar de una a otra dentro de la mensajería: lo hace la página.

**Acceso.** `messagingAccess(status)`:
- `unknown` → no pinta ni pide nada;
- `anonymous` → `replace(loginPathFor(path))`;
- `authenticated` → muestra.

Un 401 en cualquier petición → `session.expire()` y después lo mismo que `anonymous`.

**Disposición** (`useWideLayout`, 900 px). Raíz: `div.h-full.flex`.
- Por debajo de 900 px, una sola columna:
  - en `/messages`, la bandeja;
  - en `/messages/<id>`, la conversación con «Volver» (`btn btn-secondary size-11`). «Volver» hace `back()` si se llegó desde la bandeja (estado `{ fromInbox: true }`, el patrón de `closeDetailAction`) y si no `replace("/messages")`.
- Desde 900 px:
  - `aside` de `w-[340px] shrink-0 border-r` con la bandeja;
  - `section` con la conversación o, en `/messages`, el texto «Elige una conversación».
- Conversación: `flex flex-col min-h-0` con:
  - cabecera (miniatura de 48 px, título en `bdi` con `line-clamp-1 wrap-anywhere`, estado en texto y «Volver» en estrecho);
  - `ol` de mensajes con `flex-1 overflow-y-auto`;
  - redactor `shrink-0`, siempre a la vista.
- A 667 × 375 la conversación ocupa una pantalla: barra de 56 px + cabecera de unos 56 px + redactor de unos 60 px, y unos 200 px para los mensajes.

**Bandeja.**
- `h1` «Mensajes» con `tabIndex={-1}`: destino del foco al llegar.
- Región `role="status" aria-live="polite"` siempre montada:

  | Estado | Texto |
  |---|---|
  | Cargando | «Cargando las conversaciones…» |
  | Vacía | «Aún no tienes conversaciones.» (no es un error) |
  | Con conversaciones | «{n} conversaciones» |
  | Error | El motivo, y debajo «Reintentar» sin datos parciales |

- `ul aria-labelledby` con un `li` por conversación. Cada uno es un `AppLink` de bloque con `min-h-11`:
  - miniatura de 48 px (`photoPath(asset.id, photo_id, "thumb")` o `CategoryImage`);
  - título en `bdi`;
  - «Propietario» o «Interesado»;
  - vista previa `truncate`;
  - hora (`formatInboxTime`);
  - insignia de no leídos con texto para el lector: «{n} sin leer».
- Al pie, «Cargar más» (`btn btn-secondary`) si hay `next_cursor`.

**Conversación.**
- `section aria-labelledby` con un `h2` de `tabIndex={-1}`, destino del foco al abrir.
- Estado del bien en una pastilla `rounded-full border border-ink/20 px-2 text-sm font-semibold`, sin color; un bien activo o disponible no lleva etiqueta.
- `ol aria-label="Mensajes"`:
  - el separador de día es un `li` con un `h3` («Hoy», «Ayer» o «lunes, 7 de diciembre»);
  - cada mensaje es un `li` con `p dir="auto" className="whitespace-pre-wrap wrap-anywhere"`, la hora en `<time>` y «Tú» o el papel en `sr-only`;
  - los propios con `ml-auto bg-ink/6` y los recibidos con `bg-white border border-ink/10`. No hay colores nuevos.
- «Cargar anteriores» arriba, conservando la posición del desplazamiento.
- Si llega un mensaje con la vista más arriba, «Ir al último mensaje» (`btn btn-secondary`, 44 px).
- Región `polite` para el último mensaje recibido: «Nuevo mensaje del {papel}: {texto recortado a 120}», sin robar el foco.
- Redactor:
  - `textarea` con su `label` («Escribe un mensaje», en `sr-only`), `rows=1` que crece hasta 5 líneas y `maxLength` 2000 como ayuda;
  - botón «Enviar» `btn btn-primary` de 44 px con `aria-disabled` mientras no hay texto válido o se está enviando. Se usa `aria-disabled` y no `disabled`, para que el foco no se pierda;
  - el error, bajo el redactor, en `role="status"`, conservando el texto;
  - tras enviar, el foco sigue en el `textarea`.

**Campana.**
- `AppLink` a `/messages` con `btn btn-secondary size-11 px-0 relative`, el icono de campana SVG con `aria-hidden` y `aria-label={bellLabel(n)}`.
- Insignia `absolute -top-1 -right-1 min-w-5 rounded-full bg-ink text-white text-xs` con `aria-hidden`.
- Región `sr-only role="status"` con `bellAnnouncement`.
- Va a la izquierda del avatar, en el mismo grupo. A 375 px: logo de 16 a 60 px, campana de 271 a 315 y avatar de 323 a 367. No se tapan.

**Aviso del canal.**
- Franja `ConnectionNotice` en el flujo, bajo la barra: «Sin conexión en tiempo real. Reconectando…».
- `role="status"`, `text-sm`, alto de 28 px.
- No se superpone a la conversación ni al redactor.
- Se retira al reconectar. No se muestra con 4429 ni sin sesión.

**Contactar** (ficha, `Loaded`).
- `btn btn-primary` de 44 px, «Contactar», bajo el precio.
- Con la sesión por comprobar lleva `aria-disabled`.
- Sin sesión: `navigate(loginPathFor(assetPath(id)))`.
- Con sesión: `openConversation` y después `navigate(conversationPath(id))`.
- Errores en una región `role="status"` junto al botón:

  | Resultado | Texto |
  |---|---|
  | Bien propio | «Este bien es tuyo: no puedes escribirte a ti mismo.» |
  | 404 | «Este bien no está disponible.» |
  | 429 | «Has abierto muchas conversaciones hoy. Inténtalo dentro de {tiempo}.» |
  | Red, plazo o servidor | El texto de `detail.errors` y «Reintentar» |

**`/privacy`.** Sección nueva «Mensajes entre usuarios», tras «Qué datos tratamos y para qué», con tres párrafos (qué se guarda, quién lo ve y cuánto tiempo, más el uso exclusivo) y, al final, el marcador `es.legal.pending`.

**Textos** en `es.messaging`, `es.topBar.messages`, `es.detail.contact*` y `es.privacy.messages*`. Errores de envío:
- `text_empty`: «Escribe un mensaje.»
- `text_invisible`: «El mensaje no tiene ningún carácter visible.»
- `text_too_long`: «El mensaje no puede tener más de 2000 caracteres.»
- `text_forbidden_character`: «El mensaje tiene caracteres no permitidos.»
- 429: «Has enviado muchos mensajes seguidos. Espera {segundos} s.»
- Red, plazo, servidor y sesión, como en el perfil.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| D-P1 Servidor ASGI | a) Uvicorn con `websockets`; b) Daphne; c) Hypercorn | a | b: `daphne` se mete en `runserver` desde `INSTALLED_APPS` y arrastra Twisted. c: árbol mayor y menos usado con Channels | Uvicorn no acepta y cierra por nosotros: los rechazos se hacen a mano (D-E) |
| D-P2 Reparto | a) Redis 8 por digest; b) Valkey; c) `InMemoryChannelLayer` en desarrollo | a (lo decidió el coordinador) | c: no cruza procesos (`runserver` y Uvicorn son dos). b: alternativa anotada | Licencia tripartita de Redis 8 (riesgo); otro servicio en Compose |
| D-P3 Proceso del canal | a) Segundo proceso en el contenedor `backend` con `dev-start.sh`; b) servicio `realtime` aparte; c) todo en ASGI | a | b: no cabe en los comandos permitidos. c: D5 | Un script que vigila dos procesos; el contenedor muere si cae uno |
| D-P4 Vuelta tras entrar | a) Entrega en memoria; b) `?next=` validado; c) `sessionStorage` | b (decidida por el responsable el 11-12-2026) | a: una recarga en `/login` pierde el destino. c: escribe en el navegador | El destino viaja en la dirección: la validación es la única defensa y tiene mutación obligatoria |
| D-P5 Tests asíncronos | a) `async_to_sync` por escenario con `WebsocketCommunicator` y dependencias inyectadas; b) `pytest-asyncio` | a | b: una dependencia más y bucles por test | Cada escenario es una función `async` envuelta |
| D-P6 BD en los tests del consumer | a) Resolutor inyectado (D-A); b) `transaction=True` | a | b: segunda conexión bloqueada y `close_old_connections` | El resolutor real tiene sus propios tests síncronos |
| D-P7 Orden de los mensajes | a) `id` con el reloj leído dentro del bloqueo; b) `created_at` | a (D-D) | b: horas invertidas entre transacciones | El cursor resuelve un UUID a su `id` |
| D-P8 Leído | a) `read_at` por mensaje; b) puntero por participante | a (D-F) | b: contradice RF-14 | Un `UPDATE` de varias filas |
| D-P9 Visibilidad para el propietario | a) `owner` copiado y `last_message_at` nulo; b) `JOIN` al bien en cada consulta | a | b: consultas y un predicado más caros | Una columna redundante |
| D-P10 Cierre al salir | a) Revalidación cada 30 s; b) además, publicación en `LogoutView` | a (D-B) | b: toca `apps/users` y sus tests | Hasta 30 s de canal vivo tras salir |
| D-P11 Límites | a) Recuento en la BD bajo `pg_advisory_xact_lock` por cuenta; b) caché | a | b: contadores por proceso y carreras | Un bloqueo por envío o apertura |
| D-P12 Límite de lecturas | a) Dentro del manejador, al final; b) `throttle_classes` | a | b: el 429 llegaría antes que el 404 y el 400 | Una ayuda de cuatro líneas |
| D-P13 Contrato de abrir | a) `POST /conversations/` con `asset_id`; b) `POST /assets/<id>/conversation/` sin cuerpo | a | b: un cuerpo vacío no pasa por `read_json_object` y la ruta mezcla apps | Un cuerpo pequeño |
| D-P14 Errores | a) Códigos existentes con `params`; b) códigos nuevos | a (D-G) | b: tocar `ERROR_CODES` y su test exacto | El cliente lee los motivos de `params` |
| D-P15 Mismo `client_id` con otro texto | a) 400 `client_id_reused`; b) devolver el guardado | a | b: la pantalla mostraría un texto distinto del escrito | Un código más en el cliente |
| D-P16 Orígenes | a) Lista exacta por entorno; producción derivada de `ALLOWED_HOSTS`; b) `AllowedHostsOriginValidator`; c) variable de entorno | a | b: ignora el puerto y admite `.dominio`. c: no cabe en `READABLE_VALUE` | Producción solo admite `https://` |
| D-P17 Publicación | a) `async_to_sync` en `on_commit` con un plazo de 1 s; b) un bucle propio en un hilo | a, con b como alternativa si el ensayo de T4 ve crecer las conexiones | b: código de hilos sin necesidad demostrada | Ensayo de 1000 publicaciones |
| D-P18 Contador | a) Recarga REST agrupada por aviso; b) número del aviso | a (D-K) | b: avisos desordenados | Una petición por ráfaga |
| D-P19 Botón Enviar | a) `aria-disabled` y guarda; b) `disabled` | a | b: el foco se pierde al pulsarlo | La guarda en el reductor |
| D-P20 Códigos de cierre | a) 4400–4499 sin reintento, más 4429 y 4000; b) solo 4400–4403 | a (D-E) | b: bucles entre pestañas con 4429 | Dos códigos más documentados |

## Blast radius
**Backend.**
- Tests que deben seguir verdes:
  - `config/tests/test_env_template.py`: el bloque Backend debe coincidir con `KNOWN_VARIABLES` y los valores con `READABLE_VALUE`;
  - `test_settings.py` y `test_logging.py`, por `DEVELOPMENT_ENVIRON`;
  - `test_cache_settings.py`: sin alias nuevos;
  - `test_api_settings.py`: sin `THROTTLE_RATES` y sin claves nuevas en `REST_FRAMEWORK`;
  - `test_logging.py`: ningún logger nuevo en los ajustes, solo `getLogger`;
  - `test_env.py`: producción no exige Redis;
  - `test_production.py`;
  - `test_entrypoints.py`, con una entrada más;
  - `test_tooling.py`: ruff en todo el código nuevo;
  - `test_migrations.py`.
- `apps/core/tests/`:
  - `test_csrf_guard.py`: vistas con el mixin y el atributo; `include` sin `app_name`;
  - `test_api.py`: `ERROR_CODES` intacto;
  - `test_api_import.py`: no hay módulos nuevos en `core`.
- `apps/assets/tests/test_architecture.py`:
  - FK por cadena;
  - selectores nuevos solo en `assets/selectors.py`, sin escrituras;
  - `services.py` de bienes intacto.
- `apps/photos/tests/test_public_selectors.py` y `test_selectors.py`, por el parámetro nuevo de `first_photo_public_id`.
- `apps/assets/tests/test_selectors.py`, `test_public_list_api.py` y `test_own_assets_*`.
- Los tests de contrato `photos/tests/test_contract.py`, `places/tests/test_contract.py` y `assets/tests/test_public_detail_contract.py`: el diff de `openapi.json` solo añade.

**CI** (`.github/workflows/ci.yml`):
- `docker compose build` y `run backend pytest -q` levantan ahora también `redis` por `depends_on`;
- `pin-check` vigila el digest de Redis;
- `python-audit` audita los locks nuevos;
- no se toca el flujo.

**Frontend.**
- `route.test.ts`: rutas nuevas y `movesFocusToZone`.
- `TopBar.test.ts`: la campana y el grupo.
- `LegalPages.test.ts`: la lista exacta de h2 de `/privacy` gana «Mensajes entre usuarios»; `anchors(privacy())` sigue vacío.
- `AssetDetailView.test.ts`: botón nuevo.
- `HomePage.test.ts:70`, solo si el responsable decide D-L.
- Con el mismo comportamiento: `session.test.ts`, `sessionState.test.ts`, `LoginPage.tsx` (su `onLeave` cambia en `AppShell`) y `searchHandoff.test.ts`.

**Comportamiento global.**
- El contenedor `backend` arranca con dos procesos y publica 8001 en 127.0.0.1.
- `npm run dev` se reinicia en el host tras cambiar `vite.config.ts`.
- La BD de desarrollo necesita `migrate`, con el OK expreso.

## Riesgos
| Riesgo | Mitigación |
|---|---|
| `channels-redis` abre conexiones por cada bucle de `async_to_sync` y se acumulan | Ensayo en T4: 1000 publicaciones desde el backend y `CLIENT LIST` estable (± 2). Si crece, D-P17 b). Sin tocar la BD de desarrollo |
| La imagen de Redis no arranca con `user: redis` y `cap_drop: ALL` | T1 lo comprueba con `up`. Alternativa: `user: "999:1000"`. Si tampoco, se para y se avisa |
| La revalidación cada 30 s mantiene vivo el canal tras salir | Cumple los 60 s de RF-12; se mide en el navegador (T10) |
| Registro y límite de lecturas por proceso | Residuo anotado en `docs/security.md` para la 011 |
| No hay interfaz para pausar un bien ni cuentas con 10 conversaciones sin leer | RF-10 y «9+» se cubren con pytest y vitest; en el navegador, simulados con `initScript` (anotado en la validación) |
| Para la validación hacen falta dos cuentas aprobadas con contraseña conocida | Las abre el responsable en dos contextos aislados; si no hay, el recorrido de dos cuentas queda como límite |
| No se puede parar el stack para provocar la caída del canal | Caída simulada con un `initScript` que envuelve `WebSocket` y cierra con 1006; la reconexión real se ve tras la recarga de Uvicorn al guardar un `.py` |
| Licencia de Redis 8 (RSALv2, SSPLv1 o AGPLv3) | Anotada en `docs/security.md`, con Valkey como alternativa para la 011 |
| `README` o capturas con las cuentas de prueba | Las capturas se copian fuera del repo antes de commitear (MEMORY.md) |
| El texto de la home se contradice (D-L) | Lo decide el responsable antes de T9 |

## Estrategia de tests
| RF | Cómo se verifica |
|---|---|
| RF-1 | **pytest** (`test_services_open.py`, `test_api_open.py`, `test_concurrency.py`):<br>- crear da 201 y reabrir da 200 con el mismo `id`; un segundo interesado tiene su propia conversación;<br>- bien propio (activo y pausado) → 400 `asset_is_own` sin crear nada;<br>- inexistente, pausado, de propietario inactivo y mal formado → los mismos bytes de 404;<br>- reabrir sobre un bien pausado con conversación previa → 200;<br>- visitante → 401 sin consultar `messaging_*` (`CaptureQueriesContext`);<br>- bloqueo consultivo, consulta, recuento e inserción en este orden dentro de un mismo `SAVEPOINT`;<br>- `IntegrityError` de `messaging_conversation_unique_pair` (simulado) → devuelve la existente;<br>- conversación sin mensajes: el propietario no la ve en la bandeja ni con GET (404).<br>**vitest**: `contactAction` (por comprobar, sin sesión, con sesión); `contactMessage` de cada resultado; `returnPathFor` acepta `/map/assets/<uuid>`, `/messages` y `/messages/<uuid>` y rechaza `//evil.example`, `/\evil`, `/%2f%2fevil`, `javascript:alert(1)`, `/login`, `/map?x=1` y `/messages#x`; `createReturnHandoff` es de un solo uso.<br>**Navegador**: Contactar sin sesión → entrar → vuelta a la ficha; Contactar → conversación; reabrir sin duplicar; dos pestañas a la vez; bien propio |
| RF-2 | **pytest** (`test_text.py`, `test_api_messages.py`):<br>- 2000 puntos de código pasan y 2001 no;<br>- emojis compuestos con U+200D y selectores de variante pasan;<br>- solo U+200B, U+3164, U+2800 o espacios → `text_invisible`;<br>- U+202E, `\t`, NUL (`chr(0)`), U+0085 y un sustituto suelto llegado en JSON (`"\\ud800"`) → `text_forbidden_character`, sin `DataError`;<br>- `\r\n` pasa a `\n` y se recortan los extremos;<br>- `<b>x</b>` se guarda tal cual;<br>- 413 con `Content-Length` de 24577 sin leer el cuerpo;<br>- el mismo `client_id` dos veces da un solo mensaje (201 y 200), y con otro texto da 400 `client_id_reused`;<br>- `client_id` mal formado o en mayúsculas → 400;<br>- `CheckConstraint` de longitud en la BD;<br>- el texto centinela no aparece en `caplog` a DEBUG con `force_debug_cursor`, ni en el informe de excepción (`sensitive_variables`), ni en la URL.<br>**vitest**: `composerReducer` (conserva el texto ante un fallo, mismo `clientId` al reintentar, otro tras editar, vacía al acertar); `sendMessage` clasifica 201, 200, 400 por motivo, 413, 429, 401, red y plazo.<br>**Navegador**: etiquetas como texto, saltos de línea, 2000 caracteres sin espacios sin desbordar, doble clic en Enviar |
| RF-3 | **pytest** (`test_api_privacy.py`), para GET de la conversación, GET y POST de mensajes y POST de leído:<br>- un tercero con sesión recibe el mismo estado, cuerpo y cabeceras que un id inexistente y que uno mal formado;<br>- el 404 llega antes de agotar el límite (se agota con lecturas propias y el ajeno sigue dando 404);<br>- el visitante recibe 401 sin consultas a `messaging_*`;<br>- ninguna respuesta lleva el correo centinela, `pk`, `owner_id` ni `sender_id` (claves exactas por lista blanca);<br>- el aviso no lleva texto (RF-8).<br>**Mutación (a)**.<br>**vitest**: 404 → `notFound` y 401 → `expired` sin leer el cuerpo; `messagingAccess`; `resolveRoute("/messages/xyz")` → `conversation` y la página dice «no encontrada» sin pedir.<br>**Navegador**: tercera cuenta en una conversación ajena → «Conversación no encontrada»; visitante en `/messages/<id>` → entrar → vuelta |
| RF-4 | **pytest** (`test_selectors.py`, `test_api_conversations.py`):<br>- orden por actividad y, a igual actividad, por `id`;<br>- 31 conversaciones dan 30 y un cursor; insertar un mensaje en otra conversación entre páginas no repite ni salta ninguna de las ya paginadas;<br>- cursor mal formado, de otra persona o de 61 caracteres → 400;<br>- `role`, vista previa recortada a 120, `from_me` y `unread_count`;<br>- `photo_id` nulo con el bien pausado;<br>- bandeja vacía → `{"results": [], "next_cursor": null}`;<br>- una conversación sin mensajes no sale en la bandeja del propietario ni en la del interesado, y sale con el primer mensaje;<br>- `django_assert_num_queries` igual con 1 y con 6 conversaciones de dos categorías.<br>**vitest**: `mergeInboxPages` y `refreshFirstPage`; `formatInboxTime` (hoy da la hora, ayer da la fecha; 23:30 UTC del 31-12 es ya 1-1 en Madrid; cambio de hora de octubre); `inboxStatusText`; esquemas estrictos (campo de más o de menos → `invalid`); `InboxView.test.ts` con `react-dom/server` (lista, «Sin mensajes», insignia con texto, error sin lista).<br>**Navegador**: tres anchos, vacía, «Cargar más», «Reintentar» sin red |
| RF-5 | **pytest**:<br>- 30 por defecto, 50 con `limit=50`, 51 o `limit=1x` → 400;<br>- `before` de otra conversación, mal formado o de 37 caracteres → 400;<br>- páginas ascendentes que no se solapan ni dejan huecos aunque se inserte entre páginas;<br>- ids UUID.<br>**vitest**: `groupByDay` con instantes UTC alrededor de la medianoche de Madrid; `formatMessageTime` con `timeZone` fijo; `mergeMessages` sin duplicados; `scrollDecision`.<br>**Navegador**: más de una página, separadores, la vista queda en el último mensaje y «Ir al último mensaje» |
| RF-6 | **pytest** (`test_services_read.py`, `test_api_read.py`):<br>- `up_to` marca solo los recibidos con `id` menor o igual;<br>- un mensaje posterior a X queda sin leer;<br>- los del propio lector no cambian;<br>- es idempotente (segunda vez: 0 cambios y sin aviso);<br>- `up_to` ajeno, inexistente o mal formado → 400 con los mismos bytes;<br>- devuelve el contador.<br>**vitest**: `shouldMarkRead` (oculta, más arriba, ya marcado); un fallo silencioso se reintenta con el siguiente mensaje.<br>**Navegador**: dos pestañas, leer en una baja la campana en las dos |
| RF-7 | **pytest**: el contador cuenta conversaciones y no mensajes; no cuenta los propios ni la conversación vacía; una consulta.<br>**vitest**: `bellBadge` (0 → nada, 9 → «9», 10 → «9+»), `bellLabel`, `bellAnnouncement` (primera carga sin anuncio), sin número si falla; `TopBar.test.ts` (campana con `size-11`, `aria-label`, insignia con `aria-hidden` y la barra anónima sin campana).<br>**Navegador**: 44 × 44, sin solapar a 375, 667 × 375 y 1280 × 800 (`getBoundingClientRect`); «9+» simulado; teclado |
| RF-8 | **pytest** (`test_notifications.py`, `test_consumer.py`):<br>- con `django_capture_on_commit_callbacks(execute=False)` nada se publica antes de confirmar; con `execute=True`, al destinatario y al remitente, cada uno con su contador;<br>- claves exactas del aviso, sin texto;<br>- una capa que falla o tarda más de 1 s → el mensaje se guarda, 201, y un registro sin texto;<br>- sin capa, no hace nada;<br>- el consumer reenvía solo la lista blanca aunque el evento traiga más claves.<br>**vitest**: `realtimeClient` (aviso válido → `onNotice`; inválido, repetido o desordenado → sin error); `createCoalescer`.<br>**Navegador**: dos cuentas en contextos aislados; mensaje recibido sin recargar en la conversación, la bandeja y la campana |
| RF-9 | **vitest** (`reconnect.test.ts`, `realtimeClient.test.ts`):<br>- `reconnectDelay` entre 0 y el tope, creciente y acotado a 30 s;<br>- oculta, no programa nada hasta verse;<br>- `online` reconecta;<br>- contador reiniciado tras 10 s;<br>- 4400–4499 → `rejected` sin reintento;<br>- 4000 → reintento inmediato;<br>- 1006 → `down` y reintento;<br>- al reconectar llama a `onReconnected`.<br>**Navegador**: caída simulada con `initScript` y aviso; reconexión tras recargar Uvicorn; un mensaje llegado mientras tanto aparece; escribir y leer funcionan con el canal caído |
| RF-10 | **pytest**:<br>- `availability_for` en cada combinación;<br>- para el interesado, pausado y propietario inactivo dan los mismos bytes;<br>- `photo_id` nulo;<br>- la conversación sigue: lectura y envío con el bien pausado y con el propietario inactivo;<br>- el propietario ve `paused`.<br>**vitest**: `assetStatusLabel`; `ConversationView.test.ts` (sin etiqueta si está activo; «No disponible» y «Pausado» en texto).<br>**Navegador**: simulado con `initScript` |
| RF-11 | **pytest**:<br>- el mensaje 21 en 60 s → 429 con `retry_after`; a los 60 s del primero (reloj falso) vuelve a funcionar;<br>- la conversación nueva 11 en 24 h → 429;<br>- reabrir, reintentar por `client_id` y un rechazo no gastan;<br>- dos cuentas no se afectan;<br>- orden SQL: bloqueo, recuento e inserción en un `SAVEPOINT`;<br>- carrera simulada (recuento parcheado que ve 19 y después 20) → 429 sin guardar;<br>- 121 lecturas → 429; un 404 no gasta;<br>- `sender_lock_key` fijada.<br>**vitest**: 429 → `throttled` con segundos; el redactor conserva el texto.<br>**Navegador**: ráfaga de 21 |
| RF-12 | **pytest** (`test_origin.py`, `test_consumer.py`, `test_session_resolver.py`, `test_registry.py`, `test_settings.py`):<br>- `Origin` ausente, `null`, `http://evil.example`, `http://testserver:1`, `https://testserver` y `http://sub.testserver` → `connect()` acepta y `receive_output()` da un cierre 4403 sin ningún otro mensaje ni alta en un grupo;<br>- sin cookie o con el resolutor nulo → 4401;<br>- la revalidación que pasa a nulo cierra con 4401 en el siguiente ciclo (intervalo de 0,01 s en el test);<br>- una trama del cliente → 4400;<br>- la sexta conexión de una cuenta cierra la primera con 4429;<br>- la conexión 21 de una dirección → 4429.<br>Resolutor real:<br>- sesión inexistente, caducada, cuenta inactiva, hash distinto y clave mal formada (sin consultas) → `None`;<br>- ningún `INSERT`, `UPDATE` ni `DELETE`.<br>HTTP: una cuenta desactivada con sesión → 401 en escritura sin crear nada. Ajustes: orígenes exactos y producción sin `.dominio`.<br>**Mutación (b)**.<br>**Navegador**: salida con el canal abierto → cierre en 60 s como mucho (`performance` y la pestaña de red); otro origen sin conexión |
| RF-13 | **vitest**: `messagingLayout` (estrecho: una vista; ancho: dos columnas) y `composerKeyAction`.<br>**Navegador** a 375 × 667, 667 × 375 y 1280 × 800:<br>- sin desplazamiento horizontal;<br>- redactor y Enviar a la vista;<br>- «Volver» y Atrás;<br>- foco en la zona anunciada al abrir;<br>- foco en el `textarea` tras enviar;<br>- Intro y Mayús+Intro;<br>- controles de 44 px;<br>- foco visible;<br>- recorrido solo con teclado;<br>- consola sin errores;<br>- contraste de la insignia de la campana (combinación nueva de colores existentes) |
| RF-14 | **vitest** (`LegalPages.test.ts`): la sección «Mensajes entre usuarios» tras la de los datos, con qué se guarda (texto, autor, conversación, cuándo, cuándo se leyó), quién lo ve (los dos participantes y el personal técnico sin herramienta de lectura), cuánto tiempo (hasta la 014) y que no se usan para nada más; acaba con `es.legal.pending`; sigue sin citar normas.<br>**Navegador**: `/privacy` a tres anchos |

**No funcionales:**
- Sin admin: `admin.site._registry` no contiene modelos de `messaging`.
- Las claves ajenas protegen: borrar la cuenta o el bien con una conversación da `ProtectedError`.
- `no-store` y `Vary: Cookie` en cada 200.
- Una respuesta pública existente no cambia (el diff de `openapi.json` solo añade y los tests de la lista y de la ficha pública siguen verdes).

## Pruebas de mecanismo
Procedimiento de D-I:
- `sha256sum` del fichero mutado antes y después, en la copia y en el repositorio;
- una mutación cada vez;
- la suite de la app (`apps/messaging`) completa;
- se anotan en `validation.md`;
- si una sobrevive, se explica o se añade el test.

| # | Mutación | Debe fallar | Tarea |
|---|---|---|---|
| (a) obligatoria | `selectors.py`: `participant_condition` devuelve `Q()` | Los tests del tercero con 404 idéntico (GET de la conversación y de los mensajes, envío y leído) y «el propietario no ve la conversación vacía» | T3 |
| (b) obligatoria | `realtime/origin.py`: `origin_allowed` devuelve siempre `True` | «Origen ausente, nulo o ajeno cierra con 4403» | T4 |
| M3 | `services.py`: el reloj se lee antes del bloqueo | «El reloj se lee tras el bloqueo» (orden SQL más un reloj espía) | T2 |
| M4 | `services.py`: `.exclude(sender_id=user_id)` quitado | «Los mensajes del lector no cambian» | T2 |
| M5 | `notifications.py`: el aviso añade `text` | «El aviso tiene exactamente tres claves» | T4 |
| M6 | `api/messaging.ts`: `z.object` en lugar de `z.strictObject` para `Message` | «Un mensaje con `sender_id` de más es inválido» | T5 |
| M7 | `returnAfterLogin.ts`: sin la comprobación de `//` | «`//evil.example` se rechaza» | T5 |

## Afirmaciones no verificadas
| Afirmación | Quién la verifica | Tarea |
|---|---|---|
| `msgpack`, `redis`, `h11`, `click` y `websockets` tienen ruedas para CPython 3.13 en Linux x86_64 y la imagen se construye con `--only-binary=:all:` | La sesión principal con `docker compose build backend` | T1 |
| `pip-compile -o requirements.txt` con `exec -u "$(id -u)"` escribe en el bind mount | El implementer con el comando de D-H | T1 |
| `redis:8-alpine` arranca con `user: redis` y `cap_drop: ALL`; sin `protected-mode` acepta conexiones desde la red de Compose | La sesión principal con `up -d --no-deps redis backend` y su healthcheck | T1 |
| `channels` 4.3 no necesita estar en `INSTALLED_APPS` para la capa ni para el consumer | El implementer, con Context7 y el arranque de T4 | T1, T4 |
| `get_channel_layer()` devuelve `None` sin `CHANNEL_LAYERS` | Context7 y un test | T4 |
| Uvicorn de la versión del lock admite `--ws websockets-sansio`, `--ws-max-size`, `--ws-ping-*`, `--no-server-header`, `--lifespan off` y `--reload` por sondeo sin `watchfiles` | Context7 y `uvicorn --help` en el contenedor | T4 |
| `WebsocketCommunicator.connect()` devuelve `(True, None)` tras aceptar y el cierre posterior llega por `receive_output()` como `websocket.close` con su código | Test de T4 (en rojo primero) | T4 |
| `async_to_sync` en el hilo de los tests crea su bucle sin `AF_INET` (el `socketpair` de Linux es `AF_UNIX`) y la `InMemoryChannelLayer` funciona dentro de un mismo escenario | Test de T4 | T4 |
| `SessionStore(key).load()` de una clave inexistente o caducada no escribe | Test con `CaptureQueriesContext` | T4 |
| `EmailPasswordBackend.get_user` devuelve `None` para una cuenta inactiva (heredado de `ModelBackend`) | Test del resolutor | T4 |
| `channels-redis` no acumula conexiones con `async_to_sync` por publicación | Ensayo de 1000 publicaciones y `CLIENT LIST` desde el backend | T4 |
| El proxy de Vite con `ws: true` y `changeOrigin: false` conserva `Origin: http://localhost:5173` | Navegador con la pestaña de red | T4 |
| drf-spectacular con `--fail-on-warn` acepta `CharField` sin enum en `role` y `availability` y un parámetro de ruta `str` documentado con `OpenApiParameter` | Regeneración de T3 | T3 |
| `Substr` y la subconsulta del último mensaje no rompen el número constante de consultas | Test de T3 | T3 |
| `first_photo_public_id("asset_id")` sirve para `OuterRef` desde `Conversation` | Test de T3 | T3 |
| `Intl.DateTimeFormat("es-ES", { timeZone: "Europe/Madrid" })` en Node 22 da los nombres de los días en castellano y respeta el cambio de hora | vitest de T7 | T7 |
| Chrome no pierde el foco del `textarea` al pulsar un botón con `aria-disabled` | Navegador | T8 |
| Un `initScript` del MCP puede sustituir `WebSocket` para simular la caída | Navegador | T10 |

## Maqueta aprobada (D7)
Llegó por mensaje del responsable, no por fichero. Se aplica con los estilos del repositorio; las diferencias se anotan en `validation.md`.
- **Campana:** a la derecha de la cabecera, junto a lo que ya haya. Insignia roja en su esquina superior derecha, de 18 px de alto como mínimo y texto de 11 px; «9+» desde 10; `aria-label` con el número.
- **Fila de la bandeja:**
  - miniatura de 44 × 44 con radio 8 (icono si no hay foto);
  - nombre de la otra parte (con más peso si hay no leídos) y la hora a la derecha;
  - debajo, el título del bien en gris;
  - debajo, la vista previa en una línea, con «Tú: » si es propia, y una píldora con los no leídos.
- **Conversación:**
  - cabecera con flecha de atrás (solo en una columna), nombre de la otra parte y título del bien;
  - burbujas de 75 % como máximo: las propias a la derecha en tono de acento, las ajenas a la izquierda en gris; hora pequeña dentro, abajo a la derecha;
  - separador de día centrado.
- **Bien en pausa:** franja de aviso bajo la cabecera de la conversación: «Este bien está en pausa. Podéis seguir escribiéndoos.»
- **Sin conexión:** franja bajo la cabecera de la página: «Reconectando… los mensajes nuevos pueden tardar».
- **Redactor:** textarea de una línea que crece, `maxlength` 2000, marcador «Escribe un mensaje», botón con icono y `aria-label` «Enviar». Error debajo, en rojo:
  - vacío: «Escribe algo antes de enviar.»;
  - límite: «Has enviado muchos mensajes seguidos. Espera un minuto.»
- **Desde 900 px:** bandeja de 340 px a la izquierda; sin conversación elegida, «Elige una conversación» centrado.
- Donde esta descripción y los textos del plan difieren, manda esta descripción.

## Autorizaciones de operación del responsable (11-12-2026)
- `docker compose exec backend python manage.py migrate` sobre la BD de desarrollo, solo para las migraciones de `messaging`, y solo si crean tablas o índices nuevos (si alteran o borran algo existente, se para). Antes de ejecutarlo se anota la orden de vuelta atrás (`migrate messaging zero`). La validación en navegador va sobre la BD de desarrollo.
- Añadir `REDIS_HOST` y `REDIS_PORT` al `.env` (solo añadir líneas) y las mismas claves, sin valores secretos, a `.env.example`.

## Skills que aplican
- `sdd`: flujo, plantillas, una tarea cada vez y validación.
- `django-drf`:
  - capas;
  - 404 frente a 403 (aquí solo 404);
  - 401 con la clase configurada;
  - N+1 con `django_assert_num_queries`;
  - locks sin `--no-index`;
  - migraciones (preguntar antes);
  - fugas (marca centinela, `caplog` y `force_debug_cursor`);
  - pruebas de mecanismo.
- Context7 para:
  - Channels 4.3 (`WebsocketCommunicator`, `as_asgi(**kwargs)`, `InMemoryChannelLayer`, `get_channel_layer`);
  - channels-redis;
  - Uvicorn (opciones de la línea de órdenes);
  - drf-spectacular;
  - Zod 4.

Comandos:
- pytest: `docker compose exec backend pytest -q`.
- ruff: `docker compose exec backend sh -c "ruff check . && ruff format --check ."`; para formatear, `docker compose exec -u "$(id -u)" backend ruff format <ficheros>`.
- Comprobación de fijado: `sh tools/check-pins.sh .`.
- Auditoría: `pip-audit` como indica `docs/supply-chain.md`; `npm audit --omit=dev --audit-level=low`.
- Frontend (en `frontend/`): `npx vitest run`, `npm run build`, `npx eslint <ficheros>`, `npm run api:gen` y `npm run api:check`.
- Stack: solo la sesión principal, y solo `docker compose build backend` y `docker compose up -d --no-deps redis backend`.
