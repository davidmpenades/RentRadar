# Validación — 034-security-audit
Rama: `feature/034-security-audit-close` · Estado: **implementada** (etapa 2 medida, servidor reiniciado con `post-check.sh` en verde y una vuelta de `/sdd-validate`). Etapa 1: cuatro arreglos en local, medidas anónimas y con cuentas, tres vueltas de `/sdd-validate`. Etapa 2: despliegue de `4b54c477180a`, medidas en producción con las sondas corregidas, recorrido en navegador, borrado de las cuentas de prueba con recuentos correctos y una vuelta de `/sdd-validate` sobre el diff de esta rama (ver su sección). **Pendiente, fuera del cierre de esta spec:** `restore-check.sh` sobre la primera copia de las 03:17 UTC posterior al borrado (la del 19-12-2026); se hace al arrancar la siguiente spec.

Veredictos: **cumple**, **con límite** (parte no medible, descrita), **defecto** (la medida muestra algo que el RF no admite) y **pendiente**.

## Entorno
| Elemento | Estado |
|---|---|
| Línea base (17-12-2026, tras recrear, con aprobación del responsable, el contenedor del backend de la pila local, cuyo montaje de `deploy/` había quedado vacío al cambiar de rama) | Backend 6 171 pasadas y 59 omitidas; vitest 96 ficheros y 3 317 pruebas. |
| Al terminar la etapa 1 | Backend 6 180 pasadas y 59 omitidas (diez funciones de prueba añadidas y una quitada, la que se reescribió: neto nueve); `ruff check` y `ruff format --check` en verde; `check-pins` (23 referencias) en verde. El frontend no cambia. |
| Producción medida | Etapa 1 (17-12-2026): la versión de la 011 (`4b30710f7888`), sin los arreglos de esta spec. Etapa 2 (18-12-2026): `4b54c477180a`, con ellos (merge del PR #43). |
| Cuentas de prueba | Etapa 1: tres cuentas y un bien con una foto, creados y medidos el 17-12-2026 entre las 16:45 y las 16:56 UTC (ninguna viva cerca de las 03:00 UTC) y borrados con `delete_account`; sus sesiones se borraron a mano, porque el borrado de sesiones de RF-12 aún no estaba desplegado; recuentos en «Recuentos». Etapa 2: otras tres cuentas (A, B y C) y un bien con una foto, creados y medidos el 18-12-2026 por la mañana (UTC), fuera de la ventana de las 03:00 UTC, y borrados con `delete_account`; recuentos en «Etapa 2». |

## Cómo se midió
- **Producción:** `tools/audit-probes.sh <sonda> <dominio>` desde el equipo de desarrollo, con los topes de la spec (200 peticiones por sonda y 61 s entre pruebas del mismo contador). Las salidas se guardan fuera del repositorio; aquí van la medida, lo esperado y lo obtenido.
- **Local:** `pytest` en la pila de Docker; el proxy, además, con `nginx -t` y con un nginx de la imagen de producción en una red de pruebas (certificado falso, API de pega que envía las mismas cabeceras que Django), parado al terminar.
- **Mutaciones:** cada una sobre el fichero real, con copia fuera del repositorio, `sha256` antes y después y restauración.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 recurso ajeno | **con límite** | Etapa 1: 29 de 29 con la sonda anterior. **Etapa 2: `owned` corregida, 36 de 36 OK, 0 DIFIERE** (A abre la conversación, A y B la ven, C y el anónimo reciben 404 y 401 idénticos a los de un identificador inexistente, 403 en las fotos del bien visible, el perfil de B y todo lo de B sin cambios). **Límite:** tres filas negativas («la bandeja de C no contiene…», «los bienes de C no contienen…», «ese error no repite el correo de B») comparan el cuerpo sin mirar el código de su lectura (límite 1 de la vuelta 3); las otras filas son accesos cruzados, que comparan código y cuerpo, o controles previos, que miran un código o un «sí»; las filas de «sin cambios» (conversación, bienes y perfil de B) comparan capturas previas que no exigen 200. Ver «Etapa 2». |
| RF-2 bien pausado o cuenta inactiva | cumple | Etapa 2, con control positivo previo en la misma sesión de trabajo: con el bien activo la ficha y las dos fotos dan 200 (3 de 3); con el bien pausado y con la propietaria inactiva dan 404 con cuerpo idéntico al de un identificador inexistente (3 de 3 en cada estado). El bien seguía existiendo en esa ventana (`owned` lo vio en los bienes de B y en su ficha minutos antes). Método: el bien se pausó y la propietaria se dejó inactiva con el shell de Django de producción (escrituras sobre datos de prueba, como la sesión del RF-11), y se reactivaron al terminar. El control positivo es la salida de `hidden` con el bien activo (200 en 3 de 3, misma ventana), no el fichero escrito a mano. |
| RF-3 sin credenciales | cumple | Anónimo 28 de 28 (etapa 1). Etapa 2: sesión cerrada con `logout`, tras 200 con la sesión abierta y 204 al cerrar: 12 de 12 con 401; sesión de una cuenta borrada, guardada tras 200 con la sesión abierta y usada con la cuenta ya borrada y las sesiones ya borradas con ella (RF-12): 12 de 12 con 401 por HTTP, con su 200 previo en el propio script. El canal (4401) se remite a RF-8, que queda «con límite». |
| RF-4 límites del acceso | cumple | 5 de 5 en la segunda pasada (ver «Medidas»). |
| RF-5 límites de mensajería | con límite | **Lecturas y envíos, repetido en la etapa 2:** primer 429 en la lectura 121 y en el envío 21, con `retry_after`, y vuelta a aceptar tras 61 s; B ve 21 mensajes (1 previo y los 20 de la ráfaga), así que los 20 envíos anteriores se aceptaron y el 429 no ejecutó la operación. **Límites:** las aperturas de conversación (10 en 24 h) no se midieron (D-1); la sonda no comprueba que las 120 lecturas anteriores se aceptaran (límite 5 de la vuelta 3). |
| RF-6 | retirado | Límite conocido (D-2). |
| RF-7 entradas hostiles | con límite | **Respuestas:** 40 casos anónimos repetidos con el criterio estricto (solo 2xx o 4xx), 0 errores 5xx y 0 ecos. **Registro de acceso del proxy:** cumple (leído, ver «Registros»). **Registro de la API:** repite la ruta hostil en los avisos de 400 (hallazgo menor). **Límites:** escrituras con sesión no medidas; la sonda `hostile` no tiene control positivo (un dominio equivocado que responda 404 a todo daría OK). |
| RF-8 canal de avisos | **con límite** | Etapa 2, 10 de 10: sin cookie y cookie inventada 4401; origen falso y sin origen 4403; origen repetido rechazada (HTTP 400); sesión válida sin avisos (control previo de la misma pasada); trama del cliente 4400; sexta conexión de la cuenta, cierra una con 4429 y quedan cinco; sesión cerrada con `logout` 4401; cookie de la cuenta borrada 4401. **Límite:** las filas «sesión cerrada con `logout`» y «cookie de la cuenta borrada» no tienen control positivo sobre esa cookie en el canal (no se vio abierta antes) y un 4401 es lo mismo que da una cookie inventada; las apoya en parte el 200 por HTTP de la misma cookie en `session-closed` y `session-save`. Las otras ocho filas llevan control previo en la misma pasada. El tope por dirección (20) queda como límite conocido (D-8). |
| RF-9 puertos | **con límite** | **Evidencia:** las escuchas del servidor (`ss`) y el cortafuegos (`ufw`) dan solo 22, 80 y 443 hacia fuera. **Escaneo TCP desde fuera, no completado:** con lista impresa, solo los puertos 1 a 1024 y trece de servicios (22, 80 y 443 abiertos, el resto filtrado); los tramos 1025 a 25000 se recorrieron sin lista impresa y no cuentan; 25001 a 30000 se paró a los 20 minutos sin resultado y 30001 a 65535 no se completó. Ningún fichero de salida de la última tanda muestra resultados. |
| RF-10 límites del proxy | **cumple en subidas; `/api/` con límite** | Producción: `uploads` da 429 desde la petición 17 (burst 15 más una), lo da el proxy (HTML) y trae las tres cabeceras una vez. `api-burst` a 27 por segundo, con 200 peticiones, **no es evidencia (SIN-DATO)**: con 900 por minuto y ráfaga 100, a 27 por segundo el primer 429 llegaría hacia la petición 227, así que 200 no lo alcanzan; el umbral queda en unos 30 por segundo y no se paraleliza (D-7). El recorrido normal sin 429 es el del navegador (ver «Etapa 2»). La configuración se comprobó con `nginx -T` dentro del contenedor del proxy: zonas `api` 900 por minuto, `uploads` 30, `entry` 60 y `realtime` 30, y `limit_req` de `/api/` con ráfaga 100, de la subida 15, del acceso y el registro 30 y del canal 20, idénticos a los del repositorio. Local: `test_deploy_proxy` y mutaciones M10, M10b y M10c. |
| RF-11 purga de sesiones | cumple | Producción: antes 3 sesiones y 1 caducada, después 2 y 0; la tarea (`run-job.sh session-cleanup`) terminó con estado `ok` a las 09:15:44Z. La sesión caducada se creó a mano (ver «Etapa 2») y la tarea se lanzó a mano con el mismo `run-job.sh`: la ejecución programada de las 04:12 UTC no se ha observado todavía. Local: `test_deploy_scripts`, `test_session_store` y mutaciones M11a y M11b. |
| RF-12 sesiones de una cuenta borrada | cumple | Producción: C tenía 10 sesiones antes de `delete_account` y 0 después, sin tocar las de A (10 en esa medida; 12 más tarde, tras nuevos accesos de la propia cuenta), B (12), la demostración (1) ni el superusuario (1); al borrar A y B, total de sesiones 2. Local: `test_account_deletion` y mutaciones M12a y M12b. |
| RF-13 cabeceras | cumple | Producción: `headers` 40 de 40 (página, fichero real de `/assets/`, 404 de fichero y de ruta, 503 del registro, `http://` y `www`, lista pública y sesión de la API: código y una sola vez cada cabecera) y el 429 del proxy con las tres una vez (`curl`, no la sonda: `api-burst` no lo provoca). Navegador, a 375 × 667 y 1280 × 800: mapa, teselas, ficha, foto y mensajes cargan con `same-origin`, sin 429 ni errores en consola. Local: `test_deploy_proxy` y mutaciones M13, M13b y M13c. |

## Medidas contra producción (17-12-2026, sin cuentas)
**Cabeceras, línea base de RF-13** (`headers`): 6 de 24 como se espera. La API trae las tres, una vez cada una (lista pública y sesión). Las páginas `/` y `/map`, los 404 de fichero y de ruta, `http://` y `www` salen con 0 de las tres (solo llevan HSTS): 18 diferencias, que son lo que arregla el despliegue de la etapa 2.

**Sin credenciales** (`anonymous`), 28 de 28:
- `GET` de las seis rutas protegidas sin cookie: 401 con `{"code":"not_authenticated"}`; con una sesión inventada, solo dos de ellas (`me/assets/` y `conversations/`): 401.
- Diez escrituras sin protección CSRF (conversaciones, mensajes, lectura, perfil, subidas, vista previa, borrado de foto, cierre de sesión y acceso): 403 con `{"code":"csrf_failed"}`; con un valor CSRF distinto del de la cookie: 403.
- Ocho escrituras con CSRF y `Origin` y sin sesión: 401. El cierre de sesión sin sesión: 204, sin efecto.
- Observación manual, sin fila en la sonda: sin la cabecera `Origin` una escritura con CSRF recibe 403 aunque el valor coincida, porque Django exige `Origin` o `Referer` en HTTPS; un navegador siempre envía `Origin`.

**Acceso** (`login`), segunda pasada, 5 de 5 (la primera dio 400 donde esperaba 401: lo corregido es el esperado, no el sistema):
- La misma pareja dirección y correo: 400 cinco veces y 429 la sexta y la séptima.
- Tras 61 s, 25 intentos con una cabecera de reenvío distinta cada uno y correos distintos: el primer 429 llega en la petición 21, lo da la aplicación (cuerpo JSON), trae `Retry-After`, y tras otros 61 s vuelve a aceptar. Que el contador sea exacto (la 21 y no antes ni después) es compatible con un almacén compartido; que los procesos de la API sean tres es la configuración de la 011, no algo medido desde fuera.
- El límite del proxy para el acceso (60 por minuto con ráfaga de 30) no llega a actuar antes.

**Entradas hostiles anónimas** (`hostile`), segunda pasada, 40 de 40 sin 5xx ni eco del valor:
- Lista pública: `'`, `' OR 1=1--`, `UNION`, comodines, `\u202e` y `\u2028`, `q` como matriz, `limit` negativo, enorme y con exponente: 200; NUL, `q` de 2 000 caracteres, `q` repetida, categoría con comilla, zona con `nan`, exponente, fuera de rango o con comilla: 400. 1 100 parámetros en la consulta: 400 (ver «Hallazgos»).
- Municipios: 200 con comilla y `OR 1=1`; 400 con NUL, 70 caracteres, `\u202e` y `q` repetida. Ficha y fotos con comilla, NUL, 1 000 caracteres o mayúsculas: 400; con ruta relativa: 404.
- Acceso: JSON roto, lista, `null`, correo numérico, correo con NUL, tipo de contenido distinto: 400; contraseña de 5 000 caracteres: 413; método no admitido: 405.
- Ninguna respuesta repite el marcador en los casos cuyo valor lo lleva; no lo llevan los de comodines, `limit`, zonas numéricas, 1 100 parámetros, ruta relativa, mayúsculas, `%00` de la foto y `null`, donde «no repite» no se mide. Solo se mira el cuerpo, no las cabeceras. Los registros del servidor no se pudieron leer en esa pasada; se leyeron después (ver «Registros» y «Registro de acceso del proxy»).

**Con cuentas de prueba** (producción, 17-12-2026 16:45 a 16:56 UTC, salidas fuera del repositorio):
- Preparación: tres cuentas (A interesada, B propietaria, C ajena) con `create_user`, un bien de B con `create_asset` (pausado, lejos de las ciudades del catálogo, título que lo identifica) y su foto generada sin EXIF ni GPS (JFIF, 800 × 600), subida por la API como B: 201. El bien estuvo activo, visible en el mapa, de las 16:47 a las 16:56.
- **RF-2** (`hidden`): con el bien pausado y con B inactiva, ficha, foto `large` y foto `thumb`: 404 y cuerpo idéntico al de un identificador inexistente (`{"code":"not_found"}`). Con el bien activo la ficha daba 200.
- **RF-1** (`owned`), 29 de 29 en la segunda pasada (la primera dio 4 diferencias por una expectativa equivocada de la sonda: un anónimo sin la cabecera de protección recibe 403 antes que 401): A abre conversación sobre el bien de B (201) y envía un mensaje; C y el anónimo piden la conversación, sus mensajes, envían y marcan lectura: 404 (C) idéntico al de un identificador inexistente, 401 los GET y 403 las escrituras (anónimo, por la protección CSRF). La bandeja y los bienes de C no contienen lo ajeno. A y C subir foto, vista previa y borrar la foto de un bien visible ajeno: 403; A a un bien inexistente: 404. El perfil de A no contiene el correo de B. Después, la conversación, los mensajes, los bienes de B y su perfil son idénticos byte a byte a antes.
- **RF-5** (`limits`): tras 61 s, 125 lecturas de A en 25 s: el primer 429 en la 121, cuerpo `{"code":"throttled","retry_after":42}`; tras 61 s, 200. Tras otros 61 s, 24 envíos: el primer 429 en el 21 (`retry_after` 57); tras 61 s, 201. Mensajes en la base tras la ráfaga: 22 de A (1 + 20 + 1), no 24: el 429 no ejecutó la operación.
- **RF-3** (`session-closed`, `session-check`): tras `logout`, 12 rutas (6 lecturas y 6 escrituras con CSRF): 401. Tras borrar la cuenta de C con su sesión aún en la base (14 sesiones antes y después del borrado), las mismas 12: 401.
- **RF-8** (`tools/audit-ws.py`, contenedor suelto sin base de datos): 9 de 9 con A y 1 de 1 con la cookie de la cuenta borrada (4401).
- **Registros** (solo lectura, 24 h): `api` contiene el marcador 9 veces, siempre en la ruta de un aviso `django.request Bad Request: <ruta>` (identificador de bien o de foto con el marcador); no aparece en consultas ni en cuerpos. `realtime`, `proxy`, `db` y `redis`: 0. Las 6 trazas de la API son de la ruta con más de 1 000 parámetros (`TooManyFieldsSent`, nivel ERROR, respuesta 400). Registro de acceso del proxy, leído después (18-12-2026, solo lectura): ver «Registro de acceso del proxy».
- **Escuchas y cortafuegos** (solo lectura): TCP en 22, 80 y 443 (todas las direcciones) y el panel en `127.0.0.1:8081`; UDP solo DNS local y el cliente DHCP; `ufw` activo con entrada denegada por defecto y 22, 80 y 443 permitidos en IPv4 e IPv6.

**Ráfagas contra producción actual** (línea base de RF-10, sin los arreglos): `api-burst` 200 peticiones seguidas a 27,6 por segundo: **sin 429 a 27,6 peticiones por segundo**; `uploads` 40 peticiones a 26,0 por segundo: **sin 429**. No son un cumplimiento: hoy no hay límite. Con 200 peticiones y 900 por minuto más 100 de ráfaga solo habrá 429 si el cliente supera unas 30 por segundo (la sonda dice 15 y es un error de la vuelta 2).

**Entradas hostiles** repetidas con el veredicto estricto (`hostile`, 16:41 UTC): 40 de 40 válidas (12 × 200, 25 × 400, 404, 405, 413), 0 repiten el marcador. **Cabeceras** (`headers`, con el 503 del registro y un fichero real de `/assets/`): 6 de 30 como se espera; los 24 incumplimientos son los de siempre, páginas, 404, `http://`, `www`, el fichero y el 503 sin las tres cabeceras.

**Puertos** (`nmap -sT -Pn -n --max-retries 1 --open`, solo IPv4):
- El escaneo de 1 a 65535 de la sonda `ports` empezó a las 11:39 UTC y a las 13:21 UTC (más de 100 minutos) no había terminado: el servidor no responde a los puertos filtrados y a partir de unos mil puertos el ritmo cae. Se paró y no deja resultado parcial (`nmap` solo imprime al final).
- Escaneo acotado, 4,5 segundos: puertos 1 a 1024 y 3000, 3306, 5000, 5432, 6379, 8000, 8001, 8080, 8081, 8443, 9200, 11211 y 27017: 22, 80 y 443 abiertos y los 1 034 restantes filtrados sin respuesta.
- Un segundo intento del tramo 1025 a 8000 se cortó a mano antes de terminar y no cuenta.
- Segundo intento, por tramos de 5 000 con el 443 incluido en cada uno (sin un puerto abierto nmap no calibra el tiempo de respuesta): 1 a 1024, 1025 a 5000 y 5001 a 10000 en segundos; 10001 a 15000 tardó 28 minutos; 15001 a 25000 en segundos; el tramo 25001 a 30000 llevaba más de 13 minutos cuando se paró. La sonda solo imprime el resultado al terminar, así que los tramos hechos no dejan lista de abiertos. **Cubierto sin resultado impreso: hasta el 25000; sin cubrir: 25001 a 65535.**
- Tercer intento (18-12-2026, `nmap -4 -sT -Pn -n -p 443,<tramo> --max-retries 1 --open <dominio>` por tramos de 5 000, cada uno con 20 minutos de tope): 25001 a 30000 se paró a los 20 minutos y su fichero de salida no trae resultados; 30001 a 35000 llevaba 11 minutos sin salida cuando se cerró la etapa y se paró a mano. Los tramos 35001 a 65535 no se lanzaron. Por la regla de afirmar solo lo que tiene una lista impresa, **no cubierto: 1025 a 65535** (menos los trece puertos de servicios ya medidos). Durante el escaneo la conexión al servidor se cortaba a ratos, lo que apunta a pérdidas de paquetes y limita aún más lo que un escaneo desde este equipo puede afirmar.
- Para cerrar RF-9: la sonda debe imprimir cada tramo al terminarlo y repetirse; el contraste definitivo son las escuchas del servidor, ya leídas.

**Límites del proxy en local** (nginx de la imagen de producción, API de pega): 250 `GET` seguidos a una ruta de la API: 102 normales y 148 con 429; 40 `POST` seguidos a la subida de fotos: 16 normales y 24 con 429; tras 65 s, 200 de nuevo. Las sondas `api-burst` y `uploads` dan OK contra ese nginx (429 desde la petición 103 y 17) y quedan para producción en la etapa 2.

**Registro de acceso del proxy** (18-12-2026, solo lectura, tres ficheros diarios): el formato registra la hora, la dirección, el método, la ruta decodificada (`$uri`), el código, los bytes y el tiempo; nunca la consulta ni la línea de petición. El marcador aparece 9 veces, siempre en el campo de la ruta (tres casos por pasada: identificador de bien con comilla, de 1 000 caracteres y de foto con comilla); 0 líneas con marcador sin el prefijo de fecha, 0 caracteres de control en todo el registro del 17-12 y 0 `\x00`. Las peticiones con `%00` en la ruta (ficha y foto) no dejan el marcador: salen como `GET 400` con la ruta vacía. Veredicto: **cumple** para el registro del proxy.

## Mutaciones
Diez mutaciones, todas muertas; fichero restaurado con el mismo `sha256`.
| Mutación | Qué se rompe | Resultado |
|---|---|---|
| M13 | Se quita la cabecera `Referrer-Policy` del fragmento | muerta (`...three_security_headers_once`) |
| M10 | Se quita el límite de la subida de fotos | muerta (`...photo_uploads_have_their_own_stricter_limit...`) |
| M11a | Se quita la tarea `clearsessions` del cron | muerta (dos tests del cron) |
| M11b | `clear_expired` del motor propio no hace nada | muerta (la prueba pasaba sin implementar y se demostró con esta) |
| M12a | Se quita el borrado de sesiones de `delete_account` | muerta (tres tests) |
| M10b | Se quita `limit_req zone=api` de `/api/` | muerta |
| M10c | La zona `api` baja a 50 por minuto | muerta |
| M13b | Se quita un `proxy_hide_header` de la API | muerta |
| M13c | El servidor del 80 deja de incluir las cabeceras | muerta |
| M12b | El borrado de sesiones va antes de comprobar la cuenta de personal | muerta (la prueba de personal pasaba sin implementar y se demostró con esta) |

## Recuentos
| Momento | Cuentas | Bienes | Fotos | Conversaciones | Mensajes | Sesiones |
|---|---|---|---|---|---|---|
| Antes (16:45 UTC) | 2 | 30 | 2 | 1 | 2 | 2 |
| Durante (16:55) | 5 | 31 | 3 | 2 | 24 | 14 |
| Tras `delete_account` de las tres | 2 | 30 | 2 | 1 | 2 | 14 |
| Tras borrar sus 12 sesiones | **2** | **30** | **2** | 1 | 2 | 2 |
Coinciden con lo exigido (2 cuentas, 30 bienes, 2 fotos). Sin arreglo de RF-12, borrar la cuenta dejó sus 12 sesiones en la base, que se borraron a mano.

## Hallazgos
- **Menor, RF-7.** Más de 1 000 parámetros en la consulta de la lista pública dan un 400 con la página HTML de error de Django, no el JSON de la API: la 006 ya lo tenía anotado como «no se captura». No hay 5xx ni fuga. Se anota para `/sdd-change` de la 006; no entra aquí.
- **Informativo, RF-7.** Con 1 100 parámetros de cuatro caracteres, la línea de petición supera los 4 094 bytes que admite gunicorn y la respuesta es un 414 antes de llegar a Django; la sonda usa parámetros mínimos para ejercer la aplicación.
- **Menor, RF-7.** El registro de la API repite, en los avisos de 400, la ruta con el identificador hostil (`Bad Request: <ruta>`); las consultas y los cuerpos no se registran. Con la ruta entera un valor con saltos de línea codificados podría falsificar líneas del registro: no se probó.
- **Menor, RF-7.** Más de 1 000 parámetros registran una traza con nivel ERROR (`TooManyFieldsSent`) aunque la respuesta es un 400 controlado.
- **Ningún hallazgo grave** (datos ajenos legibles o modificables): RF-1 y RF-2 medidos en producción con cuentas de prueba, sin diferencias.

## Límites
- **Aperturas de conversación (RF-5):** no medidas; harían falta diez bienes de prueba contactables más (hoy solo hay uno, D-1).
- **RF-7:** las escrituras con sesión no se midieron con entradas hostiles; la sonda `hostile` no tiene control positivo.
- **RF-9:** el escaneo TCP desde fuera cubre con lista impresa solo los puertos 1 a 1024 y trece de servicios; el resto (1025 a 65535) queda sin cubrir. El veredicto se apoya en las escuchas y el cortafuegos del servidor.
- **`probe_normal`** (RF-10) no se corrige en la etapa 1: hace unas 7 peticiones y no prueba que el umbral deje pasar un recorrido largo. Se comprueba en la etapa 2 con el recorrido en Chrome.
- Dirección del cliente en el canal de avisos (D-8), límite de registros por hora (D-2) y puertos UDP desde fuera (RF-9): límites conocidos.
- IPv6: el equipo no tiene salida IPv6, el escaneo es solo de IPv4.
- El 429 del proxy es una página HTML del servidor web, no JSON; el cliente de la aplicación solo reconoce el JSON de la aplicación.
- `nginx -t` no se ejecuta en CI; se ha ejecutado en local con la imagen de producción en cada cambio del proxy.

## Vuelta 1 de `/sdd-validate` (etapa 1)
Tres revisores (calidad, seguridad y documentación vigente) sobre el diff contra `dev`. Veredicto de los tres: **sin fallos en lo que se despliega** (proxy, cron y borrado de sesiones; el revisor de documentación no encuentra ningún uso incorrecto de nginx, Django, curl ni nmap) y **cambios necesarios en las sondas y en lo que decía este informe**. No hay verificación de interfaz: la spec no tiene pantalla (la de las teselas y las fotos con `same-origin` es de la etapa 2). Las frases de este informe que exageraban lo medido ya están corregidas; los cambios de código se aprobaron aparte.

Correcciones pedidas (aplicadas, salvo el punto 2, que no se corrige):
1. `hostile_case` da OK con un `000`, un 429 o un 3xx: exigir un código de 200 a 499 y, en lo posible, uno esperado por caso; pasar `-g` a `curl`.
2. `probe_normal` hace unas 7 peticiones y no pide ninguna foto: no demuestra que el umbral de 900 por minuto deje pasar el recorrido normal. Reproducir un recorrido real (lista, 20 a 50 miniaturas, fichas) o retirar la afirmación.
3. `api-burst` solo da 429 si el cliente supera los 15 peticiones por segundo (el límite es una media, no un tope de ráfaga): lanzar la ráfaga en paralelo y medir el recuento de 429, no su posición; además hace 201 peticiones (D-7 marca 200).
4. `uploads` y `api-burst` no escriben nada en la aplicación pero sí en el registro de acceso y en los contadores: corregir el texto de la cabecera del script.
5. `headers` no mide el 503 (la ruta de registro, cerrada), ni un fichero real de `/assets/`, ni el 429: añadirlos antes de la etapa 2.
6. T5 dice «la orden con cada medida» y el script no tiene las sondas con cuentas de prueba (RF-1, RF-2, RF-5, RF-8, RF-7 con sesión) ni parámetro de credenciales: se escriben cuando haya acceso al servidor para probarlas; mientras tanto, T5 cubre solo las anónimas.
7. El comentario de la plantilla del proxy («perdería esta») y «los tres scripts» de `docs/supply-chain.md` quedan desactualizados.
8. `ports` con `--max-retries 1` puede perder un puerto abierto por pérdida de paquetes y dar OK, y el rango completo tarda más de 100 minutos desde este equipo: aceptar un parámetro de rango y escanear por tramos, con el recuento de escuchas del servidor (RF-9) como contraste.

Aceptado como riesgo, anotado: borrar una cuenta recorre y decodifica todas las sesiones dentro de la transacción (revisar al abrir el registro); un cubo compartido por IPv4 detrás de NAT agota los 900 por minuto de la API con unas quince personas activas; el 429 HTML del proxy llega al cliente como error genérico; el servidor del túnel (8081) no lleva las cabeceras; la ráfaga de la subida admite 16 peticiones seguidas, no las 20 que suponía el plan (diez fotos con sus vistas previas de golpe recibirían 429).

## Vuelta 2 de `/sdd-validate` (etapa 1, solo diff de las correcciones)
Revisaron los dos que bloquearon (calidad y seguridad). **Los dos bloquean; la etapa paró hasta que se aprobó corregir (commit «require a positive control before any probe passes»).** Los cuatro bloqueantes de la vuelta 1 están corregidos (`hostile_case` ya no da OK con un 000, ráfagas sin la petición 201, `headers` con 503 y `/assets/`, puertos por tramos). Los nuevos son de las sondas añadidas:
1. `probe_hidden` (RF-2) no tiene control positivo: con un identificador mal escrito da OK con dos 404. Medir además que la ficha da 200 con el bien activo, o que B lo ve en `me/assets/`.
2. `probe_owned` y `probe_limits` no comprueban que el bien y la conversación sean de B: con un bien de demostración un error de uso enviaría mensajes a la cuenta de demostración. Abortar si `ASSET_ID` no está en `me/assets/` de B.
3. `probe_session_check` da OK sin sesión si el fichero de cookie no existe o no trae `sessionid`: abortar si falta; `session-save` no debe guardar si el acceso no dio 200, ni fuera de un fichero con permisos 600 y fuera del repositorio.
4. La expectativa de las ráfagas no depende de la velocidad: con 200 peticiones solo hay 429 por encima de unas 30 por segundo y el mensaje dice 15; con 0 respuestas debe ser DIFIERE.
5. `headers`: las etiquetas (200) y (503) no comprueban el código; el 429 sigue sin medirse.
6. `owned`: dos filas de anónimo con 403 contra 403 solo prueban la protección CSRF; la fila del perfil de B no ejerce ningún acceso cruzado; aceptar 200 como 201 oculta un cambio de contrato; `conv` vacío no aborta.
7. `limits` no reinicia `limited_body` entre bucles y no cubre las aperturas.
8. `audit-ws.py`: «rechazada» acepta cualquier HTTP 4xx (debería ser 400 o 403), las excepciones de conexión abortan con traza, variable sin usar, docstring de varias líneas.
9. La cabecera de `audit-probes.sh` dice «cada línea es OK o DIFIERE» y ahora hay `SIN-DATO`; falta avisar de que entre invocaciones no hay espera automática.
Mediciones con estos fallos de control: los resultados de RF-2, RF-3 (cuenta borrada) y RF-1 se obtuvieron con identificadores y cookies reales y cada uno tiene su contraste en la misma pasada (la ficha activa dio 200, la sesión abierta dio 200, A y B vieron la conversación), pero la sonda en sí no lo garantiza.

## Vuelta 3 de `/sdd-validate` (última; solo calidad y seguridad, sobre el diff de las correcciones)
Revisaron calidad y seguridad el diff de las correcciones de la vuelta 2 (sondas, canal y `docs/supply-chain.md`). Los dos devuelven «cambios necesarios», sin ningún hallazgo en lo que se despliega ni vía para tocar datos ajenos sin una sesión de A, B o C. **Es la última vuelta: ningún punto se corrige; cada uno queda abajo como límite de la herramienta y el RF que podría falsear pasa a «con límite».** La corrección de `docs/supply-chain.md` es exacta.

### Límites de la herramienta
Pueden falsear un veredicto (estado tras la etapa 2 en «añadido de la etapa 2»):
1. **Filas negativas sin control del código** (`owned`, RF-1): «la bandeja de C no contiene…», «los bienes de C no contienen…» y «ese error no repite el correo de B» comparan el cuerpo sin mirar el código de la lectura; con un 401, un 429 o sin respuesta dan OK. Las capturas previas (`before-*`) tampoco exigen 200, y `curl -o` no borra el cuerpo anterior si no hay respuesta.
2. **Cookie guardada** (`session-check` y `WS_COOKIE`, RF-3 y RF-8): no se distingue una cookie caducada (14 días), de otro dominio o inventada de la de una cuenta borrada; en el canal basta `sessionid=` como subcadena, y la sesión que se cierra con `logout` no se vio abierta en el canal antes. En la etapa 2 se repitió con el control en la misma pasada.
3. **Control de `hidden`** (RF-2): es una línea con el bien y la foto en un fichero; no prueba que el bien siga existiendo ni que sea de B, y se puede escribir a mano. Tampoco se comprueba que la escritura del control tuviera éxito.
4. **Veredicto de las ráfagas** (RF-10, y RF-13 en el 429): la rama «sí» acepta cualquier primer 429 desde `ráfaga + 2` sin tope superior; no se exige que lo dé el proxy; las respuestas 5xx o 403 cuentan como respondidas; los límites se leen de `deploy/proxy/` del repositorio, no de lo desplegado. A unas 27 peticiones por segundo la rama «no» da «ningún 429» sin ejercer el límite, y no cuenta como evidencia de RF-10. `api-burst` no provocará 429 a ese ritmo (200 peticiones caben en lo que el límite deja pasar) y `uploads` no llama a la comprobación de cabeceras: mover esa llamada es el arreglo, pendiente de decisión. En la etapa 2 lo desplegado es el merge del PR #43 y la rama solo añade herramientas y documentos.
5. **`limits`** (RF-5): «primer 429 en la petición 121 y en la 21» no verifica que las anteriores se aceptaran con 2xx; un 400 o un 403 que cuente en el contador daría el mismo número. La línea de los mensajes que ve B es un comentario sin veredicto. No cubre las aperturas.
6. **`hostile` y `anonymous`** (RF-7 y RF-3 anónimo): sin control positivo; un dominio equivocado que respondiera 404 a todo daría OK en las unas 50 filas. En la pasada medida, la misma ejecución dio 12 respuestas 200 en la lista pública y en los municipios.

No falsean un veredicto (anotados):
7. Los identificadores y los correos de `owned`, `limits` y `prepare` no se validan con una forma ni contra un patrón de cuenta de prueba: si B fuera una cuenta real, la sonda escribiría sobre sus datos. El control es que el bien salga en `me/assets/` de B, por subcadena.
8. El directorio temporal de la sonda (cookies de A, B y C) sobrevive si la mata una señal: `trap` solo cubre `EXIT`; el cuerpo del acceso con la contraseña pasa por un fichero temporal.
9. `session-save` trunca el destino sin comprobar que sea un fichero regular y no un enlace; `git rev-parse` falla igual con propiedad dudosa que fuera de un repositorio (se trata como fuera).
10. `PROBE_CURL_OPTS` con `-k` o `--resolve` olvidada de una prueba local se aplicaría también contra producción; no hay lista de destinos.
11. `DIFIERE` no cambia el código de salida (solo `ABORTA` sale con 2): no se automatiza por el código. `login` del canal acepta cualquier 2xx. `ports` junta los tramos sin validar la salida de cada uno.
12. Variables compartidas entre funciones (`label`, `count`, `answered`, `total`), repeticiones de `grep -qF … && echo si || echo no` y de la extracción del token CSRF, `for id in $ids` sin comillas y `-F "file=@ruta"` con la ruta sin validar; el token CSRF va en la línea de órdenes; la cabecera del script no refleja que `hidden` no inicia sesión, que `limits` exige `A_*` y que `ports` y `${VAR:?}` no usan `ABORTA`.

## Etapa 2 (18-12-2026)
**Despliegue.** Desde `dev` (merge del PR #43, `4b54c47`) con `deploy.sh`: etiqueta `4b54c477180a`, `post-check.sh` en verde al desplegar y otra vez después. El cron nuevo (`session-cleanup`, 04:12 UTC) se instaló tras copiar el anterior en el servidor; el instalado y el del repositorio tienen el mismo `sha256`. Suite de la rama antes de desplegar: 6 180 pasadas y 59 omitidas, `ruff` y `check-pins` en verde.

**Recuentos** (cuentas, bienes, fotos, conversaciones, mensajes, sesiones):
| Momento | Cuentas | Bienes | Fotos | Conversaciones | Mensajes | Sesiones |
|---|---|---|---|---|---|---|
| Antes de crear nada (09:12 UTC) | 2 | 30 | 2 | 1 | 2 | 2 |
| Con A, B y C, el bien y la foto, tras las sondas | 5 | 31 | 3 | 2 | 24 | 34 |
| Tras `delete_account` de C | 4 | 31 | 3 | 2 | 24 | 24 |
| Tras `delete_account` de A y de B | **2** | **30** | **2** | **1** | **2** | **2** |
La conversación de la prueba se fue con el borrado de las cuentas, sin tocarla a mano. Los ficheros de la foto borrada los recoge `photo-cleanup` (03:43 UTC).

**RF-11, sesión caducada creada a mano.** Producción no tenía ninguna sesión caducada (0), así que, para que el antes y el después midieran algo, se creó una, una sola vez, a las 09:15 UTC, con el shell de Django del servidor: una sesión normal del motor de sesiones con una clave de ejemplo y la caducidad movida dos días atrás. El recuento pasó a 3 sesiones y 1 caducada; `clearsessions` (lanzada con `run-job.sh`) la borró: 2 y 0, estado `ok`. No quedó nada más.

**Navegador** (Chrome DevTools, contexto aislado, cuenta A, a 375 × 667 y 1280 × 800; capturas en una carpeta fuera del repositorio): mapa con teselas y miniaturas, ficha con la foto grande, conversación con el historial y envío de un mensaje desde la interfaz (201). Todas las respuestas 200 o 201, ningún 429; la consola solo trae cuatro avisos del estilo del mapa (`highway-shield`, de OpenFreeMap), ningún error. Las teselas y las fotos cargan con `Referrer-Policy: same-origin`, así que no hace falta cambiar el valor.

**Recorrido de las sondas** (salidas fuera del repositorio): `hidden` activo 3 de 3 y luego pausado 3 de 3 e inactivo 3 de 3; `owned` 36 de 36; `limits` con el 429 en la lectura 121 y en el envío 21; `session-closed` 12 de 12; `session-save` y `session-check` (cuenta borrada) 12 de 12; `audit-ws.py all` 9 de 9 y `cookie` 1 de 1. Las ráfagas `api-burst` y `uploads` están en RF-10.

**Dos controles fallaron contra la API real.** Las sondas corregidas se probaron solo contra un servidor HTTPS de pega, con formas de respuesta supuestas, y dos controles previos no coincidían con la API real: la foto en los bienes de B (`me/assets/` no lista fotos; commit `743c4d2`) y la conversación en la bandeja de B nada más abrirla (una conversación sin mensajes no la ve el propietario, que recibe 404; commit `16baa9e`). Antes del segundo arreglo se contrastaron los demás controles previos con GET de solo lectura; ninguno más cambió. Estas dos paradas costaron una vuelta de retraso, no un resultado erróneo. La primera abortó antes de escribir. La segunda, después de abrir la conversación (sin mensajes; la recogió el borrado de las cuentas) y antes de enviar ningún mensaje: gastó una de las diez aperturas diarias de A, y por eso `owned` acepta ahora el 200 de esa conversación conocida.

**Reinicio del servidor (18-12-2026, 10:05 UTC, fuera de la ventana de 03:00 a 04:45 UTC).** Antes, en solo lectura: `api`, `proxy`, `realtime`, `db` y `redis` tienen `restart: unless-stopped` (en el Compose y en los contenedores en marcha) y Docker arranca con el sistema. `certbot` (perfil `tools`) no tiene política de reinicio y no hace falta: el cron lo lanza con `run --rm` (`certificates`, 04:31 y 16:31 UTC). El sistema no marcaba reinicio pendiente (no existía `/var/run/reboot-required`) y el núcleo en marcha (`6.8.0-155`) era el último instalado y el candidato de `apt`: no había un parche de núcleo pendiente (mismo `uname -r` y sin `/var/run/reboot-required`): el reinicio comprueba que la pila vuelve sola, con `post-check.sh` en verde. Método: `sudo reboot` por SSH y reconexión con reintentos (tope de 10 minutos); el servidor arrancó a las 10:05:38 y SSH respondió en menos de 30 s. Después: `uname -r` igual (`6.8.0-155-generic`), `/var/run/reboot-required` ausente, los mismos cinco contenedores en marcha y sanos con las mismas imágenes (`4b54c477180a` el backend y el proxy) y `post-check.sh` en verde (todas las filas OK y «Comprobación posterior correcta»). No hubo que levantar nada a mano.

**Restauración de prueba (21-12-2026, 08:05 UTC, solo lectura).** `restore-check.sh` restaura la última copia, que a esa hora es la de las 03:17 UTC del 21-12-2026 (`rentradar-2026-12-21.dump`) y no la del 19-12, porque el script no admite elegir otra y las medidas se hicieron después de las ventanas previstas. La copia del 19-12 existe, con el mismo tamaño que la del 21-12 (478 583 B). Resultado: 8 132 municipios, 30 bienes, 2 cuentas y codificación UTF8, salida 0. El script no cuenta fotos, así que las dos fotos esperadas no se han comprobado.

**Purga de sesiones (21-12-2026, 08:05 UTC, solo lectura).** `/var/lib/rentradar-jobs/session-cleanup.status` marca `ok 2026-12-21T04:12:01Z`, la última pasada de `clearsessions`, y con el intérprete de Django en el servidor no queda ninguna sesión caducada antes de esa hora (0 de 2 sesiones). No se ha revisado la pasada del 19-12 (04:12 UTC) porque el estado se sobrescribe en cada ejecución.

### Límites de la herramienta, añadido de la etapa 2
Las sondas corregidas se probaron contra un servidor de pega y dos controles fallaron contra la API real (commits `743c4d2` y `16baa9e`): una sonda nueva se contrasta con GET de solo lectura contra la forma real antes de ejecutarla con escrituras. `owned` acepta que A ya tenga abierta la conversación (200) solo si el identificador es el de `PROBE_KNOWN_CONV`.
Pueden falsear un veredicto, tras la etapa 2:
- RF-1 sigue «con límite» por el punto 1 (filas negativas y capturas previas sin exigir 200).
- RF-3 queda «cumple»: `session-closed` y `session-save` llevan en el propio script el 200 con la sesión abierta, antes de cerrar o de borrar.
- RF-8 baja a «con límite» por el punto 2: sus filas de sesión cerrada y de cuenta borrada no se vieron abiertas en el canal.
- RF-2 queda «cumple»: el control positivo es la salida de `hidden` con el bien activo (punto 3), medida en la misma ventana.

## Vuelta 1 de `/sdd-validate` (etapa 2, sobre el diff `dev..HEAD` de esta rama)
Tres revisores (calidad, seguridad y documentación vigente) y verificación en navegador. Veredicto de los tres: **cambios necesarios, todos de redacción y de estado de la spec**; sin hallazgos de seguridad de fondo, sin secretos ni datos de prueba en el diff y sin uso incorrecto de nginx, Django, curl, nmap ni websockets. **Navegador:** sin hallazgos. A 375 × 667 y 1280 × 800, `/login` y `/map` sin desbordamiento horizontal, consola de `/map` sin errores y 13 de 13 peticiones con 200; el recorrido con Tab llega a todos los controles con contorno de 2 px y 44 a 48 px de alto. El recorrido solo con teclado con sesión (ficha y conversación) no se repitió, porque las cuentas ya estaban borradas; con sesión, mapa, ficha, foto y mensajes se recorrieron con el ratón. No falsea ningún RF.

Corregido en esta vuelta (solo documentos): el estado de cierre (T10 y la spec quedaron abiertas hasta el reinicio y la comprobación de cifras), la tabla «Entorno», los límites de la vuelta 3, la cabecera, RF-8 (baja a «con límite»), «abortaron antes de escribir», el puntero de `docs/security.md`, y las frases de RF-1, RF-2, RF-10, RF-11 y RF-12. Los dos riesgos de `docs/security.md` y el recorte de `MEMORY.md` van en el mismo cambio.

No se corrigen (código; ¿puede falsear un veredicto?):
- `tools/audit-ws.py` sin `proxy=None` ni `ProxyHandler({})`: **no**; una variable de proxy en el entorno solo reenviaría la conexión al mismo servidor, y los códigos 4403 y 4429 solo los da el servicio real.
- `tools/audit-ws.py` lee `close_code` y no `error.rcvd.code`: **no**; en un cierre anormal da 1006 y las medidas dieron los códigos esperados.
- `tools/audit-probes.sh`, control 201 dentro de la rama 201 (compara un valor consigo mismo), centinela `sin-conversacion-conocida` como valor mágico, comentario de `PROBE_KNOWN_CONV` suelto y cabecera sin todas las variables: **no**.
- `tools/audit-probes.sh`, `nmap` por tramos sin tiempos de espera: ya es el límite de RF-9.
- La demostración del `case` de `owned` (identificador inventado y real) vive solo en la carpeta de medidas, fuera del repositorio, sin test: **no**; lo que mide son las filas de RF-1, que ya llevan su límite.

Comprobación corta de cifras tras la corrección (reserva única): bloqueó por tres puntos de redacción y tres opcionales. Los tres: la cifra «doce» de los puertos de servicios, cuando la lista del escaneo acotado tiene 13 (1 024 + 13 − 3 abiertos = 1 034 filtrados, que ya cuadraba con 13), la primera persona y las atribuciones a una persona. Los opcionales: una frase sobre registros no leídos, la frase de «abiertas hasta el reinicio» y las sesiones de la etapa 1 borradas «con `delete_account`». Todo está corregido en el cierre, sin repetir la revisión.
