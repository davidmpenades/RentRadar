# Validación — 034-security-audit
Rama: `feature/034-security-audit` · Estado: **etapa 1 hecha, con la segunda vuelta de `/sdd-validate` bloqueada**. Hecho: los cuatro arreglos en local (RF-10 a RF-13), las medidas anónimas y las medidas con tres cuentas de prueba en producción (borradas, recuentos correctos). Pendiente: corregir las sondas que la segunda vuelta bloquea, el rango completo de puertos y las aperturas de conversación, y la etapa 2 (despliegue, medida de RF-10 a RF-13, reinicio y cierre).

Veredictos: **cumple**, **con límite** (parte no medible, descrita), **defecto** (la medida muestra algo que el RF no admite) y **pendiente**.

## Entorno
| Elemento | Estado |
|---|---|
| Línea base (17-12-2026, tras recrear, con aprobación del responsable, el contenedor del backend de la pila local, cuyo montaje de `deploy/` había quedado vacío al cambiar de rama) | Backend 6 171 pasadas y 59 omitidas; vitest 96 ficheros y 3 317 pruebas. |
| Al terminar la etapa 1 | Backend 6 180 pasadas y 59 omitidas (nueve pruebas nuevas); `ruff check` y `ruff format --check` en verde; `check-pins` (23 referencias) en verde. El frontend no cambia. |
| Producción medida | La versión desplegada de la 011 (`4b30710f7888`); los arreglos de esta spec no están desplegados. |
| Cuentas de prueba | Tres cuentas y un bien con una foto, creados y medidos el 17-12-2026 entre las 16:45 y las 16:56 UTC (ninguna viva cerca de las 03:00 UTC) y borrados con `delete_account` y sus sesiones. Recuentos en «Recuentos». |

## Cómo se midió
- **Producción:** `tools/audit-probes.sh <sonda> <dominio>` desde el equipo de desarrollo, con los topes de la spec (200 peticiones por sonda y 61 s entre pruebas del mismo contador). Las salidas se guardan fuera del repositorio; aquí van la medida, lo esperado y lo obtenido.
- **Local:** `pytest` en la pila de Docker; el proxy, además, con `nginx -t` y con un nginx de la imagen de producción en una red de pruebas (certificado falso, API de pega que envía las mismas cabeceras que Django), parado al terminar.
- **Mutaciones:** cada una sobre el fichero real, con copia fuera del repositorio, `sha256` antes y después y restauración.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 recurso ajeno | cumple | Conversación, mensajes, lectura, fotos del bien, bienes propios y perfil con A, B, C y anónimo: 404 idéntico byte a byte al de un identificador inexistente, 403 en el bien ajeno visible y nada cambió (29 de 29 en la segunda pasada). Ver «Con cuentas». La sonda tiene un fallo de control que bloquea la vuelta 2 (ver ahí). |
| RF-2 bien pausado o cuenta inactiva | cumple | Ficha y las dos fotos públicas: 404 con cuerpo idéntico al de un identificador inexistente, con el bien pausado y con la propietaria inactiva (3 de 3 en cada estado). La sonda no tiene control positivo (vuelta 2). |
| RF-3 sin credenciales | cumple | Anónimo 28 de 28; sesión cerrada con `logout` 12 de 12; sesión de una cuenta borrada 12 de 12 en HTTP y cierre 4401 en el canal. Medida antes del arreglo de RF-12: la fila de sesión seguía en la base y aun así da 401. Se repite en la etapa 2. |
| RF-4 límites del acceso | cumple | 5 de 5 en la segunda pasada (ver «Medidas»). |
| RF-5 límites de mensajería | con límite | **Cumple lecturas y envíos:** primer 429 en la lectura 121 y en el envío 21, con `retry_after`, sin ejecutar la operación y con vuelta a aceptar tras 61 s. **No medido:** aperturas de conversación (10 en 24 h): exige diez bienes de prueba contactables más, que D-1 no autoriza. |
| RF-6 | retirado | Límite conocido (D-2). |
| RF-7 entradas hostiles | con límite | **Respuestas:** 40 casos anónimos repetidos con el criterio estricto (solo 2xx o 4xx), 0 errores 5xx y 0 ecos. **Registros:** el de la API repite la ruta hostil en los avisos de 400 (hallazgo menor); el registro de acceso del proxy no se pudo leer. Escrituras con sesión: no medidas. |
| RF-8 canal de avisos | cumple | Sin cookie y cookie inventada: 4401; origen falso y sin origen: 4403; origen repetido: rechazada (HTTP 400); sesión válida sin avisos; trama del cliente: 4400; sexta conexión de la cuenta: cierra una con 4429 y quedan cinco; sesión cerrada y sesión de cuenta borrada: 4401 (9 de 9 más 1). El tope por dirección (20) queda como límite conocido (D-8). |
| RF-9 puertos | **con límite, no cumplido del todo** | Escuchas del servidor (`ss`) y cortafuegos coinciden con 22, 80 y 443 hacia fuera. Escaneo TCP desde fuera: solo 22, 80 y 443 en los puertos 1 a 1024 y en doce de servicios; el rango 1 a 65535 **no se cubrió entero** (ver «Puertos»). No se da por cumplido hasta cubrirlo. |
| RF-10 límites del proxy | cumple en local | `test_deploy_proxy` (umbral general sobre los límites de la aplicación, leídos de sus clases; subida más estricta), mutación M10, `nginx -t` y ráfagas en un nginx de la imagen de producción (ver «Medidas»). Producción en la etapa 2. |
| RF-11 purga de sesiones | cumple en local | `test_deploy_scripts` (línea del cron, mismo nombre en el plan, sin chocar con otra tarea) y `test_session_store` (`clearsessions` con el motor propio borra solo las caducadas), mutaciones M11a y M11b. Producción en la etapa 2. |
| RF-12 sesiones de una cuenta borrada | cumple en local | `test_account_deletion` (sesiones de la cuenta, también caducadas, y no las de otra ni las ilegibles; la cuenta de personal conserva las suyas; misma transacción), mutaciones M12a y M12b. Producción en la etapa 2. |
| RF-13 cabeceras | cumple en local | `test_deploy_proxy` (tres cabeceras en los tres servidores públicos y ocultas en la API), mutación M13, `nginx -t` y respuestas reales del nginx local en 200, 404, 429, 502 y las dos redirecciones, una sola vez cada una. Producción en la etapa 2. |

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
- Ninguna respuesta repite el marcador en los casos cuyo valor lo lleva; no lo llevan los de comodines, `limit`, zonas numéricas, 1 100 parámetros, ruta relativa, mayúsculas, `%00` de la foto y `null`, donde «no repite» no se mide. Solo se mira el cuerpo, no las cabeceras. Los registros del servidor no se pudieron leer (límite).

