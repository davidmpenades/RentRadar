# Validación — 027-registration-approval
Rama: `feature/027-registration-approval` (último commit al empezar la validación, `9e3c664`; tras la vuelta 1 de `/sdd-validate`, `d8e0956`) · Entorno: backend y base de datos en Docker Compose (arriba, sin tocarlos), frontend en el host (Vite de desarrollo, puerto 5173) y Chrome DevTools MCP con `emulate` de viewport.

Fecha: 2026-12-09 · T1 a T9 hechas. Esta validación cierra la T10: cada RF contra su criterio y su «Prueba», a 375 × 667, 667 × 375, 899 × 800, 900 × 800 y 1280 × 800, con la consola abierta.

Veredictos: **cumple**, **con límite** (parte del criterio que no se pudo probar como dice el RF, descrita en «Límites registrados») y **sin probar**.

## Entorno
| Elemento | Estado |
|---|---|
| Vite de desarrollo | Puerto 5173, ya levantado. |
| Stack de Docker Compose | `backend` y `db` arriba. No se ejecutó `up`, `build` ni `restart`. `exec` solo para pytest y para el único `migrate` que autorizó el responsable. Sin `makemigrations`. |
| Base de datos de desarrollo | Ninguna orden la consultó. Las cuentas `t27-*` se crearon desde el formulario del navegador; el panel de administración no se abrió. |
| Pruebas automáticas | Backend: `pytest` 4 615 pasadas y 58 omitidas; `ruff check` y `ruff format --check` limpios (248 ficheros). Frontend: `vitest` 59 ficheros y 2 005 pruebas; `eslint .` limpio; `npm run build` y `npm run api:check` correctos. La descripción de la API regenerada no difiere de `backend/openapi.json`. |
| `git diff dev...HEAD` | 68 ficheros (21 añadidos, 46 modificados y 1 borrado), 2 963 inserciones y 581 borrados al cerrar la vuelta 1 (con los cambios de esa vuelta): `backend/apps/users`, `backend/apps/core`, `backend/config`, `backend/openapi.json`, `frontend/src` y `specs/027-registration-approval/`. |
| Dependencias y variables | Ninguna dependencia nueva. `RESEND_API_KEY` solo se lee si existe y no está en `.env.example` ni en el Compose. |
| Correo | Ningún correo real. Por defecto sale por el backend de consola de Django; bajo pytest, por `locmem` con la red bloqueada. |

