# Arquitectura

## Estructura
```
backend/
├── manage.py              # Resuelve DJANGO_ENV antes de cargar Django
├── docker-entrypoint.sh   # Espera a la BD (wait_for_db) y ejecuta la orden del contenedor
├── dev-start.sh           # Orden del contenedor en desarrollo: runserver (8000) y Uvicorn del canal (8001); sale con error si cae uno
├── conftest.py            # Guarda de la BD de test y fixtures: bloqueo de la red y csrf_client (exige CSRF)
├── config/
│   ├── env.py             # Único lector de os.environ; valida sin mostrar valores. UNLISTED_VARIABLES: las que se leen si existen y no van en .env.example (RESEND_API_KEY)
│   ├── log_redaction.py   # Formatter que tapa secretos en los logs de producción
│   ├── settings/
│   │   ├── base.py        # Común y seguro por defecto (DEBUG=False, UTC, es); correo por consola, plantillas y estáticos del panel
│   │   ├── development.py # DEBUG según DJANGO_DEBUG; BD desde el entorno; SMTP de Resend solo si existe RESEND_API_KEY
│   │   ├── test.py        # DEBUG siempre apagado; BD rentradar_test
│   │   └── production.py  # Rechaza la configuración insegura
│   ├── urls.py            # api/v1/ y el panel de Django en backoffice/
│   ├── wsgi.py            # Mismo resolvedor que manage.py; es lo que sirve gunicorn
│   ├── gunicorn.conf.py   # Servidor de la API: síncrono, un hilo por proceso, sin registro de acceso
│   ├── realtime_asgi.py   # Aplicación ASGI del canal en tiempo real: solo websocket, HTTP recibe un 404 fijo; no hay otra entrada ASGI
│   └── tests/
└── apps/                  # Una carpeta por app: core y las de dominio
    ├── core/
    │   ├── db_wait.py     # Espera a la BD con reloj y pausa inyectados
    │   ├── text.py        # Detección de caracteres de control y de sustitutos Unicode sueltos, y su validador de Django
    │   ├── errors.py      # Error de dominio (solo campos y códigos) y traducción de errores de Django
    │   ├── db.py          # run_guarded: guardado protegido que traduce las restricciones de la BD a códigos
    │   ├── api.py         # ApiError, códigos de error de la API con su estado HTTP y manejador de excepciones de DRF (formato único)
    │   ├── serializers.py # ApiErrorSerializer: el componente ApiError de la descripción de la API
    │   ├── csrf.py        # enforce_csrf y CsrfEnforcedMixin: CSRF explícito para vistas anónimas; con csrf_before_authentication y SessionAfterCsrfAuthentication el token se exige antes de autenticar
    │   ├── request_body.py # read_json_object (cuerpo JSON acotado en bytes), read_text_fields y declared_length
    │   ├── negotiation.py # Negociación de contenido que siempre elige JSON y no importa rest_framework.views
    │   ├── middleware.py  # mark_response_cookieless y el middleware que limpia las cookies de las respuestas marcadas; RequestBodyLimitMiddleware, el tope del cuerpo de las vistas con limits_request_body
    │   ├── throttling.py  # IpRateThrottle: la clave por dirección (cubo de ip_bucket) que comparten los límites públicos de la ficha y de las fotos
    │   ├── ip.py          # ip_bucket: el cubo de una IP para los límites (IPv6 por /64, IPv4 mapeada como IPv4), solo con la biblioteca estándar
    │   ├── session_store.py # SessionStore: el motor de sesión de BD con una clave mal formada como «sin sesión»
    │   ├── management/commands/wait_for_db.py
    │   └── migrations/    # 0001 declara la extensión PostGIS (necesaria en BD gestionadas)
    ├── users/             # Usuario identificado por email
    │   ├── models.py      # User y su gestor (normaliza el email y delega el alta en el servicio)
    │   ├── services.py    # Alta de usuarios y superusuarios, registro (register_user, que crea la cuenta inactiva, y reglas de contraseña), cambio de email
    │   ├── backends.py    # EmailPasswordBackend: authenticate devuelve también la cuenta inactiva con su contraseña; get_user solo admite activas
    │   ├── selectors.py   # notice_recipients: emails de los superusuarios activos
    │   ├── notifications.py # Aviso por correo de una cuenta pendiente: lo envía en un hilo con espera máxima y sin dejar datos personales en los registros
    │   ├── admin.py       # Panel de Django: UserAdmin propio (solo is_active editable, sin altas ni borrados estándar, acciones «Aprobar» y «Eliminar la cuenta seleccionada») y Group fuera del panel
    │   ├── deletion.py    # Borrado de cuenta: delete_account (transacción duradera, orden explícito, ficheros tras confirmar) y deletion_summary (cifras de la confirmación)
    │   ├── deletion_texts.py # Textos y plurales del panel de borrado, funciones puras
    │   ├── templates/admin/users/user/ # Confirmación del borrado y enlace en la ficha
    │   ├── login.py       # Prefiltro de forma (is_queryable_email, is_checkable_password), check_credentials y ACCOUNT_INACTIVE
    │   ├── throttling.py  # client_bucket, RegistrationThrottle y los límites de la entrada: LoginIpThrottle, login_pair_key y LoginFailureLimit
    │   ├── serializers.py # Lista blanca de la sesión (solo el email), RegistrationPendingSerializer y esquemas de la documentación del registro y de la entrada
    │   ├── views.py       # RegisterView, LoginView, CurrentSessionView («quién soy») y LogoutView
    │   └── urls.py        # auth/register/, auth/session/, auth/logout/ y auth/login/, montadas bajo api/v1/ en config/urls.py
    ├── categories/        # Lista cerrada de categorías
    │   ├── models.py      # Category y la normalización de su nombre
    │   ├── services.py    # save_category: valida, normaliza y guarda
    │   └── migrations/    # 0002 siembra las once categorías; 0003 añade Esquí
    ├── assets/            # Bienes en alquiler y privacidad de su ubicación
    │   ├── location.py    # Función de aproximación (pura): centro de la celda de la cuadrícula
    │   ├── rules.py       # Reglas de los campos (puras): texto, precio, radio, estado, coordenadas
    │   ├── zone.py        # parse_zone (puro): valida los cuatro límites de la zona y devuelve Zone o ZoneError
    │   ├── filters.py     # parse_filters y parse_public_query (puros): validan category y q y los unen con la zona; devuelven PublicQuery o ZoneError
    │   ├── folding.py     # Tabla de plegado (mayúsculas y tildes) y fold_for_search, la misma que usa la columna title_folded
    │   ├── selectors.py   # visible_assets_in_zone: bienes visibles de una zona, con filtros opcionales de categoría y de título, solo con campos públicos y el id de la primera foto en la misma consulta · visible_asset_detail: la ficha de un bien visible, con la lista blanca DETAIL_FIELDS · assets_owned_by: los bienes de un propietario, con la lista blanca OWN_FIELDS
    │   ├── visibility.py  # visible_asset_condition: el Q de «bien activo de propietario activo», con prefijo opcional para llegar desde otro modelo
    │   ├── models.py      # Asset: ubicación exacta y pública en campos separados, CHECK con nombre; title_folded (columna generada con el título plegado, solo para buscar)
    │   ├── services.py    # create_asset y update_asset: única vía de escritura de bienes
    │   ├── serializers.py # Forma JSON de la lista pública (once campos), de la ficha (PublicAssetDetailSerializer, nueve) y de la propia (ocho, OwnAssetSerializer) y esquemas de respuesta de la documentación
    │   ├── views.py       # PublicAssetListView y PublicListThrottle: la lista pública, sin sesión, con límite y con los filtros category y q · PublicAssetDetailView y PublicAssetDetailThrottle: la ficha pública · OwnAssetListView y OwnAssetListThrottle: la lista de la cuenta con sesión
    │   ├── urls.py        # Rutas public/assets/, public/assets/<id>/ y me/assets/, montadas bajo api/v1/ en config/urls.py
    │   ├── demo.py        # Datos puros de los 25 bienes de demostración y DEMO_PHOTOS, los ficheros de foto de los dos que las llevan (no importa el modelo)
    │   ├── management/commands/create_demo_assets.py  # Comando de demostración: solo en development y test, en una transacción
    │   └── migrations/    # 0001 depende de categories.0001, no de la semilla
    ├── photos/            # Fotos de los bienes: subida con recorte, vista previa y borrado, sin metadatos
    │   ├── models.py      # Photo (id público, clave de almacenamiento y tamaño de la versión grande) y PhotoUploadWindow (contador horario por cuenta)
    │   ├── rules.py       # Reglas puras: identificadores, rectángulo, tamaños, orientación EXIF, cajas del contenedor HEIF y decisión de la ventana horaria
    │   ├── imaging.py     # Pillow: identify (abre sin descodificar), render_photo (las dos versiones en WebP) y render_preview (JPEG)
    │   ├── upload.py      # Lector del multipart en memoria: SinglePhotoUploadHandler y read_photo_form
    │   ├── storage.py     # photo_storage (FileSystemStorage con 0600 y 0700) y los nombres de los dos ficheros
    │   ├── services.py    # upload_photo, preview_photo, delete_photo, count_upload y DecodeSlots · render_whole_photo y add_photos_if_none, que usa el comando de demostración
    │   ├── selectors.py   # Con _VISIBLE (la condición de assets/visibility.py con el prefijo asset__) como definición de lo visible: photos_of_visible_asset, visible_photo_key y first_photo_public_id (la subconsulta de la lista) · photo_count y las consultas de claves del comando de limpieza
    │   ├── cleanup.py     # Recorrido y borrado de huérfanos sobre el descriptor de la raíz, sin seguir enlaces
    │   ├── errors.py      # Errores de dominio, sin valores
    │   ├── serializers.py # Photo (id, width, height) y esquemas de la documentación
    │   ├── views.py       # AssetPhotoListView (subir), AssetPhotoPreviewView y AssetPhotoView (borrar) · PublicAssetPhotoView y PublicPhotoThrottle: la foto pública
    │   ├── urls.py        # assets/<id>/photos/, assets/<id>/photo-preview/ y assets/<id>/photos/<id>/, bajo api/v1/, y public/assets/<id>/photos/<id>/<tamaño>/
    │   ├── management/commands/add_demo_photos.py  # Fotos de demostración: solo en development y test, con la carpeta como argumento
    │   ├── management/commands/clean_orphan_photos.py  # Comando de limpieza: por defecto solo lista
    │   └── migrations/    # 0001 crea Photo y PhotoUploadWindow
    ├── places/            # Municipios de España y sus sugerencias de búsqueda
    │   ├── rules.py       # Reglas puras: texto de búsqueda, formas buscables, ámbito de España y la cita
    │   ├── parsing.py     # parse_municipality_file (puro): valida el fichero y devuelve las filas o un FileError con código y línea
    │   ├── data/          # municipalities_ngmep_2026.csv (ISO-8859-1, CRLF, sin tocar) y ATTRIBUTION.txt
    │   ├── models.py      # Municipality: código INE único, punto en geography y CHECK con nombre
    │   ├── services.py    # load_municipalities: carga atómica e idempotente (upsert por código INE), con el recuento de total, altas, cambios y bajas
    │   ├── selectors.py   # suggest_municipalities: las sugerencias de un texto con el máximo que se le pasa, solo con el ORM
    │   ├── serializers.py # Lista blanca de seis campos y esquemas de la documentación
    │   ├── views.py       # MunicipalitySuggestionView y su límite propio de 120 por minuto
    │   ├── urls.py        # Ruta public/municipalities/, montada bajo api/v1/ en config/urls.py
    │   ├── management/commands/load_municipalities.py  # Orden de carga: recibe la ruta del fichero
    │   └── migrations/    # 0001 crea Municipality
    ├── messaging/         # Conversaciones entre interesado y propietario, y su canal de avisos
    │   ├── models.py      # Conversation (bien, interesado, propietario copiado al abrir y last_message_at) y Message (remitente, client_id del intento, texto y read_at), con restricciones e índices con nombre y claves PROTECT
    │   ├── text.py        # normalize_message_text y message_text_error (puros): texto de 1 a 2000 puntos de código y lista cerrada de caracteres prohibidos
    │   ├── rules.py       # Reglas puras: ventanas y topes, limit_wait, sender_lock_key, availability_for, parse_page_limit y el cursor de la bandeja
    │   ├── selectors.py   # participant_condition (el único predicado de participante), bandeja, historial y contadores de no leídos en consultas de número constante
    │   ├── services.py    # open_conversation, send_message y mark_read, con el reloj inyectado y leído dentro del bloqueo consultivo de la cuenta
    │   ├── errors.py      # Errores de dominio sin valores: bien no abrible o propio, conversación inexistente, texto, límite y marca de leído no válida
    │   ├── serializers.py # Listas blancas de las respuestas y esquemas de la documentación de las peticiones
    │   ├── views.py       # Vistas con sesión y CSRF explícito: abrir, bandeja, conversación, mensajes, enviar, leído y contador; ReadAllowance, el límite de 120 lecturas por minuto
    │   ├── urls.py        # conversations/…, y me/unread-conversations/, bajo api/v1/ en config/urls.py
    │   ├── notifications.py # announce_after_commit y publish: el aviso sin texto, tras confirmar, con plazo de 1 s y sin error si falla
    │   ├── realtime/      # El canal, sin la API: origin.py (OriginGuard), session.py (resolutor que no escribe), registry.py (topes de conexiones), consumer.py (NoticeConsumer) y routing.py (build_application)
    │   └── migrations/    # 0001 crea Conversation y Message
    └── <app>/
        ├── models.py
        ├── services.py    # Escrituras y reglas de negocio
        ├── selectors.py   # Lecturas (querysets con select_related, annotate…)
        ├── serializers.py # Solo traducen entre JSON y Python
        ├── views.py       # Solo traducen entre HTTP y servicios/selectores
        ├── migrations/
        └── tests/

deploy/
├── docker-compose.prod.yml  # Producción: proxy, api, realtime, db, redis y certbot (solo bajo demanda); las imágenes propias por etiqueta de commit
├── proxy/                   # Imagen de nginx: compila el frontend, plantilla del servidor, fragmentos (proxy, tls, gzip, spa) y el log de acceso sin `q`
├── bin/                     # deploy, rollback, post-check (equipo) y server-deploy, backup, restore-check, generate-secrets, run-job, compose (servidor)
└── cron/rentradar           # Tareas programadas: copia, limpieza de fotos, registros de acceso y certificado
```

