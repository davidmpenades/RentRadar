# Plan 032 — Borrado de cuenta desde el panel de administración
Spec: specs/032-account-deletion/spec.md (aprobada)

## Resumen
Spec vertical en nueve tareas:
- **Mensajería:** las tres claves de la conversación admiten nulo, las lecturas toleran nulos, el envío a una conversación cuya otra parte ya no existe da el 404 uniforme, y el contrato y el cliente cambian a la vez.
- **Borrado:** un servicio de `users` coordina, en una transacción duradera y en orden explícito, las piezas que exponen `messaging`, `photos` y `assets`. Los ficheros se borran después de confirmar.
- **Panel:** una acción propia solo para superusuarios, una página intermedia con las cifras del momento y la entrada en el historial.
- **Cierre:** `/privacy`, documentación y validación.

**Sin dependencias nuevas ni variables de entorno nuevas.**

**Una migración:** `messaging.0002_conversation_nullable_keys`, con tres `AlterField` (`null=True`, la acción de borrado sigue siendo `PROTECT`) y una operación de vuelta que borra las conversaciones desligadas.

**Contrato:**
- `Conversation` y `ConversationListItem` ganan `other_party_deleted` (booleano, obligatorio).
- `asset` pasa a admitir `null`.
- `other_display_name` es siempre `null` cuando la otra parte está eliminada.
- No hay rutas nuevas en la API.

Hechos del código comprobados en esta sesión:
- [cierto] `UserAdmin` tiene `has_delete_permission = False` y `actions = ["approve"]`. `test_admin.py:202-217` vigila que no se ofrece `delete_selected` y que la página estándar de borrado da 403.
- [cierto] Estas claves son `PROTECT`:
  - `Asset.owner`;
  - `Conversation.asset`, `interested` y `owner`;
  - `Message.conversation` y `sender`;
  - `Photo.asset`.

  `PhotoUploadWindow.user` es `CASCADE`.
- [cierto] Ni `update_asset` ni ningún otro servicio cambia el propietario de un bien. Por eso los bienes de la cuenta solo aparecen en conversaciones en las que la cuenta es `owner`.
- [cierto] `announce_after_commit` hace `tuple(sorted(user_ids))`. Con un `None` en el conjunto lanza `TypeError` dentro de la transacción del envío: hoy, enviar a una conversación con una clave nula daría un 500.
- [cierto] `assets/tests/test_architecture.py` impone tres cosas:
  - solo `models`, `selectors` y `services` de `assets` obtienen el modelo `Asset`;
  - los selectores no escriben;
  - `assets/services.py` tiene exactamente dos funciones públicas (`create_asset` y `update_asset`), y fuera de la app solo se importan esas.
- [cierto] Las apps de dominio solo importan `apps.users` en la orden `create_demo_assets` (de `assets`), así que `users` puede importar `messaging`, `photos` y `assets` sin crear ciclos.
- [cierto] La mensajería del cliente no tiene ningún enlace a la ficha del bien.
- [cierto] `ATOMIC_REQUESTS` no está activado (solo lo cambia un test con `monkeypatch`), `APP_DIRS = True` y `LANGUAGE_CODE = "es"`.
- [cierto] Ya existen la marca `measurement` y la opción `--run-measurement` en `backend/conftest.py`. También existen `RecordingStorage` (en `photos/tests/test_delete_api.py`) y `snapshot()` (en `messaging/tests/helpers.py`).
- [cierto, en la venv del host con Django 5.2.17; el contenedor lleva 5.2.20 y no se ha leído]:
  - `ModelAdmin.log_deletion` está deprecado y `LogEntryManager.log_actions` existe;
  - `changelist_view` responde a una selección vacía con su propio mensaje sin llamar a la acción;
  - `@admin.action(permissions=[x])` llama a `has_x_permission`;
  - `FileSystemStorage.delete` ignora un fichero que no existe;
  - la clase `delete-confirmation` pinta el botón de envío con `--delete-button-bg`.

## Precisiones sobre la spec
Ninguna cambia un RF. Lo que choca con la spec va en «Conflictos con la spec (resueltos)», al final.

| # | Punto | Propuesta | Por qué |
|---|---|---|---|
| P-1 | RF-9: «sección Mensajes y Cómo ejercer tus derechos» | El párrafo de conservación sustituye a `kept` en «Mensajes entre usuarios». «Borrado de la cuenta» y «Qué queda» van en «Cómo ejercer tus derechos», antes del marcador de pendiente | Es el reparto que da el título de la sección de la spec |
| P-2 | RF-6: «sin enlace a la ficha» | No hay nada que quitar: la bandeja y la cabecera no enlazan hoy a la ficha | Comprobado en el código |
| P-3 | RF-7: orden del 404 | El 404 de la superviviente sale del servicio, después de validar el cuerpo: un cuerpo mal formado recibe antes su 400 o su 413. Un tercero recibe el 404 antes de que se lea el cuerpo, como hoy | La comprobación que cuenta es la que se hace bajo bloqueo (D-P10) |
| P-4 | RF-2: «Selección vacía» | Hace falta sobrescribir `changelist_view` para la acción propia: Django contesta a una selección vacía antes de llamar a ninguna acción | Comprobado en la venv del host |
| P-5 | RF-1: «desde la ficha» | Django no ofrece acciones en la ficha. La ficha lleva un enlace con el texto de la acción a la misma página intermedia, solo si quien mira es superusuario y la cuenta no es de personal | Un único camino de confirmación y de ejecución |
| P-6 | RF-1 y RF-4: «fotos» y «ficheros» | Las cifras cuentan registros de foto. El aviso de RF-4 cuenta ficheros: cada foto tiene dos | Es el sustantivo que usa cada texto |

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| `backend/apps/messaging/models.py` | M (T1) | `null=True` en `asset`, `interested` y `owner`; comentario de una línea con el porqué | RF-3, RF-5 |
| `backend/apps/messaging/migrations/0002_conversation_nullable_keys.py` | C (T1) | Tres `AlterField` y un `RunPython` de vuelta (ver «Modelo de datos») | RF-3, RF-5 |
| `backend/apps/messaging/tests/test_models.py` | M (T1) | Una conversación con una clave nula cumple `UNIQUE` y `CHECK`; los tests de `PROTECT` siguen igual | RNF-3 |
| `backend/apps/messaging/tests/test_migration_nullable_keys.py` | C (T1) | Vuelta atrás con una conversación desligada y una intacta | RF-5 |
| `backend/apps/messaging/rules.py` | M (T2) | `other_party_gone(*, interested_id, owner_id) -> bool` (pura) | RF-6, RF-7 |
| `backend/apps/messaging/selectors.py` | M (T2, T6) | T2: `interested_id` y `owner_id` en `INBOX_FIELDS` y en el `.values()` del detalle; `locked_conversation_for_participant`. T6: `account_messaging_totals` | RF-6, RF-7, RNF-8, RF-1 |
| `backend/apps/messaging/services.py` | M (T2, T4) | T2: `_lock_account` pasa a `lock_account` (pública) y `send_message` relee la conversación bajo bloqueo. T4: `detach_account` | RF-7, RF-5, RF-3 |
| `backend/apps/messaging/serializers.py` | M (T3) | `other_party_deleted`, `asset` con `allow_null=True` y `conversation_data` con bien nulo | RF-6, RNF-6 |
| `backend/apps/messaging/tests/test_detached_reads.py` | C (T2) | Lecturas con claves nulas, envío de la superviviente, tercero, «Contactar», cursor y número de consultas | RF-6, RF-7, RNF-5, RNF-8 |
| `backend/apps/messaging/tests/test_detach_account.py` | C (T4) | Casos de RF-5 y de RNF-2 a nivel de la pieza | RF-5, RNF-2 |
| `backend/apps/messaging/tests/` (`test_api_contract.py`, `test_api_conversations.py`, `test_api_open.py`, `test_api_privacy.py`, `test_inbox_selectors.py`, `test_rules.py`) | M (T2, T3) | Claves exactas, campo nuevo y regla pura | RNF-6 |
| `backend/openapi.json` | M (T3) | Regenerado en el mismo commit que los serializers | RNF-6 |
| `backend/apps/photos/services.py` | M (T5) | `delete_photo_records_of_owner(*, owner_id) -> list[str]` y `discard_photo_files(*, storage, storage_keys) -> int`; `_discard` devuelve cuántos ficheros fallaron | RF-3, RF-4 |
| `backend/apps/photos/selectors.py` | M (T6) | `owned_photo_count(*, owner_id)` | RF-1 |
| `backend/apps/assets/services.py` | M (T5) | `delete_owned_assets(*, owner_id) -> None` | RF-3 |
| `backend/apps/assets/selectors.py` | M (T6) | `owned_asset_count(*, owner_id)` | RF-1 |
| `backend/apps/assets/tests/test_architecture.py` | M (T5) | `WRITE_FUNCTIONS` pasa a tres funciones | RNF-3 |
| `backend/apps/users/deletion.py` | C (T5, T6) | `delete_account`, `deletion_summary`, `AccountGone`, `StaffAccount` y la regla `_is_protected` | RF-1–RF-5, RF-8, RNF-3 |
| `backend/apps/users/deletion_texts.py` | C (T6) | Textos del panel y plurales, puros | RF-1, RF-2, RF-4 |
| `backend/apps/users/tests/conftest.py` | C (T5) | Cuentas, bienes, fotos con ficheros en `tmp_path`, conversaciones y mensajes (segunda copia de los ayudantes de la mensajería) | — |
| `backend/apps/users/tests/test_account_deletion.py` | C (T5) | Servicio de borrado, la medición opcional incluida | RF-3, RF-4, RF-5, RF-8, RNF-2, RNF-3, RNF-4 |
| `backend/apps/users/tests/test_deletion_summary.py` y `test_deletion_texts.py` | C (T6) | Cifras, consultas y plurales | RF-1, RNF-8 |
| `backend/apps/users/admin.py` | M (T7) | Acción, URL propia, vista intermedia, `changelist_view` y `render_change_form` | RF-1, RF-2, RF-8, RNF-1 |
| `backend/apps/users/templates/admin/users/user/delete_account.html` | C (T7) | Página intermedia con el estilo estándar | RF-1 |
| `backend/apps/users/templates/admin/users/user/change_form.html` | C (T7) | Enlace de la ficha | RF-1 |
| `backend/apps/users/tests/test_admin.py` | M (T7) | Los dos tests de «sin borrado» se renombran y amplían (ver «Blast radius») | RNF-1 |
| `backend/apps/users/tests/test_admin_deletion.py` | C (T7) | Permisos por fila, rechazos, confirmación, mensajes y delegación en el servicio | RF-1, RF-2, RF-8, RNF-1, RNF-3 |
| `frontend/src/api/messaging.ts` y `messaging.test.ts` | M (T3) | Esquemas estrictos con `other_party_deleted`, `asset` que admite nulo y dos reglas nuevas | RNF-6, RF-6 |
| `frontend/src/api/schema.gen.ts` | M (T3) | Regenerado | RNF-6 |
| `frontend/src/messaging/party.ts` y `party.test.ts` | M (T3) | Presentación de la otra parte con el caso «eliminada» | RF-6 |
| `frontend/src/messaging/PartyName.tsx`, `InboxItem.tsx`, `ConversationView.tsx` y `AssetThumbnail.tsx` | M (T3) | «Cuenta eliminada», «Bien eliminado», imagen de «Otros», sustituto del cuadro de escribir y sin franja | RF-6, RF-7 |
| `frontend/src/messaging/InboxView.test.ts`, `ConversationView.test.ts`, `inboxState.test.ts`, `conversationState.test.ts` y `frontend/src/detail/contact.test.ts` | M (T3) | Datos de prueba con el campo nuevo | RNF-6 |
| `frontend/src/i18n/es.ts` | M (T3, T8) | `messaging.party.deleted`, `messaging.assetDeleted`, `messaging.conversation.closed`, `privacy.messages.kept`, `privacy.deletion.request` y `privacy.deletion.remains` | RF-6, RF-7, RF-9 |
| `frontend/src/pages/PrivacyPage.tsx` y `LegalPages.test.ts` | M (T8) | Textos de la spec y test de la frase vieja | RF-9 |
| `docs/security.md` y `docs/architecture.md` | M (T9) | Ver T9 | RNF-7 |
| `specs/032-account-deletion/validation.md` | C (T9) | Recorrido preparado | Todos |

