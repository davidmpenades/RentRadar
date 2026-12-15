# Validación — 032-account-deletion
Rama: `feature/032-account-deletion` · Entorno: backend, base de datos y Redis en Docker Compose, frontend en el host (Vite de desarrollo, puerto 5173) y Chrome DevTools MCP con `emulate` de viewport.

Estado: **recorrido en navegador y petición real hechos**; falta el resultado de la revisión por los tres revisores.

Veredictos: **cumple**, **con límite** (parte del criterio que no se pudo probar como dice el RF, descrita en «Límites») y **defecto** (la prueba falla o muestra un comportamiento que el RF no admite).

## Entorno
| Elemento | Estado |
|---|---|
| Línea base antes de la spec | Backend 5 717 pasadas y 58 omitidas; vitest 94 ficheros y 3 258 pruebas. |
| Tras T9 | Backend 5 856 pasadas y 59 omitidas (la omitida nueva es la medición); vitest 94 ficheros y 3 278 pruebas; `ruff`, `eslint`, compilación y `api:check` en verde; `manage.py check` sin avisos. |
| Omitidas: 58 → 59 | La omitida nueva es `test_account_deletion.py::test_a_large_account_is_deleted_within_a_few_seconds` (la medición de 25 bienes con 250 fotos). Las mediciones llevan la marca `measurement` y solo corren con `--run-measurement`, como las otras tres del proyecto: un límite de tiempo en la suite normal es una prueba que falla según la carga de la máquina. No se omite por nada que falte en desarrollo: con `--run-measurement` pasa (0,04 s). |
| Base de datos de desarrollo | Aplicada solo `messaging.0002_conversation_nullable_keys`, con autorización expresa y tras comprobar con `sqlmigrate` (sobre la base de test) que el SQL es únicamente tres `ALTER COLUMN … DROP NOT NULL`. Vuelta atrás: borrar las conversaciones con alguna clave nula y `migrate messaging 0001` (la propia migración inversa las borra y devuelve las tres claves a «no nulo»). |
| Dependencias nuevas | Ninguna. |
| Cuentas de prueba | `t32-su`, `t32-a`, `t32-b` y `t32-c` (creadas para esta spec), `t31-a` (de la 031, que se borra con el panel), `t30-a` y `t30-b` (de la 030, solo se abren para comprobar que nada cambia). Contraseña inutilizable; sesiones abiertas desde el shell de Django en contextos aislados. |

## Cómo se midió
- **Anchos:** 375 × 667, 1280 × 800 y 667 × 375.
- **Mutaciones:** sobre copias fuera del repositorio, una a una, con el hash del fichero y de su test antes y después, y la suite tras cada una.
- **Petición real de punta a punta:** con la sesión de la cuenta superviviente, sobre la API pública, tras borrar la otra cuenta desde el panel.
- **Capturas:** numeradas por paso y estado, copiadas a la carpeta de capturas del responsable.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 confirmación | cumple | Navegador (capturas a06 a a08, cifras de `t32-a`: 2 bienes, 6 fotos, 3 mensajes, 1 conversación sin mensajes y 2 conservadas); pytest (`test_admin_deletion`: correo, cifras con plural, aviso, recordatorio, botones, GET sin escribir, cuenta pendiente, ficha con y sin enlace; `test_deletion_summary`; `test_deletion_texts`). |
| RF-2 rechazos | cumple | Navegador (a02 a a04, a12 y a13: ninguna cuenta, dos cuentas y cuenta de personal); pytest (`test_admin_deletion`: selección vacía, más de una, personal, superusuario, la propia, inexistente, no numérica, fuera de rango y segundo envío). |
| RF-3 borrado indivisible | cumple | pytest (`test_account_deletion`: todo lo de la cuenta borrado y lo ajeno intacto, un fallo forzado no cambia nada). |
| RF-4 ficheros | cumple | pytest (`test_account_deletion`: borrado con el registro ya confirmado y sin savepoints, un fallo cuenta uno y no deja clave ni ruta en el registro, uno ausente no cuenta, una transacción fallida no toca ficheros). Medición: 25 bienes con 250 fotos, 0,04 s. |
| RF-5 conversaciones | cumple | pytest (`test_detach_account`, `test_account_deletion`). |
| RF-6 «Cuenta eliminada» y «Bien eliminado» | cumple | Navegador (m03 a m08, a los tres anchos, sin desbordes y con el estado dicho con texto; la imagen del bien eliminado es la de «Otros»); pytest (`test_detached_reads`, `test_api_detached`, `test_api_contract`) y vitest (`party.test`, `messaging.test`, `ConversationView.test`, `InboxView.test`). |
| RF-7 enviar a una conversación sin la otra parte | cumple | pytest (`test_detached_reads`: 404 uniforme de las dos partes, relectura bajo bloqueo, texto largo) y navegador (m02: la pantalla abierta antes del borrado envía y recibe el 404 uniforme; el texto «Esta conversación ya no está disponible.» se anuncia en una región `status`). |
| RF-8 entrada del historial | cumple | Navegador (a11: «Eliminado: User 14» y «User 12», sin correo); pytest (`test_account_deletion`: «User N», quién, hora, sin correo ni alias). |
| RF-9 `/privacy` | cumple | Navegador (p01 a p03: sin enlaces, sin desborde, consola limpia, el texto viejo ausente); vitest (`LegalPages.test`: textos nuevos, ausencia de los viejos, sin enlaces, pendiente al final). |

