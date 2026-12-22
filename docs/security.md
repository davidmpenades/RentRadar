# Plan de seguridad
Lo que falta en seguridad, ordenado por la spec que lo resuelve. Lo que ya está hecho se describe en `docs/architecture.md` y en la validación de cada spec.

## Objetivo
OWASP ASVS nivel 2, verificado, más detección y recuperación.

## Proceso
- Cada spec lleva una sección «Amenazas», que revisa el subagente de seguridad.
- Al cerrar una spec sensible se declara el alcance de la revisión de seguridad: la revisión automática solo ve el diff, así que no promete cubrir el módulo entero; lo que se quiera revisar entero se nombra.

## Cadena de suministro
Procedimientos en `docs/supply-chain.md`.

Hecho en la 019 (evidencia en `specs/019-supply-chain/validation.md`):
- Imágenes del backend, de la base de datos, de la regeneración de locks y del analizador de secretos fijadas por digest del índice; acciones de la integración continua por SHA de commit; permisos de solo lectura por trabajo. El trabajo `pin-check` lo comprueba en cada ejecución.
- `pip-audit` (producción bloquea, con excepciones fechadas) y `npm audit` (producción bloquea) en trabajos propios que no esperan a los tests; las dependencias de desarrollo informan.
- Dependabot semanal con cinco ecosistemas, un grupo por ecosistema y una espera de 7 días.
- Analizador de secretos por digest, sin red y de solo lectura: en el gancho de commit y en la integración continua sobre el rango del cambio. Cinco huellas ignoradas, por hallazgo concreto.
- Pasada única del historial y dependencias de desarrollo de Python solo desde ruedas.

Falta:
- Ajustes del repositorio remoto del propietario: protección de `dev` con las comprobaciones obligatorias por nombre, aprobación de los flujos de copias ajenas y bloqueo de envíos con secretos.
- Comprobar en GitHub lo que no se puede en local: construcción con los digests, ejecución real de los seis trabajos, Dependabot y la prueba del analizador con el flujo real en un repositorio privado desechable.
- Riesgos aceptados: bibliotecas de sistema de las imágenes sin fijar, herramienta de bloqueo de locks sin hashes, SHA no contrastado con el repositorio oficial, avisos de seguridad que no esperan los 7 días (y Dependabot no da avisos de seguridad para `docker-compose`), mensajes de commit sin analizar, dependencias de desarrollo que informan pero no fallan.
- Complementos del arnés (MCP y extensiones del asistente de código) sin fijar ni auditar: ejecutan código con los permisos del desarrollador. Se lleva a la spec del arnés.