Si una tarea necesita otro fichero, se para y se avisa.

No se tocan:
- `apps/core/*` y `messaging/realtime/*`;
- `messaging/notifications.py`;
- los modelos de `users`, `assets` y `photos`;
- los demás endpoints;
- `MessageComposer.tsx` y `composer.ts`.

## Modelo de datos y migraciones
En `Conversation` solo cambian tres claves, que pasan a `null=True` y mantienen `on_delete=PROTECT` y `related_name="+"`:
- `asset`;
- `interested`;
- `owner`.

Lo demás no cambia:
- las restricciones: `UNIQUE (asset, interested)` no bloquea con nulos y `NOT (interested = owner)` da «desconocido» con un nulo y se acepta, como dice la spec;
- los índices;
- `Message`;
- `User`, `Asset`, `Photo` y `LogEntry`.

Contenido exacto. `makemigrations` genera los tres `AlterField`; el `RunPython` se añade a mano:

```python
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q


def delete_detached_conversations(apps, schema_editor):
    # Volver a «no nulo» exige que ninguna conversación haya perdido una clave
    alias = schema_editor.connection.alias
    conversation_model = apps.get_model("messaging", "Conversation")
    message_model = apps.get_model("messaging", "Message")
    detached = conversation_model.objects.using(alias).filter(
        Q(asset__isnull=True) | Q(interested__isnull=True) | Q(owner__isnull=True)
    )
    message_model.objects.using(alias).filter(conversation__in=detached).delete()
    detached.delete()
    # Las claves diferidas dejan comprobaciones pendientes y PostgreSQL no admite
    # un ALTER TABLE con ellas en la misma transacción
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")


class Migration(migrations.Migration):
    dependencies = [
        ("assets", "0005_asset_title_folded"),
        ("messaging", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name="conversation",
            name="asset",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="assets.asset",
            ),
        ),
        migrations.AlterField(
            model_name="conversation",
            name="interested",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AlterField(
            model_name="conversation",
            name="owner",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        # Va la última: al revertir se ejecuta antes de volver a «no nulo»
        migrations.RunPython(
            migrations.RunPython.noop, reverse_code=delete_detached_conversations
        ),
    ]
```

- El `noop` va **en la ida**, que no tiene nada que hacer. La regla de la skill («nunca `RunPython.noop`») trata de las vueltas que dejarían datos; esta vuelta sí borra. Es una excepción deliberada.
- SQL esperado de la ida (`sqlmigrate messaging 0002` sobre la BD de test), en este orden:
  1. `ALTER TABLE "messaging_conversation" ALTER COLUMN "asset_id" DROP NOT NULL`;
  2. lo mismo con `interested_id`;
  3. lo mismo con `owner_id`;
  4. el comentario de la operación Python.

  Si aparece un `DROP CONSTRAINT` o un `ADD CONSTRAINT` de alguna FK, **se para**. Son cambios de metadatos sin reescribir la tabla.
- Comandos (los de AGENTS.md):
  - `makemigrations messaging --name conversation_nullable_keys` con `--no-deps`, `DB_HOST=db-inexistente.invalid` y `-u "$(id -u)"`;
  - `pytest -q config/tests/test_migrations.py`;
  - `sqlmigrate` con `DJANGO_ENV=test` tras `--reuse-db`.
- **Vuelta atrás:** `migrate messaging 0001`. Borra las conversaciones con alguna clave nula y sus mensajes, que son el historial de las partes supervivientes, y vuelve a «no nulo». Antes hay que volver al código anterior a esta spec. Queda anotado en `docs/security.md`.
- **Orden de despliegue:**
  1. la migración, antes que el código: el código viejo nunca escribe nulos, así que convive con las columnas que los admiten;
  2. después, backend y cliente a la vez, porque el esquema estricto del cliente rechaza el campo nuevo.

  En desarrollo, `migrate messaging` va justo después del commit de T1 y solo con el OK expreso del responsable en ese momento. A diferencia de la 031, mientras la migración no se aplica no hay ningún 500: el código de T1 no escribe nulos.
- Migraciones pendientes: `config/tests/test_migrations.py`.