## Resumen por RNF
| RNF | Veredicto | Verificación |
|---|---|---|
| RNF-1 permisos | cumple | pytest (`test_admin_deletion` por cada fila de la tabla de permisos; `test_admin`: la acción y la página estándar siguen cerradas). |
| RNF-2 privacidad | cumple | pytest (`test_account_deletion`: ningún mensaje ni fila con el texto centinela, el alias y el texto no salen en ninguna respuesta de la superviviente; `test_api_detached`). Mutaciones M1, M2 y M2b. |
| RNF-3 guarda | cumple | pytest (`test_account_deletion`: un borrado directo sigue parado por `PROTECT`; `test_architecture`: tres escrituras en los bienes). |
| RNF-4 sesiones | cumple | pytest (`test_account_deletion`: la cookie antigua no autentica y la fila de sesión sigue; `test_consumer`: la revalidación cierra el canal cuando la sesión deja de resolverse). Navegador: un canal abierto con la sesión de una cuenta que se borra se cierra con el código 4401 a los 21 s del borrado (ver «Datos de prueba y recorrido»). |
| RNF-5 recurso ajeno | cumple | pytest (`test_detached_reads`: un tercero recibe el 404 uniforme en detalle, historial, envío y lectura, y un visitante 401). Mutación M6. |
| RNF-6 contrato | cumple | pytest (`test_api_contract`), vitest (`messaging.test`: forma anterior, alias con la cuenta eliminada y bien nulo con la otra parte viva o con el papel de propietario son inválidos) y `api:check`. |
| RNF-7 datos que quedan | cumple | `docs/security.md` y `docs/architecture.md` («Borrado de cuenta (032)»). |
| RNF-8 rendimiento | cumple | pytest (`test_deletion_summary`: cinco consultas con una cuenta vacía y con una grande; `test_detached_reads`: la bandeja no crece con las conversaciones). |