## Despliegue (011)
Hecho en la 011 (procedimientos en `docs/deployment.md`, evidencia en `specs/011-deployment/validation.md`):
- Un solo servicio escucha en internet: nginx, en 80 y 443. La API, el canal, PostGIS y Redis no publican puertos; PostGIS y Redis viven en una red sin salida a internet. El panel solo se abre por túnel SSH, en el 8081 del bucle local, con su propio host.
- gunicorn síncrono, de un hilo y solo WSGI (`config/asgi.py` borrado), con 3 trabajadores; el canal va en un proceso Uvicorn aparte con los límites de trama. La memoria se fijó con el pico medido de una descodificación de 40 MP (402 MiB por trabajador): tres a la vez llegan a 1133 MiB con el límite de 1472 MiB y sin ninguna muerte por falta de memoria.
- HTTPS con certificado de Let's Encrypt (renovación con webroot, sin cortar el servicio), redirección de `http://` y de `www`, HSTS escalonado (hoy 86 400 s), `SECURE_PROXY_SSL_HEADER`, `CSRF_TRUSTED_ORIGINS` y cookies `Secure`; la de sesión, además `HttpOnly`, y las dos `SameSite=Lax`. `check --deploy` sin avisos salvo dos silenciados a propósito.
- Dirección real del cliente: nginx sobrescribe `X-Forwarded-For`, `NUM_PROXIES = 1`, y gunicorn y Uvicorn solo aceptan cabeceras reenviadas de la dirección fija del proxy. IPv6 conserva la dirección del cliente.
- Límites en el borde, antes de la aplicación: tope del cuerpo (64 KiB; 15 MiB más 16 KiB solo donde se suben fotos), peticiones por minuto en entrada, registro y canal con grupos de /64 en IPv6, y 20 conexiones por dirección al canal. El registro está cerrado por defecto (503) hasta abrirlo a propósito.
- Contadores de los límites en Redis, con contraseña y en almacenes separados, compartidos entre los procesos de la API. El canal es un solo proceso, así que su registro de conexiones sigue en su memoria.
- Registros sin el texto buscado, sin `Referer` ni agente: un marcador único en `q` (también en las redirecciones de barra final) y los valores de todos los secretos dan 0 coincidencias en los registros de los cinco servicios y de nginx.
- Secretos generados en el servidor, en ficheros 0600 que nunca se imprimen; las imágenes no llevan `.env`, `.git`, mapas de código ni claves, y el JS compilado no nombra ninguna variable secreta.
- Copia diaria de la base en el servidor (0600, carpeta 0700) con rotación de 7 diarias y 3 semanales y tope de 27 días, y restauración de prueba en una base temporal.
- Servidor: SSH solo con clave, cortafuegos (22, 80 y 443), actualizaciones de seguridad automáticas y fail2ban solo para SSH.
- Limpieza programada de las fotos huérfanas, ejecutada antes en seco.
- Sondas contra producción: una comilla y `' OR 1=1--` en el email de la entrada y en `q` no dan 500; una cuenta no ve ni escribe en la conversación de otra (404 idéntico al de una inexistente) y sobre un bien ajeno recibe 403; el canal rechaza un origen falso (4403) y la falta de sesión (4401).

Queda, para después de la 011:
- Cookies con el prefijo `__Host-`. Obliga a cambiar el nombre de la cookie CSRF que lee `session.ts`.
- CSP. (Las cabeceras de seguridad básicas las trae la 034.) `img-src` necesita `data:` por los 39 iconos SVG del CSS de maplibre-gl y por un png de 1 × 1 de maplibre-gl; comprobar si también hace falta `blob:`, o sustituirlos por ficheros propios.
  - La 035 añade: `font-src 'self'` (las fuentes Unbounded y Manrope son ficheros propios, sin recursos de terceros), `script-src 'self'` sin `unsafe-eval` (el JavaScript sale del mismo origen y no hay trozos de terceros) y `img-src` con `data:` por MapLibre (si hace falta `blob:` se decide al fijar la política; esta spec no lo ha medido); las fotos de la portada se importan siempre con `?no-inline`, así que salen como ficheros y no en `data:`.
  - Las señales del movimiento del pin (anchura, puntero, movimiento reducido y soporte del efecto) solo se leen en el navegador: no se envían, guardan ni registran, y la pausa vive en memoria.
- Contenedores con el sistema de ficheros de solo lectura. Hoy corren con las capacidades reducidas y `no-new-privileges`; la API y el canal, sin root.
- Copias cifradas y fuera del servidor. Las propias viven en el mismo disco que la base; el proveedor guarda hasta 7 días más, y por eso `/privacy` habla de hasta 35 días en el peor caso. No hay copia en el portátil, a propósito.
- PostgreSQL con mínimos privilegios: la aplicación usa la cuenta propietaria de la base. Registro de consultas sin valores, por comprobar.
- Reserva atómica del intento de la entrada antes del hash, con un test de peticiones concurrentes. Los contadores ya son compartidos, pero esa reserva sigue pendiente.
- Sentry, alertas y monitor de disponibilidad: no hay nada más que la comprobación posterior y el estado de las tareas programadas.
- Subir HSTS a un año por tramos, tras una semana sin incidencias (`docs/deployment.md`). Hasta entonces, la primera visita por `http://` va en claro y se redirige.
- Cloudflare: WAF, gestión de bots y límites.
- Rotación de claves, documentada pero sin ensayar. Rotar `SECRET_KEY` cierra todas las sesiones y reinicia los contadores del par de la entrada, porque su clave no usa `SECRET_KEY_FALLBACKS`. El resolutor de sesión del canal sí acepta los hashes de reserva, como Django, pero sin escribir.
- Las claves reales nunca están en el portátil.

