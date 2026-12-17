# Validación — 011-deployment
Rama: `feature/011-deployment` · Entorno: un servidor virtual de 2 CPU y 3,8 GB de RAM sin swap con Ubuntu 24.04, Docker 29 y Compose 5; el dominio real por HTTPS; en el equipo, backend, base de datos y Redis en Docker Compose y frontend en el host; Chrome DevTools MCP con `resize_page` de viewport.

Estado: **puesta en producción, operaciones únicas, recorrido en navegador y vuelta de validación hechos**; segunda vuelta acotada del revisor de seguridad sin bloqueantes.

Veredictos: **cumple**, **con límite** (parte del criterio que no se pudo probar como dice el RF, descrita en «Límites») y **defecto** (la prueba falla o muestra un comportamiento que el RF no admite).

## Entorno
| Elemento | Estado |
|---|---|
| Línea base antes de la spec | Backend 5 856 pasadas y 59 omitidas; vitest 94 ficheros y 3 278 pruebas. |
| Al empezar el cierre | Backend 6 171 pasadas y 59 omitidas; vitest 96 ficheros y 3 318 pruebas. |
| Al terminar | Backend 6 171 pasadas y 59 omitidas; vitest 96 ficheros y 3 317 pruebas (una menos: la que afirmaba la frase de aviso que se quitó). `ruff check` y `ruff format --check`, `eslint .`, compilación (`tsc -b && vite build`), `api:check`, `manage.py check`, `pin-check` (23 referencias) y `python-audit` (producción y desarrollo: sin vulnerabilidades conocidas) en verde. |
| Tipos del frontend en CI | `ci.yml` ejecuta `npm run build`, que es `tsc -b && vite build`: los tipos se siguen comprobando en CI aunque la imagen del proxy compile solo con `vite build`. |
| Versiones desplegadas | `c74e35303889` (primera), `b93740b3a114`, `f1f629cb74b3`, `d09b42345ca9`, `855ccb7aa733`, `cb021add44ab` y la final, **`4b30710f7888`**. Se conservan tres juegos de imágenes. |
| Dependencias nuevas | Una: `gunicorn` 27.0.1 con sus hashes (D-3), dentro de `pin-check` y de `python-audit`. |
| Servidor | UFW activo (22, 80 y 443 en IPv4 e IPv6, entrada denegada por defecto), fail2ban solo con la cárcel `sshd`, `unattended-upgrades` activo con las de seguridad. Zona horaria UTC. |
| Cron | Instalado en `/etc/cron.d/rentradar` (0644, root): copia 03:17, limpieza de fotos 03:43, registros de acceso 04:05, certificados 04:31 y 16:31, todo en UTC. La línea de los registros de acceso se corrigió el 17-12-2026 (ver «Cambios de la vuelta de validación»). |
| Registro | **Cerrado**: `POST /api/v1/auth/register/` da 503 desde el proxy. |
| Cuentas en producción al cerrar | 2: la de demostración y el superusuario. |

