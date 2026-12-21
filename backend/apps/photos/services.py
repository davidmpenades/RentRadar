import logging
import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta
from threading import BoundedSemaphore

from django.core.files.base import ContentFile
from django.db import transaction

from apps.assets.selectors import AccessLevel, asset_access, lock_asset_row
from apps.photos.errors import (
    AssetNotVisible,
    InternalPhotoError,
    NotTheOwner,
    PhotoInputError,
    PhotoLimitReached,
    PhotoNotFound,
    ServiceBusy,
    UploadWindowExceeded,
)
from apps.photos.imaging import PREVIEW_FORMATS, identify, render_photo, render_preview
from apps.photos.models import Photo, PhotoUploadWindow
from apps.photos.rules import (
    MAX_PHOTOS_PER_ASSET,
    check_crop,
    parse_crop_fields,
    parse_preview_size,
    parse_public_id,
    whole_image_crop,
    window_decision,
)
from apps.photos.selectors import photo_count
from apps.photos.storage import file_names

logger = logging.getLogger("apps.photos")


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


class DecodeSlots:
    def __init__(self, slots):
        self._semaphore = BoundedSemaphore(slots)

    @contextmanager
    def reserve(self):
        # Sin hueco no se espera: la petición se rechaza antes de descodificar
        if not self._semaphore.acquire(blocking=False):
            raise ServiceBusy
        try:
            yield
        finally:
            self._semaphore.release()


def _owned_asset_id(public_id, user_id):
    # 404 si no lo ve y 403 si lo ve sin ser el propietario
    access = asset_access(public_id=public_id, user_id=user_id)
    if access.level is AccessLevel.NOT_VISIBLE:
        raise AssetNotVisible
    if access.level is not AccessLevel.OWNER:
        raise NotTheOwner
    return access.asset_id


def upload_photo(*, user_id, asset_ref, read_form, now, storage, decode_slots):
    public_id = parse_public_id(asset_ref)
    if public_id is None:
        raise PhotoInputError("asset", "asset_id_invalid")
    asset_id = _owned_asset_id(public_id, user_id)
    # Nivel superior y antes de leer nada: el recuento queda aunque la subida falle
    count_upload(user_id=user_id, now=now)
    if photo_count(asset_id=asset_id) >= MAX_PHOTOS_PER_ASSET:
        raise PhotoLimitReached

    form = read_form()
    try:
        rendered = _render_form(form, decode_slots)
        return _save_photo(
            asset_id=asset_id, rendered=rendered, storage=storage, now=now
        )
    finally:
        form.file.close()


def preview_photo(*, user_id, asset_ref, size_values, read_form, now, decode_slots):
    public_id = parse_public_id(asset_ref)
    if public_id is None:
        raise PhotoInputError("asset", "asset_id_invalid")
    _owned_asset_id(public_id, user_id)
    # Nivel superior y antes de leer nada: la vista previa también cuenta
    count_upload(user_id=user_id, now=now)

    form = read_form()
    try:
        identified = _image_guarded(
            identify, form.file.getvalue(), formats=PREVIEW_FORMATS
        )
        try:
            long_side = parse_preview_size(size_values)
            with decode_slots.reserve():
                return _image_guarded(render_preview, identified, long_side)
        finally:
            identified.image.close()
    finally:
        form.file.close()


def delete_photo(*, user_id, asset_ref, photo_ref, storage):
    asset_public_id = parse_public_id(asset_ref)
    if asset_public_id is None:
        raise PhotoInputError("asset", "asset_id_invalid")
    photo_public_id = parse_public_id(photo_ref)
    if photo_public_id is None:
        raise PhotoInputError("photo", "photo_id_invalid")
    asset_id = _owned_asset_id(asset_public_id, user_id)

    # Nivel superior: no cuenta en la ventana horaria ni lee el cuerpo
    storage_key = _delete_record(asset_id=asset_id, public_id=photo_public_id)
    if storage_key is None:
        raise PhotoNotFound
    # Con el registro ya confirmado: un fichero que falla queda huérfano
    _discard(storage, file_names(storage_key))


def _delete_record(*, asset_id, public_id):
    # Guarda también la confirmación de la transacción, no solo lo de dentro
    return _storage_guarded(
        _delete_in_transaction, asset_id=asset_id, public_id=public_id
    )


def _delete_in_transaction(*, asset_id, public_id):
    with transaction.atomic(durable=True):
        # Primero el bien y luego la foto, como la subida: así no se cruzan
        lock_asset_row(asset_id=asset_id)
        # Filtrar por el bien: una foto de otro bien no se borra con este identificador
        photo = (
            Photo.objects.select_for_update()
            .filter(public_id=public_id, asset_id=asset_id)
            .first()
        )
        if photo is None:
            return None
        photo.delete()
        return photo.storage_key


def _render_form(form, decode_slots):
    identified = _image_guarded(identify, form.file.getvalue())
    try:
        crop = parse_crop_fields(form.fields)
        shape = check_crop(crop, identified.oriented_size)
        # Solo la descodificación va dentro del hueco
        with decode_slots.reserve():
            return _image_guarded(render_photo, identified, crop, shape)
    finally:
        identified.image.close()


