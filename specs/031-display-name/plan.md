# Plan 031 — Alias visible en la mensajería
Spec: specs/031-display-name/spec.md (aprobada)

## Precisiones sobre la spec
Se aplican dentro de lo aprobado el 14-12-2026. Ninguna cambia un RF; las que precisan cómo se lee RF-2 quedan recogidas en la spec.

| # | Punto | Propuesta | Por qué |
|---|---|---|---|
| DV-1 | RF-2: «se dice el motivo de la primera regla incumplida, en el orden de la lista» | El «@» se comprueba **antes** que la longitud y que los caracteres. Orden: vacío → «@» → longitud → caracteres → letra → reservadas | Con el orden literal, el motivo propio del «@» nunca se alcanzaría: «@» no es un carácter permitido. Además, un correo de más de 30 caracteres recibe «no pongas tu correo» y no «demasiado largo». Recogido en RF-2 de la spec |
| DV-2 | P1: «sesión (401) → CSRF (403)» | Orden real: **CSRF (403) → sesión (401) → cuerpo**, igual que `MessagingView` (`csrf_before_authentication = True`). Un anónimo sin token recibe 403 y con token, 401. Ninguno de los dos lee el cuerpo | Es lo que hace `CsrfEnforcedMixin` con ese atributo, y lo exige la guarda de `test_csrf_guard.py` |
| DV-3 | P3: «letra latina» = L* + nombre que empieza por LATIN, con exclusiones | Un carácter es letra latina si su NFD es una letra ASCII seguida solo de marcas `Mn`, o si está en una lista cerrada de extras: ß ẞ æ Æ ø Ø œ Œ ł Ł đ Đ ħ Ħ þ Þ ð Ð. Cada extra lleva su plegado (ß→ss, æ→ae, ø→o, œ→oe, ł→l, đ→d, ħ→h, þ→th, ð→d) | Con la regla por nombre pasan ı, ſ, ʔ, el IPA y las ligaduras, y «admın» (con ı) esquiva la reservada «admin». Esta regla es cerrada y verificable carácter a carácter. Resultado: ı, ſ, ʔ, ﬁ, el ancho completo (Ａ), las letras matemáticas y una marca combinante que no compone se rechazan; ẞ, ñ, ç, ș, ő, İ se aceptan |
| DV-4 | P3: recorte y colapso de espacios | Solo con U+0020: `strip(" ")` y `" {2,}" → " "`. Un texto de solo espacios queda vacío y **quita el alias** (no es `too_short`) | `str.strip()` y el `\s` de `re` también quitan tabuladores, NBSP y U+3000, y un "\tAna" se aceptaría en silencio. RF-2 dice que los controles nunca valen |
| DV-5 | Sustituto suelto | Se comprueba (categoría `Cs`) antes de normalizar y da `display_name_character_not_allowed`, aunque el texto lleve también «@» | La BD no acepta un sustituto suelto. Comprobarlo primero no depende de cómo trate `unicodedata.normalize` ese carácter |
| DV-6 | Maqueta: «en la primera entrada, la sección va la primera de la página» | La sección «Cuenta» ya es hoy la primera de `/profile` (`ProfileView.tsx:21-29`). No se reordena nada: los dos modos solo se diferencian en «Ahora no». La posición queda fija durante toda la visita y, al decidir, solo desaparece «Ahora no» | Si la sección cambiara de sitio al guardar, React movería el nodo y el foco de «Guardar» se perdería |
| DV-7 | T2: la migración y su aplicación | La orden `migrate users` (solo la 0002, dos `AddField`) está autorizada por el responsable (14-12-2026), tras anotar la vuelta atrás `migrate users 0001`. Cualquier otra migración, o una que altere algo existente: se para | La autorización cubre solo el contenido de la 0002 |
| DV-8 | P5: el modo propuesta «se apaga al salir de /profile» | Se apaga en cuanto la ruta resuelta no es `profile` ni `redirectToProfile`, también si nunca se pasó por `/profile` (entrada con `?next=`). Se apaga además al decidir y al salir de la sesión o caducar. La bandera vive en la instantánea `authenticated` de la sesión | Con `?next=` no se pasa por `/profile`, y la bandera seguiría encendida: «Mi perfil» enseñaría luego «Ahora no». Al cambiar a la vez que el estado, el efecto de `LoginPage` la ve sin carreras |
| DV-9 | RF-5 «bandeja y cabecera» | El anuncio «Nuevo mensaje del {papel}» y el texto `sr-only` de cada burbuja siguen con el papel | RF-5 solo nombra la bandeja y la cabecera. No se amplía el alcance |
| DV-10 | Límite de lecturas del GET del perfil y de «Ahora no» | Sin límite propio. El GET responde con `request.user`, ya cargado por la sesión, sin otra consulta. «Ahora no» no escribe si la cuenta ya decidió | Ninguno de los dos cuesta más que `/auth/session/`, que tampoco tiene límite |

## Resumen
Spec vertical en nueve tareas:
- **Backend:** reglas puras, campo, migración, servicios, API del perfil, indicador al entrar y visibilidad en la mensajería.
- **Cliente:** formulario del perfil, primera entrada y presentación «Alias · Papel».
- **Cierre:** `/privacy` y documentación.

**Sin dependencias nuevas** (ni Python ni npm) **ni variables de entorno nuevas.**

**Una migración**, `users/0002`, con exactamente dos `AddField` en `users_user`:
- `display_name`: `varchar(30)`, vacío por defecto;
- `display_name_decided_at`: `timestamptz` nulo.

**Contrato** (`openapi.json`, `schema.gen.ts` y los esquemas Zod cambian en el mismo commit que su backend):
- tres operaciones nuevas: `GET` y `PUT /api/v1/me/profile/`, y `POST /api/v1/me/profile/skip/`;
- la respuesta 200 de la entrada pasa a un componente propio con `propose_display_name`;
- `Conversation` y `ConversationListItem` ganan `other_display_name` (texto o `null`, obligatorio);
- la sesión (`Session`, `SessionUser`), las respuestas públicas, `/me/assets/`, los mensajes y el aviso del canal no cambian.