## Selección de entorno
`DJANGO_ENV` (`development`, `test` o `production`) decide el módulo de settings. `manage.py`, `wsgi.py` y `realtime_asgi.py` llaman a `configure_settings_module()`, que siempre sobrescribe `DJANGO_SETTINGS_MODULE`. Un valor distinto de los tres impide arrancar. pytest usa siempre `config.settings.test` (`--ds` en `pyproject.toml`).

## Capas
Las vistas y los serializers no contienen reglas de negocio ni hacen consultas propias: las escrituras van en `services.py` y las lecturas en `selectors.py`. Los tests de cada app viven en `apps/<app>/tests/`; los de configuración, en `config/tests/`.

## Errores de dominio
Los servicios no devuelven los errores de Django tal cual: los traducen a `DomainValidationError`, una subclase de `ValidationError` que solo contiene campos y códigos estables en inglés (`email_taken`, `name_too_long`…), nunca el valor recibido ni sus parámetros. Cada servicio expone sus códigos como constantes, y un test compara el conjunto con la tabla del plan.
- `translate_validation_error` convierte cada par (campo, código de Django) en un par (campo, código de dominio); lo que no está en el mapa pasa a `validation_failed`. El campo de destino puede ser otro: la violación de una restricción de unicidad con `Lower` llega en `__all__` y se coloca en su campo.
- `run_guarded(write, constraint_codes)` (en `core/db.py`) ejecuta el bloque entero dentro de un `atomic`, captura el `IntegrityError` fuera de él, lee el nombre de la restricción (`diag.constraint_name`, sin leer el mensaje, que lleva el valor) y devuelve `(resultado, códigos)`. El servicio lanza el error de dominio fuera de cualquier `except`, de modo que no queda encadenado al error original. Lo usan users, categories y assets.
- Antes de salir del bloque ejecuta `SET CONSTRAINTS ALL IMMEDIATE` y después `ALL DEFERRED`: una clave foránea violada salta dentro del `try` y se traduce, en lugar de saltar en el `COMMIT` de una transacción exterior, y las restricciones quedan diferidas sea cual sea el modo con el que se entró. Si el bloque falla, el savepoint restaura el modo de entrada.
- Un `DomainValidationError` lanzado dentro de `write` deshace el `atomic` y sale tal cual; un `DatabaseError` que no es de integridad se propaga.
- Una restricción desconocida o sin nombre (un `NOT NULL`) da `constraint_violated`.

## Ubicación de los bienes
- Cada bien guarda dos ubicaciones en campos `geography` separados. La exacta es privada. La pública es la única que se muestra o se usa para buscar, y se deriva de la exacta y del radio de privacidad (500, 1000 o 2000 m).
- `approximate_location` proyecta la coordenada a EPSG:3035, localiza la celda cuadrada de lado igual al radio (los bordes inferior e izquierdo pertenecen a la celda) y devuelve su centro en latitud y longitud, a 6 decimales. No consulta la BD ni la red, y crea las referencias espaciales en cada llamada porque GDAL no es seguro entre hilos. Cambiar la proyección o el origen movería todas las celdas ya publicadas.
- `create_asset` y `update_asset` son las únicas funciones que escriben bienes, y solo `services.py` obtiene `Asset` y `approximate_location` (lo vigila un test por AST). No admiten una ubicación pública ni un propietario nuevo: fallan con un `TypeError`. La hora entra como parámetro. Fuera de `apps/assets`, el servicio solo se usa importando por nombre esas dos funciones y nadie llega a la app por `get_app_config("assets")`; otro test por AST lo vigila.
- `update_asset` bloquea la fila con `select_for_update` como primera lectura del bien, compara con el estado guardado y escribe solo las columnas que cambian. Con el bien activo no deja cambiar la ubicación exacta ni el radio.
- Las FK de `owner` y `category` son `PROTECT` y sin `related_name`: borrar un usuario o una categoría con bienes se rechaza, también al revertir la semilla de categorías o la migración de Esquí.
- Ni los errores, ni `str()` ni `repr()` ni los logs contienen coordenadas. `test_leaks.py` lo comprueba con coordenadas centinela en 22 formas.

## API pública
La lista pública (`GET|HEAD /api/v1/public/assets/`) no autentica al visitante ni toca la sesión: `authentication_classes` está vacío y la respuesta no depende de cookies ni de cabeceras. El límite de peticiones (`PublicListThrottle`) se aplica antes de comprobar el método y de validar la zona y los filtros, y cuenta por `REMOTE_ADDR` (`NUM_PROXIES = 0`). `category` y `q` son opcionales: `parse_public_query` los valida junto con la zona dentro de `get`. Si fallan a la vez zona y filtros, `invalid_parameters` lleva los códigos de todos; `zone_inverted` y `zone_too_large` solo salen si los filtros son válidos. El selector los aplica en la misma consulta; la comparación del texto usa `title_folded`, una columna generada por `translate()` con la tabla de `folding.py`, y el texto buscado no se registra en logs ni se devuelve en los errores. Todas las respuestas de la vista, errores incluidos, llevan la marca de `mark_response_cookieless` y salen sin cookies. Los errores salen con `Cache-Control: no-store`, y solo el 200 es cacheable. El módulo de negociación no importa `rest_framework.views`: DRF resuelve esa clase al importar la vista. Aunque exista el middleware de autenticación, la vista sigue sin leer la sesión: un test cuenta sus consultas y exige que ninguna toque `django_session`, también con una cookie de sesión válida, caducada o mal formada. Con una cookie mal formada, también la de nulos, `SessionMiddleware` añade a la respuesta el borrado de la cookie y la marca lo quita.

