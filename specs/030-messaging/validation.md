# Validación — 030-messaging
Rama: `feature/030-messaging` · Entorno: backend, base de datos y Redis en Docker Compose, frontend en el host (Vite de desarrollo, puerto 5173) y Chrome DevTools MCP con `emulate` de viewport.

Estado: **preparada**. T1 a T10 hechas. Las casillas marcadas «pendiente» se rellenan en la validación final, con dos cuentas aprobadas en contextos aislados del navegador. Las comprobadas durante las tareas T6 a T9 llevan la tarea y las capturas por nombre de fichero, que están en la carpeta de capturas del responsable y no en el repositorio.

Veredictos: **cumple**, **con límite** (parte del criterio que no se pudo probar como dice el RF, descrita en «Límites y desviaciones») y **pendiente** (sin probar todavía).

## Entorno
| Elemento | Estado |
|---|---|
| Vite de desarrollo | Puerto 5173. El proxy de `/ws` exige reiniciarlo tras cambiar `vite.config.ts` (T4). |
| Stack de Docker Compose | `backend` (API en 8000 y canal en 8001), `db` y `redis`. Solo `exec` para pytest, ruff y regenerar el contrato. |
| Base de datos de desarrollo | `messaging.0001_initial` aplicada con autorización expresa del responsable; la orden de vuelta atrás es `migrate messaging zero`. |
| Pruebas automáticas al cierre de T10 | Backend: `pytest` 5 498 pasadas y 58 omitidas; `ruff check` y `ruff format --check` limpios. Frontend: `vitest` 90 ficheros y 3 099 pruebas; `npm run build` correcto; `eslint` de los ficheros tocados limpio. |
| Auditorías y fijado | `check-pins.sh`, `pip-audit` y `npm audit`: pendiente de repetir al cerrar (ver «Límites y desviaciones», punto 2). |
| Dependencias nuevas | `channels`, `channels-redis`, `uvicorn` y `websockets` (Python), con lock y hashes, y la imagen `redis:8-alpine` por digest. Ninguna en npm. |