## Auditoría de lo desplegado (034)
Sondas en `tools/` (`audit-probes.sh`, con curl y nmap y topes de ráfaga, y `audit-ws.py`); procedimiento y evidencia en `specs/034-security-audit/validation.md`.
Las cabeceras, los límites del proxy y la purga de sesiones están desplegados desde el 18-12-2026 (etapa 2 de la 034, versión `4b54c477180a`) y medidos en producción.
- Cabeceras: el proxy añade `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` y `Referrer-Policy: same-origin` a toda respuesta (páginas, ficheros, 404, 429, 503 y redirecciones del 80 y de `www`) y oculta las que envía la API, para que salgan una sola vez. Antes solo las traía la API.
- Límites por dirección en el proxy, por encima de los de la aplicación: 900 peticiones por minuto en `/api/` (la aplicación llega a 600 por minuto en las fotos públicas, así que responde antes en las rutas con límite propio) y 30 por minuto, con ráfaga de 15, en la subida de fotos. Donde la aplicación no limita (sesión, perfil, borrado de fotos), el proxy es el único límite; su 429 es el del servidor web, no JSON. Dos cuentas desde una misma dirección comparten estos cubos: detrás de un NAT, unas quince personas activas agotan los 900 por minuto.
- Sesiones: `clearsessions` borra cada día las caducadas, y borrar una cuenta borra sus sesiones en la misma transacción. Como la sesión no guarda una clave a la cuenta, el borrado decodifica cada fila: coste lineal en las sesiones, aceptable con el volumen actual (vigencia de 14 días); revisarlo antes de abrir el registro.
- Medido contra producción sin cuentas: rutas protegidas sin sesión, con una sesión inventada o con una escritura sin protección CSRF o con otra distinta de la cookie (401 y 403); la petición 21 al acceso en un minuto da 429 de la aplicación con `Retry-After` aunque cada petición lleve una cabecera de reenvío distinta, y la pareja dirección y correo cae al sexto fallo; entradas hostiles anónimas sin ningún 5xx ni eco del valor.
- Medido en producción con tres cuentas de prueba, ya borradas con sus sesiones: recursos ajenos (conversación, mensajes, lectura, fotos del bien, bienes y perfil) con 404 idéntico al de un identificador inexistente o 403 en el bien ajeno visible; bien pausado o de cuenta inactiva con 404 idéntico; 429 en la lectura 121 y en el envío 21 de mensajes; canal de avisos cerrado con 4401, 4403 y 4400 y una conexión menos a la sexta; sesión cerrada o de cuenta borrada con 401. Las aperturas de conversación (10 al día) no se midieron. El registro de la API repite la ruta hostil en los avisos de 400.
- Límites conocidos: la dirección que ve el canal de avisos y el límite de registros por hora (el registro sigue cerrado) no se miden; el escaneo TCP completo no terminó desde fuera (solo se confirmaron los puertos 1 a 1024 y los de servicios del proyecto: 22, 80 y 443 abiertos), y los puertos UDP no se escanean desde fuera (cortafuegos y escuchas del servidor, de solo lectura). Más de 1000 parámetros en la consulta de la lista pública da un 400 HTML de Django, no el JSON de la API. El registro de acceso del proxy rota por día, no por tamaño.
- Etapa 2 (producción): cabeceras 40 de 40 y 429 del proxy con las tres una vez; subidas con 429 desde la petición 17; `/api/` con la configuración comprobada con `nginx -T` pero sin ráfaga que alcance su umbral desde un equipo (27 por segundo frente a unos 30); `clearsessions`, lanzada a mano, borró una sesión caducada creada a mano (la ejecución programada de las 04:12 UTC no se ha observado) y el borrado de una cuenta borra sus sesiones; recursos ajenos, bien oculto, sesión cerrada o de cuenta borrada y canal de avisos repetidos con las sondas corregidas (RF-8 con límite en las filas de sesión cerrada y de cuenta borrada); recorrido en Chrome sin 429 ni errores. El servidor se reinició el 18-12-2026 con `post-check.sh` en verde (sin parche de núcleo por aplicar) y `restore-check.sh` sobre la primera copia posterior al borrado (19-12-2026) queda pendiente para la siguiente spec.