## Ficha pública y fotos servidas
`GET|HEAD /api/v1/public/assets/<id>/` (`getPublicAssetDetail`, en `apps/assets`) y `GET|HEAD /api/v1/public/assets/<id>/photos/<id>/<tamaño>/` (`getPublicAssetPhoto`, en `apps/photos`) sirven la ficha de un bien y sus fotos. Ninguna escribe y las dos son anónimas.
- **Permisos**: no hay respuesta «prohibido» y las cuentas no cambian lo que se ve. `authentication_classes` está vacío, así que nunca se lee la sesión (un test cuenta las consultas, también con una cookie válida, caducada o mal formada). Todas las respuestas, errores incluidos, llevan la marca de `mark_response_cookieless` y salen sin `Set-Cookie`, tampoco el que borraría una cookie mal formada.
- **404 único**: un bien que no existe, está pausado o tiene al propietario desactivado, y una foto que no existe o es de otro bien, dan el mismo 404 a cualquier persona, también al propietario, que ve su bien pausado en el perfil. `visible_asset_detail` y `visible_photo_key` devuelven `None` y la vista no distingue los casos. `visible_asset_condition`, en `assets/visibility.py`, es la única definición de «bien activo de propietario activo»: la usan la lista, la ficha, el acceso del propietario y, con el prefijo `asset__`, las fotos (`_VISIBLE`, que reutiliza la subconsulta de la lista). El módulo solo importa de `assets.models` y de Django. La foto solo se busca junto con el bien al que pertenece.
- **Entrada**: los identificadores del bien y de la foto solo se admiten en su forma canónica (`parse_public_id`) y el tamaño es `large` o `thumb` (`parse_photo_size`). Si no, 400 `invalid_parameters` sin consultar la BD.
- **Campos de la ficha**: nueve, de la lista blanca `DETAIL_FIELDS` con `.values()`: `title`, `category_slug`, `category_name`, `description`, `price`, `currency`, `price_unit`, `privacy_radius` y `photos` (`public_id`, `width` y `height`, en orden de subida y como mucho diez). Sin coordenadas, sin propietario, sin identificador interno y sin estado.
- **Fotos**: la vista lee el fichero de `photo_storage` y lo devuelve como `HttpResponse` con `image/webp`, no como `FileResponse`, para que ninguna cabecera lleve la clave interna ni un nombre de fichero. Son los bytes que se guardaron: un solo bloque `VP8 ` y ninguno de `EXIF`, `XMP` ni `ICCP`. La vista lleva `limits_request_body = True`. Si falta el fichero, 404 como cualquier foto no visible; si el almacén no puede leerlo (permisos, disco), `read_photo` lanza `PhotoStorageUnavailable` y la vista responde 503 `service_busy` con `no-store` y sin cookies, y el registro lleva solo la clase de la excepción.
- **Límites**: `PublicAssetDetailThrottle` (60 por minuto) y `PublicPhotoThrottle` (600), por dirección y en ámbitos separados, con `IpRateThrottle`. Las fotos tienen más porque una ficha pide hasta diez, con una versión por foto gracias a `srcset`. Se aplican antes del 405 y de validar, y el 429 lleva los segundos que hay que esperar. Cuentan en `LocMemCache`, por proceso.
- **Caché**: el 200 de la ficha sale con `public, max-age=60` y `Vary: Accept-Encoding`; el de la foto, con `public, max-age=300` y sin `immutable`. Los errores salen con `no-store`. Un bien pausado o una foto borrada pueden seguir viéndose en las cachés hasta cinco minutos.
- **Lista pública**: gana `photo_id` en cada bien, el id público de su primera foto en orden de subida o `null`. Sale de una `Subquery` con `OuterRef` en la misma consulta de los bienes, sin consulta por bien, y solo nombra fotos visibles.
- **Dependencias entre apps**: `assets` importa `photos.selectors` y `photos.rules`, nunca `photos.services`, que importa de `assets` y crearía un ciclo.
- **Comando de demostración**: `manage.py add_demo_photos <carpeta>` da las fotos de `DEMO_PHOTOS` a «Piscina con zona de césped» y «Barbacoa de obra con mesa». Solo corre en `development` y `test` (lo comprueba lo primero, sin tocar la BD), valida carpeta, ficheros y formato antes de escribir, no cuenta en la ventana horaria de la cuenta de demostración y es idempotente: un bien con fotos no se toca. No corre en producción: la demostración desplegada solo tendrá fotos si el volcado incluye sus filas y el volumen `photos-data`.

## Lista de los bienes de la cuenta
`GET|HEAD /api/v1/me/assets/` (`listOwnAssets`, en `apps/assets`) devuelve los bienes del propietario de la sesión, activos y pausados, para su página de perfil.
- **Permisos**: solo con sesión. La autenticación es `SessionAfterCsrfAuthentication` con `CsrfEnforcedMixin` (`csrf_before_authentication`) e `IsAuthenticated`: el anónimo recibe 401 `not_authenticated` con `WWW-Authenticate: Session`, antes del 405 y sin tocar la sesión ni consultar los bienes; una cuenta desactivada con la sesión abierta recibe lo mismo. El mixin no exige token porque solo hay métodos seguros, pero la guarda de la configuración de URL pide esta pareja. El 401 distingue una sesión caducada de un `forbidden`.
- **Propietario**: sale siempre de `request.user`; ningún parámetro de la petición lo cambia, tampoco para el personal ni para un superusuario.
- **Campos**: los de la lista blanca `OWN_FIELDS`, con `.values()`: `public_id`, `title`, `category_slug`, `category_name`, `price`, `currency`, `price_unit`, `status` y `location_is_municipality_center` (un booleano, solo para los bienes en pausa, que dice si el punto exacto es el centro de un municipio sin devolverlo), más `photos` (como mucho 10, en orden de subida, con `public_id`, `width` y `height`, en una sola consulta para toda la lista). Sin coordenadas, sin radio de privacidad, sin identificadores internos, sin descripción y sin el propietario. `status` es un `CharField` sin enumeración en el contrato (un enum chocaría con `StatusEnum` del registro); el cliente lo acota a `active` y `paused`.
- **Orden y tope**: los más recientes primero (`-created_at`, `-id`). `OWN_LIST_LIMIT` es el mismo número que el de la lista pública (200); el selector pide uno más para saber si hay más y, en ese caso, la respuesta lleva `incomplete` verdadero con los 200 más recientes.
- **Límite de peticiones**: `OwnAssetListThrottle`, un `UserRateThrottle` de 60 por minuto y por cuenta, con la tasa en la clase. Como el resto, cuenta en `LocMemCache`, por proceso.
- **Caché**: toda respuesta, errores incluidos, sale con `Cache-Control: no-store`, y la del 200 con `Vary: Cookie`: nada queda en la caché del navegador tras salir.

## Alta, publicación y fotos propias (036)
| Operación | Permisos | Caché y límites |
|---|---|---|
| `POST /api/v1/assets/` (`createAsset`) | sesión y CSRF; el propietario sale de la sesión | `no-store`; cuerpo de 32 KiB como mucho; sin límite de tasa propio |
| `POST /api/v1/assets/<id>/publish/` (`publishAsset`) | solo el propietario: 404 si no ve el bien y 403 si lo ve | `no-store`; no lee el cuerpo |
| `GET\|HEAD /api/v1/me/assets/<id>/photos/<id>/<large\|thumb>/` (`getOwnAssetPhoto`) | solo el propietario, también con el bien en pausa | `no-store` y `Vary: Cookie`; 300 por minuto y por cuenta |

- **Alta**: crea el bien en pausa. Solo admite su lista blanca de campos; cualquier otra clave (`owner`, `status`, `currency`…) es un error y no crea nada. El botón se desactiva mientras se envía; si la respuesta se pierde, repetirla puede duplicar el bien (riesgo aceptado).
- **Tope por cuenta**: 50 bienes. Se cuentan con la fila de la cuenta bloqueada (`lock_owner_row`, `FOR NO KEY UPDATE`), de modo que dos altas simultáneas no lo saltan; los comandos de demostración pasan por el mismo `_insert`.
- **Publicar**: pasa de `paused` a `active` con la fila del bien bloqueada y al menos una foto (409 `photos_required`); repetirlo no escribe. El borrado de una foto bloquea en el mismo orden: primero el bien y después la foto.
- **Dos guardas en las fotos**: lo que falle al identificar o renderizar es culpa del fichero (400 `file_unprocessable`, o 503 si falta memoria) y el registro lleva un aviso con solo el tipo de la excepción; lo que falle al guardar o borrar es interno (500).

## Municipios
La app `places` guarda los municipios del fichero NGMEP del IGN, versionado sin cambios de bytes (`.gitattributes` con `-text`) y protegido por un test de huella. La carga (`load_municipalities <ruta>`) analiza y valida el fichero entero antes de escribir, y lo escribe en una transacción: si algo falla, la tabla queda como estaba, y una segunda carga no escribe nada y conserva las claves primarias. Es una orden manual: nada la ejecuta al arrancar ni en el despliegue.

Las sugerencias (`GET|HEAD /api/v1/public/municipalities/?q=<texto>`) siguen el mismo patrón que la lista pública de bienes: sin autenticación, sin sesión y sin cookies. `q` es obligatorio, una sola vez y de 2 a 64 caracteres tras NFC y recorte; devuelve como máximo 8 resultados con seis campos y la cita de la fuente, que la descripción del contrato repite con la misma constante. El 200 lleva `Cache-Control: private, max-age=60`; los errores, `no-store`. El límite propio es de 120 peticiones por minuto y por IP (`REMOTE_ADDR`, con IPv6 agrupada por /64), con contador distinto del de la lista pública; cuentan también las peticiones inválidas, HEAD y OPTIONS, pero no las rechazadas. Con más de 1 000 parámetros en la consulta, la respuesta es un `bad_request`. La ruta sin barra final recibe el 301 de `APPEND_SLASH` hacia la ruta con barra, sin `Cache-Control` y con `q` en `Location`; los clientes usan siempre la ruta con barra.