Ideas que sostienen el plan:
- **Reglas en un solo sitio:** `apps/users/display_name.py`, puro y sin Django, con `display_name_change(current, raw)`, que devuelve rechazado (código), sin cambio o cambiado. El cliente no copia las reglas: pinta el motivo que da el servidor.
- **El cupo solo se gasta con un cambio real.** En PUT, el límite de 10 por hora se gasta a mano tras validar y comparar. Un 400, un guardado sin cambio, un 401 y un 403 no lo gastan.
- **Una sola escritura atómica:** un `UPDATE` de dos columnas con `Coalesce` para la fecha de decisión, nunca `user.save()`.
- **RF-6 en el SQL.** La bandeja y el detalle anotan `other_display_name` con `Case(When(Exists(mensaje de la otra parte)), then=NullIf(alias, "")), default=None)`, en la misma consulta. «Sin alias» y «oculto» dan los dos `null`.
- **La primera entrada se decide en el cliente, en memoria.** Destino válido de `?next=` → ese destino (la propuesta no se gasta). Si no, con propuesta → `/profile`. Si no → `/map`. Nada se guarda en el navegador.

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| `backend/apps/users/display_name.py` | C (T1) | Reglas puras: constantes, códigos, `normalize_display_name`, `display_name_error`, `folded_display_name` y `display_name_change` | RF-1, RF-2 |
| `backend/apps/users/tests/test_display_name.py` | C (T1) | Casos de RF-2 y de los casos límite | RF-2 |
| `backend/apps/users/models.py` | M (T2) | `display_name` y `display_name_decided_at` | RF-1, RF-4 |
| `backend/apps/users/migrations/0002_display_name.py` | C (T2) | Dos `AddField` | RF-1, RF-4 |
| `backend/apps/users/services.py` | M (T2) | `save_display_name` y `mark_display_name_decided`, con `clock` inyectado | RF-1, RF-4 |
| `backend/apps/users/tests/test_display_name_services.py` | C (T2) | Escritura atómica, decisión y reloj | RF-1, RF-4 |
| `backend/apps/users/throttling.py` | M (T3) | `DisplayNameSaveAllowance(UserRateThrottle)` y `spend_display_name_save(request, view)` | RF-1 |
| `backend/apps/users/serializers.py` | M (T3, T4) | T3: `ProfileSerializer`, `ProfileUpdateRequestSerializer` y `ProfileErrorSerializer`. T4: `LoginResultSerializer` | RF-1, RF-2, RF-4 |
| `backend/apps/users/views.py` | M (T3, T4) | T3: `ProfileApiView` (base con `no-store` y `Vary: Cookie`), `ProfileView` (GET, HEAD, PUT) y `DisplayNameSkipView` (POST). T4: la respuesta de `LoginView` | RF-1, RF-2, RF-4 |
| `backend/apps/users/urls.py` | M (T3) | `me/profile/` y `me/profile/skip/` | RF-1, RF-4 |
| `backend/apps/users/tests/test_profile_api.py` y `test_profile_privacy.py` | C (T3) | Contrato, orden, permisos, límite, logs y familias de RNF-1 | RF-1, RF-2, RNF-1, RNF-4, RNF-6 |
| `backend/apps/users/tests/test_login_api.py` y `test_auth_contract.py` | M (T4) | Cuerpo de la entrada con el indicador; `Session` y `SessionUser` intactos | RF-4, RNF-3 |
| `backend/apps/messaging/selectors.py` | M (T5) | `_with_other_display_name(queryset, user_id)` en `conversation_detail` e `inbox_page`; `other_display_name` en `INBOX_FIELDS` y en el `.values()` del detalle | RF-5, RF-6, RNF-5 |
| `backend/apps/messaging/serializers.py` | M (T5) | `other_display_name` en `ConversationSerializer` y en `conversation_data` | RF-5, RF-6 |
| `backend/apps/messaging/tests/test_display_name_visibility.py` | C (T5) | RF-6, alias vigente, quitado, cuenta desactivada, tercero y número de consultas | RF-5, RF-6, RNF-1, RNF-5 |
| `backend/apps/messaging/tests/test_api_privacy.py`, `test_api_contract.py`, `test_inbox_selectors.py`, `test_api_conversations.py` y el test de los avisos | M (T5) | Claves exactas, consultas con alias y aviso sin alias | RNF-1, RNF-2, RNF-5 |
| `backend/openapi.json` y `frontend/src/api/schema.gen.ts` | M (T3, T4, T5) | Regenerados en el mismo commit que su backend | RNF-3 |
| `frontend/src/api/session.ts` y `session.test.ts` | M (T4) | `loggedInSchema` con `propose_display_name` booleano obligatorio; `LoginOutcome.loggedIn` gana `proposeDisplayName`; la rama `askWhoAmI` da `false` | RF-4, RNF-3 |
| `frontend/src/api/messaging.ts`, su test y los tests que construyen conversaciones (`InboxView.test.ts`, `ConversationView.test.ts`, `inboxState.test.ts`, `conversationState.test.ts`…) | M (T5) | `other_display_name` en los dos esquemas estrictos; fixtures | RNF-3 |
| `frontend/src/api/profile.ts` y `profile.test.ts` | C (T6), M (T7) | Cliente propio con su `init` (GET, PUT y POST), CSRF y un reintento. `getProfile` y `saveDisplayName` (T6); `skipDisplayNameProposal` (T7) | RF-1, RF-3, RF-4, RNF-3 |
| `frontend/src/profile/displayNameState.ts` y su test | C (T6) | Reductor puro del campo y textos del estado | RF-1, RF-3 |
| `frontend/src/profile/DisplayNameField.tsx` | C (T6), M (T7) | Marcado del campo, la ayuda, el estado y los botones | RF-3, RF-4 |
| `frontend/src/profile/ProfileView.tsx` y `ProfileView.test.ts` | M (T6, T7) | El campo dentro de «Cuenta», tras el correo | RF-3, RF-4 |
| `frontend/src/pages/ProfilePage.tsx` | M (T6, T7) | Carga y guardado del alias, separados de la lista de bienes; modo propuesta (T7) | RF-3, RF-4 |
| `frontend/src/session/sessionState.ts`, su test y `SessionProvider.tsx` | M (T7) | `proposeDisplayName` en la instantánea `authenticated`; `withoutProposal`; `endDisplayNameProposal()` | RF-4 |
| `frontend/src/pages/LoginPage.tsx` | M (T7) | Pasa el indicador a `markAuthenticated` | RF-4 |
| `frontend/src/app/returnAfterLogin.ts` y su test | M (T7) | `afterLoginDestination(search, propose)`, `leaveAfterLogin(navigator, propose)` y `proposalSurvives(route)` | RF-4 |
| `frontend/src/app/AppShell.tsx` | M (T7) | Salida tras entrar con el indicador; el efecto de ruta apaga la propuesta | RF-4 |
| `frontend/src/messaging/party.ts` y su test | C (T8) | `otherPartyPresentation(role, otherDisplayName)` | RF-5 |
| `frontend/src/messaging/InboxItem.tsx` y `ConversationView.tsx` | M (T8) | «Alias · Papel» con `<bdi>` truncado y separador accesible | RF-5 |
| `frontend/src/pages/PrivacyPage.tsx` y `LegalPages.test.ts` | M (T9) | Párrafo del alias y frase de quién ve qué | RF-7 |
| `frontend/src/i18n/es.ts` | M (T6–T9) | `profile.displayName.*`, `messaging.partySeparator` y `privacy.messages.*` | Interfaz |
| `docs/security.md` y `docs/architecture.md` | M (T9) | Ver T9 | RNF-1, RNF-6 |
| `specs/031-display-name/validation.md` | C (T9) | Recorrido preparado | Todos |

Si una tarea necesita otro fichero, se para y se avisa.

No se tocan:
- `apps/core/*` (ni `ERROR_CODES`, ni `request_body.py`, ni `csrf.py`);
- `apps/users/admin.py`;
- `apps/messaging/views.py`, `services.py`, `notifications.py` y `realtime/*`;
- `CurrentSessionView`;
- `SessionSerializer` y `SessionUserSerializer`;
- `MessagingView` y el cliente de mensajería (salvo sus esquemas);
- `session.ts`, salvo el esquema y el resultado de la entrada.

## Modelo de datos y migraciones
En `User`:
- `display_name = models.CharField(max_length=30, default="", blank=True)`;
- `display_name_decided_at = models.DateTimeField(null=True, blank=True)`. El `blank=True` hace falta porque el `full_clean` de `register_user` (`services.py:159`) rechazaría `None` sin él.

Sin `CheckConstraint`, sin índice y sin registro en el panel (el `fields` explícito de `UserAdmin` no cambia; `test_admin.py:223` sigue verde).