**Con cuentas de prueba** (producción, 17-12-2026 16:45 a 16:56 UTC, salidas fuera del repositorio):
- Preparación: tres cuentas (A interesada, B propietaria, C ajena) con `create_user`, un bien de B con `create_asset` (pausado, lejos de las ciudades del catálogo, título que lo identifica) y su foto generada sin EXIF ni GPS (JFIF, 800 × 600), subida por la API como B: 201. El bien estuvo activo, visible en el mapa, de las 16:47 a las 16:56.
- **RF-2** (`hidden`): con el bien pausado y con B inactiva, ficha, foto `large` y foto `thumb`: 404 y cuerpo idéntico al de un identificador inexistente (`{"code":"not_found"}`). Con el bien activo la ficha daba 200.
- **RF-1** (`owned`), 29 de 29 en la segunda pasada (la primera dio 4 diferencias por una expectativa mía equivocada: un anónimo sin la cabecera de protección recibe 403 antes que 401): A abre conversación sobre el bien de B (201) y envía un mensaje; C y el anónimo piden la conversación, sus mensajes, envían y marcan lectura: 404 (C) idéntico al de un identificador inexistente, 401 los GET y 403 las escrituras (anónimo, por la protección CSRF). La bandeja y los bienes de C no contienen lo ajeno. A y C subir foto, vista previa y borrar la foto de un bien visible ajeno: 403; A a un bien inexistente: 404. El perfil de A no contiene el correo de B. Después, la conversación, los mensajes, los bienes de B y su perfil son idénticos byte a byte a antes.
- **RF-5** (`limits`): tras 61 s, 125 lecturas de A en 25 s: el primer 429 en la 121, cuerpo `{"code":"throttled","retry_after":42}`; tras 61 s, 200. Tras otros 61 s, 24 envíos: el primer 429 en el 21 (`retry_after` 57); tras 61 s, 201. Mensajes en la base tras la ráfaga: 22 de A (1 + 20 + 1), no 24: el 429 no ejecutó la operación.
- **RF-3** (`session-closed`, `session-check`): tras `logout`, 12 rutas (6 lecturas y 6 escrituras con CSRF): 401. Tras borrar la cuenta de C con su sesión aún en la base (14 sesiones antes y después del borrado), las mismas 12: 401.
- **RF-8** (`tools/audit-ws.py`, contenedor suelto sin base de datos): 9 de 9 con A y 1 de 1 con la cookie de la cuenta borrada (4401).
- **Registros** (solo lectura, 24 h): `api` contiene el marcador 9 veces, siempre en la ruta de un aviso `django.request Bad Request: <ruta>` (identificador de bien o de foto con el marcador); no aparece en consultas ni en cuerpos. `realtime`, `proxy`, `db` y `redis`: 0. Las 6 trazas de la API son de la ruta con más de 1 000 parámetros (`TooManyFieldsSent`, nivel ERROR, respuesta 400). No se leyó el registro de acceso del proxy.
- **Escuchas y cortafuegos** (solo lectura): TCP en 22, 80 y 443 (todas las direcciones) y el panel en `127.0.0.1:8081`; UDP solo DNS local y el cliente DHCP; `ufw` activo con entrada denegada por defecto y 22, 80 y 443 permitidos en IPv4 e IPv6.