## Autenticación y sesión
Registro, entrada, «quién soy» y salida (`/api/v1/auth/register/`, `/login/`, `/session/` y `/logout/`, en `apps/users`). La autenticación es la sesión de Django con CSRF, en el mismo origen que la página; JWT y la aplicación móvil quedan fuera por ahora.
- **Sesión**: motor de BD de `django.contrib.sessions` a través de `apps.core.session_store` (`SESSION_ENGINE`), con la misma tabla y el mismo modelo. Una cookie mal formada (todo lo que no sean 32 caracteres de a-z y 0-9) equivale a no tener sesión: no se consulta la BD con ella y la respuesta la retira. La cookie es `HttpOnly` y `SameSite=Lax` (y `Secure` en producción), y caduca a los 14 días fijos: `SESSION_SAVE_EVERY_REQUEST` está apagado y la actividad no la renueva. Una sesión es válida si existe, no ha caducado y su cuenta está activa: al retirar la aprobación, la sesión abierta deja de valer en la siguiente petición.
- **Middleware y autenticación por vista**: `AuthenticationMiddleware` va justo después de `CsrfViewMiddleware`, pero `DEFAULT_AUTHENTICATION_CLASSES` sigue vacío: cada vista declara la suya. Solo «quién soy» usa `SessionAuthentication`; el registro, la entrada, la salida y la lista pública no leen la sesión al autenticar.
- **CSRF de doble envío**: la cookie `csrftoken` es legible por la página y la petición debe repetirla en la cabecera `X-CSRFToken`. El token no está ligado a la sesión; lo que se garantiza es que cambia al abrir una sesión. «Quién soy» lo deja en la cookie con `get_token`.
- **CSRF explícito en vistas anónimas** (`core/csrf.py`): DRF marca sus vistas como exentas y su autenticación por sesión solo comprueba el token a quien ya está autenticado, así que el registro, la entrada y la salida, que son anónimos, heredan `CsrfEnforcedMixin`. Este ejecuta `CSRFCheck` sobre el `HttpRequest` de Django con `POST` vacío, en `initial()` y para los métodos no seguros que la vista admite, y lanza `csrf_failed` (403, distinto de `forbidden`) sin el motivo. Un test recorre el URLconf y exige el mixin a toda vista con un método no seguro; salta solo el resolver del panel de Django (`app_name == "admin"`), que son vistas de función con su propio CSRF, y otro test fija que es el único que salta y que el panel rechaza un `POST` sin token. Si se monta una `ViewSet` u otra vista de función, esa guarda falla y hay que decidir.
- **Cuerpo acotado** (`core/request_body.py`): `read_json_object` lee como mucho 4096 bytes (más uno, para detectar el exceso), rechaza `Transfer-Encoding` y una longitud declarada mayor con `payload_too_large` (413), y todo lo que no sea un objeto JSON con `invalid_request` (400). `read_text_fields` exige texto o nulo en cada campo. Estas vistas no usan `request.data` ni `request.body`.
- **Límite de registro** (`users/throttling.py`): `RegistrationThrottle` (un `SimpleRateThrottle`) permite 10 peticiones por hora y por IP, la de la conexión (`NUM_PROXIES = 0`). `ip_bucket` (`core/ip.py`) agrupa las direcciones IPv6 por su prefijo /64, desenvuelve las IPv4 mapeadas y manda las vacías o no válidas a un cubo fijo. Solo anota las peticiones que deja pasar: las que rechaza él mismo no cuentan, y DRF no devuelve `retry_after` si el historial pasara de 10. Los contadores viven en la caché por defecto, en memoria y por proceso, hasta la spec de despliegue.
- **Límites de la entrada** (`users/throttling.py`), los dos en el almacén `login`:
  - `LoginIpThrottle`: 20 peticiones por minuto y por IP (`ip_bucket` de `core/ip.py`), con ventana deslizante. Cuenta toda petición que deja pasar, también las que acaban en otro rechazo; las que rechaza él mismo no cuentan ni alargan la espera.
  - `LoginFailureLimit`: 5 entradas fallidas en 15 minutos por par de IP y email normalizado. Solo anota los fallos de credenciales; un acierto no reinicia el contador, y con el par bloqueado se rechaza también la contraseña correcta, sin comprobarla. La clave (`login_pair_key`) es `login_pair:<cubo de la IP>:<HMAC-SHA256 del email normalizado>`, con sal propia y `SECRET_KEY` en el HMAC: lleva el cubo de la IP en claro y no lleva el email, y al cambiar `SECRET_KEY` los contadores anteriores dejan de contar.
  - La espera de los dos sale de la anotación que deja el recuento por debajo del límite (`wait_seconds`), no de la más antigua.
- **Almacén `login`** (`CACHES` en `config/settings/base.py`): `LocMemCache` aparte de `default`, con `LOCATION` propia, 20 000 entradas y `CULL_FREQUENCY` 10, para que el tráfico del mapa y del registro no expulse sus contadores. Está en memoria y por proceso, como el de `default`, hasta la spec de despliegue.
- **Orden de comprobaciones**: el registro va límite → método → CSRF → tamaño y forma del cuerpo → validación → creación. La entrada va límite por IP → método → CSRF → tamaño y forma del cuerpo → límite del par → credenciales → sesión nueva. La salida va método → CSRF. Con el límite superado (el del registro o el de la IP en la entrada), cualquier método recibe el error de límite.
- **Entrada**: `check_credentials` (`users/login.py`) descarta sin consultas ni hash un email no consultable (nulo, vacío o solo con espacios, con un carácter nulo o con un sustituto suelto) o una contraseña no comprobable (nula, vacía, de más de 128 caracteres o con un sustituto suelto). Si no, llama a `authenticate` con el email crudo, que `EmailPasswordBackend` (`users/backends.py`, copia de `ModelBackend.authenticate` sin `user_can_authenticate`) normaliza una sola vez; así se calcula un solo hash con email desconocido, contraseña errónea o contraseña inutilizable, y también con una cuenta inactiva. Las causas dan la misma respuesta (`invalid_fields` con `credentials_invalid` en `non_field`) y ninguna toca la sesión, salvo una: una cuenta inactiva con su contraseña correcta recibe `invalid_fields` con `account_inactive`, sin sesión y sin contar como fallo del par ni alargar la espera; con una contraseña errónea, la cuenta inactiva es indistinguible de un email desconocido (misma respuesta, un hash, las mismas consultas, el mismo 429 tras cinco intentos). `get_user` se hereda de `ModelBackend`, así que ninguna sesión carga una cuenta inactiva. Con éxito, `flush()` y `login()` en una transacción, como en el registro: cambian el identificador de sesión y el token CSRF aunque fuera la misma cuenta.
- **Informe de error**: con `DEBUG=False`, `@sensitive_variables` tapa el email y la contraseña en los marcos de `check_credentials` y `LoginView.post`. Los de `ModelBackend.authenticate` y del hasher no se tapan; hoy no salen de ningún sitio (en producción no hay `ADMINS` y el handler de `mail_admins` se sustituye), pero quien conecte un servicio de errores que lea las variables de los marcos tiene que tenerlo en cuenta.
- **Internos de Django y DRF**: `LoginIpThrottle.wait` usa atributos no documentados de `SimpleRateThrottle` (`history`, `now`, `num_requests` y `duration`), y `login_pair_key` usa `salted_hmac`, que tampoco está en la referencia de Django. `apps.core.session_store` redefine `_validate_session_key` y depende del setter de `_session_key`, que deja en `None` una clave no válida, y de la condición de borrado de `SessionMiddleware.process_response` (cookie en la petición y sesión vacía). En Django 6.1, `SessionBase.__bool__` devuelve `not is_empty()`; hoy no hay ningún `if request.session:`. Los fijan tests y mutaciones, pero hay que revisarlos al actualizar Django o DRF.
- **Señales**: la salida (`flush()`) y la entrada que sustituye la sesión de otra cuenta no emiten `user_logged_out`; un test lo fija y no se emite a mano, así que un receptor de esa señal no se llamará. `user_login_failed` solo se emite cuando se llama a `authenticate` (los descartes del prefiltro no la emiten) y lleva el email crudo en `credentials`: Django solo tapa la contraseña. Hoy ningún receptor se conecta a ella, y ninguno debe registrar `credentials`.
- **Registro**: `register_user` (servicio) valida el email y la contraseña con las reglas de la 004 más los validadores de contraseña de Django, en el orden fijo de `AUTH_PASSWORD_VALIDATORS` y con un máximo de 128 caracteres que se comprueba sin calcular el hash. Una contraseña con un nulo o un sustituto suelto da `password_invalid`, sola. La cuenta se crea inactiva (pendiente de aprobación) y el registro no abre sesión: ni abre ni cambia la sesión, ni en un éxito ni en un rechazo, y no emite cookies (solo se retira una cookie de sesión mal formada, como en todas las vistas); responde 201 con `{"status": "pending_approval"}` (componente `RegistrationPending`). Un registro con campos extra (`is_active`, `is_staff`, `is_superuser`, `groups`…) los ignora. `create_user` y `create_superuser` siguen creando cuentas activas.
- **Aprobación y panel** (`users/admin.py`, montado en `backoffice/`; `/admin/` da 404): el responsable aprueba una cuenta activándola desde el panel de Django, con la acción «Aprobar» en lote o con el campo `is_active` del formulario, que también sirve para retirar la aprobación. Solo entra el personal (`is_staff`) activo; el personal sin permisos sobre las cuentas ve el panel sin el módulo y recibe 403 en la lista. El `UserAdmin` es propio (no el de Django): solo `is_active` es editable, no hay alta ni borrado estándar (el borrado de cuenta es una acción propia de superusuarios, ver «Borrado de cuenta (032)») y `Group` no está en el panel; dar `is_staff` o restablecer una contraseña sigue siendo por consola. El panel no envía correo al aprobar. La dirección es fija en el código y no protege nada por sí sola.
- **Aviso de cuenta pendiente** (`users/notifications.py`): tras crear la cuenta, la vista lee los destinatarios en la petición (`selectors.notice_recipients`: superusuarios activos, no el personal) y envía un solo correo con `django.core.mail`. El envío va en un hilo `daemon` que no consulta la BD y la petición espera como mucho `EMAIL_TIMEOUT` (5 s); si falla o vence, la cuenta se crea igualmente y el registro de errores lleva solo el nombre de la clase de la excepción, nunca el email ni la contraseña. Sin superusuarios activos no se envía nada y se avisa en el registro, sin datos personales. El asunto es fijo, el email de la cuenta nueva solo va en el cuerpo y la contraseña no sale nunca. Por defecto el correo sale por el backend de consola de Django; solo si existe `RESEND_API_KEY` sale por el SMTP de Resend (`smtp.resend.com:587`, TLS, usuario `resend`), con el remitente fijo de `DEFAULT_FROM_EMAIL`. La clave se lee con `config/env.py` (`UNLISTED_VARIABLES`), no va en `.env.example` ni en el Compose, y producción la tapa en los registros. Bajo pytest el backend es `locmem` y la red está bloqueada.
- **Salida y «quién soy»**: la salida hace `flush()` (borra la fila aunque esté caducada) y retira siempre la cookie de sesión; sin sesión responde bien y no cambia nada. «Quién soy» responde `{"user": null}` sin error cuando no hay sesión válida, para que una visita anónima no deje errores en la consola, y rechaza con 405 un método no admitido antes de autenticar.
- **Respuestas**: las de éxito llevan solo el email de la propia cuenta o `null` (la del registro, solo el estado `pending_approval`), y todas, errores incluidos, `Cache-Control: no-store`; la de «quién soy» declara además `Vary: Cookie`. Los errores usan el formato único (`code`, `params`, `retry_after`) con los códigos `invalid_fields`, `invalid_request`, `payload_too_large`, `csrf_failed` y `throttled` (429, con `retry_after` y la cabecera `Retry-After`), y nunca incluyen el valor recibido.