## Correo y cuenta (013 y 014)
- Verificación del email: la cuenta no se puede usar hasta verificarlo.
- Restablecer la contraseña con tokens de un solo uso; cierra todas las sesiones de esa cuenta.
- Aviso de un nuevo inicio de sesión.
- Contraseñas filtradas: valorar HIBP.
- 2FA para el staff.
- El admin de Django, no expuesto a internet (hoy está en `backoffice/`, ver «Registro con aprobación (027)»).
- Salir de todas las sesiones.

## Registro con aprobación (027)
Hecho en la 027 (detalle en `docs/architecture.md` y `specs/027-registration-approval/validation.md`):
- El registro es abierto y deja la cuenta inactiva, sin sesión ni cookies; solo la aprobación del responsable, en el panel de Django, la activa. Una cuenta con campos extra en el cuerpo (`is_active`, `is_staff`…) sigue inactiva y sin permisos.
- La entrada de una cuenta inactiva con su contraseña correcta da `account_inactive`, sin sesión y sin contar como fallo; con una contraseña errónea es indistinguible de un email desconocido (misma respuesta, un solo hash, mismas consultas y mismo límite). `get_user` solo carga cuentas activas: retirar la aprobación cierra la sesión abierta.
- El panel (`backoffice/`) solo lo abre el personal activo; el `UserAdmin` propio no edita nada salvo `is_active`, no crea ni borra cuentas y no incluye grupos. La guarda de CSRF del URLconf salta solo el resolver del panel, y un test fija que el panel rechaza un `POST` sin token.
- El aviso al responsable lleva el email de la cuenta nueva y nunca la contraseña; el fallo del envío no cambia la respuesta ni deja datos personales en los registros; sin superusuarios activos no se envía nada.

Resuelto en la 011 (`docs/deployment.md`):
- **`RESEND_API_KEY`**: obligatoria en producción (sin ella el servicio no arranca), en `app.env` del servidor. La consola ya no puede escribir en los registros el email de quien se registra.
- **Panel**: no se sirve por el dominio público; solo por túnel SSH, con su host y su cuenta de superusuario. Sus estáticos los sirve el proxy en ese mismo puerto.
- **Texto legal**: titular y contacto en `/privacy`.

Pendiente:
- **Remitente**: fijo en el código con el dominio propio; no entrega hasta verificar el dominio en el servicio de correo (SPF y DKIM). Sin dominio verificado, Resend solo entrega al correo de la propia cuenta.
- **Último superusuario**: un superusuario puede desactivarse a sí mismo desde el panel y dejar a la instancia sin quien apruebe; no hay salvaguarda.
- **Límite de intentos en la entrada del panel**: no tiene; hoy lo cubre que solo se abre por túnel.
- **Enumeración por el registro**: `email_taken` distingue un email registrado, también pendiente, como ya hacía la 009; no hay verificación del email hasta la 013.

## Publicar bienes (010)
Hecho en la 010 (detalle en `docs/architecture.md` y `specs/010-asset-photos/validation.md`):
- Las fotos se recodifican a WebP desde una imagen nueva, sin EXIF (GPS incluido), XMP ni perfil de color; la vista previa en JPEG tampoco lleva metadatos. Lo fijan tests y pruebas de mecanismo, y se comprobó con dos JPEG reales de un móvil y una muestra pública de HEIC de iPhone.
- Formatos por contenido y sin SVG ni AVIF; límites de 15 MiB, 40 megapíxeles, 10 000 px de lado largo, 10 fotos por bien, 30 subidas por hora y cuenta (la vista previa cuenta) y dos descodificaciones a la vez por proceso.
- El original no queda en disco: el formulario se lee en memoria y las rutas de fotos tienen su propio tope del cuerpo.
- Solo el propietario sube, previsualiza y borra: 401 sin sesión, 404 si no ve el bien, 403 si lo ve. CSRF exigido también al anónimo.
- Ficheros con nombre aleatorio, modo 0600, en un directorio 0700 del UID 10001, en un volumen que solo monta el backend, sin ruta pública. Los errores y los logs no llevan rutas, nombres ni datos del fichero.
- El lienzo de los ítems grid e iovl de un HEIC se lee de su carga útil y pasa por los mismos topes antes de descodificar; lo que no se puede leer se rechaza como formato no admitido.
- Comando de limpieza de huérfanos, sin programar; un fichero que desaparece mientras corre se omite.
- `pip-audit` sin avisos sobre el lock. No audita las bibliotecas C de las ruedas (libjpeg-turbo, libwebp, libtiff, lcms2, libheif, libde265): su revisión es de la auditoría antes de lanzar.

