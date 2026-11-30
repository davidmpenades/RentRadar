from datetime import datetime

from django.db import transaction

from apps.photos.errors import UploadWindowExceeded
from apps.photos.models import PhotoUploadWindow
from apps.photos.rules import window_decision


def count_upload(*, user_id, now) -> None:
    if not isinstance(now, datetime) or now.utcoffset() is None:
        raise ValueError("now_not_aware")

    # Transacción propia y duradera: el recuento queda aunque la subida falle después
    with transaction.atomic(durable=True):
        PhotoUploadWindow.objects.get_or_create(
            user_id=user_id, defaults={"window_start": now, "count": 0}
        )
        window = PhotoUploadWindow.objects.select_for_update().get(user_id=user_id)
        decision = window_decision(window.window_start, window.count, now)
        if decision.wait_seconds is None:
            window.window_start = decision.window_start
            window.count = decision.count
            window.save(update_fields=["window_start", "count"])

    # Fuera del bloque y de cualquier except: sin contexto ni valores
    if decision.wait_seconds is not None:
        raise UploadWindowExceeded(decision.wait_seconds)