**Ráfagas contra producción actual** (línea base de RF-10, sin los arreglos): `api-burst` 200 peticiones seguidas a 27,6 por segundo: **sin 429 a 27,6 peticiones por segundo**; `uploads` 40 peticiones a 26,0 por segundo: **sin 429**. No son un cumplimiento: hoy no hay límite. Con 200 peticiones y 900 por minuto más 100 de ráfaga solo habrá 429 si el cliente supera unas 30 por segundo (la sonda dice 15 y es un error de la vuelta 2).

**Entradas hostiles** repetidas con el veredicto estricto (`hostile`, 16:41 UTC): 40 de 40 válidas (12 × 200, 25 × 400, 404, 405, 413), 0 repiten el marcador. **Cabeceras** (`headers`, con el 503 del registro y un fichero real de `/assets/`): 6 de 30 como se espera; los 24 incumplimientos son los de siempre, páginas, 404, `http://`, `www`, el fichero y el 503 sin las tres cabeceras.

**Puertos** (`nmap -sT -Pn -n --max-retries 1 --open`, solo IPv4):
- El escaneo de 1 a 65535 de la sonda `ports` empezó a las 11:39 UTC y a las 13:21 UTC (más de 100 minutos) no había terminado: el servidor no responde a los puertos filtrados y a partir de unos mil puertos el ritmo cae. Se paró y no deja resultado parcial (`nmap` solo imprime al final).
- Escaneo acotado, 4,5 segundos: puertos 1 a 1024 y 3000, 3306, 5000, 5432, 6379, 8000, 8001, 8080, 8081, 8443, 9200, 11211 y 27017: 22, 80 y 443 abiertos y los 1 034 restantes filtrados sin respuesta.
- Un segundo intento del tramo 1025 a 8000 se cortó a mano antes de terminar y no cuenta.
- Segundo intento, por tramos de 5 000 con el 443 incluido en cada uno (sin un puerto abierto nmap no calibra el tiempo de respuesta): 1 a 1024, 1025 a 5000 y 5001 a 10000 en segundos; 10001 a 15000 tardó 28 minutos; 15001 a 25000 en segundos; el tramo 25001 a 30000 llevaba más de 13 minutos cuando se paró. La sonda solo imprime el resultado al terminar, así que los tramos hechos no dejan lista de abiertos. **Cubierto sin resultado impreso: hasta el 25000; sin cubrir: 25001 a 65535.**
- Para cerrar RF-9: la sonda debe imprimir cada tramo al terminarlo y repetirse; el contraste definitivo son las escuchas del servidor, ya leídas.

**Límites del proxy en local** (nginx de la imagen de producción, API de pega): 250 `GET` seguidos a una ruta de la API: 102 normales y 148 con 429; 40 `POST` seguidos a la subida de fotos: 16 normales y 24 con 429; tras 65 s, 200 de nuevo. Las sondas `api-burst` y `uploads` dan OK contra ese nginx (429 desde la petición 103 y 17) y quedan para producción en la etapa 2.

## Mutaciones
Todas matan algún test; fichero restaurado con el mismo `sha256`.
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
- **RF-7:** el registro de acceso del proxy no se leyó; las escrituras con sesión no se midieron con entradas hostiles.
- **RF-9:** el rango TCP 25001 a 65535 no se cubrió y no hay resultado impreso del resto; se repite con la sonda corregida.
- **`probe_normal`** (RF-10) no se corrige en la etapa 1: hace unas 7 peticiones y no prueba que el umbral deje pasar un recorrido largo. Se comprueba en la etapa 2 con el recorrido en Chrome.
- Dirección del cliente en el canal de avisos (D-8), límite de registros por hora (D-2) y puertos UDP desde fuera (RF-9): límites conocidos.
- IPv6: el equipo no tiene salida IPv6, el escaneo es solo de IPv4.
- El 429 del proxy es una página HTML del servidor web, no JSON; el cliente de la aplicación solo reconoce el JSON de la aplicación.
- `nginx -t` no se ejecuta en CI; se ha ejecutado en local con la imagen de producción en cada cambio del proxy.

## Vuelta 1 de `/sdd-validate` (etapa 1)
Tres revisores (calidad, seguridad y documentación vigente) sobre el diff contra `dev`. Veredicto de los tres: **sin fallos en lo que se despliega** (proxy, cron y borrado de sesiones; el revisor de documentación no encuentra ningún uso incorrecto de nginx, Django, curl ni nmap) y **cambios necesarios en las sondas y en lo que decía este informe**. No hay verificación de interfaz: la spec no tiene pantalla (la de las teselas y las fotos con `same-origin` es de la etapa 2). Las frases de este informe que exageraban lo medido ya están corregidas; lo que cambia código lo decidió el responsable.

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
Revisaron los dos que bloquearon (calidad y seguridad). **Los dos bloquean; la etapa para aquí y no se corrige nada sin decisión del responsable.** Los cuatro bloqueantes de la vuelta 1 están corregidos (`hostile_case` ya no da OK con un 000, ráfagas sin la petición 201, `headers` con 503 y `/assets/`, puertos por tramos). Los nuevos son de las sondas añadidas:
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