Comandos:
- `docker compose run --rm --no-deps -e DB_HOST=db-inexistente.invalid -u "$(id -u)" --entrypoint "" backend python manage.py makemigrations users --name display_name`
- `docker compose exec backend pytest -q config/tests/test_migrations.py`: sin cambios pendientes.
- SQL sobre la BD de test: `docker compose exec backend pytest -q --reuse-db config/tests/test_migrations.py` y después `docker compose exec -e DJANGO_ENV=test backend python manage.py sqlmigrate users 0002`.

SQL esperado:
1. `ADD COLUMN "display_name" varchar(30) DEFAULT '' NOT NULL`;
2. `ALTER COLUMN "display_name" DROP DEFAULT`;
3. `ADD COLUMN "display_name_decided_at" timestamp with time zone NULL`.

Nada más. Si aparece otra sentencia, se para.

Aplicación y vuelta atrás:
- `docker compose exec backend python manage.py migrate users` sobre la BD de desarrollo, autorizado por el responsable para la 0002 (DV-7), anotando antes la vuelta atrás.
- Vuelta atrás: `migrate users 0001`. Borra las dos columnas y pierde los alias guardados.
- Entre la recarga de `runserver` con el modelo nuevo y el `migrate`, toda petición que cargue la cuenta (sesión, entrada, canal) da 500, porque la columna aún no existe. Por eso el `migrate` va justo después del commit de T2.

## Contrato de API
Comunes al perfil:
- `ProfileApiView(CsrfEnforcedMixin, APIView)` con `csrf_before_authentication = True`, `authentication_classes = [SessionAfterCsrfAuthentication]` y `permission_classes = [IsAuthenticated]`.
- `finalize_response` añade `Cache-Control: no-store` y `Vary: Cookie` a toda respuesta, también a los errores (copia de `MessagingView.finalize_response`).
- Esquema: `auth=[{"cookieAuth": []}]`, etiqueta `profile`.
- Ninguna ruta lleva un identificador de cuenta: la cuenta sale siempre de la sesión.
- Orden (DV-2):
  1. CSRF en los métodos que escriben → 403 `csrf_failed`;
  2. sesión → 401 `not_authenticated` con `WWW-Authenticate: Session` (anónimo o cuenta desactivada), sin leer el cuerpo;
  3. método no servido → 405.

**1. `GET /api/v1/me/profile/`** (`getProfile`; HEAD igual)
- 200: `Profile` `{"display_name": "<vacío o de 2 a 30 puntos de código>"}`.
- 401, 405.
- Sin límite propio (DV-10) y sin consulta aparte de la sesión.

**2. `PUT /api/v1/me/profile/`** (`updateProfile`)
- Cabecera `X-CSRFToken`.
- Cuerpo `ProfileUpdateRequest`: `{"display_name": "<texto>"}`, `application/json`, como mucho `PROFILE_MAX_BYTES = 1024`. El peor caso de 30 puntos escapados como `\uXXXX\uXXXX` son 360 bytes más la clave; con 1024, un texto demasiado largo recibe su motivo y no un 413.
- Orden tras la sesión:
  1. `read_json_object(max_bytes=1024)` → 413 `payload_too_large` o 400 `invalid_request`;
  2. forma: el objeto debe tener exactamente la clave `display_name` y su valor debe ser `str`. Así `{}`, `null`, un número o una clave de más dan 400 `invalid_request`;
  3. `display_name_change(request.user.display_name, raw)`: si es un rechazo → 400 `invalid_fields` `{"display_name": ["<código>"]}`, sin gastar cupo ni marcar la decisión;
  4. sin cambio → si la cuenta no había decidido, `mark_display_name_decided`; 200 con el valor, sin gastar cupo;
  5. con cambio → `spend_display_name_save` (429 `throttled` con `retry_after` y `Retry-After`, sin escribir) → `save_display_name` → 200.
- Respuestas: 200 `Profile` (el valor ya normalizado; `""` = sin alias); 400 `ProfileError`; 401; 403; 405; 413; 429.
- Códigos de 400 (en `params`, nunca el texto recibido):
  - `display_name_has_at_sign`
  - `display_name_too_short`
  - `display_name_too_long`
  - `display_name_character_not_allowed`
  - `display_name_needs_letter`
  - `display_name_reserved`

**3. `POST /api/v1/me/profile/skip/`** («Ahora no», `skipDisplayNameProposal`)
- Cabecera `X-CSRFToken`. No lee el cuerpo.
- 204: si la cuenta no había decidido, se marca ahora; si ya había decidido, no se escribe nada.
- 401, 403, 405.

**4. `POST /api/v1/auth/login/`** (`login`): solo cambia el 200.
- 200: `LoginResult` `{"user": {"email": "<str>"}, "propose_display_name": <bool>}`.
- `propose_display_name` es `display_name_decided_at is None`, leído de la cuenta que ya trae `check_credentials`. No se escribe nada: `login()` solo escribe `last_login`.
- Dos entradas seguidas sin decidir devuelven `true` las dos veces.
- El 400 de credenciales o de cuenta inactiva, el 403, el 413 y el 429 no llevan el indicador.
- `Session` y `SessionUser` no cambian; `getCurrentSession` tampoco.

**5. Mensajería** (`openConversation` 200 y 201, `getConversation` y `listConversations`)
- `Conversation` y `ConversationListItem` ganan `other_display_name`: `string` (`maxLength` 30) o `null`, obligatorio.
- Es el alias vigente de la otra parte solo si tiene alias y ya ha enviado al menos un mensaje en esa conversación. Si no, `null`. Nunca `""`.
- El resto de la 030 (404 uniforme, límites, avisos de tres claves) no cambia.

Formas nuevas en `openapi.json`:
- `Profile` `{display_name: string, maxLength 30}` con `display_name` `read_only`;
- `ProfileUpdateRequest` `{display_name: string}` sin `maxLength`: el servidor responde con el motivo;
- `ProfileError`, subclase de `LoginErrorSerializer`: mismas claves y componente propio;
- `LoginResult`.

PUT y no PATCH: un PATCH genera un componente `Patched…Request` (`COMPONENT_SPLIT_PATCH`, activo por defecto) que hoy no existe en el contrato, y el cuerpo exige siempre la clave.

Regeneración, sin tocar la BD de desarrollo:
```
docker compose exec -e DB_HOST=db-inexistente.invalid -u "$(id -u)" backend python manage.py spectacular --format openapi-json --file openapi.json --validate --fail-on-warn --lang en
docker compose exec -e DB_HOST=db-inexistente.invalid backend sh -c "python manage.py spectacular --format openapi-json --file /tmp/openapi.json --validate --fail-on-warn --lang en && diff /tmp/openapi.json openapi.json"
```
Después, en `frontend/`: `npm run api:gen` y `npm run api:check`.

## Lógica
**Backend.**

**`display_name.py`** (puro: solo `unicodedata`, `re` y `dataclasses`).

Constantes:
- `DISPLAY_NAME_MIN = 2`, `DISPLAY_NAME_MAX = 30`;
- los seis códigos de error;
- `SEPARATORS = " -._"` y `ASCII_DIGITS = "0123456789"`;
- `EXTRA_LETTERS`: diccionario cerrado de cada extra a su plegado (DV-3);
- `RESERVED_EXACT = {"propietario", "interesado"}` y `RESERVED_CONTAINED = ("rentradar", "admin", "soporte")`.

