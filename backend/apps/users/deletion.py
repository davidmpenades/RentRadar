from dataclasses import dataclass

from django.contrib.admin.models import DELETION, LogEntry
from django.contrib.auth import SESSION_KEY
from django.contrib.sessions.models import Session
from django.db import transaction
from django.views.decorators.debug import sensitive_variables

from apps.assets.selectors import owned_asset_count
from apps.assets.services import delete_owned_assets
from apps.messaging.selectors import account_messaging_totals
from apps.messaging.services import detach_account, lock_account
from apps.photos.selectors import owned_photo_count
from apps.photos.services import delete_photo_records_of_owner, discard_photo_files
from apps.users.models import User


class AccountGone(Exception):
    pass


class StaffAccount(Exception):
    pass


@dataclass(frozen=True)
class DeletionSummary:
    email: str
    assets: int
    photos: int
    messages: int
    conversations_deleted: int
    conversations_kept: int


def delete_sessions_of(*, user_id):
    # La sesión no apunta a la cuenta: se decodifica cada una para ver de quién es
    owned = [
        session.pk
        for session in Session.objects.iterator()
        if session.get_decoded().get(SESSION_KEY) == str(user_id)
    ]
    Session.objects.filter(pk__in=owned).delete()


def is_protected_account(*, is_staff, is_superuser):
    # La única regla de «cuenta de personal»: esas cuentas no se borran desde aquí
    return is_staff or is_superuser


# Todas las variables: la instancia de la cuenta trae el correo y el alias
@sensitive_variables()
def delete_account(*, user_id, actor_id, storage) -> int:
    failure = None
    keys = []
    with transaction.atomic(durable=True):
        # Primero el bloqueo de la cuenta y luego la fila, como un envío en curso
        lock_account(user_id)
        user = User.objects.select_for_update().filter(pk=user_id).first()
        if user is None:
            failure = AccountGone()
        elif is_protected_account(
            is_staff=user.is_staff, is_superuser=user.is_superuser
        ):
            failure = StaffAccount()
        else:
            detach_account(user_id=user_id)
            keys = delete_photo_records_of_owner(owner_id=user_id)
            delete_owned_assets(owner_id=user_id)
            # Solo queda «User N» y quién lo hizo: sin correo ni alias
            LogEntry.objects.log_actions(
                user_id=actor_id,
                queryset=[user],
                action_flag=DELETION,
                single_object=True,
            )
            user.delete()
            delete_sessions_of(user_id=user_id)

    # Fuera del bloque y de cualquier except: sin contexto ni valores
    if failure is not None:
        raise failure
    # Ya confirmado: un fichero que falla queda para la limpieza de huérfanos
    return discard_photo_files(storage=storage, storage_keys=keys)


# Todas las variables: trae el correo de la cuenta
@sensitive_variables()
def deletion_summary(*, user_id) -> DeletionSummary:
    # Solo lee: las cifras son las de este momento y pueden cambiar antes de confirmar
    row = (
        User.objects.filter(pk=user_id)
        .values_list("email", "is_staff", "is_superuser")
        .first()
    )
    if row is None:
        raise AccountGone
    email, is_staff, is_superuser = row
    if is_protected_account(is_staff=is_staff, is_superuser=is_superuser):
        raise StaffAccount
    messages, deleted, kept = account_messaging_totals(user_id=user_id)
    return DeletionSummary(
        email=email,
        assets=owned_asset_count(owner_id=user_id),
        photos=owned_photo_count(owner_id=user_id),
        messages=messages,
        conversations_deleted=deleted,
        conversations_kept=kept,
    )