Pendiente:
- Servir las fotos: imágenes en R2 desde otro dominio en producción, y la caché de las fotos borradas. Con el modo 0600, otro proceso o contenedor que las sirva no podría leerlas.
- Aviso de que las fotos son públicas: hecho en la 036, en la página del bien.
- Antispam, con un límite de altas por hora para cuando se abra el registro, y canal de denuncias (DSA). El tope de bienes por cuenta (50) ya está puesto.
- Borrado de cuenta: resuelto en la 032 (ver «Borrado de cuenta (032)»); un borrado directo de un bien con fotos sigue parado por la FK `PROTECT`.
- HEIC con color `nclx` sin perfil ICC (no se convierte; sin probar con un fichero real) y móviles de 48 a 50 MP, que superan el tope de 40 megapíxeles. Los HEIC con lienzos derivados (grid, iovl) solo se han probado con un HEIC real, de iPhone.
- Revisión de los avisos de seguridad de las bibliotecas C y cola de trabajos para procesar fotos fuera de la petición, antes de lanzar.
- En desarrollo con `DEBUG=true`, la página técnica de un error inesperado podría intentar leer `request.FILES`.

## Crear bienes y gestionar fotos desde la web (036)
Detalle en `docs/architecture.md`.
- El proxy admite 2 subidas simultáneas por cliente (`limit_conn uploads_conn 2`), además del límite de ritmo de la zona `uploads`.
- Las fotos de un bien en pausa solo se leen por la ruta privada, con sesión y del propietario. Si las fotos pasan a R2 con acceso público, esta lectura tiene que quedar fuera.
- El editor y la cola usan URL `blob:`: una política CSP futura tiene que admitirlas en `img-src` y el Worker propio en `worker-src`.
- El punto exacto viaja solo en el cuerpo del alta: ni dirección de la página, ni almacenamiento del navegador, ni consola.

Riesgos aceptados:
- Las teselas del mapa que se piden al afinar el punto revelan al proveedor la zona que se mira.
- Descodificar una foto grande gasta memoria en móviles modestos; el navegador puede no poder prepararla.
- libtiff y el resto de bibliotecas C de las ruedas siguen sin auditar por `pip-audit`.

## Mensajería y canal en tiempo real (030)
Hecho en la 030 (detalle en `docs/architecture.md` y `specs/030-messaging/validation.md`):
- Solo los dos participantes leen y escriben una conversación: cualquier otra persona con sesión recibe el mismo 404, byte a byte, que para un id inexistente o mal formado, y antes que cualquier 429. El visitante y la cuenta desactivada reciben 401 sin consultar las tablas de mensajería. Ninguna bandeja lista una conversación hasta su primer mensaje y el propietario no la ve hasta entonces.
- Los modelos de mensajería no están en el panel de Django y sus claves ajenas son `PROTECT`. Ninguna respuesta lleva correo, claves internas ni ubicación; todas salen con `no-store` y `Vary: Cookie`.
- El texto es texto plano, normalizado y con lista cerrada de caracteres prohibidos. No llega a los registros, a las URL ni al informe de error (`sensitive_variables()` sin argumentos en la vista y en el servicio de envío). Límites por cuenta, contados y guardados bajo un bloqueo consultivo: 20 mensajes por minuto y 10 conversaciones nuevas al día.
- Límite de lecturas, 120 por minuto por cuenta: se gasta tras el participante y la validez de la entrada y antes de la consulta pesada. Un 404 o un 400 no lo consumen ni dan 429, y un 429 no ejecuta la consulta. Los refrescos que provoca el canal se agrupan en el cliente (como máximo uno por conversación cada 3 s).
- El canal solo envía avisos del servidor al cliente, sin texto: tres claves de una lista blanca (tipo, conversación y contador). Una trama del cliente lo cierra. Se publican después de confirmar la escritura y, si Redis falla o tarda más de 1 s, el mensaje se guarda igualmente y solo se registra el tipo de error y el grupo.
- Conexión: origen exacto de una lista, sesión válida y revalidada cada 30 s sin escribirla (cierra con 4401), vida máxima de 1 hora, 5 conexiones por cuenta (la más antigua cede) y 20 por dirección, trama de entrada de 1024 bytes como máximo (1009) y cierre por inactividad. Cada rechazo se resuelve aceptando y cerrando con un código 44xx (4400, 4401, 4403 y 4429; 4000 por vida máxima), porque cerrar antes se vería en el navegador como un 1006. Un fallo interno del servidor cierra con 1011.
- Pruebas de mecanismo: sin la comprobación de participante y sin la del origen del canal fallan tests (detalle en la validación).

