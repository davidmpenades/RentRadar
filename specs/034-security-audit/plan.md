# Plan 034 — Auditoría de seguridad de lo desplegado
Spec: specs/034-security-audit/spec.md (aprobada)

## Resumen
Dos clases de trabajo. Los arreglos (RF-10 a RF-13) son cambios pequeños de configuración del proxy, de las tareas programadas y del borrado de cuenta, con test y mutación. Las medidas (RF-1 a RF-9) son sondas contra producción, reunidas en una orden de shell versionada. El despliegue solo sale de `dev`, así que va en dos etapas: la etapa 1 deja los arreglos listos en local y mide lo desplegado hoy; la etapa 2, tras la fusión, los despliega, mide RF-10 a RF-13, reinicia el servidor y cierra.

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| `deploy/proxy/snippets/security-headers.conf` | Crea | Las tres cabeceras, con `always` | RF-13 |
| `deploy/proxy/templates/rentradar.conf.template` | Modifica | Incluye el fragmento en los servidores del 80 y del 443 públicos; añade el límite de la API y el de la subida | RF-10, RF-13 |
| `deploy/proxy/snippets/proxy-api.conf` | Modifica | Oculta las tres cabeceras de la API para que salgan una sola vez | RF-13 |
| `deploy/proxy/nginx.conf` | Modifica | Dos zonas de límite nuevas (`api`, `uploads`) | RF-10 |
| `deploy/cron/rentradar` | Modifica | Tarea diaria `session-cleanup` | RF-11 |
| `backend/apps/users/deletion.py` | Modifica | Borra las sesiones de la cuenta en la misma transacción | RF-12 |
| `backend/config/tests/test_deploy_proxy.py` | Modifica | Tests de cabeceras y de límites | RF-10, RF-13 |
| `backend/config/tests/test_deploy_scripts.py` | Modifica | La tarea nueva y su orden real | RF-11 |
| `backend/apps/users/tests/test_account_deletion.py` | Modifica | Las sesiones se borran con la cuenta; invierte el test que afirmaba que la fila se quedaba | RF-12 |
| `tools/audit-probes.sh` | Crea | Las sondas contra el dominio, con topes | RF-1 a RF-5, RF-7 a RF-9, RF-13 |
| `docs/security.md`, `docs/deployment.md` | Modifica | Lo medido, los límites conocidos y la tarea nueva | todos |

## Modelo de datos y migraciones
Ninguno. Las sesiones no tienen clave a la cuenta: RF-12 las recorre y decodifica; sin migración (cambiar el esquema pediría una aprobación aparte y no hace falta con el volumen actual).

## Contrato de API
Sin cambios. El 429 del proxy es el del proxy (cuerpo del servidor web, no JSON); el 429 de la aplicación sigue siendo JSON con `Retry-After`.

## Lógica
- RF-12: función de servicio `delete_sessions_of(user_id)` en `deletion.py`, llamada dentro de `delete_account` tras borrar la cuenta y antes de cerrar la transacción. Recorre `Session.objects.iterator()` y compara el identificador de cuenta decodificado (`get_decoded()`, documentado para el modelo de sesión) con el de la cuenta; una sesión ilegible se ignora y se conserva. Una cuenta de personal no llega a ese punto.
- RF-11: `clearsessions` llama a `SessionStore.clear_expired()` del motor configurado; el motor propio hereda del de base de datos.
- RF-10: `limit_req` por `$client_bucket`, la misma clave que ya agrupa IPv4 y redes IPv6 /64.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| P-1 Dónde van las cabeceras | 1) en cada `location`; 2) fragmento incluido por servidor; 3) en la aplicación | **2** | Que una ubicación nueva se olvide de ellas: ninguna define `add_header` (lo vigila un test) y heredan del servidor | Un fichero más |
| P-2 Duplicados con la API | 1) dejar que se sumen; 2) ocultar las de la aplicación en el proxy | **2** | Una cabecera repetida que algunos navegadores ignoran o tratan como inválida | La aplicación sigue poniéndolas por si se la llama sin proxy |
| P-3 Umbral general de la API | 1) por debajo de las de la aplicación; 2) por encima del mayor (600 por minuto en las fotos públicas) | **2**: 900 por minuto con ráfaga de 100 | Que el proxy responda antes que los límites finos y los vuelva inútiles | Los puntos sin límite propio (sesión, cierre de sesión, perfil, borrado de fotos) solo caen con ráfagas superiores a eso |
| P-4 Límite de la subida | 1) el de la API; 2) uno propio más estricto | **2**: 30 por minuto con ráfaga de 15 | Que muchas cuentas desde una dirección agoten la memoria con descodificaciones (la aplicación solo cuenta por cuenta) | La ráfaga admite 16 peticiones seguidas y después una cada 2 s: diez fotos con sus vistas previas una a una caben; enviadas todas de golpe, no |
| P-5 Sesiones de una cuenta | 1) recorrer y decodificar; 2) migración con clave de cuenta; 3) dejarlas | **1** | Una migración con bloqueo y una aprobación nueva | Coste lineal en el número de sesiones, aceptable con el volumen actual (14 días de vigencia) |
| P-6 Hora de la purga | 04:12 UTC | **04:12** | Chocar con la copia (03:17), la limpieza de fotos (03:43) y los registros (04:05) | — |
| P-7 Sondas | 1) un script de shell; 2) uno de Python | **1** | Dependencias nuevas | El canal necesita un cliente de `wss`: se ejecuta en un contenedor de la API con la biblioteca que ya trae (se comprueba en T7) |