## Cómo se midió
- **Anchos:** 375 × 667, 1280 × 800 y 667 × 375 (esta última solo donde la barra cambia). El ancho de 375 se fija con `emulate` (la herramienta `resize_page` no baja de 500 px: las capturas hechas así se repitieron). En cada página se mide `scrollWidth` frente a `innerWidth`.
- **Desde fuera:** `curl` desde el equipo de desarrollo contra el dominio; sin IPv6 en el equipo, la dirección IPv6 se comprobó con `curl -6` desde el propio servidor y en el registro del proxy.
- **En el servidor:** `post-check.sh` en cada despliegue, `restore-check.sh` sobre la última copia, `docker stats`, `VmHWM` y `memory.peak` para la memoria.
- **Mutaciones:** sobre copias fuera del repositorio, una a una, con el hash del fichero antes y después, y los tests afectados tras cada una.
- **Navegador:** contextos aislados, sin sesión; consola y capturas por paso, numeradas; las cookies con F12 (por una persona) donde Chrome DevTools no llega a las marcas.
- **Secretos:** ninguna salida de `docker compose config`, `docker inspect`, `env` ni `printenv` se ha volcado a ningún fichero ni informe; los valores se buscan con `grep -F -c` y solo se anota el recuento.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 servidor endurecido | cumple | UFW con 22, 80 y 443 abiertos antes de activarlo y una segunda conexión SSH abierta después; fail2ban solo para SSH; prueba en seco de `unattended-upgrades`. Sondeo real desde fuera: 5432, 6379, 8000, 8001 y 8081 cerrados; en el servidor solo escuchan 22, 80, 443 y `127.0.0.1:8081`. `test_deploy_compose` (ningún puerto publicado de la base de datos ni de Redis). |
| RF-2 Compose de producción | cumple | `test_deploy_compose` y `test_deploy_proxy` (16 mutaciones en T8), arranque real con los cinco servicios sanos, base de datos y Redis en la red interna, volumen de fotos 0700/0600 con el usuario 10001, registros `json-file` de 10 MB y 3 ficheros. Sin variable obligatoria el servicio no arranca (`test_production_secrets`, `test_env`; M4a y M4b). Límites en «RNF-1». |
| RF-3 proxy y HTTPS | con límite | Certificado real para el dominio y `www` (caduca el 16-03-2027), renovación probada en seco con el método de ficheros y recarga de nginx. `http://` y `www` redirigen (301). Rutas listadas una a una (`proxyRoutes.test.ts`, `test_deploy_proxy`; M3b, M7, M8, M9, M10, M11, M12, M13, M14, M16, V1 y V2). `/backoffice/`, `/.env`, `/.git/config`, `/deploy/` y `/backend/.env` dan 404 genérico; El panel solo se alcanza por túnel. Los rodeos `/api/../backoffice/`, `/%62ackoffice/` y `/api/v1/..%2f..%2fbackoffice/` no llegan al panel. Dirección del cliente verificada solo en el registro de nginx (desde el servidor con `curl -6` muestra la IPv6 real y no la del puente); que la API y el canal la reciban se cubre con tests de configuración y no con tráfico real, y se mide en la 034. Los topes de cuerpo y de conexiones están fijados por test de configuración; no se hizo una prueba de carga. |
| RF-4 ajustes de producción | cumple | `manage.py check --deploy` en el entorno real: «no issues (2 silenced)», código 0 con `--fail-level WARNING`. Cookies de sesión y CSRF `Secure`, sesión `HttpOnly`, `SameSite=Lax` (ver «Cookies»). HSTS `max-age=86400`. Todos los límites en Redis (`test_shared_limits`; M1a, M1b y M1c). Cliente tras el proxy (`test_client_address`; M2 y M3a). `test_production_https` (M5a, M5b y M5c), `test_settings` (M6). |
| RF-5 metadatos y almacenamiento | cumple | `siteMetadata.test.ts` (`robots.txt` con `Disallow: /`; mutación P5 de T6), `og:image` de 640 × 640 sin ampliar. Navegador sin sesión en `/map`: la única cookie visible es `csrftoken`, `localStorage` y `sessionStorage` vacíos, y solo dos servidores contactados: el propio y el de teselas (`tiles.openfreemap.org`). Caché del navegador: las fotos de los anuncios salen con `Cache-Control: public, max-age=300`, los ficheros compilados con `max-age=31536000` y el HTML con `no-cache`. Pestaña de red con el listado de València a 1280 px: cada foto de anuncio se pide una sola vez (0 repetidas), sin dos tandas. |
| RF-6 datos y catálogo | cumple | Primera puesta: base migrada, 162 estáticos, 8 132 municipios, 30 anuncios en 10 ciudades (tres por ciudad en el mapa) y 2 fotos tras la operación única de abajo. `restore-check`: 8 132 municipios, 30 bienes, UTF8. `test_demo_catalog` y `test_load_demo_catalog_command` (C1 a C5, K1 y K2; K3 sobrevive: ver «Mutaciones»). Ficha y tarjeta de los dos anuncios cambiados a 375 y 1280, sin errores en consola (capturas 11 a 18). Créditos de `/legal`: solo las 2 fotos del catálogo (`demoPhotoCredits.test.ts`). |
| RF-7 correo | cumple | Sin la clave no arranca (M4a). `sendtestemail` a la dirección de contacto con la clave real: código 0 y sin error en el registro; el mensaje llegó. Dominio verificado en la región de Irlanda. |
| RF-8 `/privacy` | cumple | Vitest de `LegalPages.test.ts` (P1 a P4 de T6 siguen vigentes): titular y contacto, OVHcloud en el Reino Unido con la decisión de adecuación y su fecha, «hasta 7 días» y «hasta 28 días», 35 días en el peor caso, Resend desde Irlanda, mensajes (qué se guarda, quién los ve, cuánto dura y qué pasa al borrar una cuenta) y derechos (RGPD, correo, plazo de un mes, reclamación ante la AEPD). Ninguna frase «Pendiente del responsable» en la aplicación. Capturas 19 a 26 a 375 y 1280, consola limpia, sin hueco donde estuvo el aviso. |
| RF-9 despliegue | cumple | `deploy.sh` y `post-check.sh` (18 comprobaciones más las dos finales) en verde en cada despliegue. Primera puesta, despliegue repetido (encontró y corrigió el historial duplicado: H1), vuelta atrás real a la versión anterior y despliegue hacia delante. `test_deploy_scripts`. |
| RF-10 tareas programadas | cumple | Primera pasada de la limpieza sin borrar: 0 huérfanos, 0 borrados, 0 fallidos, 0 ignorados, 0 registros sin fichero; repetida tras las operaciones únicas con el mismo resultado. Copia propia 0600 en carpeta 0700, rotación con 7 diarias y 3 semanales y tope de 27 días (B1 a B5), restauración de prueba a una base temporal. Cron instalado; la ejecución de cada tarea sale en `post-check.sh`. Los registros de acceso del proxy se borran como el usuario de nginx: la orden anterior, como root sin permiso de borrado en esa carpeta, daba «Permission denied» sobre un fichero de prueba de hace 10 días y salía con código 0; con `-u nginx` y `-mtime +5` el fichero se borra y los de hoy y de ayer siguen. |
| RF-11 `/legal` | cumple | `LegalPages.test.ts` (dos secciones: «Titular» y «Créditos de las fotos»; once enlaces; sin «Pendiente del responsable»). Navegador a 375 y 1280 (capturas 13 y 14): «Titular» remite con enlace a «Quién trata tus datos» y el clic navega a `/privacy` sin recargar. |