## Contrato de API
**Mensajería** (sin rutas nuevas; cambian `openConversation` 200 y 201, `getConversation` y `listConversations`):
- `Conversation` y `ConversationListItem` ganan `other_party_deleted: boolean`, obligatorio y de solo lectura. Vale `true` si la conversación ya no tiene la clave de la otra parte (`other_party_gone`).
- `other_display_name`: sin cambios de forma. Con `other_party_deleted: true` siempre es `null`: la fila de la cuenta ya no existe y el `Exists` de la 031 no encuentra mensajes suyos.
- `asset`: `ConversationAsset | null`, obligatorio. Es `null` solo si el bien ya no existe, y eso ocurre solo cuando la otra parte es el propietario borrado. Así que `asset: null` implica `other_party_deleted: true` y `role: "interested"`. Con la otra parte eliminada y el bien aún vivo (la superviviente es la propietaria), el bien sale como hoy.
- `sendMessage` en una conversación con la otra parte eliminada: 404 `{"code": "not_found"}`, con el mismo cuerpo y las mismas cabeceras que ante una inexistente. No guarda nada ni avisa.
- `markConversationRead`, `listMessages` y `getUnreadConversationCount` funcionan para la superviviente sobre lo que queda.
- `openConversation` con el identificador de un bien borrado: el 404 de siempre (`AssetNotOpenable`).
- Un tercero recibe el 404 uniforme en `getConversation`, `listMessages`, `markConversationRead` y `sendMessage`. Un visitante recibe 401 `not_authenticated`, sin datos.
- El aviso del canal no cambia: tres claves.

Regeneración, sin tocar la BD de desarrollo (la de la 031):
```
docker compose exec -e DB_HOST=db-inexistente.invalid -u "$(id -u)" backend python manage.py spectacular --format openapi-json --file openapi.json --validate --fail-on-warn --lang en
docker compose exec -e DB_HOST=db-inexistente.invalid backend sh -c "python manage.py spectacular --format openapi-json --file /tmp/openapi.json --validate --fail-on-warn --lang en && diff /tmp/openapi.json openapi.json"
```
Después, en `frontend/`: `npm run api:gen` y `npm run api:check`.

**Panel** (HTML del panel de Django, no API; detrás de `admin_site.admin_view`, que exige personal activo y aplica CSRF):

| Ruta | Visitante y usuario sin personal | Personal sin superusuario | Superusuario |
|---|---|---|---|
| `POST /backoffice/users/user/` con `action=delete_account` | 302 a la entrada del panel | La acción no está entre las opciones: Django responde «No se ha seleccionado ninguna acción» y no hace nada | 0 seleccionadas → mensaje «Selecciona una cuenta para eliminarla.»; más de una → «Selecciona una sola cuenta para eliminarla.»; una → 302 a la página intermedia |
| `GET /backoffice/users/user/<id>/delete-account/` | 302 a la entrada | 403 | 200 con la confirmación. Cuenta de personal o inexistente (incluido un `<id>` no numérico o fuera de rango) → 302 a la lista con su mensaje |
| `POST /backoffice/users/user/<id>/delete-account/` | 302 a la entrada | 403 | 302 a la lista con «Cuenta eliminada.», el aviso de ficheros, el fallo, «La cuenta ya no existe.» o el mensaje de personal |
| `GET`/`POST /backoffice/users/user/<id>/delete/` (estándar) | 302 a la entrada | 403 | 403 |
| `delete_selected` | — | nunca se ofrece | nunca se ofrece |

Otros métodos en la URL propia → 405.

## Lógica
**`users/deletion.py` (coordina; servicio).**
- `deletion_summary(*, user_id) -> DeletionSummary`:
  - `DeletionSummary` lleva `email`, `assets`, `photos`, `messages`, `conversations_deleted` y `conversations_kept`;
  - lanza `AccountGone` o `StaffAccount`;
  - cinco consultas fijas: la cuenta, `owned_asset_count`, `owned_photo_count`, el recuento de mensajes y el agregado de conversaciones (`account_messaging_totals`). No escribe nada.
- `delete_account(*, user_id, actor_id, storage) -> int`. Devuelve cuántos ficheros no se pudieron borrar. Lleva `@sensitive_variables()`: la instancia trae el correo y el alias.

  Dentro de `transaction.atomic(durable=True)`, en este orden:
  1. `lock_account(user_id)`: el bloqueo consultivo de la mensajería con `sender_lock_key`. Un envío o una apertura de esa cuenta en curso termina antes o llega después.
  2. `User.objects.select_for_update().filter(pk=user_id).first()`:
     - si es `None`, se guarda `AccountGone` como fallo;
     - si `_is_protected(is_staff, is_superuser)`, se guarda `StaffAccount`.
  3. `detach_account(user_id=…)` (mensajería; ver abajo).
  4. `keys = delete_photo_records_of_owner(owner_id=…)` (fotos).
  5. `delete_owned_assets(owner_id=…)` (bienes). Si quedara una referencia, `PROTECT` lanza y la transacción entera se deshace.
  6. `LogEntry.objects.log_actions(user_id=actor_id, queryset=[user], action_flag=DELETION, single_object=True)`: `object_repr` es `str(user)` («User N»), `object_id` es el pk y `change_message` queda vacío.
  7. `user.delete()`: caen en cascada `PhotoUploadWindow` y las tablas M2M de grupos y permisos; `PROTECT` comprueba que no queda nada.

  Después:
  - fuera del bloque y de cualquier `except`, se lanza el fallo si lo hay;
  - con la transacción ya confirmada, `return discard_photo_files(storage=storage, storage_keys=keys)`.

  Si la confirmación falla, la excepción sale antes de tocar ficheros: nunca queda un registro sin ficheros.
- Orden de bloqueos: primero el consultivo y después la fila. Evita un abrazo mortal con un envío de la propia cuenta. Ese envío tiene el consultivo y, al confirmar, la FK diferida pide `FOR KEY SHARE` sobre la fila de la cuenta; si el borrado tuviera ya `FOR UPDATE` sobre la fila y esperara al consultivo, se bloquearían el uno al otro.
- `_is_protected` es la **única** regla de «cuenta de personal». La usan el resumen, el servicio y el enlace de la ficha.

**`messaging/services.py`.**
- `lock_account(user_id)`: es la `_lock_account` de hoy, hecha pública. Se actualizan sus dos llamadas.
- `detach_account(*, user_id) -> None`. Se llama dentro de la transacción de quien coordina.
  1. `ids` = conversaciones con `Q(interested_id=u) | Q(owner_id=u)`, `select_for_update()` y `order_by("pk")`.
  2. `Message.objects.filter(sender_id=u).delete()`.
  3. Se borran entre `ids` las que ya no tienen ningún mensaje (`~Exists(Message…)`). Incluye las que se abrieron sin escribir y aquellas cuya otra parte se borró antes.
  4. Las que quedan:
     - `filter(pk__in=ids, interested_id=u).update(interested=None, last_message_at=<último>)`;
     - `filter(pk__in=ids, owner_id=u).update(owner=None, asset=None, last_message_at=<último>)`.

     `<último>` es `Subquery(Message…filter(conversation_id=OuterRef("pk")).order_by("-created_at", "-pk").values("created_at")[:1])`. El bien se anula aquí, antes de borrar los bienes en el paso 5 de quien coordina.
  5. Los no leídos no se guardan en ningún sitio: se calculan sobre `Message`, así que reflejan lo que queda sin recalcular nada.
  6. No avisa en tiempo real.
- `send_message`: dentro de la transacción y tras `lock_account`, vuelve a leer la conversación con `locked_conversation_for_participant` (`select_for_update`, con el mismo `participant_condition`). Si no está, o si `other_party_gone(...)`, guarda `ConversationNotFound` como fallo, antes de la idempotencia y del límite. Fuera se lanza, y la vista lo traduce al 404 uniforme. Así:
  - un envío que pierde la carrera con el borrado ve la fila ya cambiada o borrada y recibe el 404, nunca un `IntegrityError`;
  - nunca se llama a `announce_after_commit` con un `None`.
- `mark_read` no cambia.

**`messaging/rules.py`.** `other_party_gone(*, interested_id, owner_id) -> bool`, que vale `interested_id is None or owner_id is None`. La superviviente siempre es una de las dos claves.

