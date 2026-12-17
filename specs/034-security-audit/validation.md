# Validación — 034-security-audit
Rama: `feature/034-security-audit` · Estado: **etapa 1 parcial**. Hecho: los cuatro arreglos en local (RF-10 a RF-13) y las medidas que no necesitan cuentas de prueba ni acceso al servidor. Pendiente: las medidas con cuentas de prueba y las lecturas del servidor (falta el destino de SSH), y la etapa 2 (despliegue, medida de RF-10 a RF-13, reinicio y cierre).

Veredictos: **cumple**, **con límite** (parte no medible, descrita), **defecto** (la medida muestra algo que el RF no admite) y **pendiente**.

## Entorno
| Elemento | Estado |
|---|---|
| Línea base (17-12-2026, tras recrear, con aprobación del responsable, el contenedor del backend de la pila local, cuyo montaje de `deploy/` había quedado vacío al cambiar de rama) | Backend 6 171 pasadas y 59 omitidas; vitest 96 ficheros y 3 317 pruebas. |
| Al terminar la etapa 1 | Backend 6 180 pasadas y 59 omitidas (nueve pruebas nuevas); `ruff check` y `ruff format --check` en verde; `check-pins` (23 referencias) en verde. El frontend no cambia. |
| Producción medida | La versión desplegada de la 011 (`4b30710f7888`); los arreglos de esta spec no están desplegados. |
| Cuentas de prueba | Ninguna creada: no hay destino de SSH. No se tocó la base de producción. |

## Cómo se midió
- **Producción:** `tools/audit-probes.sh <sonda> <dominio>` desde el equipo de desarrollo, con los topes de la spec (200 peticiones por sonda y 61 s entre pruebas del mismo contador). Las salidas se guardan fuera del repositorio; aquí van la medida, lo esperado y lo obtenido.
- **Local:** `pytest` en la pila de Docker; el proxy, además, con `nginx -t` y con un nginx de la imagen de producción en una red de pruebas (certificado falso, API de pega que envía las mismas cabeceras que Django), parado al terminar.
- **Mutaciones:** cada una sobre el fichero real, con copia fuera del repositorio, `sha256` antes y después y restauración.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 recurso ajeno | pendiente | Necesita tres cuentas de prueba (shell de Django en producción). |
| RF-2 bien pausado o cuenta inactiva | pendiente | Necesita las cuentas y el bien de prueba. |
| RF-3 sin credenciales | con límite | **Cumple lo anónimo:** 28 de 28 (ver «Medidas»). Falta la sesión cerrada y la de una cuenta borrada, que necesitan cuentas de prueba. |
| RF-4 límites del acceso | cumple | 5 de 5 en la segunda pasada (ver «Medidas»). |
| RF-5 límites de mensajería | pendiente | Necesita las cuentas y el bien de prueba. |
| RF-6 | retirado | Límite conocido (D-2). |
| RF-7 entradas hostiles | con límite | **Cumple lo anónimo:** 40 casos, 0 errores 5xx y 0 ecos del valor. Faltan la lectura de los registros del servidor y las escrituras con sesión. Hallazgo menor en «Hallazgos». |
| RF-8 canal de avisos | pendiente | Necesita las cuentas. |
| RF-9 puertos | con límite | **Cumple lo medido:** solo 22, 80 y 443 abiertos en los puertos TCP 1 a 1024 y en 3000, 3306, 5000, 5432, 6379, 8000, 8001, 8080, 8081, 8443, 9200, 11211 y 27017 (IPv4). El rango completo 1 a 65535 no terminó (ver «Medidas»). Las escuchas del servidor y el cortafuegos necesitan SSH. |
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

**Puertos** (`nmap -sT -Pn -n --max-retries 1 --open`, solo IPv4):
- El escaneo de 1 a 65535 de la sonda `ports` empezó a las 11:39 UTC y a las 13:21 UTC (más de 100 minutos) no había terminado: el servidor no responde a los puertos filtrados y a partir de unos mil puertos el ritmo cae. Se paró y no deja resultado parcial (`nmap` solo imprime al final).
- Escaneo acotado, 4,5 segundos: puertos 1 a 1024 y 3000, 3306, 5000, 5432, 6379, 8000, 8001, 8080, 8081, 8443, 9200, 11211 y 27017: 22, 80 y 443 abiertos y los 1 034 restantes filtrados sin respuesta.
- Un segundo intento del tramo 1025 a 8000 se cortó a mano antes de terminar y no cuenta.
- Para cerrar RF-9 en la etapa 2: repetir el rango completo por tramos (por ejemplo, de 5 000 en 5 000) o contrastarlo con las escuchas del servidor (`ss`), que es lo definitivo.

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