## Resumen por RNF
| RNF | Veredicto | Verificación |
|---|---|---|
| RNF-1 memoria | cumple | Base de 111 MiB por proceso de la API (maestro 30 MiB). Descodificación de fotos reales: de 208 a 361 MiB; imagen sintética de 40 MP (el máximo admitido): 402 MiB por proceso. Tres descodificaciones de 40 MP a la vez con un límite de 1 472 MiB: `memory.peak` de 1 133 MiB y 0 procesos matados. Fijado: 3 procesos y 1 472 MiB para la API; canal 256 MiB (en reposo, 56), base 640 MiB (90), Redis 128 MiB y proxy 128 MiB (5). `test_the_memory_limit_fits_the_measured_decode_peak_of_every_worker` (W1, L1 y L2). |
| RNF-2 arranque | cumple | Reinicio del servidor el 17-12-2026: volvió en unos 20 s, los cinco servicios sanos sin pasos manuales, núcleo nuevo sin aviso de reinicio pendiente, `post-check.sh` en verde, certificado sin reemitir (misma fecha de caducidad), UFW y fail2ban activos. |
| RNF-3 secretos | cumple | Los secretos se generan en el servidor en ficheros 0600 dentro de una carpeta 0700 (`/etc/rentradar`) y no se imprimen (`test_deploy_scripts`: G1 a G4). Imágenes sin `.env`, `.git`, carpetas de uso privado del equipo, `*.pem` ni `*.key` (solo los enlaces `cert.pem` del paquete de certificados raíz); el historial de capas solo lleva variables de las imágenes base. `dist` del proxy: 30 ficheros, 0 `.map`, 0 `sourceMappingURL`, 0 nombres de variables secretas. Copias 0600 en carpeta 0700. |
| RNF-4 registros | cumple | Marcador de búsqueda en 5 peticiones (también en el redireccionamiento de barra final, en una ruta de la aplicación con `?q`, en `Referer` y en `User-Agent`): 0 coincidencias en unos 90 KB de registros de Compose, del proxy y de Docker. Valor de cada secreto con `grep -F -c`: 0 coincidencias en todos los servicios. Mutación M13 (registro de acceso con la consulta). Registros de PostgreSQL con `log_error_verbosity=terse` y `log_min_error_statement=panic`: un error no vuelca la consulta ni el detalle (el mensaje principal de algún error puede llevar aún el valor; la API valida los tipos antes de llegar a la base); comprobado en la línea de órdenes del proceso en producción, sin provocar ningún error. |