**`messaging/selectors.py`.**
- `INBOX_FIELDS` y el `.values()` de `conversation_detail` ganan `interested_id` y `owner_id`. `conversation_data` no los copia: lista blanca.
- `_with_asset` y `_with_other_display_name` no cambian. Al ser nulas las claves, Django une con `LEFT OUTER JOIN` (afirmación no verificada; la comprueba un test de T2).
- `unread_counts` y `announce_after_commit` no cambian: ningún llamador les pasa `None`.
- `account_messaging_totals(*, user_id) -> (messages, deleted, kept)`, en dos consultas:
  - `Message…count()`;
  - un `aggregate` sobre las conversaciones de la cuenta con `kept=Count("pk", filter=Exists(mensaje de otra cuenta))` y `total=Count("pk")`.

**`messaging/serializers.py`.**
- `other_party_deleted = BooleanField(read_only=True)`;
- `asset = ConversationAssetSerializer(read_only=True, allow_null=True)`;
- `conversation_data` devuelve `"asset": None` si `row["asset_public_id"] is None`, sin llamar a `availability_for`. `availability_for` no cambia.
- `conversation_data` fuerza `"other_display_name": None` cuando `other_party_gone(interested_id, owner_id)` es verdadero: es el invariante del contrato (D-7) y no depende de la consulta (C-1).

**`photos/services.py`.**
- `delete_photo_records_of_owner(*, owner_id) -> list[str]`:
  - `select_for_update(of=("self",))` de `(pk, storage_key)` con `asset__owner_id`;
  - después, `filter(pk__in=…).delete()`;
  - devuelve las claves de exactamente lo borrado.
- `discard_photo_files(*, storage, storage_keys) -> int` suma `_discard(storage, file_names(key))`. `_discard` pasa a devolver cuántos `delete` fallaron y sigue registrando solo la clase del error, sin rutas ni claves. Un fichero que ya no está no cuenta como fallo.

**`assets/services.py`.** `delete_owned_assets(*, owner_id) -> None` hace `Asset.objects.filter(owner_id=owner_id).delete()`.

**`users/deletion_texts.py`** (pura).
- Constantes con los textos de la spec.
- `quantity(count, one, many) -> str`: `1 bien` o `N bienes`; el cero, en plural.
- `deletion_lines(summary) -> list[str]`. Cada línea lleva su cifra con `quantity`:
  - los bienes;
  - las fotos;
  - «{mensajes} de la cuenta»;
  - «{conversaciones} que se queda/se quedan sin mensajes».
- `kept_line(count) -> str` (ver C-3).
- `result_message(failed_files) -> str`: «Cuenta eliminada.» o el aviso de ficheros en singular o en plural.

**`users/admin.py`.**
- `actions = ["approve", "delete_account"]`.
- `has_delete_permission` sigue devolviendo `False`: es lo que quita `delete_selected` y la página estándar.
- `has_delete_account_permission(request)` devuelve `request.user.is_active and request.user.is_superuser`.
- `delete_account` (`@admin.action(description=…, permissions=["delete_account"])`): toma como mucho dos identificadores del `queryset`. Con más de uno da su mensaje; con uno redirige a la URL propia.
- `changelist_view`: si es un `POST` con `action == "delete_account"`, sin `_selected_action` y con el permiso, da «Selecciona una cuenta para eliminarla.» y redirige. En cualquier otro caso llama a `super()`.
- `get_urls()` añade al principio `"<path:object_id>/delete-account/"` → `admin_view(self.delete_account_view)`, con el nombre `users_user_delete_account`.
- `delete_account_view`:
  - sin el permiso → `PermissionDenied` (403);
  - `object_id` se convierte en entero solo si son dígitos y es menor de 2³¹. Si no, es «La cuenta ya no existe.»: `sender_lock_key` lanza `ValueError` fuera de ese rango;
  - `GET` → `deletion_summary` y `TemplateResponse` con `each_context`, `opts`, `title`, `email`, las líneas, la frase de las conservadas, el aviso, el recordatorio y `back_url` (la ficha);
  - `POST` → `delete_account(user_id, actor_id=request.user.pk, storage=photo_storage())`, con estos mensajes:

    | Resultado | Mensaje |
    |---|---|
    | `AccountGone` | «La cuenta ya no existe.» |
    | `StaffAccount` | el texto de personal |
    | `DatabaseError` (cubre `ProtectedError`) | «No se ha podido eliminar la cuenta. No se ha borrado nada.», registrando solo la clase |
    | éxito | `result_message(n)` |

    Después, redirige a la lista.
- `render_change_form` añade `can_delete_account` = permiso y no `_is_protected(obj)`.

## Interfaz
**Mensajería (cliente).**
- `party.ts`: `otherPartyPresentation(role, otherDisplayName, otherPartyDeleted)` devuelve `{ kind: "deleted" }` o `{ kind: "party", alias, role }`. Con `deleted` se ignora el alias.
- `PartyName`: con `deleted`, `<span class="font-normal text-muted">Cuenta eliminada</span>` en el sitio de «Alias · Papel», con el mismo tamaño y sin papel. El `h2` de la cabecera y el enlace de la bandeja se nombran con ese texto.
- Bien nulo:
  - en el sitio del título, «Bien eliminado» con el mismo estilo que el título (`text-sm text-muted`);
  - sin etiqueta de estado;
  - `AssetThumbnail` recibe `null` y pinta `categoryImage("other")`, decorativa (`alt=""`) y oculta si falla;
  - no hay enlace que quitar (P-2).
- Conversación con la otra parte eliminada:
  - `History` pinta, en lugar de `MessageComposer`, un `<p>` a todo el ancho con `shrink-0 min-h-11 border-t border-ink/10 bg-ink/6 px-4 py-3 text-muted` y el relleno inferior del área segura del cuadro de escribir, con el texto de la spec;
  - sin botón, sin foco y sin región viva: es texto de la sección y se lee en orden tras el historial;
  - la franja de pausa o de «no disponible» no se pinta (ver C-4).
- Pantalla abierta antes del borrado: el envío recibe 404 y sale el texto que ya existe («Esta conversación ya no está disponible.», `role="status"`).
- Carga, vacío y error: como hoy.
- Sin colores nuevos: `bg-ink/6` con `text-muted` es la pareja de las etiquetas de día (`ConversationView.tsx:185`). No se mide el contraste.

**`/privacy`.**
- `messages.kept` pasa a ser el texto de conservación.
- La sección de derechos pasa a llevar `deletion.request`, `deletion.remains` y el marcador de pendiente.
- `admin@rentradar.es` va como texto, no como enlace: el test exige que `/privacy` no tenga anclas.

**Panel.** Estilo estándar, sin CSS propio:
- `bodyclass` con `delete-confirmation`, para el botón rojo de Django;
- migas: Inicio › Usuarios › Cuentas › User N › Eliminar;
- `h1` «¿Eliminar esta cuenta?»;
- «Cuenta: {correo}»;
- «Se borrarán:» con una `ul`;
- la frase de las conservadas;
- el aviso de cifras en un `p`;
- el recordatorio destacado en `ul.messagelist > li.warning`;
- un `form` con `csrf_token`, `input type="submit"` «Sí, eliminar la cuenta» y un enlace `class="button cancel-link"` «No, volver» a la ficha.

En la ficha, un `li` en `object-tools-items` con «Eliminar la cuenta seleccionada».

## Maqueta aprobada
- **Bandeja y cabecera:**
  - «Cuenta eliminada» en el sitio de «Alias · Papel», con el mismo tamaño, color secundario y sin papel;
  - con el bien eliminado: «Bien eliminado» en el sitio del título, la imagen de «Otros» en la miniatura y sin enlace a la ficha;
  - el resto, como hoy.
- **Conversación:** el cuadro de escribir se sustituye por un párrafo en su misma posición, a todo el ancho, con alto mínimo de 44 px, fondo neutro, color secundario y el texto de la spec. Sin botón.
- **Panel:** página intermedia con el estilo estándar del panel:
  - título;
  - cuenta;
  - «Se borrarán»;
  - «Se conservarán»;
  - aviso de cifras;
  - recordatorio destacado;
  - los dos botones, el de eliminar en color de peligro.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| D-P1 Dónde vive el borrado | a) `users/deletion.py` coordina y cada app expone su pieza; b) todo en `users`, importando `Asset`, `Photo`, `Conversation` y `Message`; c) una app nueva | a | b incumple `test_architecture` (solo `assets` toca `Asset`) y mezcla dominios. c es una app para cuatro llamadas | Cinco funciones públicas nuevas y `WRITE_FUNCTIONS` pasa a tres |
