# Validación — 030-messaging
Rama: `feature/030-messaging` · Entorno: backend, base de datos y Redis en Docker Compose, frontend en el host (Vite de desarrollo, puerto 5173) y Chrome DevTools MCP con `emulate` de viewport.

Estado: **validada con límites** (hasta que la CI pase `python-audit` en la PR; ver «Límites y desviaciones», punto 2). T1 a T10 hechas y validación final en navegador hecha con dos cuentas aprobadas en contextos aislados (más una segunda pestaña de la primera cuenta para la campana y la salida). La primera pasada encontró un defecto (D-1, el canal en tiempo real se cortaba cada pocos segundos), que está corregido y revalidado: ver «Defectos» y «Franja de conexión». Tras la primera vuelta de revisión se aplicaron las correcciones de «Vuelta 1 de revisión»; la ráfaga de 19 mensajes se repitió después en el navegador y dio 0 respuestas 429 de lectura en el receptor (límite 7). Las capturas de la validación final (`v-<ancho>-<estado>`), las de la revalidación (`w-<ancho>-<estado>`) y las de las tareas T6 a T10 se citan por nombre de fichero; están en la carpeta de capturas del responsable y no en el repositorio.

Veredictos: **cumple**, **con límite** (parte del criterio que no se pudo probar como dice el RF, descrita en «Límites y desviaciones») y **defecto** (la prueba falla o muestra un comportamiento que el RF no admite, descrito en «Defectos»; ninguno abierto al cierre).

## Entorno
| Elemento | Estado |
|---|---|
| Vite de desarrollo | Puerto 5173. El proxy de `/ws/` exige reiniciarlo tras cambiar `vite.config.ts` (T4). |
| Stack de Docker Compose | `backend` (API en 8000 y canal en 8001, Uvicorn 0.56 con `--ws websockets-sansio` y `--reload`), `db` y `redis`. Solo `exec` para pytest, ruff, regenerar el contrato y los guiones de comprobación del canal. |
| Base de datos de desarrollo | `messaging.0001_initial` aplicada con autorización expresa del responsable; la orden de vuelta atrás es `migrate messaging zero`. |
| Pruebas automáticas al cierre de las correcciones | Backend: `pytest` 5 542 pasadas y 58 omitidas (5 499 al cerrar T10 con la guarda de `redis`); `ruff check` y `ruff format --check` limpios. Frontend: `vitest` 91 ficheros y 3 124 pruebas; `npm run build`, `eslint` de los ficheros tocados y `npm run api:check` correctos. |
| Auditorías y fijado | `check-pins.sh`: 16 referencias fijadas. `tools/audit-python.sh` (el de la CI) tras subir Django a 5.2.20: producción y desarrollo sin vulnerabilidades. `npm audit`: 0 vulnerabilidades. |
| Dependencias nuevas | `channels`, `channels-redis`, `uvicorn` y `websockets` (Python), con lock y hashes, y la imagen `redis:8-alpine` por digest. Ninguna en npm. |