**Recorrido de interfaz (17-12-2026, producción, sin sesión).** A 375 × 667 y a 1280 × 800: `scrollWidth` igual a `innerWidth` (sin desbordamiento horizontal) en `/legal`, `/privacy`, `/map` con el listado y las dos fichas; consola sin errores ni avisos propios. Solo con teclado a 375 px: en `/legal` el cuarto tabulador cae en el enlace «Quién trata tus datos» (44 px de alto, contorno de 2 px) y Intro navega a `/privacy` sin recargar y sin ninguna frase de pendiente; en `/map` el orden de tabulación es la cabecera, la búsqueda, las categorías, el municipio, los filtros, el mapa, los controles, el botón de resultados y las tres tarjetas, todos de al menos 44 px; Intro en una tarjeta abre la ficha con el foco en ella y Escape vuelve al listado. A 667 × 375: `/` y `/privacy` sin desbordamiento (`scrollWidth` igual a 667), sin errores en consola y sin recursos `http:` (capturas 28 y 29). Contenido mixto: 0 recursos `http:` en `/`, `/map` y una ficha, que solo contactan con el propio dominio y con el servidor de teselas. Entrada y mensajería en producción: evidencia del responsable del 17-12-2026, que entró con la cuenta de demostración y con el superusuario y comprobó el mensaje en tiempo real entre las dos sin recargar. Capturas 11 a 13, 18 a 20, 23, 24 y 27 a 375 px; 14 a 17, 21, 22, 25 y 26 a 1280 px; 28 y 29 a 667 × 375.

**Cookies.** Observadas a mano con F12 en producción: `sessionid` con `Secure`, `HttpOnly` y `SameSite=Lax`; `csrftoken` con `Secure` y sin `HttpOnly` (valor por defecto de Django; el frontend lo lee para las cabeceras). HSTS con `max-age=86400`.

**Mensajería en tiempo real y canal.** Entre la cuenta de demostración y el superusuario, dos ventanas: el mensaje aparece sin recargar en las dos. Es la variación de PA-5: no se hizo con `t11-a` (contraseña perdida y cuenta borrada el mismo día). La mensajería no distingue `is_staff` ni `is_superuser` (`git grep` sin coincidencias en `messaging`, `realtime` ni `notifications`; solo se usan en el panel, en el borrado de cuentas y en los avisos de registro), así que el recorrido con un superusuario ejercita el mismo código que con una cuenta normal. En base de datos: 1 conversación entre las dos cuentas y 2 mensajes. Sondas con `wss` (en un contenedor de la API, sesiones solo en memoria): origen propio con sesión, abre; origen falso con sesión, cierre 4403; sin sesión, 4401; origen falso sin sesión, 4403.