## Blast radius
- Proxy: cada respuesta lleva tres cabeceras nuevas; la API pasa a limitarse por dirección; el límite de subida es nuevo. Un navegador detrás de una red compartida (muchas personas, una dirección) comparte los cubos; con los umbrales elegidos no cambia el uso normal.
- Tests que pueden romperse: los de la lista de tareas del cron (cuenta y nombres) y el de HSTS (que lee los `add_header` del servidor y las ubicaciones). El test que afirmaba que la fila de sesión queda tras borrar la cuenta se invierte.
- `post-check.sh` no cambia. Una etapa 2 de despliegue recrea el proxy: un corte de un segundo.

## Riesgos
| Riesgo | Mitigación |
|---|---|
| `same-origin` rompe las teselas o las fotos | Comprobación en navegador en la etapa 2; si falla, `strict-origin-when-cross-origin` y se anota |
| Un umbral del proxy corta el uso normal | Recorrido normal en producción sin ningún 429 (RF-10) |
| Un límite del proxy oculta el de la aplicación en las pruebas | Cada ráfaga distingue quién responde por el cuerpo del 429 y se elige una ruta sin límite propio para el del proxy |
| `nginx -t` no corre en CI | Se ejecuta en local con la imagen de producción antes de cada commit del proxy |
| Un borrado de sesiones tarda con muchas filas | Hoy son decenas; se anota el límite en `docs/security.md` |
| Las cuentas de prueba cruzan la copia de las 03:17 UTC | Solo se crean con tres horas por delante hasta las 03:00 UTC y se borran antes de las 03:00 |

## Estrategia de tests
| RF | Cómo se verifica |
|---|---|
| RF-1 | Producción (T7): tabla ruta × método × actor, comparación de códigos y cuerpos |
| RF-2 | Producción (T7): bien pausado y propietaria inactiva |
| RF-3 | Producción: anónimo y CSRF en T6; sesión cerrada y de cuenta borrada en T7 |
| RF-4 | Producción (T6): ráfagas de acceso con cabeceras de reenvío falsas |
| RF-5 | Producción (T7): lecturas, envíos y aperturas |
| RF-6 | Retirado (D-2) |
| RF-7 | Producción (T6): entradas hostiles anónimas; con sesión en T7; registros con marcador en T7 |
| RF-8 | Producción (T7): canal con `wss` |
| RF-9 | Producción (T6): `nmap` de conexión completa; escuchas UDP y cortafuegos en T7 |
| RF-10 | pytest (`test_deploy_proxy`: ubicaciones y umbrales leídos de los límites de la aplicación) y mutación; producción en la etapa 2 |
| RF-11 | pytest (`test_deploy_scripts`: línea del cron; `clearsessions` borra solo las caducadas con el motor propio) y mutación; producción en la etapa 2 |
| RF-12 | pytest (`test_account_deletion`: se borran las sesiones de la cuenta, no las de otra, y una cuenta de personal conserva las suyas) y mutación; producción en la etapa 2 |
| RF-13 | pytest (`test_deploy_proxy`: tres cabeceras en cada servidor público, ocultas en la API, una sola vez) y mutación; `nginx -t` local; producción en la etapa 2 |

## Afirmaciones no verificadas
- Que las cabeceras de la aplicación salen en la respuesta de producción tal como indican los valores por defecto de Django (comprobados en el contenedor local, no en producción hasta T6).
- Que el cliente de `wss` de T7 existe en la imagen de la API; si no, el canal se mide con lo que haya o queda como límite.
- Que 900 por minuto no corta el recorrido normal: se comprueba en la etapa 2.

## Skills que aplican
`django-drf` (servicio de borrado y tests) y `sdd`.