## Cómo se midió
- **Dos cuentas aisladas:** dos contextos del navegador (`isolatedContext`), `t30-a` (interesada) y `t30-b` (propietaria del bien «Prueba 030 patinete de t30-b»), cada una con su sesión fijada por el servidor de cookies de `localhost:9100`, y origen siempre `http://localhost:5173`. Una segunda pestaña del contexto de `t30-a` hace de «otra pestaña de la misma cuenta».
- **Anchos:** 375 × 667, 1280 × 800 y 667 × 375 (la barra cambia), 899 × 800 y 900 × 800 para el cambio de una a dos columnas, y 667 × 250 como teclado «virtual» simulado.
- **Medidas:** `getBoundingClientRect` (controles de 44 px y no solapes), `scrollWidth` frente a `clientWidth` (sin desplazamiento horizontal), `document.activeElement` y `:focus-visible` (foco), un envoltorio de `WebSocket` en la página (apertura, avisos y cierres con su código y la hora) y la pestaña de red.
- **Ráfaga real:** 19 envíos por `fetch` con la cookie y el token CSRF de la cuenta, más uno desde la interfaz como mensaje 21 de la ventana de 60 s. Los 20 primeros dan 201 y el 21 da 429.
- **Contraste:** razón de luminancia calculada con los colores computados de cada elemento.
- **Teclado:** pulsaciones reales (`Tab`, `Shift+Tab`, Intro).
- **Caída del canal:** el envoltorio de `WebSocket` sustituye los sockets nuevos por uno que se cierra con 1006 durante 28 s.
- **Salida con el canal abierto:** `POST /api/v1/auth/logout/` desde la segunda pestaña de la misma cuenta, con su cookie y `X-CSRFToken`, y relojes de las dos pestañas (mismo proceso del navegador).
- **Origen y tramas del canal:** guión de Python dentro del contenedor con la librería `websockets`, contra `ws://127.0.0.1:8001/ws/messaging/`.
- **Simulados y anotados:** «9+» (la respuesta del contador sustituida en el cliente, T6) y bien pausado o no disponible (la respuesta de la conversación sustituida en el cliente), porque la interfaz no pausa bienes ni hay cuentas con diez conversaciones sin leer.
- **Capturas:** se guardan fuera del repositorio, con el prefijo de la tarea o `v-` para la validación final.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 abrir o reabrir | con límite | pytest (`test_services_open`, `test_api_open`, `test_concurrency`) y vitest (`contact.test.ts`, `returnAfterLogin.test.ts`). Capturado en T9 (Contactar sin sesión, con sesión, reapertura, bien propio, 429 simulado, error de red con «Reintentar»). En la validación final: Contactar sin sesión lleva a `/login?next=` con la ficha a 667 × 375 y 1280 × 800 (`v-667-contactar-sin-sesion-login`, `v-1280-contactar-sin-sesion-login`); Contactar con sesión sobre un bien ya contactado abre la misma conversación y la bandeja sigue con 5 a 1280 × 800 y 667 × 375 (`v-1280-reabrir-sin-duplicar`, `v-667-reabrir-sin-duplicar`) y a 375 × 667 con el teclado (`v-375-teclado-1-contactar`, `v-375-teclado-2-conversacion`). Límite: dos pestañas pulsando a la vez y la vuelta a la ficha tras entrar con una cuenta real (13) no se probaron en el navegador; no se abrieron conversaciones nuevas por el tope de 10 al día. |
| RF-2 texto del mensaje | cumple | pytest (`test_text`, `test_api_messages`, `test_leaks`) y vitest (`composer.test.ts`). Capturado en T8: etiquetas como texto, 2000 caracteres sin espacios sin desbordar, error de envío conservando el texto. Validación final: doble clic real en «Enviar» a 667 × 375 deja un solo mensaje guardado (comprobado con la API de la propia cuenta). |
| RF-3 solo los participantes | cumple | pytest (`test_api_privacy`, con la mutación (a)) y vitest (`messagingAccess.test.ts`, `route.test.ts`, `messaging.test.ts`). Validación final: `t30-b` abre el identificador de una conversación de `t30-a` con un bien de demostración, que no es suya, y ve «Conversación no encontrada» (404) a los tres anchos, sin desplazamiento horizontal y con su bandeja solo con su conversación (`v-375-ajena-no-encontrada`, `v-1280-ajena-no-encontrada`, `v-667-ajena-no-encontrada`). |
| RF-4 bandeja | cumple | pytest (`test_selectors`, `test_inbox_selectors`, `test_api_conversations`) y vitest (`inboxState.test.ts`, `InboxView.test.ts`, `time.test.ts`). Capturado en T7 (cargando, filas, no leídos, propietario, vacía simulada, error simulado, «Cargar más», paginada simulada, dos columnas). Validación final: la fila se actualiza sin recargar al llegar un mensaje, a los tres anchos (`v-375-bandeja-recibido-y-campana`, `v-1280-bandeja-recibido-y-campana`, `v-667-bandeja-recibido-y-campana`). Vuelta 1: la bandeja solo lista conversaciones con mensajes (selector, API y contrato probados desde el lado del propietario y del interesado, con mutación); desaparece «Sin mensajes». |
| RF-5 historial | cumple | pytest (`test_api_messages`, `test_selectors`) y vitest (`conversationState.test.ts`, `time.test.ts`). Capturado en T8 (paginación, separadores, «Ir al último mensaje», error de carga). Validación final a 667 × 375: separador «Hoy» y botón «Ir al último mensaje» de 205 × 44 al llegar un mensaje con el historial desplazado arriba (`v-667-historial-ir-al-ultimo`). |
| RF-6 leído | cumple | pytest (`test_services_read`, `test_api_read`; mutación M4) y vitest (`conversationState.test.ts`, con `createReadMarker`: un mensaje que llega con la marca en vuelo se marca al terminar; mutación M10). Validación final: leer la conversación en una segunda pestaña de la misma cuenta baja la campana de la primera (de «1» a sin insignia) a los tres anchos, sin recargar (`v-375-campana-baja-otra-pestana`, `v-1280-campana-baja-otra-pestana`, `v-667-campana-baja-otra-pestana`). |
| RF-7 campana | cumple | pytest (`test_api_unread`) y vitest (`unread.test.ts`, `NotificationBell.test.ts`, `TopBar.test.ts`). Capturado en T6 (44 × 44, con 1, sin insignia y «9+» simulado, foco). Validación final: 44 × 44 a los tres anchos; a 667 × 375 el logo (16–60), la campana (555–599) y el avatar (607–651) no se solapan; la insignia es blanca sobre `rgb(179, 38, 30)` con texto de 11 px y peso 700: razón 6,54:1 (mínimo 4,5:1) (`v-375-insignia-contraste`). |
| RF-8 avisos en tiempo real | cumple | pytest (`test_notifications`, `test_consumer`; mutación M5) y vitest (`realtimeClient.test.ts`, `noticeBus.test.ts`, `unread.test.ts`, `refreshPolicy.test.ts`: ritmo de 3 s por conversación y filtro del eco de la marca propia; mutaciones M11 y M12). Validación final: con dos cuentas aisladas, el mensaje enviado por una aparece en la otra sin recargar en la conversación, en la bandeja y en la campana, a los tres anchos, en los dos sentidos (`v-375-conversacion-recibido`, `v-1280-conversacion-recibido`, `v-667-conversacion-recibido` y las de bandeja del RF-4). Esa primera pasada se hizo con el canal cortándose cada pocos segundos (D-1). Revalidación con el canal sano y los mismos pasos a los tres anchos: bandeja con la fila nueva y «1 sin leer», campana con «1 conversación con mensajes sin leer» y conversación con el mensaje, en los dos sentidos, sin recargar y sin franja (`w-375-bandeja-recibido-y-campana`, `w-1280-bandeja-recibido-y-campana`, `w-667-bandeja-recibido-y-campana`, `w-375-conversacion-recibido`, `w-1280-conversacion-recibido`, `w-667-conversacion-recibido`). |
| RF-9 canal caído | cumple | vitest (`reconnect.test.ts`, `realtimeClient.test.ts`, `channelLifecycle.test.ts`). Capturado en T6 (franja «Reconectando…»). Validación final y revalidación a 375 × 667: con el canal de mensajes cerrado y bloqueado 25 s, la franja «Reconectando… los mensajes nuevos pueden tardar» aparece; un mensaje enviado por la otra cuenta durante el bloqueo aparece al reconectar (por la recarga por REST) y la franja se retira en el mismo instante, con la bandeja a «1 sin leer» y la campana a 1 (`w-375-canal-caido-franja`, `w-375-canal-reconectado-mensaje-llegado`; antes `v-375-canal-caido-franja`, `v-375-canal-reconectado-mensaje-llegado`). Sigue siendo una caída simulada: la reconexión real tras reiniciar Uvicorn se probó en T6 y no se repitió. Con el canal sano no hay franja espontánea (ver «Franja de conexión»). |
| RF-10 estado del bien | con límite | pytest (`test_rules`, `test_api_conversations`) y vitest (`conversationState.test.ts`, `ConversationView.test.ts`). Con respuesta simulada (la interfaz no pausa bienes): «Pausado» para el propietario y «No disponible» con la franja «Este bien no está disponible. Podéis seguir escribiéndoos.» para el interesado, a 375 × 667 y 1280 × 800 en T8 y a 667 × 375 en la validación final (`t8-1280-pausado-propietario`, `t8-375-no-disponible-interesado`, `v-667-pausado-propietario-simulado`, `v-667-no-disponible-interesado-simulado`). |
| RF-11 límites | cumple | pytest (`test_limits`, `test_concurrency`) y vitest (`composer.test.ts`, `messaging.test.ts`). Validación final: ráfaga real, 20 envíos con 201 y el 21 con 429, con el texto conservado en el redactor, el aviso «Has enviado muchos mensajes seguidos. Espera un minuto.», el foco en el `textarea` y sin desplazamiento horizontal, a los tres anchos (`v-375-429-rafaga-real`, `v-1280-429-rafaga-real`, `v-667-429-rafaga-real`). Lecturas: pytest (`test_api_privacy`: el límite se gasta antes de la consulta y un 404 o un 400 no lo consumen; mutaciones M13 y M14). Ver el límite 7 sobre las lecturas del receptor. |
| RF-12 acceso y origen | con límite | pytest (`test_origin`, `test_consumer`, `test_session_resolver`, `test_registry`, `test_settings`; mutación (b)). Salida con el canal abierto y vivo: el servidor lo cierra con 4401 a los 8,1 s de la petición de salida, justo a los 30,0 s de abrirse (la revalidación), y la página pasa a `/login` con «La sesión ha caducado. Vuelve a entrar.» a los 8,1 s (ver «Salida con el canal abierto»). Origen ajeno sin conexión (4403), sin cookie (4401), una trama del cliente (4400) y una trama de más de 1024 bytes (1009, no 4400; ver «Origen y tramas del canal» y el límite 20) comprobados otra vez con el canal sano. Límites: solo hubo una sesión válida de `t30-a` para la revalidación, así que la medida de salida es una (en la primera pasada hubo dos, ambas por el corte D-1); la cuenta pendiente o inactiva queda cubierta por pytest (`test_an_inactive_account_gives_nothing` del resolutor de sesión, el cierre 4401 del consumidor cuando la sesión no vale y las pruebas de la API de abrir y enviar con propietario inactivo), sin cuenta nueva por no haber precedente en el repositorio. |
| RF-13 interfaz | cumple | vitest (`messagingAccess.test.ts`, `composer.test.ts`, `ConversationView.test.ts`). Capturado por tarea a tres anchos (T6 a T9). Validación final: recorrido completo solo con teclado a 375 × 667 con foco visible en cada paso (ver «Teclado»), contraste de la insignia y de la franja de conexión (ver RF-7 y «Franja de conexión»), sin desplazamiento horizontal en bandeja, conversación y ficha a los tres anchos y a 899 y 900, y redactor a la vista a 667 × 375 y a 667 × 250 (`v-667-teclado-virtual-667x250`). |
| RF-14 privacidad | cumple | `LegalPages.test.ts` (sección tras la de los datos, con qué se guarda, quién lo ve, cuánto y para qué, y el marcador de pendiente; sin citar normas) y navegador en T10 a tres anchos: `h2` «Mensajes entre usuarios» entre «Qué datos tratamos y para qué» y «Cómo ejercer tus derechos», sin desplazamiento horizontal y consola sin errores (`t10-375-privacidad`, `t10-1280-privacidad`, `t10-667-privacidad`). Dos mutaciones sobre `PrivacyPage.tsx` (quitar el párrafo de uso y quitar el marcador) hacen caer el test. |

