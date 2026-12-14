# Validación — 031-display-name
Rama: `feature/031-display-name` · Entorno: backend, base de datos y Redis en Docker Compose, frontend en el host (Vite de desarrollo, puerto 5173) y Chrome DevTools MCP con `emulate` de viewport.

Estado: **validada** (T1 a T9 hechas; una vuelta de revisión y dos correcciones acotadas). Los límites que quedan están en «Límites».

Veredictos: **cumple**, **con límite** (parte del criterio que no se pudo probar como dice el RF, descrita en «Límites») y **defecto** (la prueba falla o muestra un comportamiento que el RF no admite).

## Entorno
| Elemento | Estado |
|---|---|
| Línea base antes de la spec | Backend 5 542 pasadas y 58 omitidas; vitest 91 ficheros y 3 124 pruebas; `python-audit` en desarrollo correcto. |
| Base de datos de desarrollo | Aplicada solo `users.0002_display_name` (dos columnas nuevas, solo añade), con autorización expresa. Vuelta atrás: `migrate users 0001`. |
| Dependencias nuevas | Ninguna. |
| Cuentas de prueba | `t31-a` (creada para esta spec), `t30-a` y `t30-b` (de la 030), todas aprobadas y con contraseña inutilizable. Sesiones abiertas desde el shell de Django y fijadas por el servidor de cookies de `localhost:9100`, en contextos aislados del navegador. No se usó el panel ni la cuenta de demostración. |

## Cómo se midió
- **Anchos:** 375 × 667, 1280 × 800 y 667 × 375 (la barra cambia), más 188 × 334 como texto al 200 % en el perfil.
- **Medidas:** `getBoundingClientRect` (controles de 44 px, campo de 400 px como máximo), `scrollWidth` frente al ancho (sin desplazamiento horizontal), `document.activeElement` y el anillo de foco.
- **Teclado:** pulsaciones reales: `Tab` del campo a «Guardar», Intro para guardar, Control+A y Supr para vaciar.
- **Primera entrada:** la cuenta no tiene contraseña utilizable, así que la respuesta de `POST /auth/login/` se simuló con un `fetch` sustituido en la página (con `propose_display_name` a `true` o `false`), que fija la cookie real de sesión; el resto de peticiones (perfil, «Ahora no») son reales.
- **Alias largos:** el corte con puntos suspensivos de un alias de 30 caracteres anchos se comprobó en T8 con respuestas sustituidas en el cliente; el resto de la mensajería, con las cuentas reales.
- **Dos cuentas reales:** `t30-a` (interesada) y `t30-b` (propietaria de «Prueba 030 patinete de t30-b») en dos contextos aislados, y `t31-a` en el contexto principal, a 375 × 667 y 1280 × 800.
- **Capturas:** guardadas donde la herramienta puede escribir y copiadas a `capturas-031/` de la carpeta del responsable, con número y estado: `a01`–`a08` (alias de `t30-a` y `t30-b` y cómo los ve la otra parte), `b01`–`b05` (`t31-a` contacta y recibe respuesta), `c01`–`c03` (`t30-b` ve a `t31-a`), `d01`–`d03` (perfil en la primera entrada a 375 × 667, 1280 × 800 y 667 × 375) y `n1-01`–`n1-03` (lo mismo tras corregir el espaciado).
- **Mutaciones:** sobre copias fuera del repositorio, con el hash del fichero antes y después.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 guardar y quitar | cumple | pytest (`test_profile_api`, `test_display_name_services`) y vitest (`profile.test.ts`, `displayNameState.test.ts`). Navegador (T6): poner, cambiar y quitar con Intro y con el botón, valor normalizado en el campo («Ana López»), «Alias guardado» anunciado, persiste al recargar, límite 429 con «dentro de 60 min» y texto conservado, fallo de red conservando el texto. |
| RF-2 reglas | cumple | pytest (`test_display_name`, 84 casos; `test_profile_api`) y vitest. Navegador (T6): rechazo de «@», reservada, un carácter, carácter no permitido, 31 caracteres y solo dígitos, cada uno con su texto, `aria-invalid` y el alias guardado sin cambiar. |
| RF-3 `/profile` | cumple | Navegador (T6): sección «Cuenta» con correo de solo lectura, «Alias» con etiqueta visible, ayuda y error asociados; botón de 44 px; campo de 343 px a 375 y de 400 px a 1280; sin desbordes a 667 × 375 ni a 188 × 334. |
| RF-4 primera entrada | cumple | vitest (`returnAfterLogin.test.ts`, `sessionState.test.ts`, `session.test.ts`) y pytest (`test_login_api`: 5 nuevos). Navegador (T7): primera entrada → `/profile` con «Guardar» y «Ahora no», «Has entrado.» anunciado y nada en `history.state`, la URL ni el almacenamiento; «Ahora no» → `/map` con `replace` y el historial no crece, también con la red caída; Guardar sin cambio deja «Ahora no» fuera; F5 solo «Guardar»; entrada con `?next=` vuelve a la ficha sin propuesta y «Mi perfil» después solo trae «Guardar»; cuenta que ya decidió va a `/map`; Atrás desde Mensajes sin propuesta. |
| RF-5 «Alias · Papel» | cumple | vitest (`party.test.ts`, `InboxView.test.ts`, `ConversationView.test.ts`) y pytest (`test_display_name_visibility`). Navegador (T8): bandeja y cabecera a los tres anchos, alias como texto principal y papel secundario, alias de 30 «W» cortado con puntos suspensivos en una línea a 375 sin empujar la hora ni la insignia (`scrollWidth` 375, filas de 92 px), sin alias solo el papel, lectura de voz «alias , papel» en el árbol de accesibilidad. Con dos cuentas reales: `t30-a` y `t30-b` se ponen alias y cada una ve el de la otra como «Alias · Papel» en la bandeja y en la cabecera de su conversación existente (`a03`–`a08`). |
| RF-6 cuándo se ve | cumple | pytest (`test_display_name_visibility`, 15 pruebas; mutación obligatoria D-8). Contrato y bandeja con 1 y con 6 conversaciones con el mismo número de consultas. Con cuentas reales: `t31-a` pulsa «Contactar» en «Prueba 030 patinete de t30-b» y escribe: ve solo «Propietario» en la cabecera, también tras recargar (`b01`–`b03`); `t30-b` ve «Ana Prueba · Interesado» desde ese primer mensaje, en la bandeja y en la cabecera (`c01`–`c03`); cuando `t30-b` responde y `t31-a` recarga, ve «Pedro Propietario · Propietario» (`b04`, `b05`). En la bandeja de `t30-a`, la conversación con un propietario que aún no ha escrito sigue solo con «Propietario» (`a05`). |
| RF-7 `/privacy` | cumple | vitest (`LegalPages.test.ts`: la otra parte ve el alias si lo ha puesto y nunca el correo, solo desde su primer mensaje y antes el papel, no es el nombre real ni el correo, cambiarlo o quitarlo y que se ve el vigente, mientras exista la cuenta y para nada más, y ya no dice «sin correo ni otros datos»; mutación). Navegador: `/privacy` a 375, 1280 y 667 × 375 sin desbordes y con el párrafo nuevo tras el de «quién lo ve». |

