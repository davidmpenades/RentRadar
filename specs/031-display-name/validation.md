# Validación — 031-display-name
Rama: `feature/031-display-name` · Entorno: backend, base de datos y Redis en Docker Compose, frontend en el host (Vite de desarrollo, puerto 5173) y Chrome DevTools MCP con `emulate` de viewport.

Estado: **en validación** (T1 a T9 hechas; falta la vuelta de revisión).

Veredictos: **cumple**, **con límite** (parte del criterio que no se pudo probar como dice el RF, descrita en «Límites») y **defecto** (la prueba falla o muestra un comportamiento que el RF no admite).

## Entorno
| Elemento | Estado |
|---|---|
| Línea base antes de la spec | Backend 5 542 pasadas y 58 omitidas; vitest 91 ficheros y 3 124 pruebas; `python-audit` en desarrollo correcto. |
| Base de datos de desarrollo | Aplicada solo `users.0002_display_name` (dos columnas nuevas, solo añade), con autorización expresa. Vuelta atrás: `migrate users 0001`. |
| Dependencias nuevas | Ninguna. |
| Cuenta de prueba | `t31-a`, aprobada y con contraseña inutilizable, con la sesión abierta desde el shell de Django y fijada por el servidor de cookies de `localhost:9100`. No se usó el panel ni la cuenta de demostración. |

## Cómo se midió
- **Anchos:** 375 × 667, 1280 × 800 y 667 × 375 (la barra cambia), más 188 × 334 como texto al 200 % en el perfil.
- **Medidas:** `getBoundingClientRect` (controles de 44 px, campo de 400 px como máximo), `scrollWidth` frente al ancho (sin desplazamiento horizontal), `document.activeElement` y el anillo de foco.
- **Teclado:** pulsaciones reales: `Tab` del campo a «Guardar», Intro para guardar, Control+A y Supr para vaciar.
- **Primera entrada:** la cuenta no tiene contraseña utilizable, así que la respuesta de `POST /auth/login/` se simuló con un `fetch` sustituido en la página (con `propose_display_name` a `true` o `false`), que fija la cookie real de sesión; el resto de peticiones (perfil, «Ahora no») son reales.
- **Bandeja y cabecera con alias:** al no haber una segunda cuenta, las respuestas de `GET /conversations/` y de la conversación se sustituyeron en el cliente, con alias largos de 30 caracteres anchos y con `null`.
- **Capturas:** inline en la sesión de trabajo. La herramienta de capturas no puede escribir en la carpeta de capturas del responsable (queda fuera de sus carpetas permitidas), así que no hay ficheros `v-<ancho>-…`.
- **Mutaciones:** sobre copias fuera del repositorio, con el hash del fichero antes y después.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 guardar y quitar | cumple | pytest (`test_profile_api`, `test_display_name_services`) y vitest (`profile.test.ts`, `displayNameState.test.ts`). Navegador (T6): poner, cambiar y quitar con Intro y con el botón, valor normalizado en el campo («Ana López»), «Alias guardado» anunciado, persiste al recargar, límite 429 con «dentro de 60 min» y texto conservado, fallo de red conservando el texto. |
| RF-2 reglas | cumple | pytest (`test_display_name`, 84 casos; `test_profile_api`) y vitest. Navegador (T6): rechazo de «@», reservada, un carácter, carácter no permitido, 31 caracteres y solo dígitos, cada uno con su texto, `aria-invalid` y el alias guardado sin cambiar. |
| RF-3 `/profile` | cumple | Navegador (T6): sección «Cuenta» con correo de solo lectura, «Alias» con etiqueta visible, ayuda y error asociados; botón de 44 px; campo de 343 px a 375 y de 400 px a 1280; sin desbordes a 667 × 375 ni a 188 × 334. |
| RF-4 primera entrada | cumple | vitest (`returnAfterLogin.test.ts`, `sessionState.test.ts`, `session.test.ts`) y pytest (`test_login_api`: 5 nuevos). Navegador (T7): primera entrada → `/profile` con «Guardar» y «Ahora no», «Has entrado.» anunciado y nada en `history.state`, la URL ni el almacenamiento; «Ahora no» → `/map` con `replace` y el historial no crece, también con la red caída; Guardar sin cambio deja «Ahora no» fuera; F5 solo «Guardar»; entrada con `?next=` vuelve a la ficha sin propuesta y «Mi perfil» después solo trae «Guardar»; cuenta que ya decidió va a `/map`; Atrás desde Mensajes sin propuesta. |
| RF-5 «Alias · Papel» | cumple | vitest (`party.test.ts`, `InboxView.test.ts`, `ConversationView.test.ts`) y pytest (`test_display_name_visibility`). Navegador (T8): bandeja y cabecera a los tres anchos, alias como texto principal y papel secundario, alias de 30 «W» cortado con puntos suspensivos en una línea a 375 sin empujar la hora ni la insignia (`scrollWidth` 375, filas de 92 px), sin alias solo el papel, lectura de voz «alias , papel» en el árbol de accesibilidad. Límite 2. |
| RF-6 cuándo se ve | cumple | pytest (`test_display_name_visibility`, 15 pruebas; mutación obligatoria D-8). Contrato y bandeja con 1 y con 6 conversaciones con el mismo número de consultas. |
| RF-7 `/privacy` | cumple | vitest (`LegalPages.test.ts`: la otra parte ve el alias si lo ha puesto y nunca el correo, solo desde su primer mensaje y antes el papel, no es el nombre real ni el correo, cambiarlo o quitarlo y que se ve el vigente, mientras exista la cuenta y para nada más, y ya no dice «sin correo ni otros datos»; mutación). Navegador: `/privacy` a 375, 1280 y 667 × 375 sin desbordes y con el párrafo nuevo tras el de «quién lo ve». |