Funciones:
- `normalize_display_name(raw: str) -> str`: NFC → `strip(" ")` → `re.sub(" {2,}", " ", …)` (DV-4).
- `is_latin_letter(char)`: está en `EXTRA_LETTERS`, o su NFD empieza por una letra ASCII y el resto son marcas `Mn`.
- `is_allowed(char)`: letra latina, dígito ASCII o separador. El resto (controles, formato, dirección, uso privado, NBSP, otras escrituras, marcas sueltas) no vale.
- `folded_display_name(text) -> str`: por carácter, NFD sin `Mn`, el plegado de los extras y `casefold()`; al final, sin `SEPARATORS`.
- `display_name_error(normalized) -> str | None`, en este orden (DV-1):
  1. `""` → `None`;
  2. «@» → `has_at_sign`;
  3. menos de 2 puntos de código → `too_short`;
  4. más de 30 → `too_long`;
  5. algún carácter no permitido → `character_not_allowed`;
  6. ninguna letra → `needs_letter`;
  7. plegado igual a una exacta o que contiene una de las contenidas → `reserved`.
- `display_name_change(current: str, raw: str)` → `Rejected(code)`, `Unchanged(value)` o `Changed(value)`:
  - primero, sustituto suelto (`Cs`) → `Rejected(character_not_allowed)` (DV-5);
  - después normaliza, valida y compara con `current`.
- Se guarda la forma NFC normalizada, nunca la plegada.

**`services.py`** (`users`). Funciones por nombre. `clock` debe devolver una hora con zona: `ValueError("now_not_aware")`, como en la mensajería.
- `save_display_name(*, user_id, display_name, clock) -> None`:
  - se defiende contra un valor sin limpiar: si `display_name_error(display_name)` no es `None` o `normalize_display_name(display_name) != display_name`, lanza `ValueError("display_name_not_clean")`;
  - después, `User.objects.filter(pk=user_id).update(display_name=…, display_name_decided_at=Coalesce(F("display_name_decided_at"), Value(now)))`: un solo `UPDATE` de dos columnas;
  - lleva `@sensitive_variables("display_name")`.
- `mark_display_name_decided(*, user_id, clock) -> bool`: `filter(pk=user_id, display_name_decided_at__isnull=True).update(display_name_decided_at=now)`. Nunca sobrescribe una fecha.

**`throttling.py`.**
- `DisplayNameSaveAllowance(UserRateThrottle)`: `rate = "10/hour"` y `scope = "display_name_saves"`, en la clase.
- `spend_display_name_save(request, view)`: `allow_request` o `Throttled(wait=throttle.wait())`. Mismo patrón que `spend_read_allowance`.
- Caché `default` (LocMem por proceso), como el límite de lecturas de la 030.

**`views.py`.**
- `ProfileView.put` con `@sensitive_variables()`.
- `display_name_of(data)`: devuelve el `str` o lanza `ApiError("invalid_request")`.
- Los errores se lanzan fuera de cualquier `except`.
- `LoginView.post` responde `LoginResultSerializer({"user": user, "propose_display_name": user.display_name_decided_at is None})`.

**`messaging/selectors.py`.** `_with_other_display_name(queryset, user_id)` anota en la misma consulta:
- `other_party_id = Case(When(interested_id=user_id, then=F("owner_id")), default=F("interested_id"))`;
- `other_display_name = Case(When(Exists(Message.objects.filter(conversation_id=OuterRef("pk"), sender_id=OuterRef("other_party_id"))), then=NullIf(Case(When(interested_id=user_id, then=F("owner__display_name")), default=F("interested__display_name")), Value(""))), default=Value(None), output_field=CharField())`.

Dónde se usa:
- solo en `conversation_detail` (con `"other_display_name"` en su `.values()`) y en `inbox_page` (en `INBOX_FIELDS`);
- nunca en `CONVERSATION_FIELDS`, `_conversation_rows` ni `conversation_for_participant`;
- la apertura ya responde con `conversation_detail` y hereda la regla.

**`messaging/serializers.py`.**
- `other_display_name = serializers.CharField(read_only=True, allow_null=True, max_length=30)` en `ConversationSerializer`; `ConversationListItemSerializer` lo hereda.
- `conversation_data` copia `row["other_display_name"]`.

**Frontend.**
- **`api/profile.ts`.**
  - `createProfileClient({ fetch, readCookies, refreshSession, setTimer, clearTimer, timeoutMs })` con `ProfileFetchInit = { method: "GET" | "PUT" | "POST"; credentials: "same-origin"; signal; headers?; body? }`.
  - CSRF (`readCsrfToken`) en PUT y POST, y un reintento ante 403 `csrf_failed` tras `sessionClient.whoAmI()`.
  - JSON con `readJsonOrUndefined`; un `TypeError` del flujo es un fallo de red. Plazo de 10 s con `runWithTimeout`.
  - Esquema: `profileSchema = z.strictObject({ display_name: z.string().max(120).refine(vacío o de 2 a 30 puntos de código) })` con `satisfies components["schemas"]["Profile"]`.
  - Resultados:
    - `getProfile` → `loaded{displayName}` | `expired` | `failed{reason}`;
    - `saveDisplayName(value)` → `saved{displayName}` | `expired` | `rejected{code}` (código conocido o `"unknown"`) | `throttled{retryAfterSeconds}` | `failed{network|timeout|server|invalid|csrf|request|tooLarge}`;
    - `skipDisplayNameProposal()` → `skipped` | `expired` | `failed{reason}` (T7).
  - El cuerpo de un 401, un 413 o un 5xx no se lee.
- **`profile/displayNameState.ts`.**
  - Estado `{ load: "loading" | "ready" | "failed", loadFailure, text, phase: "idle" | "saving" | "saved" | "removed" | "rejected" | "throttled" | "failed", code, retryAfterSeconds, failure }`.
  - Eventos: `loadStarted`, `loaded`, `loadFailed`, `edited`, `saveStarted`, `saved(value)`, `rejected(code)`, `throttled(s)` y `saveFailed(reason)`.
  - `saved("")` → `removed`. Un fallo, un rechazo o un 429 conservan `text`. `saved` sustituye `text` por el valor del servidor, nunca por un `trim()` de JS.
  - `displayNameStatusText(state)` y `isInvalid(state)`. El 429 usa `waitMinutes` de `i18n/format.ts`.
- **`session/sessionState.ts`.**
  - `SessionSnapshot` `authenticated` gana `proposeDisplayName: boolean`.
  - `authenticatedResult(how, email, proposeDisplayName)`.
  - `sessionAfterWhoAmI` crea la instantánea con `false`.
  - `withoutProposal(snapshot)`.
  - La salida y la caducidad dejan `anonymous`, y con ello la bandera se apaga.
- **`app/returnAfterLogin.ts`.**
  - `afterLoginDestination(search, propose) -> { path, proposal }`:
    - con un `next` válido → `{ next, false }`;
    - si no, con propuesta → `{ "/profile", true }`;
    - si no → `{ "/map", false }`.
  - `leaveAfterLogin(navigator, propose)`: `replace(path)` y devuelve `proposal`.
  - `proposalSurvives(route)`: `true` solo para `profile` y `redirectToProfile`.
- **`AppShell.tsx`.**
  - Tras entrar: `leaveAfterLogin(navigator, session.proposeDisplayName)`; si devuelve `false`, `session.endDisplayNameProposal()`.
  - El efecto de cambio de ruta apaga la propuesta si `!proposalSurvives(resolveRoute(path))` (DV-8). Compara la ruta anterior con la nueva y no hace nada si no cambian, así que no se rompe con StrictMode.
- **`messaging/party.ts`.** `otherPartyPresentation(role, otherDisplayName) -> { alias: string | null; role: string }`. El papel es el contrario al propio, como hoy.