## Cómo se midió
- **Rectángulos:** `getBoundingClientRect` desde la página tras recarga limpia. «Corta» es una intersección de más de 0,5 px.
- **Fotos:** `performance.getEntriesByType('resource')`, filtrando las de la rejilla de la página de inicio.
- **Desbordamiento:** `scrollWidth > innerWidth` del documento y de la zona de contenido.
- **Teclado:** pulsaciones reales (`Tab`, `Shift+Tab`, Intro, espacio) sobre el formulario de registro, el de entrada y el pie.
- **Salida del backend:** `docker compose logs backend`, solo lectura.
- **Cuentas de prueba:** cuatro cuentas `t27-*@example.com` (`t27-pendiente@example.com`, `t27-approved@example.com`, `t27-inactiva@example.com` y otra cuyo nombre consta en el informe de revisión), creadas desde el formulario de registro, nunca por consola ni por SQL.
- **Capturas:** guardadas fuera del repositorio, en la carpeta de capturas de la 027 del responsable (29 imágenes, copiadas desde `frontend/dist`, ignorado por git): `inicio-`, `login-` y `register-` a tres anchos de partida, `t5-` a `t9-` de cada tarea y `t10-` de esta validación.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 registro pendiente sin sesión | cumple | `test_register_api.py`, `test_registration_service.py` y navegador (201, sin cookies, la barra sigue en «Entrar» y «Registrarse»). Mutaciones 19, 22 y 28. |
| RF-2 aviso en la pantalla de registro | cumple | `RegistrationForm.test.ts`, `registerForm.test.ts` y capturas a 375 y 1280 (`t5-register-pending-*`); la línea de privacidad, a cinco anchos. |
| RF-3 entrada de una cuenta inactiva | cumple | `test_backends.py`, `test_login_api.py`, `test_login_credentials.py` y navegador (aviso con la contraseña correcta, respuesta de siempre con una errónea). Mutaciones 20, 21, 26 y 27. |
| RF-4 aprobar y retirar | **con límite** | `test_admin.py` y `test_csrf_guard.py` (acción en lote, `is_active`, sesión retirada, `/admin/` 404; el personal sin permisos recibe 403 en la lista y el que solo ve, la lista sin la acción: un POST forzado da 200 y no cambia ninguna cuenta). El panel no se abrió en el navegador (límite 1). Mutaciones 23a, 23b, 26 y 30. |
| RF-5 aviso por correo | cumple | `test_notifications.py` (destinatarios, asunto, cuerpo sin contraseña, un solo envío) y navegador: con un superusuario activo, el registro de `t27-approved@example.com` sacó el aviso por consola, con el email de la cuenta nueva y sin la contraseña; sin superusuario, `registration_notice_skipped`. Mutación 25. |
| RF-6 fallo del aviso | cumple | `test_notifications.py` y `test_register_api.py`: 201 y cuenta creada con el envío roto, con la espera vencida y sin destinatarios; el registro de errores lleva solo la clase. Mutaciones 24 y 29. |
| RF-7 `/legal` | cumple | `LegalPages.test.ts`, `route.test.ts` y navegador a 375, 667 × 375 y 1280. Mutaciones 11, 14 y 16. |
| RF-8 `/privacy` | **con límite** | Igual que RF-7, sin créditos (mutación 15). El texto es «pendiente del responsable» (límite 2). |
| RF-9 pie con enlaces | cumple | `HomePage.test.ts` y navegador (dos enlaces de 44 px que navegan sin recargar, un solo pie hermano de `main`, sin pie en el mapa, la entrada, el registro ni la página no encontrada). Mutación 12. |
| RF-10 «Crea una cuenta» | cumple | `HomePage.test.ts` y navegador a 375, 667 × 375 y 1280; el contacto antiguo ya no existe en el código. |
| RF-11 rejilla detrás del formulario | cumple | Navegador a cinco anchos (tabla «Rejilla y caja»). Mutación 33. Queda sin probar solo la foto bloqueada (límite 3). |
| RF-12 una sola pieza de navegación | **con límite** | `AppLink.test.ts` y navegador (los enlaces del formulario, la barra, el pie y la línea de privacidad no recargan). El clic con Ctrl no se pudo probar con un evento real (límite 4). Mutación 32. |

## Registro y entrada (RF-1, RF-2, RF-3, RF-5, RF-6)
Recorrido de punta a punta con cuentas `t27-*` y el backend real:
1. Registro de `t27-pendiente@example.com` desde `/register`: el servidor responde 201 con `{"status": "pending_approval"}`; la pantalla cambia al aviso de espera (anunciado, sin llevar al mapa) y la barra sigue en «Entrar» y «Registrarse». No hay cookie de sesión nueva.
2. Entrada con esa cuenta y su contraseña correcta: 400 `invalid_fields` con `account_inactive`; el formulario muestra el aviso de espera, vacía la contraseña y no abre sesión.
3. Entrada con una contraseña errónea: el mensaje de siempre (credenciales incorrectas), idéntico al de un email que no existe; la captura es `t10-login-wrong-password-1280`.
4. Segunda cuenta de prueba creada con el mismo formulario y el mismo resultado.
5. Salida del backend, sin superusuario activo: dos líneas `registration_notice_skipped: no active superuser`, sin email ni contraseña.
6. Salida del backend, con un superusuario activo creado por el responsable: al registrar `t27-approved@example.com`, el registro del servidor lleva el correo por consola (asunto «Cuenta pendiente de aprobación», remitente fijo, destinatario el superusuario) con el email de la cuenta nueva en el cuerpo y sin la contraseña (0 coincidencias en las últimas 80 líneas), y la respuesta es 201.