## Recorrido por ancho
«Capturada (Tn)» indica una captura de la tarea; «hecho» indica una comprobación de la validación final con su captura `v-<ancho>-…`.

| Paso | 375 × 667 | 1280 × 800 | 667 × 375 |
|---|---|---|---|
| Barra con campana, sin tapar logo ni avatar | capturada (T6) | capturada (T6) | hecho (medido: 16–60, 555–599, 607–651; `v-667-reabrir-sin-duplicar`) |
| «Contactar» sin sesión → entrar → ficha | capturada (T9) | hecho (`v-1280-contactar-sin-sesion-login`) | hecho (`v-667-contactar-sin-sesion-login`) |
| «Contactar» con sesión: primera conversación | límite: no se abrió una nueva (tope de 10 al día); capturada en T9 | capturada (T9) | límite: igual |
| Reabrir sin duplicar | capturada (T9); hecho con teclado (`v-375-teclado-2-conversacion`) | hecho (`v-1280-reabrir-sin-duplicar`) | hecho (`v-667-reabrir-sin-duplicar`) |
| Bien propio | capturada (T9) | capturada (T9) | capturada (T9) |
| Bandeja: filas, no leídos, vacía, error y «Cargar más» | capturada (T7); hecho recibido en directo (`v-375-bandeja-recibido-y-campana`) | capturada (T7, dos columnas); hecho (`v-1280-bandeja-recibido-y-campana`) | capturada (T7, filas); hecho (`v-667-bandeja-recibido-y-campana`) |
| Conversación: historial, separadores y «Ir al último mensaje» | capturada (T8) | capturada (T8) | hecho (`v-667-historial-ir-al-ultimo`) |
| Redactor siempre a la vista | capturada (T8) | capturada (T8) | hecho, también a 667 × 250 (`v-667-teclado-virtual-667x250`) |
| Mensaje recibido sin recargar (dos cuentas) | hecho (`v-375-conversacion-recibido`) | hecho (`v-1280-conversacion-recibido`) | hecho (`v-667-conversacion-recibido`) |
| Campana baja al leer en otra pestaña | hecho (`v-375-campana-baja-otra-pestana`) | hecho (`v-1280-campana-baja-otra-pestana`) | hecho (`v-667-campana-baja-otra-pestana`) |
| «9+» (simulado) | capturada (T6) | capturada (T6) | capturada (T6) |
| Canal caído: franja y reconexión | hecho (`v-375-canal-caido-franja`, `v-375-canal-reconectado-mensaje-llegado`, `w-375-canal-caido-franja`, `w-375-canal-reconectado-mensaje-llegado`) | capturada (T6, simulado) | capturada (T6, simulado) |
| Bien pausado y no disponible (simulados) | capturada (T8) | capturada (T8) | hecho (`v-667-pausado-propietario-simulado`, `v-667-no-disponible-interesado-simulado`) |
| Ráfaga de 21 y 429 | hecho, ráfaga real (`v-375-429-rafaga-real`) | hecho, ráfaga real (`v-1280-429-rafaga-real`) | hecho, ráfaga real (`v-667-429-rafaga-real`) |
| Tercera cuenta en conversación ajena → «no encontrada» | hecho (`v-375-ajena-no-encontrada`) | hecho (`v-1280-ajena-no-encontrada`) | hecho (`v-667-ajena-no-encontrada`) |
| Salida con el canal abierto: cierre en 60 s | hecho en el recorrido de 375 × 667 (ver abajo) | — | — |
| `/privacy` con la sección «Mensajes entre usuarios» | hecho (T10) | hecho (T10) | hecho (T10) |
| Sin desplazamiento horizontal (bandeja, conversación y ficha) | hecho: 375/375 | hecho: 1280/1280 | hecho: 667/667 |