| D-P2 Bloqueos | a) consultivo de la cuenta (la clave de la mensajería) y después `FOR UPDATE` de la fila; b) solo la fila; c) solo el consultivo | a | b: un envío de la propia cuenta podría insertar un mensaje entre la lectura y el borrado, y con el orden al revés habría abrazo mortal con la FK diferida. c: la comprobación de personal sin fila bloqueada | Una consulta más |
| D-P3 Ficheros | a) tras el bloque `atomic`, en la misma función, devolviendo los fallos; b) `transaction.on_commit`; c) en el panel | a | b: el panel no sabría cuántos fallaron y en los tests no se ejecuta. c: lógica en la interfaz | Si el proceso muere entre la confirmación y el borrado, quedan huérfanos (aceptado en D-4) |
| D-P4 Historial | a) el servicio escribe `LogEntry.log_actions` dentro de la transacción; b) `log_deletions` del panel antes de llamar; c) el panel, después | a | b deja una entrada falsa si el borrado falla (o obliga a quitar `durable`). c puede perder la entrada | El servicio conoce `LogEntry` y recibe `actor_id` |
| D-P5 Mecanismo del panel | a) URL propia `<id>/delete-account/` (GET confirma, POST ejecuta), la acción de la lista redirige y la ficha enlaza; b) la acción pinta la página y esta vuelve a la lista (patrón `delete_selected`), con otra vista para la ficha; c) solo la lista | a | b: dos caminos de confirmación. c incumple RF-1 | Sobrescribir `get_urls`, `changelist_view` y `render_change_form` |
| D-P6 Permiso | a) `has_delete_account_permission` = superusuario activo; b) permiso de modelo `delete_account` en `Meta.permissions` | a | b se puede asignar a personal (contradice D-1) y necesita una migración en `users` | Ninguno |
| D-P7 Regla de personal | a) una función `_is_protected` en el servicio, usada por todos; b) comprobar solo en el panel | a | b deja el servicio sin defensa y la mutación obligatoria sin efecto | Ninguno |
| D-P8 Selección vacía | a) sobrescribir `changelist_view` para la acción propia; b) aceptar el mensaje de Django | a (P-4) | b incumple el texto de RF-2 | Depende de un detalle interno de Django: se revisa al actualizarlo |
| D-P9 «Otra parte eliminada» | a) regla pura `other_party_gone` con `interested_id` y `owner_id` en las filas; b) anotación SQL | a | b repite la regla en SQL y en el envío | Dos columnas más en las filas (no salen por la lista blanca) |
| D-P10 Envío con carrera | a) releer la conversación con `select_for_update` dentro de la transacción; b) solo la lectura de fuera; c) capturar el `IntegrityError` de la confirmación | a | b: 500 si la conversación se borra entre medias. c: un error de la BD como control de flujo | Una consulta más por envío |
| D-P11 Bien nulo en el cliente | a) `asset: null` y la miniatura con `categoryImage("other")`; b) un objeto falso en el cliente | a | b: un bien que no existe con forma de bien | Comprobar nulos en tres componentes |
| D-P12 Vuelta atrás de la migración | a) la propia vuelta borra las desligadas (`RunPython` al final y `SET CONSTRAINTS ALL IMMEDIATE`); b) la vuelta falla si quedan y hay un paso previo explícito | a | b exige borrar a mano en la BD de desarrollo (shell o SQL, prohibido a los agentes) | Revertir borra el historial de las supervivientes: anotado |
| D-P13 Textos del panel | a) módulo puro con plurales a mano; b) `ngettext` y catálogos | a | b: un catálogo para un solo idioma | Ninguno |
| D-P14 Medición de la cuenta grande | a) test opcional (`--run-measurement`) en la BD de test con 25 bienes y 10 fotos cada uno; b) borrar la cuenta de demostración en desarrollo | a (C-6) | b destruye los datos de demostración | La medida no es la de la BD de desarrollo |

## Blast radius
**Backend.**
- `users/tests/test_admin.py:202-217`:
  - `test_the_delete_selected_action_is_not_offered` sigue igual;
  - `test_accounts_cannot_be_added_or_deleted_from_the_panel` pasa a `…with_the_standard_delete_page`, se parametriza con superusuario y con personal con `delete_user` (403 en GET y POST) y suma un visitante (302).

  Siguen siendo la prueba de RNF-1 para la vía estándar.
- `assets/tests/test_architecture.py`: `WRITE_FUNCTIONS` y `test_the_only_public_functions_of_the_service_are_the_two_writers` pasan a tres. `users/deletion.py` importará `delete_owned_assets`.
- `messaging/tests/test_api_contract.py:116-156`: claves de `Conversation` y `ConversationListItem`, y `asset` admite nulo.
- Claves exactas en `messaging/tests/`:
  - `test_api_conversations.py:29` y `:350`;
  - `test_api_open.py:39`;
  - `test_api_privacy.py:632`;
  - `test_inbox_selectors.py:25` (`INBOX_FIELDS`).
- `messaging/tests/test_limits.py:322-399` (orden del bloqueo, recuento e inserción, y reloj tras el bloqueo): la relectura va después del bloqueo; deben seguir en verde.
- Tests de consultas de la bandeja (`test_inbox_selectors.py:450`, `:478`, `:575`; `test_display_name_visibility.py:242`): no deben cambiar el número.
- Tests de `PROTECT` que **no** cambian y pasan a ser la guarda de RNF-3:
  - `assets/tests/test_models.py:280-290`;
  - `assets/tests/test_leaks.py:235-254`;
  - `assets/tests/test_deletion.py`;
  - `photos/tests/test_models.py:164-168`;
  - `messaging/tests/test_models.py:142-178`.

  `photos/tests/test_models.py:191` (`owner.delete()` sin dependencias) sigue igual.
- `photos/tests/test_delete_api.py:368-460`: `_discard` devuelve un número y no cambia lo que registra.
- `config/tests/test_migrations.py`.
- `core/tests/test_csrf_guard.py`: su recorrido se salta el resolvedor del panel (afirmación no verificada).

**Frontend.**
- `tsc -b` rompe todo dato de prueba sin `other_party_deleted` y todo acceso a `asset.` sin comprobar el nulo: se arreglan en T3.
- `LegalPages.test.ts:173-184` (la sección de derechos ya no es solo el marcador) y `:201` (la frase «sin límite de tiempo»).

**Documentos.**
- `docs/security.md:89`, `:117`, `:123` y `:137`.
- `docs/architecture.md:45`, `:100`, `:141` y `:211`, más una sección nueva «Borrado de cuenta (032)».

## Riesgos
| Riesgo | Mitigación |
|---|---|
| Django no promueve a `LEFT JOIN` alguna unión (`asset__category`, `asset__owner`) y la conversación desligada desaparece de la bandeja | Test de T2 con bandeja y detalle de una conversación con el bien y la otra parte nulos, y `sqlmigrate`/SQL capturado si falla |
| Abrazo mortal entre el borrado y escrituras concurrentes | Orden fijo: consultivo → fila de la cuenta → conversaciones por pk → mensajes → fotos → bienes. Las ventanas de carrera no se prueban (D-8) |
| Una acción de la propia cuenta en curso (abrir una conversación, subir una foto) pierde la carrera y la FK diferida falla al confirmar: 500 | Ver C-5 |
| El borrado falla por una referencia imprevista | `PROTECT` lo detiene todo y el panel dice «No se ha podido eliminar…». Test con un fallo forzado |
| La vuelta atrás de la migración borra conversaciones de supervivientes | Anotado en el plan y en `docs/security.md`; nunca sin el OK del responsable |
| La sobrescritura de `changelist_view` depende de detalles internos de Django | Test de la selección vacía; revisar al actualizar Django |
| Alguien activa `ATOMIC_REQUESTS` y el `durable=True` lanza `RuntimeError` | Hoy no está activado. El test de «no se puede anidar» lo documenta |
| T3 es un commit grande (contrato, cliente y pantalla) | RNF-6 obliga a cambiarlos juntos y `tsc` obliga a tratar el nulo en los componentes. Los datos de prueba van en el mismo commit |
| El cliente desplegado sin el backend, o al revés | Desplegar los dos a la vez (anotado para la 011) |
| Crear datos de prueba toca la BD de desarrollo | Autorizado por el responsable solo para las cuentas `t32-*`, sus bienes y `t31-a` (ver «Datos de prueba») |