Consola: los únicos errores son el `400 (Bad Request)` que el navegador registra por cada entrada rechazada (la de la cuenta inactiva y la de la contraseña errónea), igual que ya ocurría con `credentials_invalid`; no hay avisos ni errores de la aplicación.

## Rejilla y caja (RF-11)
Entrada y registro, tras recarga limpia. Medidas de la caja y de las fotos:

| Ancho × alto | Fotos de la rejilla | Peticiones de fotos de la página de inicio | Caja de la entrada | Caja del registro | Desplazamiento |
|---|---|---|---|---|---|
| 375 × 667 | ninguna | 0 | 343 × 438 | 343 × 530 | ninguno |
| 667 × 375 | ninguna | 0 | 384 × 438 | 384 × 530 | solo vertical en la zona |
| 899 × 800 | ninguna | 0 | 384 × 438 | 384 × 530 | ninguno |
| 900 × 800 | 8 | 8 | 384 × 438 | 384 × 530 | ninguno |
| 1280 × 800 | 8 | 8 | 384 × 438 en (448, 120) | 384 × 530 en (448, 120) | ninguno |

- La caja del registro mide 64 px más que antes de la 027 (466 → 530): los 48 px de la línea de privacidad y su separación. La de la entrada no cambia.
- Ningún ancho tiene desbordamiento horizontal. Los controles conservan sus 44 px.
- El umbral es exacto: 899 px no pinta fotos y 900 px sí, con la caja del mismo tamaño y centrada en los dos.

## Entrada de una cuenta aprobada (RF-4)
Con `t27-approved@example.com`, registrada desde el formulario y aprobada por el responsable en el panel:
- 375 × 667: entrada desde `/login` con teclado (Intro) y llegada a `/map` con «Has entrado.» anunciado; la barra pasa a «Salir», sin desbordamiento horizontal. Captura `t10-approved-map-375x667`.
- 1280 × 800: «Salir» y nueva entrada con el botón; llegada a `/map`, la barra con «Salir» y sin desbordamiento horizontal. Captura `t10-approved-map-1280x800`.
- El DOM no contiene la contraseña tras entrar. Consola: solo dos avisos del estilo del mapa (`highway-shield`), ajenos a la 027.

## Páginas legales y pie (RF-7, RF-8, RF-9, RF-10)
- `/legal` y `/privacy` a 375 × 667, 667 × 375 y 1280 × 800: un `h1`, secciones con `h2`, una región principal y desplazamiento solo vertical; sin desbordamiento horizontal. `/privacy` a 375 × 667: `t10-privacy-375`.
- Los créditos de `/legal` salen de `credits.json`, uno por foto, con el autor como texto.
- Pie de la página de inicio a 375 × 667, 667 × 375 y 1280 × 800: «Aviso legal» y «Privacidad» miden 44 px de alto, caben en pantalla y navegan sin recargar; la captura a 667 × 375 es `t10-home-bottom-667x375`. Pie contado en `/map`, `/login`, `/register`, `/legal`, `/privacy` y en una página no encontrada: 0.
- Botón «Crea una cuenta» de la página de inicio: lleva a `/register` sin recargar.

## Teclado y foco (RF-2, RF-9)
- Registro: `Tab` recorre el email, la contraseña, «Mostrar contraseña», «Crear cuenta» y la línea de privacidad; el foco es visible y el aviso de cuenta pendiente se anuncia en una región `status`.
- Entrada (375 × 667): `Tab` recorre la marca, «Entrar», «Registrarse», email, contraseña, «Mostrar contraseña», «Entrar» y «¿No tienes cuenta? Regístrate» (44 px de alto); el foco es visible (2 px) en todos y Intro envía el formulario.
- Pie: los dos enlaces se alcanzan con `Tab` y se activan con Intro; la captura del foco es `t8-footer-focus-1280`.