Fichas: `v-375-ficha-contactar`, `v-1280-ficha-contactar` y `v-667-ficha-contactar` (botón «Contactar» de 131 × 44).

Cambio de columnas: 899 × 800 con una columna (la conversación sin bandeja, con el botón «Volver a los mensajes») y 900 × 800 con dos columnas (bandeja de 339 px y redactor desde 352 px), sin desplazamiento horizontal en ninguno de los dos (`v-899-una-columna`, `v-900-dos-columnas`; antes `t7-900-dos-columnas` y `t8-900-dos-columnas`).

## Franja de conexión
- **Contraste:** `rgb(66, 75, 90)` sobre `rgb(232, 238, 255)`, 14 px: razón 7,59:1 (mínimo 4,5:1). Medido con los mismos estilos aplicados a un elemento de prueba, porque con el canal bueno no hay franja.
- **Recargas con el canal sano:** 3 recargas a 667 × 375, 3 a 375 × 667 y 2 a 1280 × 800, con la franja sondeada cada 50 ms durante 4 s: no sale en ningún caso. La franja no aparece en la carga. La franja «Reconectando…» vista una vez a 667 × 375 (límite 12) no era un defecto del ancho ni de la carga: era el corte D-1, que la hacía salir unos 0,4 s cada vez que el servidor cerraba el canal.
- **Revalidación tras corregir D-1:** con una página de cada cuenta abierta 90 s (más lo que llevaban abiertas antes), con la franja sondeada cada 250 ms y un envoltorio de `WebSocket` en la página: ningún cierre 1006, ninguna franja y los dos sockets de cada página abiertos (`readyState` 1; el de Vite y el del canal), sin peticiones nuevas en ese tiempo (`w-375-canal-estable-90s`). Con la franja a la vista por la caída simulada, el contraste y la posición (en el flujo bajo la barra, sin tapar logo ni avatar) cumplen.

## Salida con el canal abierto (RF-12, máximo 60 s)
Cuenta `t30-a`, con la salida pedida desde la segunda pestaña del mismo contexto aislado (`POST /api/v1/auth/logout/`, 204) y el canal de la primera pestaña abierto y vivo (envoltorio de `WebSocket` con la hora de apertura y de cierre, relojes de las dos pestañas).

