# Tareas 032 — Borrado de cuenta desde el panel de administración
Plan: specs/032-account-deletion/plan.md · Spec: specs/032-account-deletion/spec.md (aprobada)

Reglas para todas las tareas:
- Cada tarea termina con los tests de su capa en verde, un commit y `git log --oneline -3`. En el backend, `pytest` y `ruff`; en el frontend, `npx vitest run`, `npm run build` y `npx eslint` de los ficheros tocados.
- La casilla se marca en el commit de su tarea.
- Los tests van solo donde un fallo no se ve en el navegador: nada de clases CSS ni de tamaños. Los tests se escriben primero y deben fallar por la razón esperada.
- Contrato, tipos generados y esquemas Zod cambian en el mismo commit que su backend (`npm run api:check` a 0).
- Las mutaciones siguen el procedimiento de la 030: una cada vez, sobre copia fuera del repositorio, con `sha256` del test y del fichero mutado antes y después, la suite de la app tras cada una y restauración comprobada. Se anotan para `validation.md`.
- `migrate` sobre la BD de desarrollo solo para `messaging 0002_conversation_nullable_keys`, autorizado por el responsable y solo si `sqlmigrate` muestra únicamente los tres `DROP NOT NULL`; antes se anota la vuelta atrás (borrar las conversaciones con alguna clave nula y `migrate messaging 0001`). Cualquier otra migración que altere algo existente: se para. Sobre la base de datos nunca `up`, `rm`, `down`, recrear ni `--volumes`.
- Si una tarea necesita un fichero que no está en el plan, se para y se avisa.

- [x] **T1. Las tres claves de la conversación admiten nulo.** RF-3, RF-5
  - Commit: `feat(messaging): let conversation keys become null`
  - Toca migraciones y datos personales.
  - Requiere:
    - `makemigrations messaging --name conversation_nullable_keys` con `DB_HOST=db-inexistente.invalid`, reescrita a mano porque su SQL recrea las claves foráneas: `RunSQL` con tres `DROP NOT NULL`, el estado en `state_operations` y el `RunPython` de la vuelta;
    - el SQL revisado con `sqlmigrate messaging 0002` sobre la BD de test;
    - tras el commit y con el SQL correcto, `migrate messaging 0002_conversation_nullable_keys` sobre la BD de desarrollo, anotando antes la vuelta atrás.
  - Hecho cuando:
    - `asset`, `interested` y `owner` admiten nulo y siguen en `PROTECT`;
    - `sqlmigrate` muestra solo los tres `DROP NOT NULL`;
    - un test crea una conversación con una clave nula y cumple la unicidad y la restricción «no uno mismo»; los tests de `PROTECT` siguen en verde;
    - un test de la migración recorre la vuelta atrás con una conversación desligada y una intacta;
    - `test_migrations.py` sin cambios pendientes; pytest y ruff en verde.

- [ ] **T2. Lecturas y envío con claves nulas.** RF-6, RF-7, RNF-5, RNF-8
  - Commit: `feat(messaging): serve conversations whose other party is gone`
  - Toca seguridad (recurso ajeno) y privacidad.
  - Hecho cuando:
    - `other_party_gone` es una regla pura; `interested_id` y `owner_id` salen en las filas de la bandeja y del detalle;
    - la bandeja y el detalle con las claves y el bien nulos devuelven filas (uniones opcionales comprobadas) con el mismo número de consultas;
    - el envío de la superviviente da el 404 uniforme byte a byte, no guarda nada y no avisa; la relectura bajo bloqueo va tras el bloqueo de la cuenta;
    - el tercero recibe el mismo 404 al leer, listar mensajes, marcar como leído y escribir; «Contactar» sobre un bien borrado y un cursor viejo dan sus respuestas de siempre;
    - `mark_read`, `listMessages` y el contador siguen funcionando para la superviviente;
    - mutación M6 hecha y anotada; pytest y ruff en verde.

- [ ] **T3. Contrato y pantalla de la superviviente.** RF-6, RF-7, RNF-2, RNF-6
  - Commit: `feat(messaging): show a deleted party and a deleted asset`
  - Toca contrato de la API, privacidad e interfaz.
  - Hecho cuando:
    - `other_party_deleted` (obligatorio) y `asset` que admite nulo salen en los serializers; `other_display_name` se fuerza a nulo con la otra parte eliminada;
    - `backend/openapi.json`, `schema.gen.ts` y los esquemas Zod estrictos cambian juntos; `api:check`, los tests de contrato y vitest, en verde;
    - el cliente trata como inválida la forma anterior, un alias con la otra parte eliminada y un bien nulo con la otra parte viva o con el papel de propietario;
    - bandeja y cabecera muestran «Cuenta eliminada» sin papel, y «Bien eliminado» con la imagen de «Otros» y sin enlace; el sustituto del cuadro de escribir ocupa su sitio y no se pinta la franja de pausa;
    - textos nuevos en `i18n/es.ts`; build y eslint de los ficheros tocados en verde;
    - mutaciones M2 y M2b hechas y anotadas.