Resuelto en la 011 (`docs/deployment.md`):
- **Redis en producción**: con contraseña, sin puertos publicados, sin volumen ni persistencia (`--save "" --appendonly no`), en una red sin salida a internet, y la contraseña entra en la lista de valores que el formateador de registros oculta. Sin TLS: nunca sale de la red interna de Compose.
- **Licencia de Redis**: se mantiene la imagen Redis 8, con licencia no permisiva (RSALv2, SSPLv1 o AGPLv3 a elección); la alternativa sigue siendo Valkey, compatible con `channels-redis`.
- **Orígenes y capa de canales**: `REALTIME_ALLOWED_ORIGINS` se deriva de `ALLOWED_HOSTS` (`https://<host>` por cada host exacto, sin comodines, y el host del túnel nunca entra); `CHANNEL_LAYERS` usa Redis con contraseña. Comprobado contra producción: un origen falso se cierra con 4403 y sin sesión con 4401.
- **Contadores y límites**: el límite de 120 lecturas por minuto, el de alias y los de la entrada y el registro están en almacenes de Redis propios, compartidos entre procesos. El tope por cuenta y por dirección vive en la memoria del único proceso del canal.
- **Tramas del canal**: el comando de Uvicorn fija `--ws-max-size 1024` y los tiempos de latido, con un test sobre el Compose.
- **Conexiones sin autenticar**: el proxy limita las conexiones por dirección y las peticiones por minuto al canal antes de que lleguen a la aplicación.
- **Dirección compartida**: con `NUM_PROXIES = 1` los topes por dirección usan la del cliente, no la del proxy.

Pendiente, para las specs posteriores:
- **Cierre no inmediato al salir.** La salida no avisa al canal: la conexión se cierra en la siguiente revalidación, a los 30 s como máximo, dentro de los 60 s que pide la spec. El cierre inmediato (un grupo por sesión y una publicación desde la salida) queda como mejora; obliga a tocar `apps/users`.
- **Límite de lecturas y abrir una conversación.** Las lecturas gastan el límite tras el participante y la entrada y antes de la consulta, así que un 404 o un 400 no lo consumen. Abrir una conversación gasta tras el servicio, antes de leer el detalle: puede aplicarse y responder 429, y el reintento recibe un 200 y no repite el cambio.
- **Sentry y el texto de los mensajes.** Sigue vigente `include_local_variables=False` de «Antes de lanzar»: el servicio y la vista de envío manejan el texto en memoria y solo `sensitive_variables` lo tapa del informe de error de Django, no del de Sentry. El consumer del canal solo maneja avisos sin texto.
- **Moderación.** Sin bloqueo, denuncia ni herramienta de lectura por el personal, un mensaje abusivo solo se puede ignorar: imprescindible antes de abrir el registro. Diez conversaciones nuevas al día permiten contactar con diez propietarios distintos al día.
- **Retención y borrado.** Los mensajes se conservan mientras exista la cuenta de quien los escribió y se borran con ella (032); ninguna persona puede editarlos ni borrarlos sueltos.

