import io
from dataclasses import dataclass

from django.conf import settings
from django.core.exceptions import SuspiciousOperation
from django.core.files.uploadhandler import FileUploadHandler, SkipFile
from django.http.multipartparser import MultiPartParser, MultiPartParserError

from apps.core.api import ApiError
from apps.photos.errors import PhotoInputError

MAX_FILE_BYTES = 15_728_640
FILE_FIELD = "file"


@dataclass(frozen=True)
class PhotoForm:
    # El original en memoria y sin nombre; los campos de texto, en crudo
    file: io.BytesIO
    size: int
    fields: dict[str, str]


@dataclass(frozen=True)
class _ReceivedFile:
    file: io.BytesIO
    size: int

    # Django cierra los ficheros ya entregados cuando el analizador falla
    def close(self):
        self.file.close()


class SinglePhotoUploadHandler(FileUploadHandler):
    def __init__(self, request=None, *, max_bytes=MAX_FILE_BYTES):
        super().__init__(request)
        self.max_bytes = max_bytes
        self.file_fields = []
        self.received = None
        self.too_many = False
        self.too_large = False
        self._total = 0

    def new_file(self, field_name, *args, **kwargs):
        # Sin llamar a super(): guardaría el nombre original del fichero
        self.file_fields.append(field_name)
        if len(self.file_fields) > 1:
            self.too_many = True
            # Salta solo esta parte: el analizador sigue leyendo los campos siguientes
            raise SkipFile
        self.file = io.BytesIO()

    def receive_data_chunk(self, raw_data, start):
        self._total += len(raw_data)
        if self._total > self.max_bytes:
            self.too_large = True
            # Lo recibido se suelta y el exceso no se guarda
            self.file.close()
            raise SkipFile
        self.file.write(raw_data)

    def file_complete(self, file_size):
        self.file.seek(0)
        self.received = _ReceivedFile(self.file, file_size)
        return self.received


def read_photo_form(http_request, *, field_names):
    if http_request.content_type != "multipart/form-data":
        raise ApiError("invalid_request")
    handler = SinglePhotoUploadHandler(http_request)
    post = _parse(http_request, handler)
    if post is None:
        raise ApiError("invalid_request")
    _check(handler, post, field_names)
    return PhotoForm(
        file=handler.received.file,
        size=handler.received.size,
        fields={name: post[name] for name in field_names if name in post},
    )


def _parse(http_request, handler):
    # El error se lanza fuera del except: no arrastra nada de lo recibido
    encoding = http_request.encoding or settings.DEFAULT_CHARSET
    try:
        parser = MultiPartParser(http_request.META, http_request, [handler], encoding)
        post, _ = parser.parse()
    except (MultiPartParserError, SuspiciousOperation):
        return None
    return post


def _check(handler, post, field_names):
    # Un texto llamado «file» es un fichero de nombre vacío: no es un campo desconocido
    unknown_text = any(name != FILE_FIELD and name not in field_names for name in post)
    if unknown_text or any(name != FILE_FIELD for name in handler.file_fields):
        raise PhotoInputError("non_field", "field_unknown")
    for name in field_names:
        if len(post.getlist(name)) > 1:
            raise PhotoInputError(name, "field_repeated")
    if handler.too_many:
        raise PhotoInputError(FILE_FIELD, "file_too_many")
    if handler.too_large:
        raise PhotoInputError(FILE_FIELD, "file_too_large")
    if handler.received is None:
        raise PhotoInputError(FILE_FIELD, "file_required")