## RNF
| RNF | Veredicto | Verificación |
|---|---|---|
| RNF-1 alias solo para quien debe | cumple | pytest (`test_profile_privacy`: respuestas públicas, bienes propios y sesión, login y el perfil de otra cuenta; `test_display_name_visibility`: tercera persona con el 404 de siempre, conversación entre otras dos, páginas de mensajes y aviso del canal). Petición real con la sesión de `t31-a`: `GET me/profile/` devuelve solo `{"display_name": …}`; `GET conversations/`, `unread-conversations/` y `auth/session/` no llevan el alias; `GET assets/` y la ficha del bien, sin sesión, no contienen ni el alias ni el correo de la cuenta; todas con `no-store` y `Vary: Cookie`. Con las tres sesiones reales, `GET conversations/` no contiene ningún correo (`@`) y el alias de la otra parte solo aparece en la conversación común; `GET conversations/` sin sesión da 401. |
| RNF-2 canal | cumple | pytest: el aviso sigue con tres claves (tipo, conversación y contador), sin alias. |
| RNF-3 contrato y esquema | cumple | `api:check` y `spectacular --validate --fail-on-warn` correctos en T3, T4, T5 y al cierre; el esquema del cliente rechaza un alias de tipo o longitud fuera de forma (`messaging.test.ts`, mutación). |
| RNF-4 servidor valida | cumple | pytest: las reglas se aplican en el servidor con entradas hostiles (tipos, tamaño, claves de más, ausentes, sustitutos sueltos, nulos) con el orden CSRF → sesión → cuerpo. |
| RNF-5 sin consultas por conversación | cumple | pytest: la bandeja de 1 y la de 6 conversaciones hacen las mismas consultas. |
| RNF-6 privacidad | cumple | `grep` de `display_name`: solo lo tocan `users/models.py`, la migración `0002_display_name.py`, `display_name.py`, `throttling.py`, `views.py`, `serializers.py`, `services.py` y `messaging/selectors.py` y `serializers.py`; ninguno de esos ficheros usa `logging`, `logger` ni `print`; el panel de usuarios no lo expone (`users/admin.py` no lo nombra); en el cliente no se guarda en `localStorage`, `sessionStorage` ni `history.state`, y los `console.error` de la página reciben errores de código que no llevan el alias. `sensitive_variables` tapa las variables de la vista y del servicio, con tests de registros y de informe de error (`test_profile_privacy`). `/privacy` y `docs/security.md` dicen que se conserva mientras exista la cuenta y que la 014 debe borrarlo. |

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
| Revisión (RNF-6) | quitar `@sensitive_variables()` de `save_display_name`, sobre una copia | cae `test_a_failure_inside_the_service_leaves_the_alias_out_of_the_error_report` (1 fallo en `apps/users`); el test llama al servicio sin la vista porque el decorador de la vista ya tapa los marcos que cuelgan de ella |
| Revisión (RNF-1) | añadir `display_name` a la ficha pública, a la lista pública, a los bienes propios, a la sesión y a la respuesta de entrar, una cada vez sobre una copia en el contenedor (hash del fichero antes y después, en una carpeta fuera del repositorio; con `apps/users` y `apps/assets` tras cada una: 6, 10, 6, 17 y 6 fallos; la de la ficha toca el serializer y el selector, porque la lista blanca del serializer es la barrera real) | cae el test de privacidad de cada una. Al añadir el 200 de la foto, esa familia daba 404 (sin fichero) y no miraba nada: el test ahora escribe un fichero real |