## Interfaz
**`/profile`, sección «Cuenta».**
- El correo sigue como texto de solo lectura (`dl`).
- Debajo, el formulario del alias (`DisplayNameField`):
  - `form` con `noValidate` y Intro para guardar;
  - `label` visible «Alias» con `htmlFor`;
  - `input` `type="text"` con `autoComplete="off"` (Chrome marca «nickname» como valor no estándar y el alias no debe autorrellenarse), `spellCheck={false}`, sin `maxLength` (un texto largo recibe su motivo), las clases del campo de `LoginForm`, `w-full max-w-[400px] min-h-11`, `aria-describedby="display-name-help display-name-status"` y `aria-invalid` con un rechazo;
  - ayuda `p#display-name-help` con «Así te verán otros usuarios en los mensajes» (`text-sm text-muted`);
  - hueco del error y del estado: `p#display-name-status`, `role="status"` siempre montado, `min-h-5`, `text-danger` si hay rechazo o fallo y `text-muted` si no;
  - botones en `flex flex-wrap gap-2` (pasan a dos filas si no caben): «Guardar» (`btn btn-primary min-h-11`, `aria-disabled` mientras guarda, sin perder el foco) y, solo en modo propuesta, «Ahora no» (`btn btn-secondary min-h-11`).
- Estados:

  | Estado | Lo que se ve y se anuncia |
  |---|---|
  | Cargando | «Cargando tu alias…» en el estado; el campo aún no se pinta |
  | Carga fallida | El motivo y «Reintentar» (44 px) en el lugar del campo; la lista de bienes sigue con su propio estado |
  | Listo | El campo con el valor guardado (o vacío) |
  | Guardando | «Guardando el alias…» (vaciar al empezar hace que un mismo mensaje se repita) |
  | Guardado | El campo con el valor del servidor; «Alias guardado» |
  | Quitado | Campo vacío; «Alias quitado. En los mensajes se te verá por tu papel.» |
  | Rechazado | El motivo del código; campo con `aria-invalid`; el texto escrito se conserva |
  | 429 | «Has cambiado el alias muchas veces. Vuelve a intentarlo dentro de {n} min.»; el texto se conserva |
  | Fallo de red, plazo, servidor, respuesta inválida o CSRF | El texto del fallo; el texto se conserva y «Guardar» reintenta |
  | 413 | El texto de `too_long` |
  | 401 | `session.expire()`: se anuncia la caducidad y se va a `/login` |

- Textos de los motivos (`es.profile.displayName.errors`):
  - `has_at_sign`: «No pongas tu correo: el alias no puede llevar «@».»
  - `too_short`: «El alias debe tener al menos 2 caracteres.»
  - `too_long`: «El alias no puede tener más de 30 caracteres.»
  - `character_not_allowed`: «Usa solo letras latinas, números, espacios, guiones, puntos y guiones bajos.»
  - `needs_letter`: «El alias debe tener al menos una letra.»
  - `reserved`: «Ese alias no está disponible. Elige otro.»
  - `unknown`: «No se ha podido guardar el alias.»
- Foco: al llegar, a la zona de la página, como hoy (no al campo). Al guardar, sigue en «Guardar». Al desaparecer «Ahora no» tras decidir, nada se mueve (DV-6).
- Modo propuesta (T7):
  - la misma sección, en el mismo sitio, con «Ahora no»;
  - «Ahora no» llama a `skipDisplayNameProposal` y, vaya bien o mal (R-6), apaga la propuesta y hace `replace("/map")`; un 401 además caduca la sesión;
  - «Guardar» con éxito apaga la propuesta y deja a la persona en `/profile` con «Alias guardado».

**Bandeja y cabecera** (T8).
- Con alias visible:
  - `<span class="flex min-w-0 items-baseline gap-1">` con `<bdi class="min-w-0 truncate">{alias}</bdi>`, `<span aria-hidden="true"> · </span>`, `<span class="sr-only">, </span>` y `<span class="shrink-0">{papel}</span>`;
  - el alias es el texto principal y el papel va en `text-muted`.
- Sin alias, o con `null`: solo el papel, con el marcado de hoy.
- Sin `aria-label` en elementos genéricos: el `h2` y el enlace de la bandeja se nombran con su propio texto.
- A 375 px, un alias de 30 caracteres anchos se corta con puntos suspensivos en una línea y no empuja la hora ni la insignia.

**`/privacy`** (T9).
- `seen` deja de decir que se ve «por su papel, sin correo ni otros datos».
- Párrafo nuevo `alias`, tras `seen`: qué es, quién lo ve y desde cuándo, que no es el nombre real ni el correo, que se puede cambiar o quitar, que se ve el vigente, cuánto se conserva y que no se usa para nada más.
- Sin colores nuevos, así que no hace falta medir el contraste.

## Maqueta aprobada
Cambio frente a la maqueta: el campo lleva `autoComplete="off"` y no un valor de autocompletado, porque Chrome marca `nickname` como no estándar y el alias no debe autorrellenarse. Aprobado por el responsable.