## Hallazgos
- **Menor, RF-7.** Más de 1 000 parámetros en la consulta de la lista pública dan un 400 con la página HTML de error de Django, no el JSON de la API: la 006 ya lo tenía anotado como «no se captura». No hay 5xx ni fuga. Se anota para `/sdd-change` de la 006; no entra aquí.
- **Informativo, RF-7.** Con 1 100 parámetros de cuatro caracteres, la línea de petición supera los 4 094 bytes que admite gunicorn y la respuesta es un 414 antes de llegar a Django; la sonda usa parámetros mínimos para ejercer la aplicación.
- Ningún hallazgo grave (datos ajenos legibles o modificables): no se pudo medir RF-1 ni RF-2 en producción.

## Límites
- **Sin destino de SSH** no se pudieron hacer: crear las tres cuentas y el bien de prueba (RF-1, RF-2, RF-3 con sesión, RF-5, RF-8), leer los registros con marcador (RF-7), `ss` y el cortafuegos (RF-9) ni los recuentos de cuentas, bienes y fotos de antes y después. Los recuentos de producción son los de la 011 (2 cuentas, 30 bienes y 2 fotos) y no se tocó nada.
- Dirección del cliente en el canal de avisos (D-8), límite de registros por hora (D-2) y puertos UDP desde fuera (RF-9): límites conocidos.
- IPv6: el equipo no tiene salida IPv6, el escaneo es solo de IPv4.
- El 429 del proxy es una página HTML del servidor web, no JSON; el cliente de la aplicación solo reconoce el JSON de la aplicación.
- `nginx -t` no se ejecuta en CI; se ha ejecutado en local con la imagen de producción en cada cambio del proxy.

## Vuelta 1 de `/sdd-validate` (etapa 1)
Tres revisores (calidad, seguridad y documentación vigente) sobre el diff contra `dev`. Veredicto de los tres: **sin fallos en lo que se despliega** (proxy, cron y borrado de sesiones; el revisor de documentación no encuentra ningún uso incorrecto de nginx, Django, curl ni nmap) y **cambios necesarios en las sondas y en lo que decía este informe**. No hay verificación de interfaz: la spec no tiene pantalla (la de las teselas y las fotos con `same-origin` es de la etapa 2). Las frases de este informe que exageraban lo medido ya están corregidas; lo que cambia código queda a la espera de decisión.

Propuestas de corrección, sin aplicar:
1. `hostile_case` da OK con un `000`, un 429 o un 3xx: exigir un código de 200 a 499 y, en lo posible, uno esperado por caso; pasar `-g` a `curl`.
2. `probe_normal` hace unas 7 peticiones y no pide ninguna foto: no demuestra que el umbral de 900 por minuto deje pasar el recorrido normal. Reproducir un recorrido real (lista, 20 a 50 miniaturas, fichas) o retirar la afirmación.
3. `api-burst` solo da 429 si el cliente supera los 15 peticiones por segundo (el límite es una media, no un tope de ráfaga): lanzar la ráfaga en paralelo y medir el recuento de 429, no su posición; además hace 201 peticiones (D-7 marca 200).
4. `uploads` y `api-burst` no escriben nada en la aplicación pero sí en el registro de acceso y en los contadores: corregir el texto de la cabecera del script.
5. `headers` no mide el 503 (la ruta de registro, cerrada), ni un fichero real de `/assets/`, ni el 429: añadirlos antes de la etapa 2.
6. T5 dice «la orden con cada medida» y el script no tiene las sondas con cuentas de prueba (RF-1, RF-2, RF-5, RF-8, RF-7 con sesión) ni parámetro de credenciales: se escriben cuando haya acceso al servidor para probarlas; mientras tanto, T5 cubre solo las anónimas.
7. El comentario de la plantilla del proxy («perdería esta») y «los tres scripts» de `docs/supply-chain.md` quedan desactualizados.
8. `ports` con `--max-retries 1` puede perder un puerto abierto por pérdida de paquetes y dar OK, y el rango completo tarda más de 100 minutos desde este equipo: aceptar un parámetro de rango y escanear por tramos, con el recuento de escuchas del servidor (RF-9) como contraste.

Aceptado como riesgo, anotado: borrar una cuenta recorre y decodifica todas las sesiones dentro de la transacción (revisar al abrir el registro); un cubo compartido por IPv4 detrás de NAT agota los 900 por minuto de la API con unas quince personas activas; el 429 HTML del proxy llega al cliente como error genérico; el servidor del túnel (8081) no lleva las cabeceras; la ráfaga de la subida admite 16 peticiones seguidas, no las 20 que suponía el plan (diez fotos con sus vistas previas de golpe recibirían 429).