## Límites
1. **Inicio de sesión simulado.** La respuesta de la entrada de la primera entrada se sustituyó en la página porque la cuenta no tiene contraseña utilizable; el servidor y el cliente de la entrada se cubren con pytest y vitest.
2. **Límite por proceso y por caché compartida.** Los 10 cambios por hora se cuentan en la caché `default`, que es `LocMemCache` del proceso con 300 entradas: con varios procesos se multiplican y, si otro tráfico la llena, expulsa claves y el contador se reinicia antes de la hora. La caché propia va en el despliegue (`docs/security.md`).
3. **Primera entrada a 667 × 375 (N1, corregido):** con el espaciado normal, «Guardar» y «Ahora no» quedaban cortados en el borde inferior de la primera pantalla (`d03`). Con la propuesta activa y una altura de pantalla de 416 px o menos, el perfil aprieta solo el espaciado (margen superior, separación entre bloques y dentro de la sección y del formulario) y los dos botones, de 44 px, quedan enteros (de 312 a 356 px de 375; `n1-03`). A 375 × 667 y 1280 × 800 el espaciado medido no cambia (16, 24, 8 y 8 px) y la captura de 1280 × 800 es idéntica byte a byte a la anterior (`n1-01`, `n1-02`; `d01` y `n1-01` solo difieren en un píxel de suavizado de una letra).
4. **Cambio frente a la maqueta:** `autocomplete="off"` en el campo del alias (anotado en `plan.md`).
5. **Riesgos R-1 a R-7** aceptados en la spec.
6. **Aceptado como riesgo tras la revisión:** un frontend y un backend de versiones distintas dan «respuesta inválida» hasta recargar (se despliegan a la vez, `docs/security.md`); «Guardar» y «Ahora no» pueden coincidir y el último guardado gana; sin carga del perfil, con la propuesta activa, solo hay «Reintentar»; no hay un test del propietario que escribe solo (el código es simétrico); el tope de 30 puntos de código está en dos esquemas del cliente.
7. **Datos que quedan en la base de desarrollo:** los alias de `t30-a` («Lucía Interesada») y `t30-b` («Pedro Propietario») y la conversación de `t31-a` con «Prueba 030 patinete de t30-b». Las sesiones de prueba se borraron al cierre. La cuenta `t31-a` no se pudo borrar: sus conversaciones y mensajes la protegen (`ProtectedError`); queda, sin sesión y sin alias.

## Comprobaciones finales
- Backend: `pytest` 5 717 pasadas y 58 omitidas (la línea base era 5 542; se cambió un test que comprobaba un atributo interno de Django por uno de comportamiento sobre el servicio); `ruff check` y `ruff format --check` limpios; `spectacular --validate --fail-on-warn` correcto.
- Frontend: `vitest` 94 ficheros y 3 258 pruebas (línea base 3 124); `npm run build`, `eslint` y `npm run api:check` correctos.
- Consola sin errores en las páginas de las tres cuentas a 375 × 667, 1280 × 800 y 667 × 375; el único mensaje es el 400 nativo de la prueba de rechazo de un alias con «@».
- Segunda pasada de revisión: encontró un bloqueante (el `sensitive_variables` del servicio no tenía test). Se corrigió con un test cuya mutación cae, y ese último diff no se volvió a revisar: la mutación es su prueba.
- Veredicto: **la spec se cumple**, con los límites anotados.
