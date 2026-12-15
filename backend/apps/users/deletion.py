from django.contrib.admin.models import DELETION, LogEntry
from django.db import transaction
from django.views.decorators.debug import sensitive_variables

from apps.assets.services import delete_owned_assets
from apps.messaging.services import detach_account, lock_account
from apps.photos.services import delete_photo_records_of_owner, discard_photo_files
from apps.users.models import User


class AccountGone(Exception):
    pass


class StaffAccount(Exception):
    pass


def _is_protected(*, is_staff, is_superuser):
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
        elif _is_protected(is_staff=user.is_staff, is_superuser=user.is_superuser):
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

    # Fuera del bloque y de cualquier except: sin contexto ni valores
    if failure is not None:
        raise failure
    # Ya confirmado: un fichero que falla queda para la limpieza de huérfanos
    return discard_photo_files(storage=storage, storage_keys=keys)