**Sondas contra producción (24 de 24).**
- Inyección: `'` y `' OR 1=1--` en el correo del acceso: 400, nunca 500. `q` con `'`: 400 en municipios y 200 en bienes (0 resultados); con `' OR 1=1--`: 200.
- Recurso ajeno: una cuenta abre una conversación sobre un bien de demostración (201) y lee la suya; otra cuenta pide el detalle, los mensajes, el envío y la lectura: 404 con cuerpo idéntico al de un identificador inexistente, y no aparece en su bandeja. Fotos de un bien ajeno: POST 403, vista previa 403, borrado 403; anónimo 401.
- Cabeceras y cookies: HSTS presente; `csrftoken` con `Secure` y `SameSite=Lax`.
- Panel por túnel sin credenciales: entrada 200, estáticos 200, `/backoffice/` 302, la API y `/` 404. Con el superusuario (a mano): entra y lista las cuentas.

## Operaciones únicas en producción (17-12-2026)
Con el shell de Django y los servicios del proyecto, sin entrar con ninguna cuenta y sin tocar el entorno de desarrollo.

**1. Anuncios de demostración.** Copia propia antes (0600 en carpeta 0700; `restore-check`: municipios 8 132, bienes 30, cuentas 3, UTF8). Lectura previa: 30 anuncios de la cuenta de demostración, 6 fotos, 1 conversación (con 0 mensajes). Con `delete_photo` (registro y fichero) se borran 4 fotos (3 de la piscina y 1 de la barbacoa) tras comprobar que eran exactamente las esperadas; con `update_asset` se cambian el título y la descripción de los dos anuncios a los del catálogo. Después: usuarios 3 → 3, bienes 30 → 30, conversaciones 1 → 1, mensajes 0 → 0, fotos 6 → 2. Limpieza en seco: 0 huérfanos y 0 registros sin fichero. No hizo falta borrar nada más.

**2. Cuentas de prueba.** Copia propia antes: `restore-check` contó **4 cuentas** (marca «FALLA cuentas: más de 2», esperado con las de prueba). Con `delete_account` (actor: el superusuario) se borran `t11-a` (0 bienes, 0 fotos, 0 mensajes, 0 conversaciones) y `t11-b` (0 bienes, 0 fotos, 0 mensajes y 1 conversación sin mensajes, que se borra con ella), y se eliminan sus 4 sesiones. Las 2 sesiones de la demostración y del superusuario quedan intactas. Antes: usuarios 4, bienes 30, fotos 2, conversaciones 2, mensajes 2, sesiones 6. Después: usuarios 2, bienes 30, fotos 2, conversaciones 1, mensajes 2, sesiones 2. Nueva copia y `restore-check`: **2 cuentas** (municipios 8 132, bienes 30, UTF8), código 0. Ficheros que fallan al borrar: 0.

**Lo que queda en la base de datos.** 1 conversación (demostración y superusuario, 2 mensajes), 30 anuncios, 2 fotos y 0 conversaciones con «Cuenta eliminada». Los datos de las cuentas borradas siguen en la copia del 16-12-2026 hasta que la rotación la retire (7 días como diaria) y en la copia automática del proveedor, como dice `/privacy`.

## Cambios de la vuelta de validación (17-12-2026)
**Registros de acceso del proxy.** La tarea programada borraba como root del contenedor, que no tiene permiso en la carpeta de nginx (el servicio quita todas las capacidades). Reproducido en producción con un fichero de prueba con fecha de hace 10 días: la orden anterior da «Permission denied» y el código de salida no lo delata. Cambio: `exec -u nginx` y `-mtime +5`, sin tocar `/privacy`. En el servidor: copia previa de `/etc/cron.d/rentradar`, versión nueva instalada y diff de una sola línea (la de los registros). Prueba con la línea instalada: el fichero de prueba se borra, `access-2026-12-16.log` y `access-2026-12-17.log` siguen y la tarea deja el estado `ok`.