## Fotos de los bienes
Tres operaciones, todas con sesión, CSRF y `Cache-Control: no-store`: `POST /api/v1/assets/<id>/photos/` (subir una foto con su rectángulo), `POST /api/v1/assets/<id>/photo-preview/` (vista previa JPEG de un HEIC, BMP o TIFF; no guarda nada) y `DELETE /api/v1/assets/<id>/photos/<id>/`. La lectura privada está en «Alta, publicación y fotos propias (036)». Solo el propietario del bien opera: otro usuario recibe 404 si no ve el bien y 403 si lo ve. La lectura pública de las fotos está en «Ficha pública y fotos servidas».
- **Orden de las comprobaciones** (subida): tope del cuerpo (413, también al anónimo y antes del CSRF) → CSRF (también al anónimo) → autenticación (401) → identificador del bien (400) → permiso (404 o 403) → límite horario (429) → límite de 10 fotos (409) → lectura del formulario (cuerpo ilegible → campo desconocido → campo repetido → más de un fichero → fichero de más de 15 MiB → fichero ausente) → formato y tamaño declarado → campos y rectángulo del recorte → servicio ocupado (503) → procesado y guardado. El peso y el número de ficheros se conocen al leer el cuerpo, por eso un fichero grande que no es imagen recibe el error de peso y no el de formato. La vista previa sigue el mismo orden sin el límite de 10 y sin campos de recorte (un campo de texto es un campo desconocido), con el parámetro de tamaño después del formato y del tamaño declarado y antes del servicio ocupado. El borrado valida los dos identificadores, decide el permiso antes de buscar la foto, no cuenta en la ventana horaria y no lee el cuerpo. Cada respuesta lleva un solo error: el primero de esa lista.
- **Tope del cuerpo**: `RequestBodyLimitMiddleware` rechaza con 413, sin leer la entrada, un `Content-Length` mayor que `PHOTO_REQUEST_MAX_BYTES` (15 745 024) o cualquier `Transfer-Encoding`, pero solo en las vistas con `limits_request_body = True`; las tres de fotos lo llevan. El fichero admite hasta 15 728 640 bytes y el resto del tope es margen para el multipart.
- **Formulario en memoria** (`upload.py`): la vista declara `parser_classes = []` y no usa `request.data`, `request.POST` ni `request.FILES`. `read_photo_form` llama directamente a `MultiPartParser` con un único manejador que deja el fichero en un `BytesIO` sin nombre, salta el segundo fichero o lo que pase del máximo y sigue leyendo los campos siguientes. Así el original no se escribe nunca en disco, ni siquiera con los manejadores por defecto de Django, que lo harían por encima de 2,5 MiB. `CsrfEnforcedMixin` vacía `POST` antes de comprobar el token, para que esa comprobación tampoco analice el cuerpo; con `csrf_before_authentication` el token se exige antes de autenticar y la autenticación (`SessionAfterCsrfAuthentication`) ya no lo repite.
- **Procesado** (`imaging.py`): `identify` abre con una lista blanca de formatos sobre el `BytesIO`, sin descodificar, y rechaza por tamaño declarado antes de reservar memoria; en HEIC, un lector de cajas comprueba cada `ispe` y rechaza AVIF. La orientación EXIF se aplica en JPEG, PNG y WebP; en HEIC y TIFF la aplica la biblioteca. `render_photo` recorta en el original, orienta el recorte, convierte a sRGB, aplana sobre blanco, centra los recortes verticales en un lienzo blanco 4:3 y reduce sin ampliar a 1600 × 1200 (miniatura de 400 × 300). Cada versión se guarda en WebP con pérdida desde una imagen nueva, sin `info`, y con `exif`, `xmp` e `icc_profile` vacíos. La vista previa es un JPEG de calidad 85, sin metadatos, de 1024 o 2048 px de lado largo.
- **Almacenamiento** (`storage.py`): `FileSystemStorage` sobre `PHOTO_STORAGE_ROOT` (`/var/lib/rentradar/photos`), un volumen con nombre (`photos-data`) montado solo en el servicio `backend`. El directorio lo crea el Dockerfile con el UID 10001 y modo 0700; los ficheros se escriben con 0600. Cada foto son dos ficheros planos, `<clave>-large.webp` y `<clave>-thumb.webp`, con una clave aleatoria de 32 caracteres hexadecimales que no se deriva del id público ni del nombre original. Quien sirva las fotos tendrá que decidir si las lee con el mismo usuario o cambia modos y volumen.
- **Consistencia**: la subida guarda los dos ficheros y después, en `atomic(durable=True)`, bloquea la fila del bien, vuelve a contar las fotos e inserta. Si algo falla, borra lo escrito a mejor esfuerzo y responde `internal_error`. El borrado confirma primero el borrado del registro, bloqueando la foto con `select_for_update`, y después borra los ficheros: si uno falla, se registra solo la clase de la excepción, la respuesta sigue siendo 204 y el fichero queda huérfano. Un bien con fotos no se puede borrar directamente (la FK es `PROTECT`); el borrado de cuenta (032) borra primero los registros de las fotos. El logger `apps.photos` solo recibe la clase de la excepción, nunca rutas, nombres ni tamaños.
- **Guardián de descodificaciones** (`DecodeSlots`): un `BoundedSemaphore` de 2 huecos que no espera; sin hueco, 503 `service_busy` antes de descodificar. Cubre desde descodificar hasta codificar, no el guardado. Vale por proceso (hilos de `runserver` o de un servidor con hilos) y solo bajo WSGI: con un worker síncrono por proceso nunca se llena.
- **Contador horario** (`count_upload`): una fila de `PhotoUploadWindow` por cuenta, con 30 subidas por hora; la ventana empieza con la primera subida contada y la vista previa también cuenta. La hora entra como parámetro. Se abre en su propia transacción duradera, con `select_for_update`, antes de leer el fichero, y se confirma aunque la subida falle después; no se puede llamar dentro de otro `atomic`. Se borra con la cuenta (`CASCADE`).
- **Comando de limpieza**: `manage.py clean_orphan_photos` lista los ficheros del volumen sin registro. Por defecto solo cuenta; con `--delete` borra los más antiguos que `--min-age-hours` (24 por defecto, mínimo 1). Recorre la raíz con un descriptor abierto sin seguir enlaces, ignora subcarpetas, enlaces y nombres que no cumplen el patrón, y lista el directorio antes de consultar la BD para no borrar el fichero de una subida en curso. No está programado: la 011 decide cuándo se ejecuta.

## Mensajería y canal en tiempo real
Una conversación es el hilo entre un interesado y el propietario de un bien, única por pareja (bien, interesado). La abre el interesado; ninguna bandeja la lista hasta el primer mensaje (`last_message_at` nulo hasta entonces) y el propietario no la ve hasta entonces; el interesado sí la abre por su identificador desde «Contactar». La otra parte se muestra por su papel y, si lo ha puesto y ya ha escrito en la conversación, por su alias; nunca por su correo.
- **API** (bajo `/api/v1/`, todas con sesión, CSRF y `Cache-Control: no-store` con `Vary: Cookie`): `POST conversations/` (abrir o reabrir: 201 o 200), `GET conversations/` (bandeja de 30 en 30 con cursor opaco), `GET conversations/<id>/`, `GET` y `POST conversations/<id>/messages/` (historial de 30, máximo 50, y envío), `POST conversations/<id>/read/` (leído hasta un mensaje) y `GET me/unread-conversations/`. Los ids son UUID públicos en minúsculas; las claves internas no salen.
- **Orden de las comprobaciones**: CSRF → sesión (401) → participante (404 uniforme, también para un id mal formado) → tope del cuerpo (413) → forma y texto (400) → límites (429). El límite de 120 lecturas por minuto por cuenta se gasta tras el participante y la validez de la entrada, y antes de la consulta pesada: un 404 o un 400 no lo consumen ni dan 429, y un 429 no ha costado la consulta. Abrir una conversación es la excepción: gasta tras el servicio, antes de leer el detalle. Los refrescos que provoca el canal se agrupan en el cliente: como máximo uno por conversación cada 3 s.
- **Un solo predicado de participante** (`participant_condition`): lo usan las vistas, los servicios y la publicación de avisos.
- **Escrituras**: `send_message` y `open_conversation` cuentan y guardan bajo un `pg_advisory_xact_lock` por cuenta dentro de `atomic(durable=True)`, con el reloj leído dentro del bloqueo, de modo que los mensajes se ordenan por `id` y el orden coincide con el de confirmación. Cada intento lleva un `client_id`: reintentar no duplica y el mismo id con otro texto da `client_id_reused`. Marcar como leído es un `UPDATE` de `read_at` sobre lo recibido con `id` hasta el indicado.
- **Canal** (`ws(s)://<host>/ws/messaging/`): solo avisos del servidor al cliente. Lo sirve Uvicorn con `config/realtime_asgi.py` en el puerto 8001 del contenedor `backend`, junto a `runserver` (8000), arrancados por `dev-start.sh`; Vite reenvía `/ws` conservando `Origin` y `Host`. HTTP en ese proceso recibe siempre un 404 fijo.
  - Cada rechazo acepta y cierra con un código: 4403 (origen ausente, nulo o fuera de `REALTIME_ALLOWED_ORIGINS`), 4401 (sin sesión, caducada o cuenta inactiva), 4400 (el cliente envía una trama) y 4429 (demasiadas conexiones). 4000 es la vida máxima de una hora y el cliente reconecta enseguida. 1011 (error interno del servidor) cierra una conexión sin capa de canales o cuando falla la revalidación de la sesión, y el cliente reconecta. 1009 lo emite la biblioteca de WebSocket cuando una trama supera `--ws-max-size 1024`.
  - La sesión se revalida cada 30 s con `session_user_id`, que lee sin escribir y acepta los hashes de `SECRET_KEY_FALLBACKS` como `contrib.auth.get_user`, sin cerrar ni rotar la sesión. El registro de conexiones (5 por cuenta, la más antigua cede; 20 por dirección) vive en la memoria del proceso.
  - Cada persona tiene un grupo `u.<id>` en Redis (`channels-redis`). `announce_after_commit` publica tras confirmar al destinatario y al remitente (sus otras pestañas) un aviso de tres claves (`type`, `conversation_id` y `unread_conversations`) y, al marcar leído, a quien marca. El aviso nunca lleva texto, y si la capa falla o tarda más de 1 s el cambio ya está guardado.
  - Los ajustes: `CHANNEL_LAYERS` con Redis en desarrollo, en memoria en test y ninguno en producción; los orígenes, exactos por entorno y en producción derivados de `ALLOWED_HOSTS` solo con `https://`.