## Cómo se medirá
- **Dos cuentas aisladas:** dos contextos del navegador (`isolatedContext`), cada uno con su cuenta aprobada, y un tercero para el acceso ajeno.
- **Anchos:** 375 × 667, 1280 × 800 y 667 × 375 (la barra cambia), y 900 × 800 y 899 × 800 para el cambio de una a dos columnas.
- **Medidas:** `getBoundingClientRect` (controles de 44 px y no solapes), `scrollWidth` frente a `clientWidth` (sin desplazamiento horizontal), `document.activeElement` (foco) y la pestaña de red (canal y 429).
- **Teclado:** pulsaciones reales (`Tab`, `Shift+Tab`, Intro, Mayús+Intro, Escape), recorrido completo de «Contactar», bandeja y conversación sin ratón.
- **Caída del canal:** `initScript` que sustituye `WebSocket` y cierra con 1006; la reconexión real, al recargar Uvicorn tras guardar un `.py`.
- **Salida con el canal abierto:** salir en una pestaña, medir con `performance.now()` hasta el cierre del canal de la otra pestaña de la misma sesión (máximo 60 s, esperado hasta 30 s).
- **Simulados y anotados:** «9+» (la respuesta del contador sustituida en el cliente) y bien pausado o propietario inactivo (respuesta de la conversación sustituida), porque la interfaz no pausa bienes ni hay cuentas con diez conversaciones sin leer.
- **Capturas:** se guardan fuera del repositorio, en la carpeta de capturas del responsable, con el prefijo de la tarea o `val-` para la validación final.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 abrir o reabrir | pendiente | pytest (`test_services_open`, `test_api_open`, `test_concurrency`) y vitest (`contact.test.ts`, `returnAfterLogin.test.ts`). Capturado en T9: Contactar sin sesión, con sesión, reapertura, bien propio, 429 simulado y error de red con «Reintentar» (`t9-375-anon-ficha`, `t9-1280-ficha-con-sesion`, `t9-1280-201-conversacion-nueva`, `t9-375-reabrir-conversacion`, `t9-1280-bien-propio`, `t9-375-bien-propio`, `t9-667-bien-propio`, `t9-667-429-simulado`, `t9-375-error-red-reintentar-foco`, `t9-667-sin-conexion-simulado`, `t9-375-sesion-por-comprobar`). Falta: dos pestañas pulsando a la vez, y la vuelta a la ficha tras entrar con una cuenta real (límite 13). |
| RF-2 texto del mensaje | pendiente | pytest (`test_text`, `test_api_messages`, `test_leaks`) y vitest (`composer.test.ts`). Capturado en T8: etiquetas como texto, 2000 caracteres sin espacios sin desbordar, error de envío conservando el texto (`t8-375-html-como-texto`, `t8-1280-html-como-texto`, `t8-375-2000-sin-espacios`, `t8-375-error-envio`). Falta: doble clic en Enviar con dos cuentas. |
| RF-3 solo los participantes | pendiente | pytest (`test_api_privacy`, con la mutación (a)) y vitest (`messagingAccess.test.ts`, `route.test.ts`, `messaging.test.ts`). Capturado en T7 y T8: conversación inexistente o mal formada dice «no encontrada» (`t8-375-no-encontrada`, `t7-1280-id-no-valido`), y la entrada con vuelta. Falta: tercera cuenta en una conversación ajena real → 404. |
| RF-4 bandeja | pendiente | pytest (`test_selectors`, `test_inbox_selectors`, `test_api_conversations`) y vitest (`inboxState.test.ts`, `InboxView.test.ts`, `time.test.ts`). Capturado en T7: cargando, filas, no leídos, propietario, vacía simulada, error simulado, «Cargar más», paginada simulada, dos columnas (`t7-375-cargando`, `t7-375-filas`, `t7-375-no-leidos`, `t7-375-propietario`, `t7-375-vacia-simulada`, `t7-375-error-simulado`, `t7-375-cargar-mas-error`, `t7-375-paginada-simulada`, `t7-667-filas`, `t7-1280-dos-columnas`, `t7-900-dos-columnas`, `t7-375-foco`). |
| RF-5 historial | pendiente | pytest (`test_api_messages`, `test_selectors`) y vitest (`conversationState.test.ts`, `time.test.ts`). Capturado en T8: más de una página, separadores por día, «Ir al último mensaje», error de carga (`t8-375-paginacion-separadores`, `t8-375-ir-al-ultimo`, `t8-375-conversacion`, `t8-1280-conversacion`, `t8-375-error-de-carga`, `t8-900-dos-columnas`). |
| RF-6 leído | pendiente | pytest (`test_services_read`, `test_api_read`; mutación M4) y vitest (`conversationState.test.ts`). Falta en el navegador: leer en una pestaña baja la campana en las dos. |
| RF-7 campana | pendiente | pytest (`test_api_unread`) y vitest (`unread.test.ts`, `NotificationBell.test.ts`, `TopBar.test.ts`). Capturado en T6: 44 × 44 sin tapar logo ni avatar, con 1, sin insignia y «9+» simulado, foco visible (`t6-375-con-1`, `t6-1280-con-1`, `t6-375-sin-insignia`, `t6-375-foco-campana`, `t6-375-con-9mas-simulado`, `t6-1280-con-9mas-simulado`, `t6-667-con-9-simulado`). |
| RF-8 avisos en tiempo real | pendiente | pytest (`test_notifications`, `test_consumer`; mutación M5) y vitest (`realtimeClient.test.ts`, `noticeBus.test.ts`, `unread.test.ts`). Falta: dos cuentas aisladas; mensaje recibido sin recargar en la conversación, la bandeja y la campana. |
| RF-9 canal caído | pendiente | vitest (`reconnect.test.ts`, `realtimeClient.test.ts`, `channelLifecycle.test.ts`). Capturado en T6: franja «Reconectando…» (`t6-375-aviso-conexion`, `t6-1280-aviso-conexion`). Falta: caída simulada completa, reconexión tras recargar Uvicorn y mensaje llegado mientras tanto. |
| RF-10 estado del bien | pendiente | pytest (`test_rules`, `test_api_conversations`) y vitest (`conversationState.test.ts`, `ConversationView.test.ts`). Capturado en T8 con respuesta simulada: «Pausado» para el propietario y «No disponible» para el interesado (`t8-1280-pausado-propietario`, `t8-375-no-disponible-interesado`). |
| RF-11 límites | pendiente | pytest (`test_limits`, `test_concurrency`) y vitest (`composer.test.ts`, `messaging.test.ts`). Capturado en T8: 429 con el texto conservado (`t8-375-429`). Falta: ráfaga real de 21. |
| RF-12 acceso y origen | pendiente | pytest (`test_origin`, `test_consumer`, `test_session_resolver`, `test_registry`, `test_settings`; mutación (b)). Falta: salida con el canal abierto en 60 s como máximo y otro origen sin conexión. |
| RF-13 interfaz | pendiente | vitest (`messagingAccess.test.ts`, `composer.test.ts`, `ConversationView.test.ts`). Capturado por tarea a tres anchos (T6 a T9). Falta: recorrido final solo con teclado, y el contraste de la insignia de la campana (combinación nueva de colores existentes). |
| RF-14 privacidad | cumple | `LegalPages.test.ts` (sección tras la de los datos, con qué se guarda, quién lo ve, cuánto y para qué, y el marcador de pendiente; sin citar normas) y navegador en T10 a tres anchos: `h2` «Mensajes entre usuarios» entre «Qué datos tratamos y para qué» y «Cómo ejercer tus derechos», sin desplazamiento horizontal y consola sin errores (`t10-375-privacidad`, `t10-1280-privacidad`, `t10-667-privacidad`). Dos mutaciones sobre `PrivacyPage.tsx` (quitar el párrafo de uso y quitar el marcador) hacen caer el test. |