| Medida | Cierre del canal | Reacción de la página |
|---|---|---|
| Revalidación (canal sano) | Socket abierto 22 s antes de la petición; el servidor lo cierra con 4401 a los 8,1 s de la petición, que son 30,0 s después de abrirse | A los 8,1 s: pantalla `/login` con «La sesión ha caducado. Vuelve a entrar.», sin errores en la consola |

El cierre cae justo en la primera revalidación de 30 s del consumidor tras abrirse el canal, así que el máximo esperado es de 30 s y la prueba cumple los 60 s de RF-12. Solo hubo una sesión válida de `t30-a` en el fichero de sesiones (las demás se consumieron en la primera pasada), así que no se repitió la medida; no se crearon cuentas ni sesiones por otras vías.

Primera pasada, con el canal cortándose cada pocos segundos por D-1: la página reaccionó a los 14,9 s y a los 1,8 s de la petición, siempre por el rechazo 4401 al reconectar y nunca por la revalidación.

## Origen y tramas del canal (RF-12)
Guión de Python en el contenedor, contra `ws://127.0.0.1:8001/ws/messaging/` con la sesión de `t30-a` (la clave no se imprime):

| Caso | Resultado |
|---|---|
| `Origin: http://evil.example` con cookie válida | Se acepta y se cierra con 4403 |
| `Origin: http://evil.example` sin cookie | 4403 |
| Sin `Origin`, con cookie válida | 4403 |
| `Origin: null`, con cookie válida | 4403 |
| `Origin: http://localhost:5174` (otro puerto), con cookie válida | 4403 |
| Origen permitido sin cookie | 4401 |
| Trama de texto corta del cliente | 4400 |
| Trama binaria corta del cliente | 4400 |
| Trama de texto de 1024 bytes | 4400 |
| Trama de texto de 1025 bytes | 1009 (mensaje demasiado grande) |
| Trama binaria de 1025 bytes | 1009 |
| Trama de texto de 70 000 bytes | 1009 |

Los mismos casos se repitieron con el canal corregido (con la sesión de `t30-b`) y dieron los mismos códigos.

Diferencia con el plan: una trama de más de 1024 bytes no se responde con 4400 sino con el 1009 que manda Uvicorn al superar `--ws-max-size 1024`, antes de que el consumidor la vea. El resultado de seguridad es el mismo (la conexión se cierra y nada se procesa) y el cliente de la aplicación nunca envía tramas; la desviación está en el límite 20. Un 1009 se trata en el cliente como una caída y reconecta con espera creciente; no es un problema con un cliente honrado.

## Teclado
| Recorrido | Estado |
|---|---|
| Campana: Tab, foco visible, Intro lleva a `/messages` | capturado en T6 (`t6-375-foco-campana`); repetido al final del recorrido completo |
| Bandeja: Tab por las filas, foco en el título al llegar | capturado en T7 (`t7-375-foco`); repetido: al llegar a `/messages` el foco cae en el `h1` «Mensajes» |
| Conversación: foco en el título al abrir, Intro envía, foco en el `textarea` tras enviar | hecho en el recorrido completo; Mayús+Intro, comprobado por tarea en T8 |
| «Contactar» y errores con «Reintentar», foco | capturado en T9 (`t9-375-error-red-reintentar-foco`) |
| **Recorrido completo solo con teclado a 375 × 667: ficha → Contactar → conversación → escribir → enviar → bandeja → campana** | **cumple.** Desde la ficha (foco en la sección «Ficha del bien»): Tab, Tab → «Contactar» (contorno de 2 px, `:focus-visible`), Intro → conversación con el foco en el título «Propietario» (`h2`); Tab → «Historial de mensajes» (región con contorno); Tab → `textarea`, escribir «val 375 teclado»; Intro → mensaje enviado, el `textarea` vacío y con el foco; Mayús+Tab dos veces → «Volver a los mensajes» (foco visible), Intro → bandeja con el foco en el `h1` «Mensajes»; Mayús+Tab dos veces → campana «Mensajes» (contorno de 2 px). Sin tocar el ratón y sin desplazamiento horizontal en ningún paso. Capturas: `v-375-teclado-1-contactar`, `v-375-teclado-2-conversacion`, `v-375-teclado-3-escribir`, `v-375-teclado-4-enviado`, `v-375-teclado-5-volver`, `v-375-teclado-6-campana` |

## Consola
- T10: `/privacy` sin mensajes de error ni de aviso a los tres anchos.
- Validación final: sin errores propios (ningún error de JavaScript ni excepción no capturada) en todo el recorrido. Mensajes de red esperados por las pruebas: 404 al abrir la conversación ajena (dos por carga), 429 de la ráfaga (uno por el envío 21 y varios de lectura en el receptor, ver el límite 7), 401 tras la salida con el canal abierto. Avisos de MapLibre sobre filtros del estilo del mapa (`highway-shield-non-us`, `highway-shield-us-interstate`) en la ficha, que no son del código de la aplicación. Los cortes del canal de la primera pasada (D-1) no escribían nada en la consola.
- Revalidación tras D-1: consola de las páginas de las dos cuentas sin errores ni avisos propios.

## Pruebas de mecanismo
Hechas con el procedimiento del plan, sobre una copia fuera del repositorio, con las huellas del fichero antes y después y la suite de la app completa. Cada una hace fallar algún test.