- /profile, sección «Cuenta»: correo de solo lectura; campo «Alias» con etiqueta visible; debajo, el texto de ayuda asociado y el hueco del error; botones «Guardar» (principal) y «Ahora no» (secundario) de 44 px de alto, en una fila que pasa a dos si no caben. El campo ocupa el ancho de la sección, con un máximo de 400 px en pantallas anchas.
- En la primera entrada, la sección va la primera de la página; «Ahora no» solo aparece ahí. En una visita normal, la sección sigue en su sitio actual y solo hay «Guardar».
- Al guardar: el valor se queda normalizado en el campo y se anuncia «Alias guardado». Vaciar el campo y guardar quita el alias.
- Bandeja y cabecera: «Alias · Papel», con el alias en texto principal; un alias largo se corta con puntos suspensivos en una línea. Sin alias, o antes del primer mensaje de esa parte, solo el papel, como hoy.
- Sin colores nuevos.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| D-P1 Recurso del perfil | a) GET y PUT en `/me/profile/` más POST `/me/profile/skip/`; b) PATCH; c) el alias en la sesión | a | b: un componente `Patched…Request` nuevo. c: crecer el esquema estricto de la sesión (D-6) | Dos rutas y tres operaciones |
| D-P2 Forma del cuerpo | a) exactamente `{"display_name": str}`, comprobado a mano; b) `read_text_fields` | a | b deja pasar `None` e ignora claves extra: un `{}` borraría el alias | Una función de cinco líneas |
| D-P3 Límite de 10 por hora | a) `UserRateThrottle` propio gastado a mano tras validar y comparar; b) `throttle_classes`; c) contador en la BD | a | b: gasta con un 400 o sin cambio. c: otra tabla y otra migración | LocMem por proceso: con varios workers el tope se multiplica (precedente de la 030) |
| D-P4 Letra latina | a) L* y nombre LATIN… con exclusiones; b) NFD con base ASCII y solo `Mn`, más extras cerrados con su plegado | b (DV-3) | a: ı, ſ, IPA y ligaduras pasan, y «admın» esquiva la reservada | Rechaza ı (turco) y ŀ (catalán); la lista de extras se mantiene a mano |
| D-P5 Orden de los motivos | a) literal de RF-2; b) «@» primero | b (DV-1) | a: el motivo del «@» es inalcanzable | Lectura deliberada de RF-2 |
| D-P6 Espacios | a) solo U+0020; b) `strip()` y `\s` | a (DV-4) | b: tabuladores y NBSP aceptados en silencio | Ninguno |
| D-P7 Escritura | a) un `UPDATE` de dos columnas con `Coalesce`; b) `user.save()`; c) `save(update_fields)` | a | b: pisa otras columnas con datos viejos. c: dos pasos para la fecha | Sin señales ni `full_clean`: las reglas van antes, y el servicio se defiende |
| D-P8 Indicador al entrar | a) serializer `LoginResult` propio; b) ampliar `Session` | a (D-6) | b: tocar la sesión y todo lo que la usa | Un componente más |
| D-P9 RF-6 | a) anotación SQL en la bandeja y el detalle; b) consulta aparte; c) ocultar en el cliente | a | b: consultas que crecen (RNF-5). c: incumple RF-6 | Dos JOIN a `users_user` y un `Exists` por fila |
| D-P10 Vacío y oculto | a) los dos `null` con `NullIf`; b) `""` y `null` | a | b: distinguirlos revelaría que la cuenta tiene alias antes de escribir | Ninguno |
| D-P11 Bandera de propuesta | a) en memoria, dentro de la instantánea `authenticated`; b) `history.state`; c) `sessionStorage` | a | b y c sobreviven a F5 y escriben en el navegador (D-3) | Se pierde al recargar, como pide RF-4 |
| D-P12 Vida de la bandera | a) se apaga al decidir, en cualquier ruta que no sea el perfil, con `next` y al salir; b) solo al salir de `/profile` | a (DV-8) | b: con `?next=`, «Mi perfil» enseñaría «Ahora no» más tarde | Una función pura más |
| D-P13 Cliente del PUT | a) `api/profile.ts` con su propio `init`; b) ampliar `SessionFetchInit`, `RequestSpec` y la mensajería | a | b: tocar dos clientes que funcionan | Un cuarto lector de respuestas (reutiliza `readJsonOrUndefined`) |
| D-P14 Validación en el cliente | a) ninguna: el servidor da el motivo; b) copiar las reglas | a | b: dos reglas que divergen | Un viaje por intento; un 400 no gasta cupo |
| D-P15 Presentación accesible | a) texto real con separador `sr-only`; b) `aria-label` en un `span` | a | b: los lectores ignoran `aria-label` en un elemento genérico | Dos `span` más |
| D-P16 Anuncio y burbujas | a) siguen con el papel; b) alias | a (DV-9) | b: ampliar RF-5 | El lector oye el papel en el anuncio |
| D-P17 Error 400 del perfil | a) `ProfileErrorSerializer(LoginErrorSerializer)`; b) cuarta copia; c) extraer uno común | a | b: repetir campos. c: renombrar componentes de contratos existentes | Herencia de nombre poco expresivo |
| D-P18 Límite del GET y de «Ahora no» | a) sin límite; b) límite propio | a (DV-10) | b: un `throttle_classes` que también gastaría el PUT | Ninguno: no consultan más que la sesión |

## Blast radius
**Backend.**
- `users/tests/test_login_api.py` (`:195`, `:263-264` y `:677` asertan `{"user": {"email"}}` y `list(body) == ["user"]`) y `test_auth_contract.py` (`:114-124` y `:280-296`): el 200 de la entrada cambia de componente.
- `users/tests/test_services.py`, `test_registration_service.py` y `test_admin.py`: el registro sigue pasando el `full_clean` y el panel no muestra los campos nuevos. `NON_EMAIL_FIELDS` crece solo.
- `users/tests/test_leaks.py`: sin el alias en ningún registro.
- `messaging/tests/test_api_privacy.py`:
  - conjunto exacto de claves (`:606-646`);
  - subcadenas prohibidas (`:566-603`): los alias de los fixtures no contienen «email», «pk», «owner_id», «location» ni «read_at»;
  - los `monkeypatch` de selectores (`:249-273` y `:392-402`): ninguna consulta nueva fuera de los selectores actuales.
- `test_api_contract.py` (`:116-143`), `test_inbox_selectors.py` (`:20-34`), `test_api_conversations.py` (`:270-290`).
- `config/tests/test_migrations.py`, `core/tests/test_csrf_guard.py` (PUT con el mixin y el atributo), `core/tests/test_api_import.py` (nada nuevo en `core`), `test_api_settings.py` (sin `THROTTLE_RATES`) y `test_cache_settings.py` (sin alias de caché nuevos).
- Contratos de `assets`, `photos` y `places`: su parte de `openapi.json` no cambia.

**Frontend.**
- `session.test.ts`: los cuerpos de la entrada llevan el indicador.
- `sessionState.test.ts`, `returnAfterLogin.test.ts`, `messaging.test.ts`, `InboxView.test.ts`, `ConversationView.test.ts` (`:65-66` y `:168`), `inboxState.test.ts`, `conversationState.test.ts`, `ProfileView.test.ts` y `LegalPages.test.ts` (`:186-200`).
- `tsc -b` rompe cualquier fixture de conversación sin el campo nuevo: se arreglan en T5.

**Comportamiento global.**
- Entre el commit de T2 y el `migrate`, toda petición con cuenta da 500.
- `runserver` reinicia el contador LocMem del límite al recargar.

## Riesgos
| Riesgo | Mitigación |
|---|---|
| 500 entre la recarga de `runserver` con el modelo nuevo y el `migrate` | El `migrate` va justo después de T2 (autorizado, DV-7). Hasta entonces no se valida en el navegador |
| Cada primera entrada sin destino gasta el «no decidido» de una cuenta, y no se puede reiniciar sin tocar la BD de desarrollo | Recorrido ordenado en `validation.md`: con la cuenta A, primero `?next=` desde «Contactar» (no gasta); después, entrada sin destino → propuesta → «Guardar». Con la cuenta B: propuesta → fallo simulado de «Ahora no» (`initScript`) → nueva entrada → propuesta otra vez → «Ahora no» real → nueva entrada → `/map`. Hacen falta dos cuentas aprobadas sin decidir y con contraseña conocida; si no las hay, ese tramo queda como límite |
| Límite LocMem por proceso | Igual que la 030: anotado en `docs/security.md` para la 011 (caché dedicada) |
| Rechazo de ı, ŀ y «l·l» | Aceptado: la spec pide letras latinas con acentos, ñ y ç. Reciben `character_not_allowed` |
| Choque de nombres de componentes en spectacular (`Login` frente a `LoginRequest`) | Nombres sin choque: `LoginResult`, `Profile`, `ProfileUpdateRequest` y `ProfileError`. Se regenera con `--fail-on-warn` |
| Volver a la 0001 borra los alias | Anotado; nunca sin el OK |
| Entre T5 y T9 la API entrega alias mientras `/privacy` dice «solo el papel» | La rama entra en dev en un solo PR; T9 lo corrige antes |
| Un fixture de prueba olvidado rompe `tsc` | Los fixtures se arreglan en el mismo commit que el esquema (T4 y T5) |
| El `ADD COLUMN` bloquea `users_user` un instante | La tabla es pequeña y la columna no tiene valor por defecto en la BD tras la migración |