## Estrategia de tests
Los tests van solo donde un fallo no se ve en el navegador: nada de clases CSS ni de tamaños.

| RF | Cómo se verifica |
|---|---|
| RF-1 | **pytest** (`test_admin_deletion.py`, `test_deletion_summary.py`, `test_deletion_texts.py`):<br>- el GET de la confirmación lleva el correo, las cinco cifras con su plural, el aviso, el recordatorio y los dos botones;<br>- el GET no borra nada (recuentos iguales);<br>- una cuenta pendiente y una vacía muestran la confirmación con ceros en plural («0 bienes»);<br>- la ficha de una cuenta normal tiene el enlace; la de una de personal y la que ve personal sin ser superusuario, no;<br>- `deletion_summary` cuenta solo lo de la cuenta: las fotos de sus bienes, sus mensajes, y separa las conversaciones conservadas (con mensajes de otra cuenta) de las borradas, incluidas las abiertas sin mensajes;<br>- `quantity`, `deletion_lines` y `kept_line` con 0, 1 y 2.<br>**Navegador**: la confirmación a 375 × 667, 1280 × 800 y 667 × 375 |
| RF-2 | **pytest**:<br>- selección vacía, dos cuentas, una cuenta de personal, la propia cuenta del superusuario, `<id>` inexistente, no numérico y ≥ 2³¹, en GET y en POST: su mensaje exacto, redirección, nada borrado y ningún 500;<br>- dos POST seguidos: el primero borra y el segundo recibe «La cuenta ya no existe.»;<br>- los mensajes no llevan detalles internos |
| RF-3 | **pytest** (`test_account_deletion.py`):<br>- tras el servicio no quedan la cuenta, sus bienes, los registros de sus fotos, sus mensajes, su `PhotoUploadWindow` ni las conversaciones vacías, y lo de terceros sigue intacto;<br>- con `delete_owned_assets` parcheado en `apps.users.deletion` para lanzar `DatabaseError`: no se borra ni se anula nada, no hay `LogEntry` y los ficheros siguen;<br>- el panel con ese fallo dice «No se ha podido eliminar la cuenta. No se ha borrado nada.» y el registro solo lleva la clase;<br>- el orden del SQL: bloqueo consultivo con `sender_lock_key(pk)` → `SELECT … FROM "users_user" … FOR UPDATE` → primer `DELETE`/`UPDATE`, todo en un mismo savepoint;<br>- dentro de otro `atomic` lanza `RuntimeError` y no borra nada |
| RF-4 | **pytest**:<br>- con `RecordingStorage`, cada fichero se borra con el registro ya borrado y sin savepoints abiertos;<br>- un almacén que falla en un fichero → devuelve 1, la base de datos queda confirmada y el registro lleva la clase y nunca la clave (centinela en `caplog`); con dos → 2;<br>- un fichero que ya no está no cuenta;<br>- un fallo de la transacción deja los ficheros;<br>- el panel muestra el aviso en singular y en plural.<br>**Mutación M4** |
| RF-5 | **pytest** (`test_detach_account.py` y el servicio):<br>- la superviviente conserva la conversación con solo sus mensajes;<br>- `last_message_at` es el de su último mensaje aunque la borrada escribiera después;<br>- `unread_count`, `unread_conversation_count` y `unread_counts` no cuentan los mensajes borrados;<br>- se borran enteras la conversación en la que solo escribió la borrada y la que el interesado abrió sin escribir y cuyo propietario se borra;<br>- dos conversaciones del mismo par en bienes distintos se conservan las dos con el bien nulo;<br>- al borrar después a la superviviente, la conversación desaparece;<br>- con la capa de canales falsa no se publica nada.<br>**Mutaciones M1 y M3** |
| RF-6 | **pytest** (`test_detached_reads.py` en T2, API en T3):<br>- bandeja y detalle de la superviviente interesada: `other_party_deleted: true`, `other_display_name: null` y `asset: null`;<br>- la superviviente propietaria ve el bien como hoy;<br>- `markConversationRead` → 200;<br>- `listMessages` → solo lo que queda;<br>- `openConversation` con el bien borrado → mismo `snapshot` que con un bien inexistente;<br>- un cursor emitido antes y que apunta a una conversación borrada → 400 `cursor_invalid`.<br>**vitest** (`party.test.ts`, `messaging.test.ts`):<br>- la presentación «eliminada» ignora el alias;<br>- el esquema acepta las dos formas nuevas.<br>**Navegador**: bandeja y cabecera a los tres anchos |
| RF-7 | **pytest**:<br>- el envío de la superviviente → `snapshot` igual al de una conversación inexistente;<br>- no se crea ningún `Message`;<br>- `transaction.on_commit` no recibe ningún aviso (antes de T2 falla con `TypeError` en `sorted`: falla por la razón esperada).<br>**Navegador**: el sustituto del cuadro de escribir; con la pantalla abierta antes del borrado, el envío muestra «Esta conversación ya no está disponible.» |
| RF-8 | **pytest**:<br>- una sola `LogEntry` nueva con `action_flag=DELETION`, `user=actor`, `object_repr == f"User {pk}"`, `object_id == str(pk)` y `change_message == ""`;<br>- el correo y el alias centinela no están en ningún campo de ninguna `LogEntry`;<br>- una entrada anterior de la cuenta (un cambio de `is_active` desde el panel) sigue idéntica;<br>- sin entrada si el borrado falla |
| RF-9 | **vitest** (`LegalPages.test.ts`):<br>- «Mensajes entre usuarios» lleva el texto nuevo y ya no contiene «sin límite de tiempo» ni «aún no existe»;<br>- «Cómo ejercer tus derechos» lleva la petición (correo de la cuenta, respuesta al correo, plazo de un mes, qué se borra, «Cuenta eliminada», la conversación vacía, volver como cuenta nueva) y «Qué queda» (12 meses, 5 minutos), y acaba con el marcador;<br>- sigue sin anclas ni citas de normas.<br>**Navegador**: `/privacy` a los tres anchos |

| RNF | Cómo se verifica |
|---|---|
| RNF-1 | **pytest**, una fila de la tabla por test:<br>- visitante y usuario sin personal: 302 a la entrada en la lista con la acción, en GET y POST de la URL propia y en la página estándar;<br>- personal sin superusuario (con `view_user` y `change_user`, y otra vez con `delete_user`): la acción no sale en la lista, forzarla no hace nada, la URL propia da 403 y la página estándar da 403;<br>- superusuario: la acción sale, `delete_selected` no, y la página estándar da 403.<br>Sin test de CSRF (la spec lo excluye) |
| RNF-2 | **pytest** con un alias centinela y un texto centinela de la cuenta borrada, que ya había escrito:<br>- tras el borrado, ningún `Message` con su `sender_id` y ninguna fila de `messaging_message` con el texto centinela (SQL sobre la tabla);<br>- en el cuerpo y las cabeceras de la bandeja, el detalle, los mensajes y el contador de la superviviente no aparece el alias;<br>- tampoco en el aviso que provoca la superviviente al marcar como leído (capa falsa).<br>**Mutaciones M1 y M2** |
| RNF-3 | Los tests de `PROTECT` existentes siguen en verde (ver «Blast radius»). Un test del panel sustituye `apps.users.admin.delete_account` por un espía: el POST lo llama una vez con `user_id` y `actor_id` y no borra nada por su cuenta |
| RNF-4 | **pytest**:<br>- un cliente con la cookie de la cuenta antes del borrado: `GET /api/v1/auth/session/` → `{"user": null}` y `GET /api/v1/conversations/` → 401;<br>- `session_user_id(clave)` → `None`;<br>- la fila de sesión sigue existiendo.<br>El cierre del canal lo cubre `test_consumer.py:290` (deja de resolver → 4401 en la siguiente revalidación).<br>**Navegador**: medida con el canal abierto, como en la 030 |
| RNF-5 | **pytest**:<br>- un tercero en `getConversation`, `listMessages`, `markConversationRead` y `sendMessage` sobre una conversación con la cuenta eliminada: `snapshot` igual al de `MISSING_ID`;<br>- un visitante: 401 `not_authenticated` sin datos.<br>**Mutación M6** |
| RNF-6 | **pytest** de contrato:<br>- `other_party_deleted` es booleano, obligatorio y de solo lectura;<br>- `asset` admite nulo;<br>- las claves son exactas.<br>Además:<br>- `diff` de `openapi.json` y `npm run api:check` en el mismo commit;<br>- **vitest**: la forma anterior (sin `other_party_deleted`) → `invalid`; `asset: null` con `other_party_deleted: false` o con `role: "owner"` → `invalid`; alias con la otra parte eliminada → `invalid` |
| RNF-7 | Revisión en la validación: `docs/security.md` y `/privacy` declaran cada dato que queda; la caché pública se comprueba con las cabeceras medidas (60 s y 300 s) |
| RNF-8 | **pytest**:<br>- `django_assert_num_queries` igual en la bandeja con 1 y con 6 conversaciones, mezclando desligadas y normales;<br>- `deletion_summary` con 5 consultas en una cuenta vacía y en una con 3 bienes, 5 fotos y 4 conversaciones |
| Accesibilidad y móvil | **Navegador** a 375 × 667, 1280 × 800 y 667 × 375:<br>- sin desbordes;<br>- el estado se dice con texto;<br>- el árbol de accesibilidad nombra la cabecera «Cuenta eliminada» y lee el sustituto;<br>- teclado y foco visible;<br>- consola sin errores, también en el panel |
| Caso límite: cuenta grande | `test_account_deletion.py::test_measure_a_large_account`, con `@pytest.mark.measurement` (`--run-measurement`): 25 bienes con 10 fotos cada uno; el tiempo se anota en `validation.md` (C-6) |

