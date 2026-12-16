from datetime import datetime

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.db.models import F, Value
from django.db.models.functions import Coalesce
from django.views.decorators.debug import sensitive_variables

from apps.core.db import CONSTRAINT_VIOLATED, run_guarded
from apps.core.errors import (
    UNMAPPED_ERROR,
    DomainValidationError,
    translate_validation_error,
)
from apps.core.text import contains_lone_surrogate
from apps.users.display_name import display_name_error, normalize_display_name
from apps.users.models import User

EMAIL_EMPTY = "email_empty"
EMAIL_INVALID = "email_invalid"
EMAIL_CONTROL_CHAR = "email_control_char"
EMAIL_TOO_LONG = "email_too_long"
EMAIL_TAKEN = "email_taken"
PASSWORD_REQUIRED = "password_required"
PASSWORD_INVALID = "password_invalid"
PASSWORD_TOO_LONG = "password_too_long"
PASSWORD_TOO_SHORT = "password_too_short"
PASSWORD_TOO_COMMON = "password_too_common"
PASSWORD_ENTIRELY_NUMERIC = "password_entirely_numeric"
PASSWORD_TOO_SIMILAR = "password_too_similar"
VALIDATION_FAILED = UNMAPPED_ERROR[1]

ERROR_CODES = frozenset(
    {
        EMAIL_EMPTY,
        EMAIL_INVALID,
        EMAIL_CONTROL_CHAR,
        EMAIL_TOO_LONG,
        EMAIL_TAKEN,
        PASSWORD_REQUIRED,
        PASSWORD_INVALID,
        PASSWORD_TOO_LONG,
        PASSWORD_TOO_SHORT,
        PASSWORD_TOO_COMMON,
        PASSWORD_ENTIRELY_NUMERIC,
        PASSWORD_TOO_SIMILAR,
        CONSTRAINT_VIOLATED,
        VALIDATION_FAILED,
    }
)

PASSWORD_MAX_LENGTH = 128

# Al cambiar el email solo se valida ese campo: los demás no se tocan
NON_EMAIL_FIELDS = frozenset(
    field.name for field in User._meta.fields if field.name != "email"
)

# (campo, código de Django) -> (campo, código de dominio)
DJANGO_CODES = {
    ("email", "blank"): ("email", EMAIL_EMPTY),
    ("email", "invalid"): ("email", EMAIL_INVALID),
    ("email", "control_char"): ("email", EMAIL_CONTROL_CHAR),
    ("email", "max_length"): ("email", EMAIL_TOO_LONG),
    ("email", "unique"): ("email", EMAIL_TAKEN),
    (NON_FIELD_ERRORS, EMAIL_TAKEN): ("email", EMAIL_TAKEN),
}

CONSTRAINT_CODES = {
    "users_user_email_key": ("email", EMAIL_TAKEN),
    "users_user_email_lower_unique": ("email", EMAIL_TAKEN),
}


def create_user(*, email, password):
    return _create_account(email, password, is_admin=False)


def create_user_without_password(*, email):
    # Sin contraseña usable: quien la fija es el responsable, después y en el servidor
    return _create_account(
        email, None, is_admin=False, password_errors=_accept_no_password
    )


def create_superuser(*, email, password):
    return _create_account(email, password, is_admin=True)


def register_user(*, email, password):
    # Pendiente de aprobación: no entra hasta que el responsable la active
    return _create_account(
        email,
        password,
        is_admin=False,
        is_active=False,
        password_errors=_registration_password_errors,
    )


def change_user_email(*, user, email):
    previous_email = user.email
    errors = {}
    if isinstance(email, str) or email is None:
        user.email = User.objects.normalize_email(email or "")
        if contains_lone_surrogate(user.email):
            errors["email"] = [EMAIL_INVALID]
        else:
            errors.update(_validation_errors(user, exclude=NON_EMAIL_FIELDS))
        if not errors:
            _, errors = run_guarded(
                lambda: user.save(update_fields=["email"]), CONSTRAINT_CODES
            )
    else:
        errors["email"] = [EMAIL_INVALID]
    if errors:
        user.email = previous_email
        raise DomainValidationError(errors)
    return user


def _accept_no_password(password, *, user):
    return []


def _basic_password_errors(password, *, user):
    if password is None or password == "":
        return [PASSWORD_REQUIRED]
    # make_password falla con un sustituto suelto: se rechaza antes de calcular el hash
    if not isinstance(password, str) or contains_lone_surrogate(password):
        return [PASSWORD_INVALID]
    if len(password) > PASSWORD_MAX_LENGTH:
        return [PASSWORD_TOO_LONG]
    return []


def _registration_password_errors(password, *, user):
    if password is None or password == "":
        return [PASSWORD_REQUIRED]
    # Los validadores de Django no frenan estos valores: se comprueban antes
    if (
        not isinstance(password, str)
        or "\x00" in password
        or contains_lone_surrogate(password)
    ):
        return [PASSWORD_INVALID]
    codes = [PASSWORD_TOO_LONG] if len(password) > PASSWORD_MAX_LENGTH else []
    return codes + _validator_codes(password, user)


def _validator_codes(password, user):
    try:
        validate_password(password, user=user)
    except ValidationError as exc:
        # Solo el código: el mensaje y los params pueden llevar datos
        return [error.code for error in exc.error_list]
    return []


def _create_account(
    email, password, *, is_admin, is_active=True, password_errors=_basic_password_errors
):
    errors = {}
    user = None
    if isinstance(email, str) or email is None:
        normalized = User.objects.normalize_email(email or "")
        if contains_lone_surrogate(normalized):
            errors["email"] = [EMAIL_INVALID]
        else:
            user = User(
                email=normalized,
                is_staff=is_admin,
                is_superuser=is_admin,
                is_active=is_active,
            )
            errors.update(_validation_errors(user, exclude={"password"}))
    else:
        errors["email"] = [EMAIL_INVALID]
    password_codes = password_errors(password, user=user)
    if password_codes:
        errors["password"] = password_codes
    if not errors:
        user.set_password(password)
        _, errors = run_guarded(user.save, CONSTRAINT_CODES)
    if errors:
        raise DomainValidationError(errors)
    return user


def _validation_errors(user, *, exclude):
    try:
        user.full_clean(exclude=exclude)
    except ValidationError as exc:
        return translate_validation_error(exc, DJANGO_CODES)
    return {}


def _aware(moment):
    if not isinstance(moment, datetime) or moment.utcoffset() is None:
        raise ValueError("now_not_aware")
    return moment


# Sin valores locales en un informe de error: el alias es un dato personal
@sensitive_variables()
def save_display_name(*, user_id, display_name, clock) -> None:
    # El valor llega ya limpio de las reglas; si no, es un fallo del llamador
    if (
        display_name_error(display_name) is not None
        or normalize_display_name(display_name) != display_name
    ):
        raise ValueError("display_name_not_clean")
    now = _aware(clock())
    # Un solo UPDATE de dos columnas: nunca user.save(), que reescribiría el resto
    User.objects.filter(pk=user_id).update(
        display_name=display_name,
        display_name_decided_at=Coalesce(F("display_name_decided_at"), Value(now)),
    )


def mark_display_name_decided(*, user_id, clock) -> bool:
    now = _aware(clock())
    # Nunca sobrescribe una decisión anterior
    changed = User.objects.filter(
        pk=user_id, display_name_decided_at__isnull=True
    ).update(display_name_decided_at=now)
    return changed == 1