**Registros de PostgreSQL.** El servicio `db` arranca con `log_error_verbosity=terse` y `log_min_error_statement=panic` desde el Compose del repositorio. En el despliegue la base se recreó sin tocar el volumen y arrancó sana, con 0 errores en su registro.

**Despliegue.** `deploy.sh` y `post-check.sh` en verde, 20 comprobaciones OK, versión **`4b30710f7888`** (la anterior era `cb021add44ab`); la API arranca sin el error del socket de control de gunicorn.

**Segunda vuelta.** El revisor de seguridad revisó solo el diff de esta vuelta: sin bloqueantes. Quedan como opcionales, aceptados como límite, que el «Cambio 2» no recoge el cambio del cron (RF-10) ni el de los registros de la base (RNF-4), y que ningún test los protege.

**Textos.** Se borran de `docs/` y de esta spec las frases de texto pendiente; la spec recoge el «Cambio 2» (RF-8, RF-11 y el socket de gunicorn). Siguen 11 RF y 10 tareas. Sin tests ni mutaciones nuevos.

## Mutaciones
Todas matan algún test salvo la indicada. Copias y resultados fuera del repositorio.
| Tarea | Mutaciones | Resultado |
|---|---|---|
| T2 | M2 (`NUM_PROXIES` a 0), M3a (acepta cualquier cabecera de reenvío), M5a (sin redirección a HTTPS), M5b (sin HSTS), M5c (depuración encendida), M6 (orígenes del canal desde `ALLOWED_HOSTS` con el túnel) | muertas (obligatoria: dirección del cliente tras el proxy) |
| T3 | M4a (sin exigir la clave del correo), M4b (sin exigir la contraseña de Redis) | muertas |
| T4 | M1a (límites a la memoria), M1b (solo `default` en Redis), M1c (lecturas de mensajes al almacén por defecto) | muertas (obligatoria: límites compartidos) |
| T5 | C1 (ubicación a más de 2 km), C2 (un texto nombra otra ciudad), C3 (categoría que no casa), C4 (título repetido), C5 (Alicante por Bilbao), K1 (repite sin comprobar), K2 (valida las fotos después de crear), K3 (comprobación redundante), V1 | muertas salvo **K3** (sobrevive: la comprobación que muta es redundante con otra) |
| T6 | P1 (registros 7 → 30 días), P2 (copias 28 → 14), P3 (quita los 35 días), P4 (el aviso lleva el texto del mensaje), P5 (`robots` deja pasar todo) | muertas |
| T8 | M3b (nginx añade a la cabecera del cliente), M3c y M3d (el canal o la API confían en cualquier origen), M7 (tope grande en todo el servidor), M8 (registro abierto por defecto), M9 (una IPv6 entera cuenta como un cubo), M10 (canal sin límite de conexiones), M11 (panel por el dominio público), M12 (ubicación con sus cabeceras), M13 (registro de acceso con la consulta), M14 (el esquema sale de la petición), M16 (ruta con identificador a comodín), M17 (la base publica su puerto), M18 (Redis sin contraseña), V1 y V2 (rutas del proxy) | muertas |
| T9 | G1 a G4 (secretos), B1 a B5 (copias; B5 reformulada: se quitó un `chmod` redundante y se muta el `umask`), S1 a S6, R1, P1 a P4 (P2 reforzada con un `openssl` que respeta `-checkend`) | muertas |
| T10 | W1 (cuatro procesos con el mismo límite), L1 y L2 (límite de Compose y del generador), H1 (repetir el commit lo añade al historial) | muertas |

Los cambios del 17-12-2026 (datos del catálogo, `/legal`, `/privacy`, aviso quitado y `control_socket_disable`) no añaden lógica nueva: se actualizaron los tests que afirmaban lo anterior (`test_demo_catalog`, `test_load_demo_catalog_command`, `demoPhotoCredits.test.ts`, `LegalPages.test.ts`) y no se crearon tests ni mutaciones.