- [ ] **T4. Pieza de la mensajería del borrado.** RF-5, RNF-2
  - Commit: `feat(messaging): detach a deleted account from its conversations`
  - Toca privacidad.
  - Hecho cuando:
    - `lock_account` es pública; `detach_account` borra los mensajes de la cuenta, borra las conversaciones que se quedan sin mensajes, deja a nulo las claves de las que se conservan (y el bien si la cuenta era la propietaria) y fija `last_message_at` en el último mensaje que queda;
    - la superviviente conserva solo sus mensajes; los no leídos no cuentan los borrados; dos conversaciones del mismo par se conservan; borrar después a la superviviente borra la conversación; no se publica ningún aviso;
    - mutaciones M1 y M3 hechas y anotadas; pytest y ruff en verde.

- [ ] **T5. Servicio de borrado de cuenta.** RF-3, RF-4, RF-8, RNF-2, RNF-3, RNF-4
  - Commit: `feat(users): delete an account with its assets, photos and messages`
  - Toca seguridad, privacidad y datos personales.
  - Hecho cuando:
    - `delete_account` borra en una transacción duradera y en orden explícito, deja la entrada del historial («User N», quién, hora, sin correo ni alias) y devuelve cuántos ficheros no se pudieron borrar tras confirmar;
    - una cuenta de personal o inexistente no se borra; un fallo forzado no borra ni anula nada y no deja entrada ni toca ficheros;
    - los ficheros se borran tras confirmar, con el registro ya borrado; un fallo se cuenta y se registra sin rutas ni claves; un fichero ausente no cuenta;
    - la cookie antigua no autentica y la fila de sesión sigue; `test_architecture` tiene tres escrituras;
    - `PROTECT` sigue parando un borrado directo; la medición opcional (25 bienes × 10 fotos) ejecutada y su tiempo anotado;
    - mutaciones M4 y M5 (servicio) hechas y anotadas; pytest y ruff en verde.

- [ ] **T6. Cifras de la confirmación y textos del panel.** RF-1, RF-2, RF-4, RNF-8
  - Commit: `feat(users): count what an account deletion removes`
  - Hecho cuando:
    - `deletion_summary` cuenta bienes, fotos, mensajes y conversaciones borradas y conservadas, sin escribir, en un número fijo de consultas con una cuenta vacía y con una grande;
    - los textos del panel y los plurales con 0, 1 y 2 (incluida la concordancia de «se conserva(n)» y «se queda(n)») están en un módulo puro con test;
    - pytest y ruff en verde.

- [ ] **T7. Acción del panel.** RF-1, RF-2, RF-8, RNF-1, RNF-3
  - Commit: `feat(users): delete an account from the admin panel`
  - Toca seguridad.
  - Hecho cuando:
    - la acción propia y la URL propia solo existen para un superusuario activo; la acción y la página estándar de borrado dan 403 a todos; hay un test por fila de la tabla de permisos;
    - selección vacía, más de una, cuenta de personal, la propia, inexistente, no numérica y fuera de rango dan su mensaje exacto sin borrar nada ni error del servidor; un segundo envío recibe «La cuenta ya no existe.»;
    - el GET de la confirmación no borra nada y lleva correo, cifras con su plural, aviso y recordatorio; la ficha ofrece el enlace solo cuando procede;
    - el panel delega en el servicio y traduce sus resultados a los mensajes de la spec;
    - los dos tests de «sin borrado» renombrados y ampliados; `manage.py check` sin avisos;
    - mutación M5 (panel) hecha y anotada; pytest y ruff en verde.

- [ ] **T8. `/privacy`.** RF-9
  - Commit: `feat(legal): explain account deletion in the privacy page`
  - Toca privacidad.
  - Hecho cuando:
    - «Mensajes entre usuarios» lleva el texto de conservación nuevo y ya no contiene «sin límite de tiempo» ni «aún no existe»;
    - «Cómo ejercer tus derechos» lleva la petición, qué se borra, qué ve la otra parte, el plazo de un mes, «Qué queda» (12 meses y 5 minutos) y acaba con el marcador de pendiente;
    - la página sigue sin anclas; `LegalPages.test.ts` vigila los textos nuevos y la ausencia de los viejos; build y eslint de los ficheros tocados en verde.

- [ ] **T9. Documentación y validación preparada.** RNF-7
  - Commit: `docs(032): record account deletion and what it leaves behind`
  - Hecho cuando:
    - `docs/security.md` y `docs/architecture.md` dejan de dar el borrado de cuenta, el alias y los mensajes como pendientes de la 014 y anotan lo que queda (historial seudónimo, cachés de 60 s y 300 s, filas de sesión, vuelta atrás de la 0002, límite de la carrera);
    - `validation.md` tiene el recorrido, los datos de prueba y las mutaciones por rellenar.