| # | Mutación | RF | Estado |
|---|---|---|---|
| (a) | `participant_condition` devuelve `Q()` | RF-3 | hecha en T3 |
| (b) | `origin_allowed` devuelve siempre `True` | RF-12 | hecha en T4 |
| M3 | el reloj se lee antes del bloqueo | RF-11 | hecha en T2 |
| M4 | marcar leído sin `.exclude(sender_id=…)` | RF-6 | hecha en T2 |
| M5 | el aviso añade `text` | RF-8 | hecha en T4 |
| M6 | `z.object` en lugar de `z.strictObject` en `Message` | validación de respuestas (RF-3, RF-4, RF-5) | hecha en T5 |
| M7 | sin la comprobación de `//` en el destino de vuelta | RF-1, RF-3 | hecha en T5 |
| M8 | `/privacy` sin el párrafo de uso de los mensajes | RF-14 | hecha en T10 |
| M9 | `/privacy` sin el marcador de pendiente en la sección | RF-14 | hecha en T10 |
| M10 | `createReadMarker` sin el relanzamiento de lo que llega en vuelo | RF-6 | hecha en la vuelta 1 (caen 3 tests) |
| M11 | el ritmo no programa la petición final de la ventana | RF-8 | hecha en la vuelta 1 |
| M12 | el filtro del eco no se consume, o ignora el contador | RF-8 | hecha en la vuelta 1 (caen 2 tests) |
| M13 | el límite de lecturas se gasta después de la consulta pesada | RF-11 | hecha en la vuelta 1 |
| M14 | el límite de lecturas se gasta antes de comprobar el participante, o sin comprobar `up_to` | RF-11, RF-3 | hecha en la vuelta 1 (caen 11 y 4 tests) |
| M15 | la bandeja sin el filtro de «al menos un mensaje», o sin filtro alguno | RF-4 | hecha en la vuelta 1 (caen 8 y 9 tests) |
| M16 | el resolutor de sesión del canal sin los hashes de reserva, con reserva que acepta todo, o rotando la clave | RF-12 | hecha en la vuelta 1 (cae un test por mutación) |
| M17 | `--ws-max-size` distinto de 1024 en `dev-start.sh` | RF-12 | hecha en la vuelta 1 |
| M18 | `@sensitive_variables` de la vista de envío con otro argumento | privacidad (RF-2) | hecha en la vuelta 1 |
| M19 | el esquema de la bandeja vuelve a admitir `last_message` nulo | RF-4 | hecha en la vuelta 1 |
| M20 | `inboxWanted` sin mirar la disposición | RF-4, RF-8 | hecha en la vuelta 1 |

## Defectos
Ninguno abierto.

1. **D-1 (corregido): el servidor cortaba el canal en tiempo real a los pocos segundos.** Sin ninguna acción, cada conexión a `/ws/messaging/` se cerraba con 1006 (sin trama de cierre) entre 5 y 15 s después de abrirse, y el cliente reconectaba; con la espera exponencial del cliente (el intento solo se reinicia tras 10 s abierto) la franja «Reconectando…» salía cada vez. Afectaba a RF-8, RF-9 y RF-12.
   - **Cómo se vio:** un guión dentro del contenedor que abría `ws://127.0.0.1:8001/ws/messaging/` con `Origin: http://localhost:5173` y la cookie de una cuenta aprobada, sin enviar nada, recibía el cierre 1006 a los 5,0 s (seis veces seguidas con una sola conexión y el navegador cerrado) y, con las dos cuentas del navegador conectadas, entre 5 y 20 s (la mayoría a 14–15 s). En el navegador, un envoltorio de `WebSocket` registraba `close 1006` y un socket nuevo de forma repetida.
   - **Qué se descartó:** el proxy de Vite (se reproducía contra el puerto 8001 directo), un reinicio por `--reload`, los códigos del consumidor (llegan con trama de cierre) y el tope de conexiones. La opción `--timeout-keep-alive` de Uvicorn, que parecía una pista por coincidir con los 5 s, tampoco era la causa.
   - **Causa real:** `redis` 8.2.0, una dependencia sin acotar de `channels-redis`, cuya lectura bloqueante vencía a los 5 s y cortaba el consumidor del canal. Se fijó `redis<8` (7.4.1) en el lock, se reconstruyó la imagen y se recreó el backend (commit de corrección de redis).
   - **Revalidación:** el canal real queda abierto más de 90 s sin cortes ni franja, y las pruebas de RF-8, RF-9 y RF-12 se repitieron con el canal sano (ver «Franja de conexión», «Salida con el canal abierto» y el resumen por RF).

## Vuelta 1 de revisión
Correcciones aprobadas por el responsable tras `/sdd-validate`, cada una en su commit:
- **Marca de leído** que se relanza al terminar la anterior si llegó otro mensaje (RF-6).
- **Lecturas del canal** (cambio de requisito aprobado): refrescos agrupados (como máximo uno por conversación cada 3 s), eco de la marca propia ignorado, contador del POST de leído aplicado a la campana, bandeja cargada solo si se ve; en el servidor, el límite de lecturas se gasta antes de la consulta y un 404 o un 400 no lo consumen (RF-8, RF-11).
- **Bandeja** solo con conversaciones con mensajes (cambio de requisito aprobado, RF-4); `last_message` no es nulo en el contrato de la bandeja.
- **Django 5.2.20** (commit aparte de dependencias): cierra los 9 avisos de `pip-audit`; solo cambian los requisitos y el lock.
- **Sesión del canal** acepta los hashes de `SECRET_KEY_FALLBACKS` sin escribir; **`@sensitive_variables()`** sin argumentos en la vista y el servicio de envío; test de `--ws-max-size 1024`; sin aserciones de clases CSS ni tamaños en los tests; proxy de Vite en `/ws/`; cierre 1011 documentado; enlace a la incidencia de `redis` 8 con `channels-redis` en `requirements.in`.