## Límites registrados
1. **Panel no abierto por el asistente (RF-4).** El responsable pidió no abrirlo; el comportamiento (aprobar en lote, `is_active`, retirar, permisos, 404 de la dirección por defecto, CSRF) lo fijan los tests y cinco mutaciones. El responsable aprobó `t27-approved@example.com` a mano desde el panel y la entrada funcionó después; no se vio la pasada visual del panel ni la retirada de la aprobación en el navegador.
2. **Textos legales (RF-8, RF-7).** La identidad y el contacto del titular, el canal de derechos y el texto definitivo están «pendiente del responsable»; el registro no debe abrirse al público sin ellos.
3. **Foto bloqueada sin icono roto (RF-11).** Ninguna herramienta disponible bloquea una petición concreta; el CSS conserva el color de fondo de la 024, pero no se comprobó con una foto bloqueada.
4. **Clic con Ctrl o con la rueda (RF-12).** Los eventos sintéticos no abren una pestaña; solo se comprobó que el manejador no llama a `preventDefault`. La decisión pura la fija `AppLink.test.ts`, con la mutación 32.
5. **`useWideLayout` sin test propio**, límite heredado de la 020; la presencia y la ausencia de la rejilla las fijan `LoginForm.test.ts` y `RegistrationForm.test.ts`, y el umbral se midió en el navegador.
6. **Entrega real con Resend** (clave, dominio verificado, SPF, DKIM y DMARC): fuera de alcance, pasa a la 011.
7. **Las pruebas de ausencia del contacto antiguo** contienen su nombre para afirmar que no aparece; ningún código de la aplicación lo contiene.

## Hallazgos para la 011 y decisiones que revisar
- `RESEND_API_KEY` se lee si existe pero no se documenta en `.env.example`; la 011 decide cómo se pasa al contenedor.
- El aviso se envía en un hilo `daemon` con espera máxima de 5 s en la petición, sin cola ni reintentos.
- Los destinatarios son los superusuarios activos; el personal sin superusuario no recibe el aviso.
- Sin la clave, el backend de consola escribiría en los registros el email de quien se registra: hay que exigirla antes de abrir el registro.
- Remitente fijo con dominio propio; sin verificarlo, Resend solo entrega al correo de su propia cuenta.
- El panel está en `backoffice/` (no es una protección): exposición, límite de intentos de su entrada, doble factor y servicio de estáticos son de la 011.
- Un superusuario puede desactivarse a sí mismo desde el panel y dejar a la instancia sin quien apruebe.
- `Group` no está en el panel; dar `is_staff` o restablecer una contraseña sigue siendo por consola.
- El pie y el botón de contacto cambian de alcance respecto a la 024: el commit del pie lleva el ámbito `landing`.

## Mutaciones
Cada mutación se hizo sobre una copia del repositorio fuera de él, con `backend/openapi.json` al lado; antes de cada una, el sha256 de los tests era igual en el repositorio y en la copia, y el del fichero mutado se restauró igual después. Una a una, con la suite completa después.