def render_whole_photo(data):
    # Sin hueco de descodificación: es un proceso de consola, no una petición
    identified = _image_guarded(identify, data)
    try:
        crop = whole_image_crop(identified.oriented_size)
        shape = _image_guarded(check_crop, crop, identified.oriented_size)
        return _image_guarded(render_photo, identified, crop, shape)
    finally:
        identified.image.close()


def add_photos_if_none(*, asset_id, rendered, now, storage) -> bool:
    names = [file_names(secrets.token_hex(16)) for _ in rendered]
    confirming = False
    try:
        for (large_name, thumbnail_name), photo in zip(names, rendered, strict=True):
            storage.save(large_name, ContentFile(photo.large))
            storage.save(thumbnail_name, ContentFile(photo.thumbnail))
        with transaction.atomic(durable=True):
            lock_asset_row(asset_id=asset_id)
            # Con el bien bloqueado, nadie puede haberle dado fotos entre medias
            if photo_count(asset_id=asset_id) > 0:
                return False
            for index, ((large_name, _), photo) in enumerate(
                zip(names, rendered, strict=True)
            ):
                Photo.objects.create(
                    asset_id=asset_id,
                    storage_key=large_name.removesuffix("-large.webp"),
                    width=photo.width,
                    height=photo.height,
                    created_at=now + timedelta(microseconds=index),
                )
            # Desde aquí lo que falle es la confirmación de la transacción
            confirming = True
            return True
    finally:
        # Un huérfano es mejor que un registro sin ficheros si falla la confirmación
        if not confirming:
            for pair in names:
                _discard(storage, pair)


def _save_photo(*, asset_id, rendered, storage, now):
    key = secrets.token_hex(16)
    names = file_names(key)
    photo = None
    confirming = []
    try:
        photo = _storage_guarded(
            _write_and_insert,
            asset_id=asset_id,
            key=key,
            names=names,
            rendered=rendered,
            storage=storage,
            now=now,
            confirming=confirming,
        )
    finally:
        # Sin foto no debe quedar ningún fichero, salvo si falló la confirmación:
        # no se sabe si la base de datos la aplicó y un huérfano es mejor que un
        # registro sin ficheros
        if photo is None and not confirming:
            _discard(storage, names)
    if photo is None:
        raise PhotoLimitReached
    return photo


def _write_and_insert(*, asset_id, key, names, rendered, storage, now, confirming):
    large_name, thumbnail_name = names
    storage.save(large_name, ContentFile(rendered.large))
    storage.save(thumbnail_name, ContentFile(rendered.thumbnail))
    with transaction.atomic(durable=True):
        lock_asset_row(asset_id=asset_id)
        # Con el bien bloqueado, otra subida no puede haber llegado a 10 entre medias
        if photo_count(asset_id=asset_id) >= MAX_PHOTOS_PER_ASSET:
            return None
        photo = Photo.objects.create(
            asset_id=asset_id,
            storage_key=key,
            width=rendered.width,
            height=rendered.height,
            created_at=now,
        )
        # Desde aquí lo que falle es la confirmación de la transacción
        confirming.append(photo)
        return photo


def delete_photo_records_of_owner(*, owner_id):
    # Dentro de la transacción de quien borra la cuenta; devuelve las claves a borrar
    rows = list(
        Photo.objects.select_for_update(of=("self",))
        .filter(asset__owner_id=owner_id)
        .order_by("pk")
        .values_list("pk", "storage_key")
    )
    Photo.objects.filter(pk__in=[pk for pk, _ in rows]).delete()
    return [key for _, key in rows]


def discard_photo_files(*, storage, storage_keys) -> int:
    # Con los registros ya confirmados: devuelve cuántos ficheros no se pudieron borrar
    return sum(_discard(storage, file_names(key)) for key in storage_keys)


def _discard(storage, names):
    failed = 0
    for name in names:
        # A mejor esfuerzo: un fallo al borrar no cambia el resultado de la petición
        try:
            storage.delete(name)
        except Exception as error:
            failed += 1
            logger.error("photo cleanup failed: %s", type(error).__name__)
    return failed


def _image_guarded(call, *args, **kwargs):
    # Lo que falle al descodificar o renderizar es culpa del fichero, no del servidor
    failure = None
    out_of_memory = False
    try:
        return call(*args, **kwargs)
    except (PhotoInputError, ServiceBusy):
        raise
    except Exception as error:
        failure = type(error).__name__
        out_of_memory = isinstance(error, MemoryError)
    # Solo el tipo y fuera del except: ni el mensaje ni el contexto del fallo
    logger.warning("photo image processing failed: %s", failure)
    if out_of_memory:
        raise ServiceBusy
    raise PhotoInputError("file", "file_unprocessable")


def _storage_guarded(call, *args, **kwargs):
    # Todo fallo que no sea un error de entrada es interno; solo envuelve esta llamada
    failure = None
    try:
        return call(*args, **kwargs)
    except (PhotoInputError, ServiceBusy, PhotoLimitReached):
        raise
    except Exception as error:
        failure = type(error).__name__
    logger.error("photo processing failed: %s", failure)
    raise InternalPhotoError