## Límites y desviaciones
1. **Maqueta por mensaje.** La maqueta aprobada llegó por mensaje del responsable, no por fichero; se aplicó su descripción del plan con los estilos del repositorio.
2. **`pip-audit` y la CI.** Los 9 avisos de Django 5.2.18 existían antes de la 030 y se cerraron subiendo Django a 5.2.20 en un commit aparte de esta rama (solo requisitos y lock); `tools/audit-python.sh` da 0 avisos en producción y en desarrollo con `pip-audit` 2.10.1 instalado desde el lock de la herramienta. La spec queda «validada con límites» hasta que el trabajo `python-audit` de la CI lo repita en la PR. El lock de Django 5.2.20 lleva solo el hash de la rueda, porque el lock exige solo binarios (`--only-binary`); la imagen se construyó con `--require-hashes` sin problema.
3. **Migración aplicada en desarrollo.** `messaging.0001_initial` se aplicó con `migrate` sobre la base de datos de desarrollo, con la autorización expresa del responsable, que solo cubría migraciones de `messaging` que crean tablas o índices.
4. **Licencia de Redis 8.** Es no permisiva (RSALv2, SSPLv1 o AGPLv3); la alternativa es Valkey. Anotado en `docs/security.md`.
5. **D-B: sin cierre inmediato al salir.** El canal se cierra en la siguiente revalidación, a los 30 s como máximo, y eso cumple los 60 s de RF-12. El cierre inmediato queda como mejora. En la primera pasada el cierre llegó antes por D-1; con el canal corregido llegó a los 30,0 s de abrirse el canal (8,1 s después de la petición de salida), dentro de lo esperado.
6. **Abrir una conversación gasta el límite de lecturas tras el servicio.** Las demás lecturas lo gastan antes de la consulta pesada; abrir lo hace después de crear o reabrir, antes de leer el detalle, y puede aplicarse y responder 429 (el reintento da 200 y no repite el cambio).
7. **Lecturas con ráfagas: medida tras la vuelta 1, 0 respuestas 429 de lectura.** Antes de la vuelta 1, 19 mensajes seguidos dejaron 12 respuestas 429 de lectura en el receptor. Tras ella (el servidor gasta el límite antes de la consulta y el cliente agrupa los refrescos) se repitió la medida en el navegador con dos cuentas en contextos aislados y 19 envíos por `fetch` de la cuenta emisora, todos con 201, en dos casos: con la conversación abierta en el receptor, 0 respuestas 429 de lectura (además de la carga, dos refrescos de mensajes y dos de la bandeja y el contador, con sus marcas de leído en 200, y la campana y el contador en 0 al final); con la bandeja visible en el receptor, 0 respuestas 429 de lectura (además de la carga, dos refrescos de la bandeja y del contador, sin peticiones a la conversación) y sin errores en la consola. Se cumple el objetivo de 0. Medida original: El fallo es silencioso hasta el siguiente aviso, y el aviso eco de marcar como leído repite refrescos. Confirmado en la validación final: en una ráfaga de 20 mensajes la conversación del receptor quedó atrasada (su lista mostraba hasta el mensaje 14 de 19) y, en una carga posterior, la bandeja de la otra cuenta mostró «Demasiadas peticiones seguidas. Espera un momento y vuelve a intentarlo.» con «Reintentar» hasta pasar la ventana.
8. **Tope por dirección en desarrollo.** El tope de 20 conexiones por IP se comparte detrás del proxy de Vite.
9. **Sin tests de página ni de proveedor.** `/messages` y la conversación no tienen test de página ni de proveedor porque vitest corre sin DOM; se comprobaron en el navegador.
10. **Foco al título con `queueMicrotask`.** No se comprobó con un build de producción.
11. **Hueco de recarga.** Tras más de 30 cambios entre dos refrescos posteriores a «Cargar más» puede quedar un hueco hasta la siguiente recarga. Riesgo aceptado.
12. **Franja «Reconectando…» a 667 × 375.** Explicada y resuelta: la causa era el corte D-1 del canal, no el ancho ni la carga; con el canal corregido no sale en 8 recargas a los tres anchos ni en 90 s de página abierta (ver «Franja de conexión»).
13. **Entrada tras el login probada con respuesta simulada.** Las cuentas de prueba no tienen contraseña usable, así que la vuelta a la ficha tras entrar se probó con la respuesta de entrada simulada.
14. **Franja del interesado.** «Este bien no está disponible. Podéis seguir escribiéndoos.» es texto propio, no de la maqueta.
15. **La campana usa el contador que devuelve la marca de leído.** El aviso que el servidor devuelve a quien marca se ignora una sola vez, si trae el mismo contador. Si llegara un mensaje nuevo en una conversación que ya contaba como no leída y el contador no cambiara dentro de los 5 s del eco, ese aviso se confundiría con el eco y el refresco se perdería hasta el siguiente aviso, la reconexión o abrir la conversación. El eco se registra al llegar la respuesta de la marca: si el aviso llegara antes, solo cuesta un refresco; y si la marca no cambia nada y no hay aviso, la espera de 5 s podría tragarse un aviso real con el mismo contador. Además, la bandeja pone a 0 los no leídos de la fila al marcar aunque el contador devuelto indique que llegó otro mensaje durante la marca; se corrige con el siguiente refresco.
16. **`/login?next=…` y la barra final.** `/login?next=/login` deja una pantalla vacía a una persona ya autenticada, y `/login/?next=…` con barra final pierde el destino y va a `/map`.
17. **D-L: texto de la home.** Desviación del plan: la frase «ni se contacta con nadie» de `es.home.demo.intro` dejó de ser cierta y se cambió, junto con su test (`HomePage.test.ts`), en el commit de T9; el texto nuevo dice que los mensajes a los bienes de ejemplo no llegan a ningún propietario real (no promete que nadie pueda leerlos, porque `/privacy` reconoce el acceso técnico a la base de datos).
18. **`createReturnHandoff` obsoleto.** El plan lo nombra; D-P4 eligió `?next=`, y no existe.
19. **Variable de entorno de Compose sin valor por defecto.** Una variable así tumba el contenedor por la autorrecarga de `runserver` y Uvicorn; `REDIS_HOST` y `REDIS_PORT` llevan valor por defecto en Compose.
20. **Tramas de más de 1024 bytes.** Sin tests de trama de más de 1024 bytes: el corte lo hace Uvicorn. Comprobado con un guión, también con el canal corregido: el cierre es 1009 (no 4400) para 1025 y 70 000 bytes, de texto o binarias; 1024 bytes exactos llegan al consumidor y dan 4400, igual que las tramas cortas.
21. **Operación de las tareas.** Las tareas de T1 en adelante se hicieron con la sesión principal ejecutando `build`, `up` y `migrate`.
22. **`docs/security.md` recogido.** Los pendientes y los riesgos aceptados de la 030 están en la sección «Mensajería y canal en tiempo real (030)» de `docs/security.md`.
23. **Retención.** Los mensajes se conservan hasta que la 014 defina el borrado de cuenta; `/privacy` lo dice tal cual, sin plazo, y el texto sigue pendiente de revisión legal.
24. **Cuenta pendiente o inactiva sin prueba en navegador.** Se cubre con pytest; no se creó una cuenta de prueba nueva para esta validación.
25. **Altura útil a 667 × 375 y 667 × 250.** Con la franja de conexión o la del bien no disponible, el historial queda con poca altura (unos 118 px de 375 con las dos franjas, 32 px a 667 × 250); el redactor sigue a la vista y a 44 px o más. No se tocó el diseño.
26. **Una sola medida de salida con el canal vivo.** El fichero de sesiones de `t30-a` solo tenía una sesión válida tras la primera pasada (las otras tres se consumieron con las salidas y la reautenticación), así que la revalidación de 30 s se midió una vez (8,1 s tras la petición, 30,0 s tras abrirse el canal).
27. **Dependencia `redis` acotada a menos de 8.** `redis` queda fijada por debajo de la 8 (7.4.1 en el lock) por una incompatibilidad con la espera bloqueante de `channels-redis` 4.3.0: con `redis` 8.2.0 la lectura bloqueante vencía a los 5 s y cortaba el canal (D-1). Una prueba de guarda en `config/tests` vigila la cota. `pip-audit` no se repitió tras ese cambio de lock.
28. **Ficheros fuera de la tabla del plan.** Añadidos durante la implementación y no previstos en el plan: `frontend/src/messaging/ConversationPane.tsx`, `AssetThumbnail.tsx`, `useConversation.ts`, `useMessageScroll.ts`, `noticeBus.ts` y `channelLifecycle.ts`; `backend/config/tests/test_dependency_guards.py` y `backend/apps/messaging/tests/communicator.py`. En la vuelta 1 se añadieron además `frontend/src/messaging/refreshPolicy.ts` y `backend/config/tests/test_dev_start.py`.
29. **No se corrige en esta spec (decisión del responsable).** Repeticiones de código de seguridad ya revisado (el bloque de traducción de errores del dominio en las vistas y `reportUnlessAborted` en el cliente), `maxLength` del redactor contado en unidades UTF-16 frente a los puntos de código de la spec, las dos ramas casi iguales de `MessagesPage` en `AppShell`, la doble consulta de participante al enviar, `api_error_of` con el error desconocido tratado como `message_invalid`, el orden de `@sensitive_variables` bajo `@extend_schema` y `sender_lock_key` con identificadores de usuario de 2^31 o más.
30. **Pendiente de la 011.** Repetir `--ws-max-size 1024` y los demás límites de trama en el servidor ASGI de producción, una caché dedicada para el contador de lecturas (hoy `default`, `LocMemCache` con 300 entradas en desarrollo) y un tope a las conexiones sin autenticar en el borde. Anotado en `docs/security.md`.
31. **Segunda vuelta de seguridad.** Sin bloqueantes. Quedan como riesgo aceptado: con el límite de lecturas agotado siguen alcanzables las consultas ligeras por clave (participante, `up_to`, cursor) y la lectura del cuerpo, porque un 404 o un 400 no gastan límite; el ritmo de 3 s es por pestaña, así que con varias pestañas, o con la campana, la bandeja y una conversación a la vez, el total puede superar 120 por minuto; y `ConversationView.get` no comprueba que el detalle exista tras comprobar el participante (casi inalcanzable, el modelo protege el borrado).

## Observaciones para revisar
- La sección de `/privacy` usa cinco párrafos (qué se guarda, quién lo ve, cuánto tiempo, uso exclusivo y el marcador) y no tres como decía el plan, para que cada hecho se lea por separado.
- El plan citaba el comportamiento de la 014 con «hasta la 014»; en `/privacy` se redactó sin citar specs: «El borrado de la cuenta aún no existe y sus reglas […] aún no están definidas».