| Id | Qué se rompe | Falla | Tarea |
|---|---|---|---|
| 11 | `LegalSections.tsx` pinta con `dangerouslySetInnerHTML` | «un párrafo o un punto con marcado sale escapado, como texto» | T7 |
| 12 | `HomePage.tsx` mete el pie dentro de `<main>` | «es un solo pie, hermano de la región principal y después de ella» | T8 |
| 14 | `PhotoCredits.tsx` salta el primer crédito | «cada entrada de credits.json sale una vez, con el autor como enlace a su página» | T7 |
| 15 | `PrivacyPage.tsx` pinta los créditos | «no lleva la sección de créditos de las fotos ni sus enlaces» | T7 |
| 16 | `PhotoCredits.tsx` pinta el autor como HTML | «un autor con marcado sale escapado, como texto» | T7 |
| 19 | `views.py` abre sesión tras registrar | `test_a_successful_registration_leaves_the_session_untouched` (4), `test_a_rejected_registration_leaves_the_session_untouched` (3) y `test_a_well_formed_key_without_row_is_never_looked_up` | T1 |
| 20 | `backends.py` calcula un hash extra con la cuenta inactiva y contraseña errónea | `test_each_kind_of_wrong_credentials_computes_exactly_one_hash[inactive_with_a_wrong_password]` | T2 |
| 21 | `backends.py` devuelve la cuenta inactiva sin comprobar la contraseña | `test_an_inactive_account_is_returned_only_with_its_password`, `test_every_wrong_credential_gets_the_same_answer` (4 casos de cuenta inactiva con contraseña errónea), `test_a_wrong_password_of_an_inactive_account_counts_as_a_failure`, `test_with_the_pair_blocked_an_inactive_account_gets_the_throttle`, `test_an_inactive_account_with_its_password_is_returned_with_one_hash` y `test_each_kind_of_wrong_credentials_computes_exactly_one_hash[inactive_with_a_wrong_password]` | T2 |
| 22 | `views.py` copia `is_active`, `is_staff` e `is_superuser` del cuerpo | `test_privileged_fields_ids_and_unknown_fields_are_ignored` | T1 |
| 23a | `admin.site.has_permission` solo mira `is_active` | `test_an_account_that_is_not_staff_is_sent_to_the_panel_login` | T4 |
| 23b | `UserAdmin` concede cambio y vista a todos | `test_staff_without_permissions_sees_the_panel_but_not_the_accounts` y `test_without_the_change_permission_the_approve_action_does_nothing` | T4 |
| 24 | el aviso se envía en la petición, sin límite de espera | `test_without_an_active_superuser_nothing_is_sent_and_the_log_has_no_email`, `test_a_failing_backend_still_creates_the_account_and_logs_only_the_class`, `test_the_real_smtp_backend_with_the_network_blocked_does_not_break_it` y `test_a_slow_server_does_not_hold_the_response_past_the_deadline` | T3 |
| 25 | el aviso lleva la contraseña | `test_the_notice_names_the_new_account_and_never_carries_the_password` | T3 |
| 26 | el backend admite cuentas inactivas en `get_user` | `test_get_user_returns_only_active_accounts` | T2 |
| 27 | la rama inactiva anota un fallo del par | `test_six_correct_attempts_of_a_pending_account_are_never_throttled` | T2 |
| 28 | `register_user` crea la cuenta activa | `test_a_valid_registration_creates_a_pending_account_and_answers_201`, `test_privileged_fields_ids_and_unknown_fields_are_ignored` y `test_registered_user_is_pending_until_the_staff_approves_it` | T1 |
| 29 | el registro del fallo incluye la excepción entera | `test_a_failing_backend_still_creates_the_account_and_logs_only_the_class` | T3 |
| 30 | una vista de función fuera del panel sin `CsrfEnforcedMixin` | `test_every_project_view_that_changes_state_has_the_explicit_csrf_check` | T4 |
| 31 | `session.ts` acepta cualquier 201 como pendiente | «un 201 con %s es failed invalid, sin preguntar quién soy» (los casos de otra forma) | T5 |
| 32 | `AppLink.tsx` intercepta también con modificador | «con %s lo deja al navegador: ni navega ni cancela el clic» (los casos con modificador y botón) | T6 |
| 33 | `LoginForm.tsx` pinta la rejilla sin mirar `showPhotos` | «sin showPhotos no hay ningún elemento de collage ni tesela: no se pide ninguna foto» (entrada y registro) | T9 |


## Aceptado como riesgo
- La cadena de clases del enlace subrayado se repite en la entrada y el registro, con variantes en los créditos y el pie.
- `authenticatedResult` y `markAuthenticated` conservan un parámetro `how` con un solo valor posible.
- `send_within` devuelve el hilo para que lo use un test, y `notify_pending_account` propaga ese valor sin que la vista lo use.
- Hay comentarios de más de una línea en `backends.py` y en `views.py`.
- El bloque de la clave de correo se repite en `development.py` y `production.py` (dos repeticiones, por debajo del umbral de tres).
- El `href` de cada entrada de `credits.json` no se comprueba como `https`; el fichero es propio y versionado.

## Cuentas de prueba
Cuatro cuentas creadas desde el formulario de registro de la base de desarrollo: `t27-pendiente@example.com`, `t27-inactiva@example.com` (para las capturas del aviso reescrito) y una tercera `t27-*@example.com` (su nombre consta en el informe de revisión del responsable), inactivas y sin aprobar, y `t27-approved@example.com`, aprobada por el responsable. Pueden borrarse desde el panel.