- **Cliente**: `src/api/messaging.ts` valida cada respuesta con esquemas estrictos. `MessagingProvider` abre un canal por pestaña con la sesión comprobada y lo cierra al salir o caducar; cada aviso es una pista que agenda una petición REST del contador, agrupada con las que lleguen mientras está en curso, y los avisos desordenados o repetidos no cambian el resultado. Las pantallas se suscriben al mismo aviso para refrescar lo suyo; al reconectar se recarga todo. Con el canal caído sale la franja «Reconectando…» y leer, escribir y abrir siguen funcionando.
- **Rutas**: `/messages` (bandeja) y `/messages/<id>` (conversación), una columna bajo 900 px y dos desde 900 (bandeja de 340 px). Un visitante va a `/login?next=<ruta>` y vuelve a ella tras entrar; el destino solo se acepta si pasa `validReturnPath`.
- **Privacidad**: lo que se guarda, quién lo ve y cuánto tiempo está en `/privacy` («Mensajes entre usuarios»); lo pendiente y los riesgos, en `docs/security.md`.

## Alias visible (031)
- **Datos**: `users.User.display_name` (texto, vacío = sin alias) y `display_name_decided_at` (nulo = aún no decidió), migración `0002_display_name` que solo añade columnas.
- **Reglas** (`users/display_name.py`, funciones puras): composición canónica, conteo en puntos de código (2 a 30), solo letras latinas, espacios colapsados, sin «@», al menos una letra y palabras reservadas. Las aplica el servidor siempre; el cliente solo ayuda.
- **API** (con sesión y CSRF, `no-store`, `Vary: Cookie`): `GET` y `PUT me/profile/` (el alias propio; PUT y no PATCH: un PATCH generaría un componente `Patched…Request` que no existe en el contrato y el cuerpo exige siempre la clave) y `POST me/profile/skip/` («Ahora no»: marca decidido sin cambiar el alias). La respuesta de `auth/login/` lleva solo `propose_display_name`; la sesión no cambia. Límite de 10 cambios por hora y cuenta (`DisplayNameSaveAllowance`); guardar sin cambio no lo gasta.
- **Visibilidad** (`messaging/selectors.py`, `_with_other_display_name`): `other_display_name` se anota en la misma consulta de la bandeja y del detalle con `Case(When(Exists(mensaje de la otra parte)))`: es el alias vigente de la otra parte solo si ya ha escrito en esa conversación, y `null` en cualquier otro caso (sin alias, oculto o ausente son indistinguibles). El número de consultas no crece con las conversaciones. El aviso del canal no lo lleva.
- **Cliente**: `api/profile.ts` valida cada respuesta; `displayNameState.ts` es el reductor de la pantalla y `profile/DisplayNameField.tsx` el campo. La propuesta de la primera entrada es una bandera en memoria de `SessionProvider` (no va en el historial, la URL ni el almacenamiento): un destino `?next=` válido la aplaza y recargar la pierde. «Alias · Papel» lo pinta `messaging/PartyName.tsx` con la lógica de `messaging/party.ts`.

## Borrado de cuenta (032)
- **Datos**: las tres claves de `Conversation` (bien, interesado y propietario) admiten nulo y siguen siendo `PROTECT`; migración `messaging.0002_conversation_nullable_keys`, escrita a mano con tres `ALTER COLUMN … DROP NOT NULL` (`SeparateDatabaseAndState`: el `AlterField` de Django recrea también las claves foráneas). La vuelta borra las conversaciones con alguna clave nula y sus mensajes.
- **Servicio** (`users/deletion.py`, el único que coordina; cada app expone su pieza): `lock_account` (bloqueo consultivo de la mensajería) → fila de la cuenta con `select_for_update` (`AccountGone` o `StaffAccount` se guardan y se lanzan fuera del bloque) → `messaging.detach_account` (borra los mensajes de la cuenta y las conversaciones que se quedan sin ninguno, deja nulas las claves de las demás y fija `last_message_at` en el último mensaje que queda) → `photos.delete_photo_records_of_owner` → `assets.delete_owned_assets` → entrada del historial (`LogEntry.objects.log_actions`) → `user.delete()`. Tras confirmar, `photos.discard_photo_files` devuelve cuántos ficheros fallaron. `is_protected_account` es la única regla de «cuenta de personal».
- **Contrato**: `Conversation` y `ConversationListItem` llevan `other_party_deleted` (obligatorio) y `asset` nulo cuando el bien desapareció con su propietario; `other_display_name` es nulo siempre que `other_party_deleted` es verdadero. `send_message` relee la conversación bajo bloqueo (`locked_conversation_for_participant`) y, si falta una clave, responde el 404 uniforme.
- **Panel**: acción propia (`has_delete_account_permission`: superusuario activo), `changelist_view` para la selección vacía, URL `<id>/delete-account/` con confirmación (GET sin escribir, POST delega en el servicio y traduce sus resultados), y el enlace en la ficha solo para cuentas normales.
- **Cliente**: `party.ts` devuelve `deleted` o `party`; `PartyName` pinta «Cuenta eliminada»; el bien nulo se pinta «Bien eliminado» con la imagen de «Otros»; el cuadro de escribir se sustituye por un párrafo y no se pinta la franja de pausa.

## Producción (011)
Procedimientos en `docs/deployment.md`; las decisiones de seguridad, en `docs/security.md`.
- **Despliegue.** `deploy.sh` construye las dos imágenes propias (`rentradar-backend` y `rentradar-proxy`) desde `git archive` del commit, las envía con `docker save` por SSH y las etiqueta con el commit. En el servidor, `server-deploy.sh` hace la copia de la base, para la API y el canal, migra, recoge los estáticos y arranca con la etiqueta nueva; si la migración falla, vuelve a arrancar la anterior. `rollback.sh` cambia de etiqueta sin migrar.
- **Red.** Dos redes de Compose: `edge` (con IPv6 y direcciones fijas, solo el proxy publica puertos) y `data`, sin salida a internet, donde viven PostGIS y Redis. El proxy tiene una dirección fija porque la API y el canal solo aceptan las cabeceras reenviadas de esa dirección.
- **Proxy.** nginx termina TLS, sirve la compilación del frontend y las rutas de la aplicación una a una (las demás dan 404), y reenvía `/api/` a gunicorn y `/ws/` a Uvicorn. Lleva la política de entrada: topes de cuerpo, peticiones por minuto y conexiones por dirección, con la dirección agrupada por /64 en IPv6. Un segundo servidor, en el 8081 del bucle local, sirve el panel y sus estáticos para el túnel.
- **API.** gunicorn síncrono con tres trabajadores de un hilo; el límite de memoria del contenedor sale del pico medido de una descodificación de 40 MP (`API_MEM_LIMIT` en `compose.env`). No registra accesos.
- **Canal.** Un proceso Uvicorn con `config/realtime_asgi.py`, con los límites de trama del comando; su registro de conexiones vive en su memoria, por eso es uno solo.
- **Datos.** PostGIS con un volumen y Redis sin persistencia. Las fotos en un volumen propio y los estáticos del panel en otro, que la API escribe y el proxy lee.
- **Secretos y estado.** `/etc/rentradar` (0700) con un fichero por servicio y `compose.env`; `/var/backups/rentradar` con las copias; `/var/lib/rentradar-jobs` con el estado de las tareas y el historial de etiquetas. `generate-secrets.sh` los crea en el servidor sin imprimirlos ni sobrescribirlos.
- **Tareas.** `run-job.sh` envuelve cada tarea del cron y deja su último estado, que lee `post-check.sh`.

## Logs
`django.db.backends` está fijado en INFO en los tres entornos (en producción, con el handler que redacta secretos): con DEBUG, Django registra cada consulta con sus valores, entre ellos el email y el hash.

## Arranque y aislamiento de tests
El `ENTRYPOINT` del contenedor ejecuta `wait_for_db`, que reintenta la conexión hasta 60 s y, si no llega, falla con un mensaje fijo sin credenciales. Durante los tests, un fixture autouse de `backend/conftest.py` bloquea los sockets de internet (libpq y los sockets AF_UNIX siguen funcionando; el loopback TCP, 127.0.0.1 y ::1, también queda bloqueado) y una guarda aborta la sesión si la BD de test no contiene `test` o coincide con `DB_NAME`.

## Frontend
Vive en `frontend/` (React, TypeScript, Vite y Tailwind v4) y corre en el host, no en Docker. Las versiones están fijadas con `save-exact` y `package-lock.json` está en git; se instala con `npm ci --ignore-scripts`.