## Límites
- **Franja blanca bajo la foto de la ficha de la barbacoa a unos 500 px de ancho** (visible en la primera captura de la ficha, tomada a 500 px por el mínimo de la herramienta): la foto no llena el marco. Con 375 px emulados (captura 11 actual) y con 1280 px no aparece. No se arregla en esta spec.
- **HSTS en 1 día** (`max-age=86400`), escalonado (D-7). Subirlo a un año a partir del 24-12-2026 si no hay incidencias (`docs/deployment.md`).
- **Sin política de contenido (CSP)** ni DMARC (P-2 y P-3, descartadas).
- **Sin alta disponibilidad**: un solo servidor, base de datos y Redis sin réplica.
- **Copias solo en el servidor** (D-4): 7 diarias y 3 semanales, más la copia del proveedor de hasta 7 días; si se pierde el servidor entero, se pierden las propias.
- **Los datos de una cuenta borrada** siguen en las copias hasta 28 días (35 con la del proveedor) (RF-8, D-5).
- **Topes de cuerpo, de conexiones y de peticiones del proxy** fijados por tests de configuración, sin prueba de carga real.
- **Aviso de gunicorn al arrancar** («Control server error: Permission denied», por el directorio personal del usuario de la aplicación): resuelto con `control_socket_disable`; tras el despliegue final, 0 apariciones en el registro.
- **Mutación K3** de T5 sobrevive (comprobación redundante).
- **PA-5 con `t11-a` no se hizo**; se cubre con la variación entre la demostración y el superusuario (ver arriba).
- **Capturas**: las diez primeras (a 375, 1280 y 667 × 375) se perdieron al borrar su carpeta; quedan las numeradas 11 a 26.
- **Cron en UTC**: la copia de las 03:17 se ejecuta a las 04:17 en España.
- **Avisos de MapLibre** en consola (`highway-shield-non-us` y `highway-shield-us-interstate`, filtros del estilo de OpenFreeMap): de un tercero, no son errores de la aplicación.
- **La cookie `sessionid` de un cierre de sesión** no lleva `Secure` ni `HttpOnly` en la respuesta que la borra (la fija el código de Django); las marcas reales se comprobaron con la sesión abierta.
- **Dirección del cliente (RF-3)** verificada solo en el registro de nginx; que la API y el canal la reciban con tráfico real se mide en la 034.
- **Para la 034:** las sesiones caducadas no se purgan ni se borran con la cuenta (`clearsessions`); sin límite por dirección en la subida de fotos ni en el resto de `/api/`, y el registro de acceso no rota por tamaño; la aplicación de una página sale sin `X-Content-Type-Options`, `X-Frame-Options` ni `Referrer-Policy`.
- **Certificado:** la primera renovación real (hacia mediados de febrero de 2027) solo se ha probado en seco.
- **`post-check.sh`** da verde a una tarea programada que nunca se ha ejecutado, y el código de salida de la orden de borrado de registros no delata un fallo.
- **Rotación de copias** solo tras una copia correcta: si `pg_dump` falla varios días, las viejas pasan de 28 días.
- **Despliegue que falla en `compose up -d`:** la etiqueta y el historial quedan desajustados, y un `rollback.sh` posterior retrocede dos versiones.
- **Redacción de `docs/security.md` y `docs/deployment.md`:** la base de datos se llama «cuenta propietaria» y es superusuario, falta el mínimo de `DB_PASSWORD`, no consta que con Redis caído la API da 500 en las rutas con límite y el comentario de `FORWARDED_ALLOW_IPS` exagera (la protección real es la red).
- **Tests y CI:** `control_socket_disable`, el `-u nginx` del cron y el `command` de la base sin test, un test con un nombre más amplio de lo que comprueba, los textos nuevos del catálogo sin aserción y CI sin `nginx -t`.
- **Otros:** el commit `d09b423` mezcla catálogo y `/legal`; `restore-check.sh` fija 30 bienes y no usa `createdb -T template0`.