## RNF
| RNF | Veredicto | Verificación |
|---|---|---|
| RNF-1 alias solo para quien debe | cumple | pytest (`test_profile_privacy`: respuestas públicas, bienes propios y sesión, login y el perfil de otra cuenta; `test_display_name_visibility`: tercera persona con el 404 de siempre, conversación entre otras dos, páginas de mensajes y aviso del canal). Petición real con la sesión de `t31-a`: `GET me/profile/` devuelve solo `{"display_name": …}`; `GET conversations/`, `unread-conversations/` y `auth/session/` no llevan el alias; `GET assets/` y la ficha del bien, sin sesión, no contienen ni el alias ni el correo de la cuenta; todas con `no-store` y `Vary: Cookie`. Límite 2 para la parte de dos cuentas. |
| RNF-2 canal | cumple | pytest: el aviso sigue con tres claves (tipo, conversación y contador), sin alias. |
| RNF-3 contrato y esquema | cumple | `api:check` y `spectacular --validate --fail-on-warn` correctos en T3, T4, T5 y al cierre; el esquema del cliente rechaza un alias de tipo o longitud fuera de forma (`messaging.test.ts`, mutación). |
| RNF-4 servidor valida | cumple | pytest: las reglas se aplican en el servidor con entradas hostiles (tipos, tamaño, claves de más, ausentes, sustitutos sueltos, nulos) con el orden CSRF → sesión → cuerpo. |
| RNF-5 sin consultas por conversación | cumple | pytest: la bandeja de 1 y la de 6 conversaciones hacen las mismas consultas. |
| RNF-6 privacidad | cumple | `grep` de `display_name`: solo lo tocan `users/models.py`, `display_name.py`, `throttling.py`, `views.py`, `serializers.py`, `services.py` y `messaging/selectors.py` y `serializers.py`; ninguno de esos ficheros usa `logging`, `logger` ni `print`; el panel de usuarios no lo expone (`users/admin.py` no lo nombra); en el cliente no se guarda en `localStorage`, `sessionStorage`, `history.state` ni se escribe en consola. `sensitive_variables` tapa las variables de la vista y del servicio, con tests de registros y de informe de error (`test_profile_privacy`). `/privacy` y `docs/security.md` dicen que se conserva mientras exista la cuenta y que la 014 debe borrarlo. |

## Mutaciones
| Tarea | Mutación | Resultado |
|---|---|---|
| T1 | 7 mutaciones sobre las reglas puras | caen todas |
| T2 | 2 mutaciones sobre escritura y decisión | caen |
| T3 | 6 sobre la vista (clave de más, gastar cupo antes de comparar, cabeceras privadas, `sensitive_variables`, CSRF tras la sesión, clave ausente = vacío) | caen todas |
| T4 | el login decide la propuesta (2 fallos), siempre `false` (3), siempre `true` (1), indicador opcional en zod (2), `proposeDisplayName` siempre `false` (4) | caen todas |
| T5 | (a) quitar `Case/Exists` (obligatoria, 4 fallos en pruebas separadas de apertura, detalle, bandeja y «oculto»), (b) quitar `NullIf` (3), (c) condición invertida (9), (d) zod sin límite de puntos de código (4) | caen todas |
| T6 | editar mientras guarda (1), quitar = guardar (2), 429 en todas las operaciones (2) | caen |
| T7 | la propuesta pisa el destino (10), sobrevive a toda ruta (10), «quién soy» propone (1), cerrar la propuesta sin efecto (1) | caen |
| T8 | papel propio en vez del contrario (12), sin alias no muestra el papel (2), alias como HTML (2) | caen |
| T9 | quitar el párrafo del alias de la página | cae (1) |

## Límites
1. **Capturas inline.** La herramienta de capturas no puede escribir en la carpeta de capturas del responsable; las capturas se vieron en la sesión y no hay ficheros guardados. Lo medido (tamaños, desbordes, foco) se registra en las tablas anteriores.
2. **Sin una segunda cuenta real.** La autorización nombraba solo la cuenta `t31-a`; abrir la sesión de otra cuenta se denegó y no se rodeó. La visibilidad del alias entre dos cuentas reales (RF-5 y RF-6 de punta a punta en el navegador) queda cubierta por pytest, con mutaciones, y por la petición real de una sola cuenta; la presentación «Alias · Papel» se comprobó en el navegador con respuestas sustituidas en el cliente.
3. **Inicio de sesión simulado.** La respuesta de la entrada se sustituyó en la página porque la cuenta no tiene contraseña utilizable; el servidor y el cliente de la entrada se cubren con pytest y vitest.
4. **`autocomplete="off"` en el campo del alias**, en vez del valor `nickname` que preveía el plan: Chrome lo marcó como no estándar. Razón anotada en el plan.
5. **Límite por proceso.** Los 10 cambios por hora se cuentan en `LocMemCache` del proceso de la API; con varios procesos se multiplican hasta la 011 (`docs/security.md`).
6. **Riesgos R-1 a R-7** aceptados en la spec.

## Comprobaciones finales
Pendientes de la vuelta de revisión: suite completa, `ruff`, `eslint`, `build`, `api:check` y veredicto.