```
frontend/
├── index.html
├── vite.config.ts      # Proxy de /api y de /ws (objetos con changeOrigin: false; /ws con ws: true hacia el 8001), puerto 5173 y configuración de vitest (entorno node)
├── eslint.config.js    # Incluye no-restricted-syntax contra dangerouslySetInnerHTML, innerHTML y setHTML
├── .env.example        # VITE_MAP_STYLE_URL: estilo del mapa base (https)
└── src/
    ├── main.tsx        # Monta la aplicación (StrictMode, SessionProvider, MessagingProvider y AppShell) y normaliza las direcciones con replaceState
    ├── styles/         # index.css: Tailwind, tokens de @theme (también --color-danger), foco global y tipografía autoalojada · fonts.css (los @font-face latinos) · cover.css (la portada y su recogida)
    ├── i18n/           # es.ts: catálogo de mensajes en castellano · format.ts: precios, radios y minutos de espera
    ├── assets/fonts/   # Licencia OFL de Unbounded y Manrope; los woff2 (solo el subconjunto latino) salen de los paquetes de @fontsource y los declara styles/fonts.css
    ├── assets/cover/   # Fotos del kayak (960 y 1600 px) y la imagen del pin de la portada, con su procedencia en README.md
    ├── api/            # Clientes HTTP y validación de lo que llega
    │   ├── schema.gen.ts    # Tipos generados desde backend/openapi.json (no se edita a mano)
    │   ├── validate.ts      # Esquema Zod estricto de la lista pública, validateResponse y MAX_ASSETS (el tope de las dos listas)
    │   ├── messaging.ts     # Cliente de la mensajería (cookies del mismo origen, 10 s, CSRF con un reintento): esquemas Zod estrictos frente a schema.gen.ts, listas acotadas y sin ids repetidos, y la clasificación de cada resultado (cargado, creado, no encontrada, caducada, límite, rechazada o fallo)
    │   ├── ownAssets.ts     # Cliente de la lista de la cuenta (cookies del mismo origen, 10 s): esquema Zod estricto, que reutiliza los campos del público y acota status a active y paused; 401 es «caducada» sin leer el cuerpo, 429, otros estados, forma inválida, red y plazo son fallos con su motivo
    │   ├── publicAssets.ts  # Cliente de la lista pública (sin cookies) y clasificación de sus fallos
    │   ├── assetDetail.ts   # Cliente de la ficha (sin cookies, 10 s): esquema Zod estricto (z.strictObject, uuidv4 en las fotos), 404 es «no disponible» y un identificador que no es un UUID no hace ninguna petición
    │   ├── photoPath.ts     # photoPath: la ruta de una foto (encodeURIComponent) que comparten la tarjeta y el carrusel
    │   ├── session.ts       # Cliente de sesión (cookies del mismo origen), con el email de la cuenta en «quién soy» y en la entrada: «quién soy» (5 s), registro, entrada y salida (10 s), con un reintento ante csrf_failed y esquemas Zod. El registro devuelve «pending» (201 con el estado exacto) y no pregunta «quién soy»; la entrada distingue «accountInactive»
    │   ├── timeout.ts       # runWithTimeout: el tiempo máximo común de todos los clientes
    │   └── http.ts          # hasJsonContentType
    ├── app/            # Cáscara de la aplicación
    │   ├── AppShell.tsx     # Columna con la barra, la zona de contenido y la región de estado global; el foco va a la zona al cambiar de página y a «Entrar» tras salir
    │   ├── AppLink.tsx      # followAppLink (puro) y AppLink: el enlace interno compartido (barra, inicio, pie y formularios); con un clic simple navega sin recargar y con un modificador lo deja al navegador
    │   ├── SiteFooter.tsx   # Pie de la página de inicio: la cita de los municipios y los enlaces «Aviso legal» y «Privacidad»
    │   ├── TopBar.tsx       # Barra de 56 px: la marca (enlace a /map) y «Entrar» y «Registrarse», o la campana y el menú de la cuenta
    │   ├── NotificationBell.tsx # Enlace a /messages de 44 × 44 con la insignia («9+» desde 10) y su región polite; sin número si el contador falla
    │   ├── ConnectionNotice.tsx # Franja «Reconectando…» en el flujo bajo la barra, solo con el canal caído
    │   ├── returnAfterLogin.ts  # validReturnPath (ruta de una sola barra, sin esquema, host, barra invertida ni controles) y loginPathFor: el destino viaja en /login?next=
    │   ├── AccountDisclosure.tsx # Botón del avatar y su lista oculta con «Mi perfil» y «Salir»: un disclosure (aria-expanded y aria-controls, sin aria-haspopup), con z-30 sobre el aviso, el panel y el mapa; la barra lo monta con key={path} para cerrarlo al cambiar de página
    │   ├── accountMenu.ts   # nextMenuStep (puro): cada evento del menú (botón, Escape, clic fuera, foco que sale, opción activada, cambio de ancho) da si queda abierto y si el foco vuelve al botón; un foco sin destino no lo cierra
    │   ├── useAccountMenu.ts # Conecta esa función con el documento y la ventana solo mientras está abierto; lee el estado de una ref porque devolver el foco al botón dispara onBlur antes de repintar
    │   ├── LogoutNotice.tsx # Aviso de fallo de «Salir», con «Reintentar»
    │   ├── NotFoundPage.tsx # «Página no encontrada», con desplazamiento propio
    │   ├── navigation.ts    # createNavigator: History API (pushState, replaceState y popstate) sin librería de rutas, e isPlainLeftClick (solo lo usa AppLink)
    │   └── route.ts         # resolveRoute: de la dirección a la ruta (/map, /map/assets/<id> (la ficha, hija del mapa), /register, /login, /legal, /privacy, /profile, /profile/assets/new, /profile/assets/<id>, /messages y /messages/<id>, sus redirecciones con barra final y no encontrada)
    ├── session/        # Estado de la sesión
    │   ├── sessionState.ts      # Lógica pura: estado (desconocido, sin sesión, con sesión y su email), acción de la barra, resultado de la salida, de la entrada y de la sesión caducada (expiredResult), sessionAfterWhoAmI (una respuesta tardía no deshace una entrada ni una salida), settleUnexpected y salida de los formularios con sesión
    │   └── SessionProvider.tsx  # Contexto: «quién soy» al montar, el email, salida, sesión abierta por la entrada y expire() cuando el servidor dice que ya no vale
    ├── detail/         # Ficha de un bien, pintada sobre el mapa sin desmontarlo
    │   ├── detailState.ts       # Lógica pura: estado de la carga (cargando, cargada, no disponible, error), mensaje de cada fallo y a dónde va el foco al cerrar
    │   ├── AssetDetail.tsx      # Contenedor: pide la ficha con el identificador de la dirección, anuncia el estado, devuelve el foco y cierra con Escape y el atrás del navegador
    │   ├── contact.ts           # Puras: acción del botón «Contactar» según la sesión y mensaje de cada resultado
    │   ├── AssetDetailView.tsx  # Solo marcado: título, categoría, precio, aviso de zona aproximada y descripción como texto; una columna bajo 640 px y dos desde 640
    │   ├── carousel.ts          # Lógica pura del carrusel: foto visible, paso entre fotos, cuáles se cargan (la visible y sus vecinas), movimiento reducido y textos
    │   ├── photoSources.ts      # src y srcSet de cada foto (miniatura de 400 px y versión grande)
    │   └── PhotoCarousel.tsx    # Carrusel con scroll-snap, sin librería: PhotoCarouselView (marcado) y PhotoCarousel (estado, teclado y botones con aria-disabled)
    ├── messaging/      # Mensajería y canal en tiempo real
    │   ├── realtimeClient.ts    # Máquina de estados del WebSocket con el socket, los temporizadores y el azar inyectados; valida el aviso con Zod y descarta los inválidos
    │   ├── reconnect.ts         # Puras: espera creciente con variación completa (tope de 30 s), qué hace cada código de cierre y si reconectar con la pestaña oculta
    │   ├── channelLifecycle.ts  # Puras: un solo canal por pestaña y solo con la sesión comprobada, y qué hacer tras un rechazo
    │   ├── noticeBus.ts         # Reparte que llegó un aviso, nunca su contenido
    │   ├── MessagingProvider.tsx # Bajo SessionProvider: abre y cierra el canal según la sesión, pide el contador por REST (agrupado) y refresca al reconectar
    │   ├── unread.ts            # bellBadge, bellLabel, bellAnnouncement, el reductor del contador y createCoalescer
    │   ├── messagingAccess.ts   # Esperar, salir o mostrar según la sesión, y la disposición (una columna o dos desde 900 px)
    │   ├── inboxState.ts        # Lógica pura de la bandeja: vista, fusión de páginas, refresco de la primera y texto de estado
    │   ├── conversationState.ts # Lógica pura de la conversación: fusión, separadores por día, decisión de desplazamiento, cuándo marcar leído y etiqueta del estado del bien
    │   ├── composer.ts          # Reductor del redactor (texto, clientId por intento, enviando y error) y la acción de cada tecla
    │   ├── time.ts              # Horas y días en Europe/Madrid con Intl
    │   ├── InboxView.tsx, InboxItem.tsx, AssetThumbnail.tsx # Solo marcado de la bandeja
    │   ├── ConversationView.tsx, MessageComposer.tsx # Solo marcado de la conversación
    │   └── ConversationPane.tsx, useConversation.ts, useMessageScroll.ts # Carga, aviso, marca de leído y desplazamiento de la conversación abierta
    ├── newAsset/       # Alta de un bien
    │   ├── assetFormState.ts    # Lógica pura: valores, errores por campo, un solo envío en vuelo, cuerpo de la petición y navegación con solo el identificador
    │   ├── fieldMessages.ts     # Texto y acción de cada código
    │   ├── locationState.ts     # Municipio, punto (empieza en su centro y el mapa solo lo afina) y mapa caído; el punto vive solo aquí
    │   └── AssetForm.tsx, LocationPicker.tsx, PickerMap.tsx # Formulario, buscador de municipio y mapa con cruz central
    ├── ownAsset/       # Página de un bien propio: estado puro, lista de fotos y cola de subida, y sección de publicar
    ├── photos/         # Preparación y subida de fotos
    │   ├── frame.ts             # Geometría pura del marco 4:3, giro y estado del editor
    │   ├── photoPreparer.ts     # Elige un Worker (preparePhoto.worker.ts) o el hilo principal; lo enviado es un JPEG de 1600 × 1200 como mucho, sin metadatos
    │   ├── uploadQueue.ts       # Cola: de una en una y en orden; una respuesta perdida nunca se reintenta sola
    │   ├── objectUrls.ts        # Cada URL de objeto se revoca al sustituirla, soltarla o desmontar
    │   └── PhotoEditor.tsx, PhotoPreviews.tsx # Editor y vistas previas de la tarjeta y de la ficha
    ├── profile/        # Perfil de la cuenta
    │   ├── profileState.ts      # Lógica pura: acceso (esperar, salir o mostrar), vista de la lista (cargando, vacío, resultados, error) y el texto de su región de estado
    │   ├── ProfileView.tsx      # Solo marcado (probado con react-dom/server): el email, la región de estado con «Reintentar» y la lista
    │   └── OwnAssetCard.tsx     # Tarjeta de un bien: superficie con la inicial de la categoría, título, categoría, precio y estado en texto
    ├── ui/             # Piezas compartidas: FoldButton, Indicator y useWideLayout; CategoryInitial.tsx y categoryInitial.ts (la superficie neutra con la inicial de la categoría, que sustituye a la foto ausente o rota en la ficha, el carrusel y las tarjetas) e imageVisibility.ts (hideOnError y showOnLoad, que usa también AssetCard)
    ├── register/       # Página de registro
    │   ├── registerForm.ts      # Lógica pura: errores por campo, foco, estado tras el resultado y guarda del doble envío
    │   ├── EyeIcons.tsx         # Iconos de «Mostrar contraseña», que usa también la entrada
    │   └── RegistrationForm.tsx # Solo marcado (probado con react-dom/server); la contraseña no tiene valor en el DOM; con la cuenta pendiente sustituye el formulario por el aviso y lleva la línea que enlaza a /privacy. Exporta Messages, que usa también la entrada
    ├── login/          # Página de entrada
    │   ├── loginFormState.ts    # Lógica pura: estado del formulario tras cada resultado de la entrada (la contraseña solo se borra con credenciales incorrectas o con la cuenta inactiva)
    │   └── LoginForm.tsx        # Solo marcado (probado con react-dom/server): email con autocomplete="email" y contraseña no controlada con "current-password"
    ├── landing/        # HomeCover.tsx: la portada (foto del kayak que se recoge al desplazar, con CSS puro) · CoverPin.tsx: el pin, una imagen con sus ondas de CSS, y el botón de pausa, que solo existe en pantalla ancha con puntero fino · pin/: pinDecision.ts y pinState.ts (lógica pura) y usePinMotion.ts (el hook) · PhotoCollage.tsx: la rejilla de 8 fotos (desde 900 px, detrás de la entrada y el registro, que no la pintan por debajo para no pedir las fotos) · homeSearch.ts: lógica del buscador de inicio
    ├── legal/          # LegalSections.tsx (secciones de texto, nunca marcado) y PhotoCredits.tsx (créditos por grupos, cada uno con su presentación: los de assets/landing/credits.json y los de demoPhotoCredits.json, que llegan por parámetro)
    ├── pages/          # MapPage.tsx (mapa, barra de filtros, panel y ficha), RegisterPage.tsx y LoginPage.tsx (estado, sesión, guarda y foco del formulario), LegalPage.tsx (aviso legal y créditos de las fotos), NewAssetPage.tsx y OwnAssetPage.tsx (acceso y peticiones del alta y del bien propio), PrivacyPage.tsx y ProfilePage.tsx (acceso, una petición por visita y por reintento, y sesión caducada), MessagesPage.tsx (acceso, disposición y carga de la bandeja y de la conversación).
    ├── map/            # Mapa MapLibre
    │   ├── MapView.tsx      # Crea y libera el mapa, la capa de círculos y los controles
    │   ├── style.ts         # Validación del estilo y de las URL permitidas, atribución fija
    │   ├── loadStyle.ts     # Descarga del estilo con tiempo máximo
    │   ├── loadAssets.ts    # Petición de los bienes de la vista, con los filtros vigentes
    │   ├── requestBox.ts    # Caja de petición a partir de los límites visibles
    │   ├── scheduler.ts     # Retardo y cancelación de las peticiones al mover el mapa
    │   ├── viewport.ts      # Vista inicial y su comprobación con tolerancia
    │   ├── circles.ts       # Círculos únicos y su colección GeoJSON
    │   ├── hitTest.ts       # assetsAtPoint: los bienes cuyo círculo contiene el punto pulsado, por distancia sobre los datos
    │   ├── singleClick.ts   # createSingleClick: el clic sencillo espera 350 ms y un segundo clic lo anula, para que el doble clic solo acerque
    │   └── geodesy.ts       # Distancias y puntos sobre la esfera
    ├── panel/          # Panel de resultados: ResultsPanel.tsx (con «Ver todos» cuando hay selección), AssetCard.tsx (un enlace a la ficha, con la miniatura de la primera foto), header.ts (textos de cabecera y estado)
    ├── search/         # Búsqueda por texto y categoría
    │   ├── filters.ts       # Lógica pura: estado de los filtros, los que se mandan al servidor y su consulta
    │   ├── categories.ts    # CATEGORY_CHIPS: los chips, en orden de presentación
    │   └── FilterBar.tsx    # Solo marcado (probado con react-dom/server): campo de búsqueda por título, «Quitar filtros» y chips con aria-pressed
    └── state/          # viewState.ts: estado de la petición y de la vista (cargando, resultados, selección, vacío, acercar el mapa y errores) y pruneSelection · foldState.ts: plegado de la barra y del panel
```