## Estrategia de tests
| RF | Cómo se verifica |
|---|---|
| RF-1 | **pytest** (`test_display_name_services.py`, `test_profile_api.py`):<br>- guardar devuelve el valor normalizado y `GET` lo lee;<br>- `""` y «solo espacios» quitan el alias;<br>- un solo `UPDATE` sobre `users_user` con solo `display_name` y `display_name_decided_at` (`CaptureQueriesContext`; ni `password` ni `email` en el SQL);<br>- la cuenta ajena no cambia;<br>- un cuerpo con una clave de más (`user_id`), `{}`, `null`, un número, un objeto no JSON y un `Content-Type` ajeno dan 400 `invalid_request` sin cambiar nada;<br>- 1025 bytes → 413;<br>- anónimo con token y un `Content-Length` enorme → 401 sin leer el cuerpo;<br>- anónimo sin token → 403;<br>- cuenta desactivada → 401;<br>- 10 cambios y el undécimo → 429 con `retry_after` y el alias anterior conservado;<br>- guardados sin cambio intercalados no gastan, ni un 400, un 401 o un 403;<br>- `decided_at` se marca con un cambio y sin él, y no con un 400 ni un 429;<br>- reloj sin zona → `ValueError`;<br>- `save_display_name` con un valor sin limpiar → `ValueError`;<br>- `no-store` y `Vary: Cookie` en 200, 400, 401, 403, 405, 413 y 429.<br>**Mutaciones** M2 y M3.<br>**vitest** (`profile.test.ts`, `displayNameState.test.ts`):<br>- 200, 400 por código (y `unknown`), 401 sin leer el cuerpo, 403 CSRF con un reintento, 413, 429, 5xx, red, plazo y un cuerpo con una clave de más → `invalid`;<br>- el reductor conserva el texto ante un fallo, un rechazo o un 429, y pone el valor del servidor al guardar.<br>**Navegador**: poner, cambiar y quitar; fallo de red simulado; 429 real tras diez cambios; dos pestañas (la otra no cambia hasta volver a leer) |
| RF-2 | **pytest** (`test_display_name.py`), un caso por fila:<br>- «Ana»; «  Ana   López  » → «Ana López»;<br>- «A» → `too_short`; 30 y 31 → `too_long`; 30 «e»+U+0301 → 30 «é» (válido);<br>- «a@b.c», «@» y un correo de 40 caracteres → `has_at_sign`;<br>- «Иван», «Ivаn» con а cirílica, ʔ, ﬁ, «Ａna», U+0301 suelta tras «q», ı, ſ, U+202E, U+200B, U+200E, U+2066, U+FEFF, U+3164, U+00A0, U+2003, `\t`, `\n`, NUL, U+E000 y `chr(0xD800)` → `character_not_allowed`;<br>- «٣», «²» → `character_not_allowed`;<br>- «1234», «_.-» → `needs_letter`; un alias de 29 dígitos y una letra → válido;<br>- «Propietario», «PROPIETARIO», «Pro-pie.ta_rio», «Própietario», «Interesado» → `reserved`; «Propietarios» → válido;<br>- «RentRadar fan», «r.e.n.t-radar», «Ádmin», «ſoporte» (antes rechazado por carácter), «soporte técnico» → el motivo que toca;<br>- ß, ẞ, ø, ł, đ, ħ, þ, ð, æ, œ, ñ, ç, ș, ő, İ → válidos;<br>- «Admınistrador» → `character_not_allowed`;<br>- cada motivo es el primero incumplido en el orden de DV-1.<br>Ningún código ni registro repite el texto (centinela en `caplog` y en el cuerpo del 400).<br>**pytest de la API**: cada código llega como `{"display_name": [código]}` y el alias guardado no cambia.<br>**vitest**: cada código tiene su texto y uno desconocido da el genérico.<br>**Navegador**: un rechazo de cada tipo, con `aria-invalid` y el motivo anunciado |
| RF-3 | **vitest** (`ProfileView.test.ts` con `react-dom/server`):<br>- `label` asociado y `aria-describedby` con la ayuda y el estado;<br>- `aria-invalid` con un rechazo;<br>- en modo normal no hay «Ahora no»;<br>- la carga fallida muestra «Reintentar» y la lista de bienes sigue;<br>- `displayNameStatusText` de cada estado.<br>**Navegador** a 375 × 667, 1280 × 800 y 667 × 375:<br>- campo de hasta 400 px;<br>- botones de 44 px que pasan a dos filas;<br>- foco a la zona al llegar y en «Guardar» al guardar;<br>- «Alias guardado» y «Alias quitado» anunciados;<br>- teclado completo y foco visible;<br>- texto al 200 %;<br>- teclado móvil (667 × 375) con los botones alcanzables;<br>- consola sin errores |
| RF-4 | **pytest** (`test_login_api.py`):<br>- `propose_display_name` es `true` sin decidir, también en dos entradas seguidas, y `false` tras un PUT (con texto o vacío) o tras «Ahora no»;<br>- el 400 de credenciales y el de cuenta inactiva no lo llevan;<br>- la entrada no escribe nada más que `last_login` (SQL capturado);<br>- skip: 204, no sobrescribe la fecha, no escribe si ya decidió, y 401, 403 y 405.<br>**vitest**:<br>- `afterLoginDestination` (con `next` válido y propuesta → `next` sin propuesta; sin `next` → `/profile`; `//evil.example` con propuesta → `/profile`; sin propuesta → `/map`);<br>- `proposalSurvives`;<br>- `authenticatedResult` y `sessionAfterWhoAmI` (sin indicador → `false`);<br>- `withoutProposal`;<br>- `loggedInSchema` exige el booleano y la rama `askWhoAmI` da `false`;<br>- `skipDisplayNameProposal` con 204, 401, red y plazo.<br>**Navegador**: el recorrido ordenado de «Riesgos»:<br>- `?next=` desde «Contactar» en la primera entrada vuelve a la ficha y no gasta la propuesta;<br>- la siguiente entrada sin destino va a `/profile` con «Ahora no»;<br>- F5 no la reabre;<br>- «Ahora no» va a `/map` sin dejar `/profile` en el historial (Atrás);<br>- un fallo simulado de «Ahora no» no bloquea y la propuesta se repite;<br>- una cuenta que ya decidió entra en `/map`;<br>- «Mi perfil» tras una entrada con `next` no enseña «Ahora no» |
| RF-5 | **pytest** (`test_display_name_visibility.py`):<br>- bandeja, detalle y apertura devuelven el alias vigente de la otra parte cuando ya escribió;<br>- un alias cambiado se ve en una conversación antigua y uno quitado vuelve a `null`;<br>- con la otra cuenta desactivada se sigue viendo;<br>- un tercero recibe el 404 de siempre;<br>- el alias de A no aparece en la conversación entre B y C;<br>- nunca sale el correo.<br>**vitest** (`party.test.ts`, `InboxView.test.ts`, `ConversationView.test.ts`): con alias, `<bdi>` con el alias, el separador `sr-only` y el papel; con `null`, solo el papel.<br>**Navegador** con dos cuentas a los tres anchos: «Alias · Papel» en la bandeja y en la cabecera de las dos partes; un alias de 30 caracteres anchos cortado sin desbordar a 375 px; el árbol de accesibilidad nombra el enlace y el `h2` con el alias y el papel |
| RF-6 | **pytest**:<br>- con alias en las dos cuentas, la apertura (201 y 200) da `null` mientras el propietario no ha escrito;<br>- la bandeja y el detalle del interesado tras su propio mensaje dan `null`;<br>- el alias aparece en cuanto la otra parte escribe;<br>- un alias puesto después de escribir también se ve;<br>- «sin alias» y «oculto» dan los dos `null`, nunca `""`.<br>**Mutación (a)** obligatoria |
| RF-7 | **vitest** (`LegalPages.test.ts`):<br>- la sección sigue tras los datos;<br>- dice que la otra parte ve el alias desde el primer mensaje de esa persona y antes el papel;<br>- que no es el nombre real ni el correo;<br>- que se puede cambiar o quitar y que se ve el vigente;<br>- cuánto se conserva y que no se usa para nada más;<br>- ya no contiene «sin correo ni otros datos»;<br>- acaba con el marcador de pendiente.<br>**Navegador**: `/privacy` a los tres anchos |