## Recorrido por ancho
«Capturada» indica que existe una captura de esa tarea a ese ancho en la carpeta de capturas del responsable; no sustituye a la comprobación final. Todo lo demás se rellena en la validación final con las capturas `val-<ancho>-…`.

| Paso | 375 × 667 | 1280 × 800 | 667 × 375 |
|---|---|---|---|
| Barra con campana, sin tapar logo ni avatar | capturada (T6) | capturada (T6) | pendiente |
| «Contactar» sin sesión → entrar → ficha | capturada (T9) | pendiente | pendiente |
| «Contactar» con sesión: primera conversación | pendiente | capturada (T9) | pendiente |
| Reabrir sin duplicar | capturada (T9) | pendiente | pendiente |
| Bien propio | capturada (T9) | capturada (T9) | capturada (T9) |
| Bandeja: filas, no leídos, vacía, error y «Cargar más» | capturada (T7) | capturada (T7, dos columnas) | capturada (T7, filas) |
| Conversación: historial, separadores y «Ir al último mensaje» | capturada (T8) | capturada (T8) | pendiente |
| Redactor siempre a la vista | capturada (T8) | capturada (T8) | capturada (T8, redactor creciendo) |
| Mensaje recibido sin recargar (dos cuentas) | pendiente | pendiente | pendiente |
| Campana baja al leer en otra pestaña | pendiente | pendiente | pendiente |
| «9+» (simulado) | capturada (T6) | capturada (T6) | capturada (T6) |
| Canal caído: franja y reconexión | capturada (T6, simulado) | capturada (T6, simulado) | pendiente |
| Bien pausado y no disponible (simulados) | capturada (T8) | capturada (T8) | pendiente |
| Ráfaga de 21 y 429 | capturada (T8, simulado) | pendiente | capturada (T9, simulado) |
| Tercera cuenta en conversación ajena → «no encontrada» | capturada (T8, id mal formado) | capturada (T7, id no válido) | pendiente |
| Salida con el canal abierto: cierre en 60 s | pendiente | pendiente | — |
| `/privacy` con la sección «Mensajes entre usuarios» | hecho (T10) | hecho (T10) | hecho (T10) |
| Sin desplazamiento horizontal | pendiente (medido en cada tarea) | pendiente (medido en cada tarea) | pendiente (medido en cada tarea) |

Cambio de columnas: 900 × 800 con dos columnas y la bandeja de 340 px, capturado en T7 y T8 (`t7-900-dos-columnas`, `t8-900-dos-columnas`); 899 × 800 con una columna, pendiente.

## Teclado
| Recorrido | Estado |
|---|---|
| Campana: Tab, foco visible, Intro lleva a `/messages` | capturado en T6 (`t6-375-foco-campana`) |
| Bandeja: Tab por las filas, foco en el título al llegar | capturado en T7 (`t7-375-foco`) |
| Conversación: foco en el título al abrir, Intro envía, Mayús+Intro salta de línea, foco en el `textarea` tras enviar | comprobado por tarea en T8; repetir en la validación final |
| «Contactar» y errores con «Reintentar», foco | capturado en T9 (`t9-375-error-red-reintentar-foco`) |
| Recorrido completo de punta a punta solo con teclado | pendiente |

## Consola
- T10: `/privacy` sin mensajes de error ni de aviso a los tres anchos. En T6 a T9, la consola de cada tarea: a repasar en la validación final.
- Validación final: pendiente.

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