- **Contrato de la API**: `backend/openapi.json` es la descripción versionada de la API (no se sirve por HTTP). Se genera con `docker compose run --rm -T --no-deps --entrypoint "" -u "$(id -u)" backend python manage.py spectacular --format openapi-json --file openapi.json --validate --fail-on-warn --lang en`. De ella salen los tipos con `npm run api:gen`, y `validateResponse` valida en ejecución cada respuesta con Zod y devuelve el tipo generado. Un test compara las claves del esquema con las del `openapi.json`. Si el esquema dejase de caber en el tipo generado, el build no compilaría. El cliente de sesión valida igual cada respuesta, con esquemas `z.strictObject` propios comprobados en compilación frente a los tipos generados.
- **Mismo origen**: en desarrollo el navegador solo habla con `localhost:5173`; Vite reenvía `/api` a `http://localhost:8000` con `changeOrigin: false`, escrito como objeto porque la forma abreviada lo activaría. Así Django recibe `Host: localhost:5173`, el `Origin` de los POST coincide con él y no hace falta `CSRF_TRUSTED_ORIGINS`. La API no emite cabeceras CORS: las `Access-Control-Allow-Origin` que se ven en desarrollo las añade el servidor de Vite para los orígenes `localhost`.
- **Lógica pura y componentes finos**: las reglas (sesión, formulario, navegación, tiempos máximos, peticiones) viven en funciones de `.ts` con sus dependencias inyectadas (`fetch`, temporizadores, historial), que vitest prueba en `node`. Los componentes solo pintan y conectan; los de solo marcado se prueban con `react-dom/server`. jsdom no calcula layout, así que el desbordamiento, el responsive y el foco real se verifican en el navegador.
- **Navegación propia**: `createNavigator` usa la History API, sin librería de rutas. `pushState` no emite `popstate`, así que notifica a mano; las redirecciones usan `replaceState` y no añaden entradas al historial.
- **Ficha sobre el mapa y selección por pulsación**: `/map/assets/<id>` es una ruta hija del mapa. `MapPage` pinta la ficha como hermana de `<main inert>`, de modo que el mapa, los filtros y el panel siguen montados y con su estado, y lo de debajo no recibe foco ni pulsaciones; el estado de la carga lo calcula `detailState.ts`. Al abrir desde el mapa el navegador guarda `history.state = { fromMap: true }`: cerrar es entonces volver atrás, y tras entrar por enlace es `replace("/map")`. El foco vuelve a la tarjeta que abrió la ficha o, si no hay (un círculo), a la cabecera del panel. Pulsar el mapa usa `assetsAtPoint` contra los bienes de la última respuesta cargada: un solo bien abre su ficha y varios fijan una selección (`pruneSelection` la recorta con cada respuesta) que el panel enseña con «Ver todos». La pulsación sencilla espera 350 ms para que el doble clic solo acerque. Los círculos no son enfocables: con teclado se llega a los bienes por la lista.
- **Barra y zona de contenido**: columna `h-dvh` con la barra de 56 px (`shrink-0`) y la zona (`min-h-0 flex-1`), de modo que las páginas ocupan la zona con `h-full` y la página nunca hace scroll. La zona recibe el foco por código al cambiar de página y no dibuja contorno (`outline-none!`: la regla global `:focus-visible` no va en una capa de Tailwind y solo le gana una utilidad importante).
- **Contraseña fuera del DOM**: el campo es no controlado y se lee de un `ref` al enviar, porque React copia el valor de un campo controlado al atributo `value`, también en `type="password"`.
- **Tiempos máximos y errores de red**: todos los clientes pasan por `runWithTimeout`. Con el backend parado, el proxy de Vite responde 502 `text/plain` sin cuerpo, así que el registro y la entrada dan el error de servidor (la entrada, después de preguntar «quién soy» y no encontrar sesión) y «quién soy» da sin sesión; el error de red solo aparece si cae el propio Vite o falla la conexión del navegador.
- **Comandos** (desde `frontend/`): `npm run dev`, `npx vitest run`, `npm run build`, `npx eslint .`, `npm run api:gen` y `npm run api:check`.
- **Puertas de CI**: el backend regenera la descripción en `/tmp` y la compara con `backend/openapi.json` con `diff`; el job `frontend-quality` ejecuta vitest, build, eslint, `api:check` (los tipos generados corresponden al `openapi.json`); la auditoría de npm tiene su propio job, `npm-audit`, que no depende de los tests; la fijación de imágenes y acciones, las auditorías y el análisis de secretos están descritos en `docs/supply-chain.md`.
- **Pin de la portada** (035): una imagen (`assets/cover/pin.webp`) que flota con CSS y cuyos anillos del suelo son cuatro elipses CSS que avanzan un tramo por ciclo (`transform` y `opacity`), con un ciclo de 2,4 s. En pantalla ancha con puntero fino, sin movimiento reducido y con el navegador capaz del efecto de recogida el movimiento no termina y hay un botón de pausa; el pin y las ondas se paran también cuando no se ven (`pinOnScreen`) o con la pestaña oculta. En el resto de casos dura dos ciclos (4,8 s) y queda en reposo, sin botón. No hay librería de gráficos ni trozo diferido. `build.license` (Vite 8, sin dependencias nuevas) escribe los avisos de licencia de todo lo empaquetado (MapLibre, React y Zod, entre otros) en `third-party-licenses.md`, en la raíz de `dist` y sin carpeta con punto. El proxy sirve cualquier fichero de la compilación (`location /` con `try_files`), así que se pide en `/third-party-licenses.md`. Las fuentes (Unbounded y Manrope, OFL) van con su licencia en `assets/fonts/<familia>/OFL.txt`.