### Mutaciones obligatorias
Procedimiento de la 030, como en la 031:
- una mutación cada vez;
- copia del fichero en una carpeta fuera del repositorio;
- `sha256sum` del fichero de test y del mutado antes y después;
- la suite de la app tras cada una;
- se restaura y se comprueba que el `sha256` vuelve al original;
- se anotan en `validation.md`.

| # | Mutación | Debe fallar | Tarea |
|---|---|---|---|
| M1 | `messaging/services.py`: `detach_account` sin el `Message…filter(sender_id=…).delete()` | El borrado lanza `ProtectedError` y fallan los tests de RF-3 («todo borrado»), RNF-2 («ningún mensaje de la cuenta») y RF-5 | T4 |
| M2 | `messaging/serializers.py`: `conversation_data` sin la guarda que fuerza `other_display_name = None` con `other_party_gone` (C-1) | El test del invariante del contrato (fila con alias y `other_party_deleted` verdadero → respuesta con alias nulo) y el de privacidad de RNF-2 | T3 |
| M2b | Cliente: quitar la regla «otra parte eliminada ⇒ alias nulo» de los esquemas y la rama `deleted` de `party.ts` | vitest: «alias con la otra parte eliminada → `invalid`» y «la presentación eliminada ignora el alias» | T3 |
| M3 | `messaging/services.py`: los `update` de `detach_account` sin `last_message_at` | «La actividad es el último mensaje de la superviviente» | T4 |
| M4 | `users/deletion.py`: `delete_account` devuelve 0 sin llamar a `discard_photo_files` | «Los ficheros de la cuenta ya no están» y el aviso de fallos | T5 |
| M5 | `users/deletion.py`: `_is_protected` devuelve siempre `False` | Servicio: «una cuenta de personal no se borra». Panel: el POST directo sobre una cuenta de personal y la del propio superusuario | T5 y T7 |
| M6 | `messaging/selectors.py`: `conversation_for_participant` sin `participant_condition(user_id)` | El tercero que lee una conversación con la cuenta eliminada (500 en lugar del 404 uniforme), además de los tests de la 030 | T2 |

## Datos de prueba y recorrido de validación
Los datos de prueba en la BD de desarrollo están autorizados por el responsable en el mensaje de aprobación de la spec (cuentas `t32-*`, sus bienes, sesiones desde el shell de Django, y el borrado de `t31-a`, `t32-b` y `t32-su`); nunca `admin@…` ni la cuenta de demostración. Todo lo que se pueda se hace por la interfaz o por la API.

- **`t32-su`**: superusuario. Lo crea la sesión principal desde el shell de Django con la autorización del responsable.
- **`t32-a`, `t32-b` y `t32-c`**: registro por `/register` y aprobación en el panel con `t32-su`. Así tienen contraseña y no hace falta abrir sesiones desde el shell.
- **Bienes**: no hay API de alta. La sesión principal crea dos bienes de `t32-a` y uno de `t32-b` con `create_asset` y `update_asset` (estado activo) desde `manage.py shell`, y se anota en `validation.md`.
- **Fotos reales de `t32-a`**: imágenes generadas con Pillow en el contenedor (cuadrantes de color, sin EXIF ni GPS), subidas con la API real (`POST /api/v1/assets/{id}/photos/`) con la sesión y el CSRF de `t32-a`: tres fotos, seis ficheros en el volumen.
- **Conversaciones**, por la interfaz:
  - `t32-b` interesada en el bien 1 de `t32-a`; escriben las dos → se conserva con «Bien eliminado»;
  - `t32-b` abre el bien 2 de `t32-a` sin escribir → se borra;
  - `t32-a` interesada en el bien de `t32-b`; escriben las dos → se conserva para la propietaria con el bien vivo;
  - `t32-a` escribe a un bien de demostración sin respuesta → se borra;
  - `t32-c` con `t32-b`, que no se toca.
- **Alias**: `t32-a` pone un alias centinela.
- **`t31-a`**: se borra también con el panel (caso real que dejó la 031: `t30-b` conserva la conversación y ve «Cuenta eliminada» con su propio bien).

Recorrido (Chrome DevTools a 375 × 667, 1280 × 800 y 667 × 375, con la consola sin errores):
1. `/privacy`.
2. Panel con `t32-su`:
   - rechazos: ninguna, dos, `t32-su` y `t31-a` tras borrarla desde otra pestaña;
   - confirmación de `t32-a` con las cifras esperadas (2 bienes, 3 fotos, N mensajes, 2 conversaciones que se quedan sin mensajes; se conservarán 2);
   - «No, volver»;
   - confirmar → «Cuenta eliminada.»;
   - la entrada «User N» en el historial.
3. Antes de confirmar, `t32-b` deja abierta la conversación del bien 1. Tras el borrado, envía → «Esta conversación ya no está disponible.». Al recargar:
   - la bandeja y la cabecera muestran «Cuenta eliminada», «Bien eliminado» y la imagen de «Otros»;
   - el sustituto del cuadro de escribir;
   - recorrido con teclado y árbol de accesibilidad.
4. La conversación de `t32-b` como propietaria: «Cuenta eliminada», su bien como hoy y sin franja.
5. La pestaña de `t32-a`, abierta antes: el canal se cierra en ≤ 60 s (envoltorio de `WebSocket` con las horas, como en la 030) y al recargar está sin sesión.
6. **Petición real de punta a punta**, con la sesión de `t32-b` (`fetch` desde DevTools o `curl` con su cookie):
   - `GET /api/v1/conversations/` y el detalle: `other_party_deleted: true`, `other_display_name: null` y `asset: null`, sin el alias centinela ni el correo de `t32-a`;
   - con la cookie de `t32-c`: 404 en el detalle;
   - `ls /var/lib/rentradar/photos | wc -l` en el contenedor: 6 ficheros menos;
   - las URL públicas de las tres fotos responden 404 a una petición sin caché.
7. `t30-b` tras borrar `t31-a`.