## Mutaciones
Cada una hace fallar algún test; después se restaura el fichero (hash igual al de antes) y la suite vuelve a pasar.
Los hashes son los de cada fichero en el momento de la mutación; después, `_is_protected` se renombró a `is_protected_account` y se acortaron comentarios, y la suite completa se repitió al final: 5 856 pasadas y 59 omitidas, `ruff` limpio.
| Mutación | Fichero | Hash de antes → mutado | Tests que fallan |
|---|---|---|---|
| M1 sin borrar los mensajes de la cuenta | `messaging/services.py` | `3c80b6c1…` → `dd7f44d7…` | 7 de `test_detach_account` |
| M2 sin anular el alias en el servidor | `messaging/serializers.py` | `868b1230…` → `681908cd…` | `test_the_alias_is_dropped_even_if_the_row_still_carried_one` |
| M2b-1 sin ignorar el alias en la presentación del cliente | `messaging/party.ts` | `b7b50109…` → `548ab841…` | `party.test`: «ignora un alias que llegara» |
| M2b-2 sin la regla del esquema «alias con la otra parte eliminada» | `api/messaging.ts` | `f552c89c…` → `cfe49537…` | `messaging.test`: alias con la otra parte eliminada es inválido |
| M3 sin recalcular la actividad (dos ramas) | `messaging/services.py` | `3c80b6c1…` → `921e348b…` | `test_the_activity_is_the_last_message_of_the_survivor` |
| M3b sin recalcular la actividad (rama de la propietaria) | `messaging/services.py` | `3c80b6c1…` → `b1158cdd…` | `test_the_activity_follows_the_remaining_messages_when_the_owner_goes` |
| M4 sin borrar los ficheros | `users/deletion.py` | `f64dc8d6…` → `b61161c3…` | 4 de `test_account_deletion` |
| M5 (servicio) sin la comprobación de cuenta de personal | `users/deletion.py` | `f64dc8d6…` → `a8f3f055…` | 4 de `test_account_deletion` |
| M5 (panel) la misma, por el panel | `users/deletion.py` | `9a64df1d…` → `1116aab3…` | 7 de `test_admin_deletion` |
| M6 sin el participante en la lectura de la conversación | `messaging/selectors.py` | `3305ab0e…` → `49f4531f…` | 31 de `apps/messaging`, entre ellos seis de `test_detached_reads` |

## Datos de prueba y recorrido
**Datos.** Creados en el shell de Django con los servicios del proyecto, sin pasar por la API: `t32-a` con dos bienes y tres fotos en cada uno (imágenes generadas con Pillow, sin GPS, pasadas por `upload_photo` y guardadas en el volumen: 12 ficheros antes, 24 tras las fotos), `t32-b` con un bien, y cuatro conversaciones: (1) `t32-b` abre el bien de `t32-a` y se escriben tres mensajes, dos de `t32-b` y uno de `t32-a`; (2) `t32-b` abre el segundo bien de `t32-a` sin escribir; (3) `t32-a` abre el bien de `t32-b` y se escriben tres mensajes, dos de `t32-a`; (4) `t32-c` y `t32-b` en el bien de `t32-b`, que no se toca. Sesiones en contextos aislados del navegador, una por cuenta.

**Panel (cuenta `t32-su`).** Sin selección, con dos cuentas y con una cuenta de personal: mensaje de rechazo y ninguna escritura (a02 a a04; a 375 y 667 × 375, a12 y a13). La confirmación de `t32-a` dice 2 bienes, 6 fotos, 3 mensajes de la cuenta, 1 conversación que se queda sin mensajes y 2 conservadas (a06 a a08). «No, volver» lleva a la ficha y la cuenta sigue (a09). Al confirmar: «Cuenta eliminada.», la cuenta ya no está en la lista (a10) y el historial dice «Eliminado: User 14» (a11). Consola de la página de confirmación: sin mensajes. En la lista y en la ficha de Django aparece «Permissions policy violation: unload», que sale de la página estándar del panel (ver «Límites»).

**Mensajería de la superviviente (`t32-b`).** Antes del borrado (m01) y con la pantalla de la conversación 1 abierta durante el borrado: sigue mostrando los mensajes de la cuenta borrada y, al enviar, la respuesta es 404 con `{"code":"not_found"}` y el texto «Esta conversación ya no está disponible.» (m02). Tras recargar (m03 a m08, a 1280 × 800, 375 × 667 y 667 × 375): la bandeja enseña «Cuenta eliminada» y, en la conversación 1, «Bien eliminado» con la imagen de «Otros»; los mensajes de `t32-a` ya no están y los de `t32-b` sí; el cuadro de escribir está sustituido por «Esta cuenta ya no existe, así que no puedes enviar más mensajes en esta conversación.»; el bien vivo (conversación 3) conserva su miniatura y no hay franja de pausa; sin desbordes (el ancho del documento es el de la ventana) y consola sin errores. La conversación 2, que solo abrió `t32-b`, desaparece de su bandeja (404).