Riesgos aceptados de la 030:
- Sin nombres, quien tiene varios interesados los distingue por el contenido y la hora (014). La 031 añade un alias opcional, visible desde el primer mensaje de cada parte.
- Sin correo de aviso, quien no entra no sabe que tiene mensajes (013).
- Un mensaje enviado a una cuenta que luego se desactiva queda guardado sin entregarse, y un interesado puede seguir escribiendo a un propietario inactivo hasta el límite por minuto.
- «Eliminado»: la 032 lo resuelve con las claves de la conversación nulas, «Cuenta eliminada» y «Bien eliminado».
- La hora exacta de cada mensaje es un metadato visible para los dos participantes.
- Quedan diferencias residuales de tiempo entre un 404 y otro.
- Tras más de 30 cambios entre dos refrescos de la bandeja posteriores a «Cargar más», puede quedar un hueco hasta la siguiente recarga.
- Con ráfagas, cada aviso agenda una lectura y marcar como leído devuelve un aviso a quien marca. Los refrescos se agrupan en el cliente (como máximo uno por conversación cada 3 s) y el límite de lecturas se gasta antes de la consulta, pero una tercera persona con una conversación abierta contigo puede provocar refrescos en tu cuenta. El agrupamiento y el orden del límite lo acotan, y el tope de 20 mensajes por minuto del emisor lo limita; con todo, alguna lectura puede responder 429, un fallo silencioso hasta el siguiente aviso.

## Alias visible en la mensajería (031)
Detalle en `docs/architecture.md` y `specs/031-display-name/validation.md`:
- El alias es un dato personal de la cuenta (`display_name`, con `display_name_decided_at` para saber si ya decidió). Solo lo entregan el recurso propio del perfil (la dueña de la cuenta) y la conversación o la bandeja, a la otra parte y solo desde el primer mensaje de la persona dueña del alias: antes, nulo, igual que «sin alias» u «oculto», así que no se distingue. No sale en el mapa, la ficha, las fotos, la sesión, el aviso del canal (siguen tres claves) ni el panel de Django.
- Fuera de los registros y del informe de error: `sensitive_variables` tapa las variables de la vista y del servicio en el informe de error con `DEBUG` apagado (en desarrollo, con `DEBUG` encendido, la página técnica del 500 las enseñaría), y el valor recibido no va en ningún mensaje de error. Todas las respuestas del perfil llevan `no-store` y `Vary: Cookie`.
- Los cambios se limitan a 10 por hora y cuenta (`UserRateThrottle`); guardar el mismo valor no gasta cupo. El contador vive en la caché `default`, que es `LocMemCache` del proceso de la API con 300 entradas: con varios procesos se multiplica y, si otro tráfico llena la caché, expulsa claves y el contador se reinicia antes de la hora. La 011 lo pasa a Redis y le da una caché propia, como la de `login`.
- Vuelta atrás de la migración `users.0002_display_name` (solo añade dos columnas): `migrate users 0001`. Borra los aliases guardados.
- Despliegue: `other_display_name` y `propose_display_name` son obligatorios en los esquemas estrictos del cliente; con un frontend antiguo contra un backend nuevo, o al revés, la bandeja y la conversación dan «respuesta inválida» hasta recargar. Se despliegan a la vez.
- El alias (y el indicador) se borra junto con la cuenta (032).

Riesgos aceptados de la 031: dos cuentas pueden compartir alias y uno puede engañar sin estar en la lista reservada; un cambio no avisa ni deja historial; el responsable no puede ver ni bloquear aliases (moderación en la 014); un alias puede insinuar un nombre, un teléfono o una dirección web, igual que el texto de los mensajes; las variantes de palabras reservadas no cubiertas no se detectan; si no se puede registrar la decisión de la primera entrada, la propuesta se repite; una conversación abierta no recibe el cambio por tiempo real.