## Afirmaciones no verificadas
| Afirmación | Cómo se verifica | Tarea |
|---|---|---|
| Con `null=True`, Django une con `LEFT OUTER JOIN` en `F("asset__title")`, `F("asset__category__slug")`, `F("asset__owner__is_active")`, `F("owner__display_name")` y `F("interested__display_name")` | Test de T2 (bandeja y detalle con nulos) | T2 |
| `sqlmigrate` da solo tres `DROP NOT NULL`, sin tocar las FK | `sqlmigrate` en la BD de test | T1 |
| La vuelta necesita `SET CONSTRAINTS ALL IMMEDIATE` para no fallar con «pending trigger events» y, con él, funciona | Test de la migración con `call_command("migrate", "messaging", "0001_initial")` dentro de `atomic` y `set_rollback` (patrón de `assets/tests/test_deletion.py`) | T1 |
| drf-spectacular publica un serializer anidado con `allow_null=True` como `allOf` y `nullable: true`, y openapi-typescript genera `ConversationAsset \| null` | Regeneración y `tsc` | T3 |
| En Django 5.2.20 (contenedor): `log_actions`, el aviso de `log_deletion`, `changelist_view` con la selección vacía y `has_<x>_permission` funcionan como en 5.2.17 | Context7 o leer el código en el contenedor | T5, T7 |
| `select_for_update(of=("self",))` con `values_list` y una unión por `asset__owner_id` compila y bloquea solo `photos_photo` | SQL capturado | T5 |
| `Count("pk", filter=Exists(...))` dentro de `aggregate` compila (precedente: `unread_counts`) | Test de T6 | T6 |
| El collector borra mensajes, conversaciones, fotos y bienes con un número de consultas que no depende de las filas | Medición opcional y SQL capturado | T5 |
| La plantilla `admin/users/user/change_form.html` de la app tiene prioridad sobre la de Django con `APP_DIRS` | Test del enlace de la ficha | T7 |
| El recorrido de `test_csrf_guard.py` se salta el resolvedor del panel | Suite de `core` | T7 |
| PostgreSQL no reutiliza el identificador de una cuenta borrada | Documentación de la secuencia o identidad; no se prueba | — |
| El orden de bloqueos evita el abrazo mortal con la FK diferida | Razonamiento; las ventanas no se prueban (D-8) | — |
| `t31-a` sigue con su conversación y los mensajes de las dos partes (031) | Antes de la validación, desde el panel (cifras) | Validación |

## Orden de tareas sugerido
1. **T1. Las tres claves de la conversación admiten nulo.** RF-3, RF-5
   - Commit: `feat(messaging): let conversation keys become null`.
   - Hecho cuando:
     - `sqlmigrate` muestra solo los tres `DROP NOT NULL`;
     - los tests de nulos y de vuelta atrás están en verde;
     - no hay migraciones pendientes y la suite está en verde.
   - Se para y se pide el `migrate`.
2. **T2. Lecturas y envío con claves nulas.** RF-6, RF-7, RNF-5, RNF-8
   - Commit: `feat(messaging): serve conversations whose other party is gone`.
   - Hecho cuando:
     - las filas de la bandeja y del detalle salen con nulos con el mismo número de consultas;
     - el envío de la superviviente da el 404 byte a byte;
     - el tercero da 404 en las cuatro operaciones;
     - «Contactar» y el cursor dan sus respuestas de siempre;
     - M6 anotada.
3. **T3. Contrato y pantalla de la superviviente.** RF-6, RF-7, RNF-2, RNF-6
   - Commit: `feat(messaging): show a deleted party and a deleted asset`.
   - Hecho cuando:
     - `openapi.json`, `schema.gen.ts` y los esquemas Zod cambian juntos;
     - `api:check`, vitest, build y eslint están en verde;
     - los tests de contrato del backend están en verde;
     - M2 y M2b anotadas.
4. **T4. Pieza de la mensajería del borrado.** RF-5, RNF-2
   - Commit: `feat(messaging): detach a deleted account from its conversations`.
   - Hecho cuando: los casos de RF-5 están en verde, y M1 y M3 anotadas.
5. **T5. Servicio de borrado de cuenta.** RF-3, RF-4, RF-8, RNF-2, RNF-3, RNF-4
   - Commit: `feat(users): delete an account with its assets, photos and messages`.
   - Hecho cuando:
     - los tests del servicio, de los ficheros, del historial y de las sesiones están en verde;
     - `test_architecture` tiene tres escrituras;
     - la medición opcional se ha ejecutado;
     - M4 y M5 (servicio) anotadas.
6. **T6. Cifras de la confirmación y textos del panel.** RF-1, RF-2, RF-4, RNF-8
   - Commit: `feat(users): count what an account deletion removes`.
   - Hecho cuando: las cifras se calculan en 5 consultas en los dos casos y los plurales con 0, 1 y 2 están en verde.
7. **T7. Acción del panel.** RF-1, RF-2, RF-8, RNF-1, RNF-3
   - Commit: `feat(users): delete an account from the admin panel`.
   - Hecho cuando:
     - hay un test por fila de la tabla de permisos;
     - están en verde los rechazos y el doble envío;
     - los dos tests de «sin borrado» están renombrados y ampliados;
     - `manage.py check` sin avisos;
     - M5 (panel) anotada.
8. **T8. `/privacy`.** RF-9
   - Commit: `feat(legal): explain account deletion in the privacy page`.
   - Hecho cuando: `LegalPages.test.ts` vigila los textos nuevos y la ausencia de los viejos, y build y eslint están en verde.
9. **T9. Documentación y validación preparada.** RNF-7
   - Commit: `docs(032): record account deletion and what it leaves behind`.
   - Hecho cuando:
     - `docs/security.md` y `docs/architecture.md` dejan de dar el borrado, el alias y los mensajes como pendientes de la 014 y anotan lo que queda (historial seudónimo, cachés, sesiones, vuelta atrás de la 0002, límite de C-5);
     - `validation.md` tiene el recorrido y los datos de prueba.

## Conflictos con la spec (resueltos)
Resueltos al aprobar el responsable la spec y su implementación entera. La redacción de la spec que cambia va en un commit aparte.
- **C-1. Mutación del alias.** El alias es una columna de la fila de la cuenta, que se borra, y el `Exists` de la 031 ya da `null` con la clave nula. Se adopta la guarda en el servidor: `conversation_data` fuerza `other_display_name = None` cuando `other_party_gone` es verdadero, porque es el invariante del contrato (D-7) y no depende de cómo se obtenga la fila. M2 quita esa línea y hace fallar su test; la regla equivalente del cliente (esquema y `party.ts`) lleva su propia mutación (M2b).
- **C-2. «Recálculo de la actividad y los no leídos».** Solo `last_message_at` se guarda; los no leídos se calculan sobre `Message`. M3 cubre la actividad y M1 cubre los no leídos (sin borrar los mensajes, su test falla).
- **C-3. Concordancia.** «Se conservará 1 conversación…» y «Se conservarán N conversaciones…». La spec se corrige.
- **C-4. Franja de «podéis seguir escribiéndoos».** No se pinta cuando la otra parte está eliminada; la etiqueta «Pausado» de la cabecera se queda. La spec lo recoge en RF-7.
- **C-5. Carrera con una acción de la propia cuenta.** El envío, de las dos partes, queda cubierto con la relectura bloqueada. Abrir una conversación o subir una foto de la cuenta que se borra, si pierde la carrera, falla al confirmar con la clave diferida y da un error del servidor. Límite registrado junto a D-8: ventana de milisegundos, cuenta ya en borrado y su siguiente petición da 401. La spec lo recoge en los casos límite.
- **C-6. Cuenta grande.** La medición es opcional y en la base de test (25 bienes con 10 fotos cada uno), anotada en `validation.md`; no se destruye la cuenta de demostración. La spec se corrige.

## Skills que aplican
- `sdd`: flujo, una tarea cada vez y validación.
- `django-drf`:
  - capas;
  - 404 frente a 403;
  - `django_assert_num_queries`;
  - migraciones (preguntar antes, `sqlmigrate` en la BD de test, funciones de migración con apps históricas);
  - fugas (centinela, `caplog`, `sensitive_variables`);
  - pruebas de mecanismo.
- Context7 para:
  - Django 5.2: `ModelAdmin.get_urls`, `admin_view`, acciones con `permissions`, `changelist_view`, `render_change_form`, `LogEntry.log_actions`, `select_for_update(of=…)` y promoción de uniones;
  - drf-spectacular 0.30: serializer anidado con `allow_null`;
  - openapi-typescript;
  - Zod 4: `strictObject`, `nullable` y `refine` encadenados.
- MCP de Chrome DevTools para la validación.

Comandos:
- `docker compose exec backend pytest -q` y `docker compose exec backend pytest -q --run-measurement apps/users/tests/test_account_deletion.py`
- `docker compose exec backend sh -c "ruff check . && ruff format --check ."`
- En `frontend/`: `npx vitest run`, `npm run build`, `npx eslint <ficheros>`, `npm run api:gen` y `npm run api:check`

Línea base: backend con 5 717 pruebas pasadas y 58 omitidas; vitest con 94 ficheros y 3 258 pruebas.