**Respuestas de red miradas con la sesión de `t32-b`** (tras el borrado, desde la página): `GET /api/v1/conversations/` (tres elementos: la conversación 4 con `other_party_deleted: false`; las conversaciones 3 y 1 con `other_party_deleted: true` y `other_display_name: null`; la 1 con `asset: null`), `GET` del detalle y de los mensajes de las conversaciones 1 a 4 (200 en las conversaciones 1, 3 y 4 y el 404 uniforme en la 2) y el `POST` de envío a la 1 (404). En ninguna aparece «t32-a», «Alicia», «Centinela» ni «rentradar.test».

**Tercero (`t32-c`).** El detalle y los mensajes de la conversación 1 dan 404 uniforme; su bandeja sigue con su conversación 4 y el alias de `t32-b`.

**Ficheros del volumen.** 24 antes del borrado y 12 después; ninguno de los 12 ficheros (6 fotos, grande y miniatura) de `t32-a` existe. Las rutas públicas de los bienes de `t32-a` dan 404, la de una foto que su bandeja había cargado también, y el bien de `t32-b` sigue activo en su lista y en la ficha pública.

**Canal de avisos.** Con el origen que el servidor admite en desarrollo (`http://localhost:5173`) y la sesión de `t32-b`, un canal queda abierto (comprobado a los 4 s). Se borra `t32-b` con el servicio a las 14:33:19 y el canal se cierra con el código 4401 («sin sesión») a las 14:33:40, 21 s después del borrado y dentro de los 30 s de la revalidación; la propia página pasa a la pantalla de acceso. Con el origen `http://127.0.0.1:5173` el servidor cierra todos los canales con el 4403 (guard de origen), también para una cuenta viva, así que las comprobaciones del canal se hacen siempre desde `localhost`.

**Borrado de `t31-a` con `t30-b` como superviviente.** La confirmación de `t31-a` dice 0 bienes, 0 fotos, 1 mensaje de la cuenta y 1 conversación conservada. Tras confirmar, la bandeja de `t30-b` pasa de la conversación con un interesado sin nombre a la misma conversación con `other_party_deleted: true`, con su bien `Prueba 030 patinete de t30-b` y sin nombre (m09); la otra conversación de `t30-b` y la bandeja completa de `t30-a` son idénticas antes y después.

## Límites
- Las cachés públicas (60 s la lista y la ficha, 300 s las fotos) pueden seguir enseñando un bien o una foto borrados.
- Abrir una conversación o subir una foto en la ventana del borrado puede dar un error del servidor, sin dejar datos a medias; el envío sí está cubierto con la relectura bajo bloqueo y recibe el 404 uniforme. La spec lo recoge así en «Casos límite» y en D-8 («nunca un error del servidor al enviar»); las ventanas de carrera no se prueban.
- Los botones de la confirmación miden 34 y 35 px de alto (estilo estándar del panel de Django, no un diseño propio): por debajo de los 44 px de la constitución.
- El panel estándar de Django emite en consola «Permissions policy violation: unload» en la lista y en la ficha de usuario; la página de confirmación de esta spec no la emite.
- No se creó una conversación de `t32-a` con un bien ajeno sin respuesta, para no tocar datos de otras cuentas.
- Las cifras de la confirmación son las del momento y pueden cambiar antes de confirmar.
- El borrado no se puede deshacer y no hay copia del historial.
- El texto de `/privacy` sobre el borrado, la conservación y los plazos queda pendiente de revisión legal.