## Borrado de cuenta (032)
Detalle en `docs/architecture.md` y `specs/032-account-deletion/validation.md`:
- **Quién y cómo**: solo un superusuario activo, desde el panel (`backoffice/`), una cuenta por vez y solo sobre cuentas sin marca de personal ni de superusuario (tampoco la propia). El borrado estándar de Django sigue cerrado (403) y `delete_selected` no se ofrece. La petición se atiende fuera del código: solo la que llega desde el correo de la cuenta y se confirma respondiendo a un correo del responsable; el panel recuerda esa comprobación en la página de confirmación.
- **Qué se borra**, en una transacción y en orden explícito (`users/deletion.py`): mensajes de la cuenta, conversaciones que se quedan sin mensajes, fotos (registros), bienes y la cuenta con su alias; las demás conversaciones conservan a la otra parte con las tres claves de la conversación a nulo. Los ficheros se borran tras confirmar; los que fallan quedan huérfanos para `clean_orphan_photos`, sin rutas ni claves en el registro.
- **Privacidad de la otra parte**: nunca recibe el alias ni otro dato de la cuenta borrada. El servidor fuerza `other_display_name` a nulo si falta una clave, además de que ya no existe la fila; el cliente ignora un alias que llegara y rechaza la forma incoherente. Un envío a una conversación cuya otra parte ya no existe recibe el 404 uniforme, también bajo bloqueo (sin error del servidor); no se publica ningún aviso del canal.
- **Rastro**: una entrada del historial del panel con «User N», quién y cuándo, sin correo ni alias (el texto del modelo es «User N» desde su primer commit y las entradas previas no guardan correo). Es seudónimo, no anónimo.
- **Sesiones**: la fila de sesión no se borra (no lleva columna de cuenta); la cookie antigua deja de autenticar de inmediato y el canal cierra en la siguiente revalidación (≤ 30 s).
- **Vuelta atrás de `messaging.0002_conversation_nullable_keys`**: borra las conversaciones con alguna clave nula (y sus mensajes) y devuelve las tres claves a «no nulo»; `migrate messaging 0001`.
- **Despliegue**: `other_party_deleted` es obligatorio y `asset` admite nulo en los esquemas estrictos del cliente; con un frontend antiguo contra un backend nuevo, la bandeja y la conversación dan «respuesta inválida» hasta recargar. Se despliegan a la vez.
- **Límites aceptados**:
  - las cachés públicas (60 s la lista y la ficha, 300 s las fotos) pueden seguir enseñando un bien o una foto borrados;
  - abrir una conversación o subir una foto justo mientras se borra la cuenta puede dar un error del servidor, sin dejar datos a medias;
  - las cifras de la confirmación son las del momento y pueden cambiar antes de confirmar;
  - el borrado no se puede deshacer y no hay copia del historial de mensajes;
  - el riesgo del panel (acceso, SPF y DKIM) es el de la 011.

## Pagos
- Formulario alojado por el proveedor.
- Webhooks con firma verificada e idempotencia.

## Antes de lanzar
- Sentry sin datos personales: `include_local_variables=False`, con un test que lo fije.
- Si algún día se configura `ADMINS`, revisar el riesgo de los marcos sin tapar en el informe de error (spec 015, «Riesgos aceptados»).
- Alertas de 5xx, de fallos de entrada y de 429.
- Monitor de disponibilidad.
- `security.txt`.
- Runbook de incidentes.
- Copias de seguridad cifradas, con prueba de restauración.
- Auditoría con la skill de Cloudflare.
- OWASP ZAP con sesión y sin ella.
- Checklist de ASVS 2, anotada.
- Pentest cuando haya ingresos.

## Cadencia
- En cada PR: la CI.
- Cada semana: las propuestas de Dependabot, leídas y revisadas.
- Cada mes: dependencias y alertas.
- Cada trimestre: prueba de restauración, rotación de claves, OWASP ZAP y la pasada del historial con el analizador de secretos.

## Riesgo conocido: IP compartida
Con `NUM_PROXIES=0`, detrás de un proxy todas las peticiones llegan con la IP del proxy, así que los límites por IP la comparten todos los usuarios. Hoy solo lo acota no desplegar antes de la 011.

## Riesgo conocido: ráfaga simultánea en la entrada
Entre la comprobación del límite del par y la anotación del fallo pasa el hash, así que una ráfaga simultánea supera los 5 fallos antes de que se anote ninguno. Con un servidor de hilos, el tope lo fija el límite por IP (unas 20 cada 15 minutos, ×4); con gunicorn síncrono, se reduce al efecto de los contadores por proceso.
