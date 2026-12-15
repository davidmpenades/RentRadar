# Validación — 032-account-deletion
Rama: `feature/032-account-deletion` · Entorno: backend, base de datos y Redis en Docker Compose, frontend en el host (Vite de desarrollo, puerto 5173) y Chrome DevTools MCP con `emulate` de viewport.

Estado: **en preparación** (T1 a T9 hechas; falta el recorrido en navegador y la petición real de punta a punta, que se anotan abajo).

Veredictos: **cumple**, **con límite** (parte del criterio que no se pudo probar como dice el RF, descrita en «Límites») y **defecto** (la prueba falla o muestra un comportamiento que el RF no admite).

## Entorno
| Elemento | Estado |
|---|---|
| Línea base antes de la spec | Backend 5 717 pasadas y 58 omitidas; vitest 94 ficheros y 3 258 pruebas. |
| Tras T9 | Backend 5 856 pasadas y 59 omitidas (la omitida nueva es la medición); vitest 94 ficheros y 3 278 pruebas; `ruff`, `eslint`, compilación y `api:check` en verde; `manage.py check` sin avisos. |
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
| RF-1 confirmación | por verificar en navegador | pytest (`test_admin_deletion`: correo, cifras con plural, aviso, recordatorio, botones, GET sin escribir, cuenta pendiente, ficha con y sin enlace; `test_deletion_summary`; `test_deletion_texts`). |
| RF-2 rechazos | cumple | pytest (`test_admin_deletion`: selección vacía, más de una, personal, superusuario, la propia, inexistente, no numérica, fuera de rango y segundo envío). |
| RF-3 borrado indivisible | cumple | pytest (`test_account_deletion`: todo lo de la cuenta borrado y lo ajeno intacto, un fallo forzado no cambia nada). |
| RF-4 ficheros | cumple | pytest (`test_account_deletion`: borrado con el registro ya confirmado y sin savepoints, un fallo cuenta uno y no deja clave ni ruta en el registro, uno ausente no cuenta, una transacción fallida no toca ficheros). Medición: 25 bienes con 250 fotos, 0,04 s. |
| RF-5 conversaciones | cumple | pytest (`test_detach_account`, `test_account_deletion`). |
| RF-6 «Cuenta eliminada» y «Bien eliminado» | por verificar en navegador | pytest (`test_detached_reads`, `test_api_detached`, `test_api_contract`) y vitest (`party.test`, `messaging.test`, `ConversationView.test`, `InboxView.test`). |
| RF-7 enviar a una conversación sin la otra parte | cumple | pytest (`test_detached_reads`: 404 uniforme de las dos partes, relectura bajo bloqueo, texto largo; navegador por verificar). |
| RF-8 entrada del historial | cumple | pytest (`test_account_deletion`: «User N», quién, hora, sin correo ni alias). |
| RF-9 `/privacy` | por verificar en navegador | vitest (`LegalPages.test`: textos nuevos, ausencia de los viejos, sin enlaces, pendiente al final). |

## Resumen por RNF
| RNF | Veredicto | Verificación |
|---|---|---|
| RNF-1 permisos | cumple | pytest (`test_admin_deletion` por cada fila de la tabla de permisos; `test_admin`: la acción y la página estándar siguen cerradas). |
| RNF-2 privacidad | cumple | pytest (`test_account_deletion`: ningún mensaje ni fila con el texto centinela, el alias y el texto no salen en ninguna respuesta de la superviviente; `test_api_detached`). Mutaciones M1, M2 y M2b. |
| RNF-3 guarda | cumple | pytest (`test_account_deletion`: un borrado directo sigue parado por `PROTECT`; `test_architecture`: tres escrituras en los bienes). |
| RNF-4 sesiones | cumple | pytest (`test_account_deletion`: la cookie antigua no autentica y la fila de sesión sigue). Cierre del canal: por verificar. |
| RNF-5 recurso ajeno | cumple | pytest (`test_detached_reads`: un tercero recibe el 404 uniforme en detalle, historial, envío y lectura, y un visitante 401). Mutación M6. |
| RNF-6 contrato | cumple | pytest (`test_api_contract`), vitest (`messaging.test`: forma anterior, alias con la cuenta eliminada y bien nulo con la otra parte viva o con el papel de propietario son inválidos) y `api:check`. |
| RNF-7 datos que quedan | cumple | `docs/security.md` y `docs/architecture.md` («Borrado de cuenta (032)»). |
| RNF-8 rendimiento | cumple | pytest (`test_deletion_summary`: cinco consultas con una cuenta vacía y con una grande; `test_detached_reads`: la bandeja no crece con las conversaciones). |

## Mutaciones
Cada una hace fallar algún test; después se restaura el fichero (hash igual al de antes) y la suite vuelve a pasar.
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
Por rellenar con el recorrido en navegador: `/privacy`, el panel (rechazos, confirmación, «No, volver», confirmar y entrada del historial), la bandeja y la conversación de la superviviente (con el bien eliminado y con el bien vivo), el cuadro de escribir sustituido, la pantalla abierta antes del borrado, el cierre del canal en menos de 60 s, la petición real de punta a punta con la cuenta superviviente y con un tercero, los ficheros del volumen y el borrado de `t31-a` con `t30-b` como superviviente.

## Límites
- Las cachés públicas (60 s la lista y la ficha, 300 s las fotos) pueden seguir enseñando un bien o una foto borrados.
- Abrir una conversación o subir una foto en la ventana del borrado puede dar un error del servidor, sin dejar datos a medias; el envío sí está cubierto con la relectura bajo bloqueo.
- Las cifras de la confirmación son las del momento y pueden cambiar antes de confirmar.
- El borrado no se puede deshacer y no hay copia del historial.
- El texto de `/privacy` sobre el borrado, la conservación y los plazos queda pendiente de revisión legal.