## Límites y desviaciones
1. **Maqueta por mensaje.** La maqueta aprobada llegó por mensaje del responsable, no por fichero; se aplicó su descripción del plan con los estilos del repositorio.
2. **`pip-audit` de producción.** Da 9 avisos de Django 5.2.18 que ya existían antes de la 030: son los mismos con el lock de `HEAD`. Django no se sube en esta spec.
3. **Migración aplicada en desarrollo.** `messaging.0001_initial` se aplicó con `migrate` sobre la base de datos de desarrollo, con la autorización expresa del responsable, que solo cubría migraciones de `messaging` que crean tablas o índices.
4. **Licencia de Redis 8.** Es no permisiva (RSALv2, SSPLv1 o AGPLv3); la alternativa es Valkey. Anotado en `docs/security.md`.
5. **D-B: sin cierre inmediato al salir.** El canal se cierra en la siguiente revalidación, a los 30 s como máximo, y eso cumple los 60 s de RF-12. El cierre inmediato queda como mejora.
6. **Límite de lecturas aplicado tras el servicio.** Abrir una conversación o marcar como leído pueden aplicarse y responder 429; el reintento da 200.
7. **Amplificación de lecturas con ráfagas.** 19 mensajes seguidos dejaron 12 respuestas 429 de lectura en el receptor. El fallo es silencioso hasta el siguiente aviso, y el aviso eco de marcar como leído repite refrescos.
8. **Tope por dirección en desarrollo.** El tope de 20 conexiones por IP se comparte detrás del proxy de Vite.
9. **Sin tests de página ni de proveedor.** `/messages` y la conversación no tienen test de página ni de proveedor porque vitest corre sin DOM; se comprobaron en el navegador.
10. **Foco al título con `queueMicrotask`.** No se comprobó con un build de producción.
11. **Hueco de recarga.** Tras más de 30 cambios entre dos refrescos posteriores a «Cargar más» puede quedar un hueco hasta la siguiente recarga. Riesgo aceptado.
12. **Franja «Reconectando…» a 667 × 375.** Se vio una vez tras una recarga a 667 × 375; a comprobar.
13. **Entrada tras el login probada con respuesta simulada.** Las cuentas de prueba no tienen contraseña usable, así que la vuelta a la ficha tras entrar se probó con la respuesta de entrada simulada.
14. **Franja del interesado.** «Este bien no está disponible. Podéis seguir escribiéndoos.» es texto propio, no de la maqueta.
15. **La campana se actualiza por el aviso del canal al marcar leído.** No hay una segunda petición propia al marcar.
16. **`/login?next=…` y la barra final.** `/login?next=/login` deja una pantalla vacía a una persona ya autenticada, y `/login/?next=…` con barra final pierde el destino y va a `/map`.
17. **D-L: texto de la home.** Desviación del plan: la frase «ni se contacta con nadie» de `es.home.demo.intro` dejó de ser cierta y se cambió, junto con su test (`HomePage.test.ts`), en el commit de T9; el texto nuevo dice que los mensajes a los bienes de ejemplo no llegan a ningún propietario real (no promete que nadie pueda leerlos, porque `/privacy` reconoce el acceso técnico a la base de datos).
18. **`createReturnHandoff` obsoleto.** El plan lo nombra; D-P4 eligió `?next=`, y no existe.
19. **Variable de entorno de Compose sin valor por defecto.** Una variable así tumba el contenedor por la autorrecarga de `runserver` y Uvicorn; `REDIS_HOST` y `REDIS_PORT` llevan valor por defecto en Compose.
20. **Tramas de más de 1024 bytes.** Sin tests de trama de más de 1024 bytes: el corte lo hace Uvicorn y se comprueba en el navegador.
21. **Operación de las tareas.** Las tareas de T1 en adelante se hicieron con la sesión principal ejecutando `build`, `up` y `migrate`.
22. **`docs/security.md` recogido.** Los pendientes y los riesgos aceptados de la 030 están en la sección «Mensajería y canal en tiempo real (030)» de `docs/security.md`.
23. **Retención.** Los mensajes se conservan hasta que la 014 defina el borrado de cuenta; `/privacy` lo dice tal cual, sin plazo, y el texto sigue pendiente de revisión legal.

## Observaciones para revisar
- La sección de `/privacy` usa cinco párrafos (qué se guarda, quién lo ve, cuánto tiempo, uso exclusivo y el marcador) y no tres como decía el plan, para que cada hecho se lea por separado.
- El plan citaba el comportamiento de la 014 con «hasta la 014»; en `/privacy` se redactó sin citar specs: «El borrado de la cuenta aún no existe y sus reglas […] aún no están definidas».