**No funcionales:**

| RNF | Cómo se verifica |
|---|---|
| RNF-1 | **pytest** (`users/tests/test_profile_privacy.py` en T3 y `messaging/tests` en T5), con un alias centinela («Kqzv Centinela») guardado en A y comprobado en el cuerpo y en las cabeceras:<br>- lista pública y ficha;<br>- foto;<br>- `/me/assets/`;<br>- `auth/session`;<br>- entrada;<br>- avisos del canal;<br>- registros (`caplog` con la configuración real, para 200, 400 y 429);<br>- `frame_variables` del informe de excepción de la vista y del servicio;<br>- la conversación vista por un tercero (404);<br>- la conversación entre B y C.<br>Más la petición real de punta a punta de la validación |
| RNF-2 | **pytest**: con alias en las dos cuentas, el aviso sigue con exactamente sus tres claves y sin el centinela |
| RNF-3 | `openapi.json`, `schema.gen.ts` y Zod en el mismo commit (T3, T4 y T5), `npm run api:check` y la comparación de `openapi.json`.<br>**vitest**: `other_display_name` con 31 puntos de código, `""`, un número o ausente → `invalid`, y el cliente no pinta; el perfil con una clave de más o 31 → `invalid` |
| RNF-4 | Cubierto por los tests de RF-1 y RF-2, que mandan los cuerpos directamente a la API, sin pasar por el cliente |
| RNF-5 | **pytest**:<br>- `django_assert_num_queries` igual con 1 y con 6 conversaciones de la bandeja, con alias en las dos cuentas y una mezcla de conversaciones con y sin mensajes de la otra parte;<br>- el número de consultas de `getConversation` y de la apertura (201 y 200) no cambia con alias o sin él |
| RNF-6 | Revisión en la validación: `grep` de `display_name` en `backend/apps`, que solo aparece en `users` (modelo, reglas, servicios, vistas, serializers y migración) y en los selectores y serializers de `messaging`. `/privacy` (RF-7) y `docs/security.md` anotan que la 014 lo incluye en el borrado |

## Pruebas de mecanismo
Procedimiento D-I de la 030:
- copia fuera del repositorio;
- `docker compose cp` al contenedor y la suite de la app sobre la copia;
- `sha256sum` antes y después;
- una mutación cada vez;
- anotadas en `validation.md`.

| # | Mutación | Debe fallar | Tarea |
|---|---|---|---|
| (a) obligatoria | `messaging/selectors.py`: `other_display_name` pasa a `NullIf(alias, "")` sin el `Case`/`Exists` | Los tests de RF-6 de la bandeja, del detalle y de la apertura (no basta con uno) | T5 |
| M2 | `users/views.py`: `display_name_of` deja de rechazar las claves de más | «Una clave de más da `invalid_request` y no cambia nada» | T3 |
| M3 | `users/views.py`: el cupo se gasta antes de comparar | «Los guardados sin cambio no gastan» | T3 |

## Afirmaciones no verificadas
| Afirmación | Cómo se verifica | Tarea |
|---|---|---|
| Ninguno de los extras (ß ẞ æ ø œ ł đ ħ þ ð) tiene descomposición canónica; ı y ſ tampoco (ſ solo la tiene de compatibilidad); İ se descompone en I + U+0307 con el `unicodedata` de CPython 3.13 | Test de T1 | T1 |
| `unicodedata.normalize("NFC", …)` no falla con un sustituto suelto (de todos modos se comprueba antes, DV-5) | Test de T1 | T1 |
| El SQL de la 0002 es exactamente el de «Modelo de datos» | `sqlmigrate` sobre la BD de test | T2 |
| `Coalesce(F("display_name_decided_at"), Value(now))` dentro de `update()` compila sin `output_field` explícito | Test de T2 | T2 |
| spectacular publica `maxLength: 30` y `nullable` para un `CharField(read_only=True, allow_null=True, max_length=30)`, y los nombres `Profile`, `ProfileUpdateRequest`, `ProfileError` y `LoginResult` no chocan con `--fail-on-warn` | Regeneración de T3, T4 y T5 | T3–T5 |
| openapi-typescript genera `other_display_name: string \| null` obligatorio | `npm run api:gen` y `tsc` | T5 |
| `NullIf` se importa de `django.db.models.functions` y funciona dentro de `When(then=…)` con un `CharField` de salida | Context7 y test de T5 | T5 |
| `OuterRef("other_party_id")` hacia una anotación `Case` funciona dentro de `Exists` en `values()`, en la misma consulta | Test de consultas de T5 | T5 |
| Los dos JOIN a `users_user` (owner e interested) no alteran el número de consultas | `django_assert_num_queries` | T5 |
| La clase `UserRateThrottle` con `rate` en la clase no lee `THROTTLE_RATES` | Precedente de `ReadAllowance` y test de T3 | T3 |
| La entrada no hace ninguna consulta más para el indicador (`check_credentials` trae la cuenta completa) | SQL capturado en T4 | T4 |
| El foco se queda en «Guardar» cuando desaparece «Ahora no» | Navegador | T7 |
| Los lectores leen el alias, el separador `sr-only` y el papel como nombre del enlace y del `h2` | Árbol de accesibilidad en el navegador | T8 |
| `<bdi>` con `truncate` dentro de un `flex` con `min-w-0` corta sin empujar la hora | Navegador a 375 px | T8 |
| Con StrictMode, el efecto de ruta no apaga la propuesta al llegar a `/profile` | Navegador y vitest de `proposalSurvives` | T7 |
| Hay al menos dos cuentas aprobadas sin decidir y con contraseña conocida para el recorrido | El responsable, antes de la validación | T9 |

## Autorizaciones del responsable (14-12-2026)
- Una sola migración, `users/0002`, con exactamente dos `AddField` en `users_user`. La orden `migrate` de la 0002 sobre la BD de desarrollo está autorizada por el responsable.
- Sin dependencias ni variables secretas nuevas.
- Tests solo donde un fallo no se ve en el navegador: nada de tests de clases CSS ni de tamaños.
- Interfaz comprobada a 375 × 667, 1280 × 800 y 667 × 375.
- Mutación obligatoria (a).
- En el navegador, la vuelta de «Contactar» con `?next=` en la primera entrada.

## Skills que aplican
- `sdd`: flujo, una tarea cada vez y validación.
- `django-drf`:
  - capas;
  - 401 con la clase configurada;
  - `django_assert_num_queries`;
  - migraciones (preguntar antes);
  - fugas (centinela, `caplog` y `sensitive_variables`);
  - pruebas de mecanismo.
- Context7 para:
  - Django 5.2 (`NullIf`, `Case`, `Exists`, `OuterRef`, `update` con expresiones);
  - DRF 3.18 (`UserRateThrottle`);
  - drf-spectacular 0.30 (`extend_schema_serializer`, `COMPONENT_SPLIT_REQUEST`);
  - Zod 4 (`strictObject`, `refine`).
- MCP de Chrome DevTools para la validación.

Comandos:
- `docker compose exec backend pytest -q`
- `docker compose exec backend sh -c "ruff check . && ruff format --check ."`; para formatear, `docker compose exec -u "$(id -u)" backend ruff format <ficheros>`
- En `frontend/`: `npx vitest run`, `npm run build`, `npx eslint <ficheros>`, `npm run api:gen` y `npm run api:check`
