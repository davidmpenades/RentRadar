from django.conf import settings
from django.contrib.auth import (
    BACKEND_SESSION_KEY,
    HASH_SESSION_KEY,
    SESSION_KEY,
    load_backend,
)
from django.http.cookie import parse_cookie
from django.utils.crypto import constant_time_compare

from apps.core.session_store import SessionStore


def session_key_from_headers(headers) -> str | None:
    cookies = "; ".join(
        value.decode("latin-1") for name, value in headers if name == b"cookie"
    )
    return parse_cookie(cookies).get(settings.SESSION_COOKIE_NAME)


def session_user_id(session_key) -> int | None:
    """Cuenta de una sesión viva, o None. Solo lee: no crea ni cierra sesiones."""
    store = SessionStore(session_key)
    # Una clave mal formada queda en None sin consultar nada
    if store.session_key is None:
        return None
    data = store.load()
    user_id = data.get(SESSION_KEY)
    backend_path = data.get(BACKEND_SESSION_KEY)
    stored_hash = data.get(HASH_SESSION_KEY)
    if user_id is None or stored_hash is None:
        return None
    if backend_path not in settings.AUTHENTICATION_BACKENDS:
        return None
    # No se usa auth.get_user: cierra la sesión o rota su clave al verificar (escribe)
    user = load_backend(backend_path).get_user(user_id)
    if user is None:
        return None
    if not _hash_matches(user, stored_hash):
        return None
    return user.pk


def _hash_matches(user, stored_hash) -> bool:
    if constant_time_compare(stored_hash, user.get_session_auth_hash()):
        return True
    # Una sesión de antes de rotar la clave vale con las de reserva, igual que en Django
    return any(
        constant_time_compare(stored_hash, fallback_hash)
        for fallback_hash in user.get_session_auth_fallback_hash()
    )
