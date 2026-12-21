from django.http import HttpResponse
from django.utils import timezone
from django.utils.cache import patch_cache_control, patch_vary_headers
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, Throttled
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.assets.selectors import AccessLevel, asset_access
from apps.core.api import ApiError
from apps.core.csrf import CsrfEnforcedMixin, SessionAfterCsrfAuthentication
from apps.core.middleware import mark_response_cookieless
from apps.core.serializers import ApiErrorSerializer
from apps.core.throttling import IpRateThrottle
from apps.photos.errors import (
    AssetNotVisible,
    InternalPhotoError,
    NotTheOwner,
    PhotoInputError,
    PhotoLimitReached,
    PhotoNotFound,
    PhotoStorageUnavailable,
    ServiceBusy,
    UploadWindowExceeded,
)
from apps.photos.rules import PHOTO_SIZES, parse_photo_size, parse_public_id
from apps.photos.selectors import owned_photo_key, visible_photo_key
from apps.photos.serializers import (
    PhotoErrorSerializer,
    PhotoPreviewSerializer,
    PhotoSerializer,
    PhotoUploadSerializer,
)
from apps.photos.services import (
    DecodeSlots,
    delete_photo,
    preview_photo,
    upload_photo,
)
from apps.photos.storage import photo_storage, read_photo
from apps.photos.upload import read_photo_form

PUBLIC_PHOTO_MAX_AGE = 300

CROP_FIELDS = ("crop_left", "crop_top", "crop_width", "crop_height")
DECODINGS_AT_ONCE = 2

# Una sola instancia por proceso: los tests ponen otra
DECODE_SLOTS = DecodeSlots(DECODINGS_AT_ONCE)

CSRF_HEADER = OpenApiParameter(
    "X-CSRFToken",
    OpenApiTypes.STR,
    OpenApiParameter.HEADER,
    required=True,
    description="Igual al valor de la cookie csrftoken.",
)
ASSET_ID = OpenApiParameter(
    "asset_id",
    OpenApiTypes.STR,
    OpenApiParameter.PATH,
    description="Identificador público del bien: UUID en minúsculas con guiones.",
)
PHOTO_ID = OpenApiParameter(
    "photo_id",
    OpenApiTypes.STR,
    OpenApiParameter.PATH,
    description="Identificador público de la foto: UUID en minúsculas con guiones.",
)
PREVIEW_SIZE = OpenApiParameter(
    "size",
    OpenApiTypes.INT,
    OpenApiParameter.QUERY,
    required=False,
    enum=[1024, 2048],
    description="Lado largo de la vista previa en píxeles; sin él, 1024.",
)


DOMAIN_ERRORS = (
    AssetNotVisible,
    PhotoNotFound,
    NotTheOwner,
    UploadWindowExceeded,
    PhotoLimitReached,
    ServiceBusy,
    InternalPhotoError,
    PhotoInputError,
)


def api_error_of(error):
    # Foto inexistente y bien no visible dan el mismo 404
    if isinstance(error, (AssetNotVisible, PhotoNotFound)):
        return NotFound()
    if isinstance(error, NotTheOwner):
        return PermissionDenied()
    if isinstance(error, UploadWindowExceeded):
        return Throttled(wait=error.wait_seconds)
    if isinstance(error, PhotoLimitReached):
        return ApiError("photo_limit_reached")
    if isinstance(error, ServiceBusy):
        return ApiError("service_busy")
    if isinstance(error, PhotoInputError):
        return ApiError("invalid_fields", {error.field: [error.code]})
    return ApiError("internal_error")


class AssetPhotoListView(CsrfEnforcedMixin, APIView):
    # El token se exige antes de autenticar y el cuerpo se lee con su propio lector
    csrf_before_authentication = True
    limits_request_body = True
    authentication_classes = [SessionAfterCsrfAuthentication]
    permission_classes = [IsAuthenticated]
    parser_classes = []
    http_method_names = ["post"]

    @extend_schema(
        operation_id="uploadAssetPhoto",
        tags=["photos"],
        # La misma cookie de sesión que el resto; la clase propia no tiene esquema
        auth=[{"cookieAuth": []}],
        parameters=[ASSET_ID, CSRF_HEADER],
        request={"multipart/form-data": PhotoUploadSerializer},
        responses={
            201: PhotoSerializer,
            400: PhotoErrorSerializer,
            401: ApiErrorSerializer,
            403: ApiErrorSerializer,
            404: ApiErrorSerializer,
            409: ApiErrorSerializer,
            413: ApiErrorSerializer,
            429: ApiErrorSerializer,
            500: ApiErrorSerializer,
            503: ApiErrorSerializer,
        },
    )
    def post(self, request, asset_id):
        # DRF no conserva el boundary en content_type: el lector necesita la de Django
        http_request = request._request
        translated = None
        try:
            photo = upload_photo(
                user_id=request.user.pk,
                asset_ref=asset_id,
                read_form=lambda: read_photo_form(
                    http_request, field_names=CROP_FIELDS
                ),
                now=timezone.now(),
                storage=photo_storage(),
                decode_slots=DECODE_SLOTS,
            )
        except DOMAIN_ERRORS as error:
            translated = api_error_of(error)
        # Se lanza fuera del except: el error de dominio no queda como contexto
        if translated is not None:
            raise translated

        response = Response(PhotoSerializer(photo).data, status=status.HTTP_201_CREATED)
        patch_cache_control(response, no_store=True)
        return response


class AssetPhotoPreviewView(CsrfEnforcedMixin, APIView):
    # El token se exige antes de autenticar y el cuerpo se lee con su propio lector
    csrf_before_authentication = True
    limits_request_body = True
    authentication_classes = [SessionAfterCsrfAuthentication]
    permission_classes = [IsAuthenticated]
    parser_classes = []
    http_method_names = ["post"]

    @extend_schema(
        operation_id="previewAssetPhoto",
        tags=["photos"],
        # La misma cookie de sesión que el resto; la clase propia no tiene esquema
        auth=[{"cookieAuth": []}],
        parameters=[ASSET_ID, CSRF_HEADER, PREVIEW_SIZE],
        request={"multipart/form-data": PhotoPreviewSerializer},
        responses={
            (200, "image/jpeg"): OpenApiTypes.BINARY,
            400: PhotoErrorSerializer,
            401: ApiErrorSerializer,
            403: ApiErrorSerializer,
            404: ApiErrorSerializer,
            413: ApiErrorSerializer,
            429: ApiErrorSerializer,
            500: ApiErrorSerializer,
            503: ApiErrorSerializer,
        },
    )
    def post(self, request, asset_id):
        # DRF no conserva el boundary en content_type: el lector necesita la de Django
        http_request = request._request
        translated = None
        try:
            jpeg = preview_photo(
                user_id=request.user.pk,
                asset_ref=asset_id,
                size_values=request.query_params.getlist("size"),
                read_form=lambda: read_photo_form(http_request, field_names=()),
                now=timezone.now(),
                decode_slots=DECODE_SLOTS,
            )
        except DOMAIN_ERRORS as error:
            translated = api_error_of(error)
        # Se lanza fuera del except: el error de dominio no queda como contexto
        if translated is not None:
            raise translated

        # Una HttpResponse y no una Response de DRF: aquí no se renderiza JSON
        response = HttpResponse(jpeg, content_type="image/jpeg")
        patch_cache_control(response, no_store=True)
        return response


class AssetPhotoView(CsrfEnforcedMixin, APIView):
    # El token se exige antes de autenticar; el borrado no lee cuerpo
    csrf_before_authentication = True
    limits_request_body = True
    authentication_classes = [SessionAfterCsrfAuthentication]
    permission_classes = [IsAuthenticated]
    http_method_names = ["delete"]

    @extend_schema(
        operation_id="deleteAssetPhoto",
        tags=["photos"],
        # La misma cookie de sesión que el resto; la clase propia no tiene esquema
        auth=[{"cookieAuth": []}],
        parameters=[ASSET_ID, PHOTO_ID, CSRF_HEADER],
        responses={
            204: None,
            400: PhotoErrorSerializer,
            401: ApiErrorSerializer,
            403: ApiErrorSerializer,
            404: ApiErrorSerializer,
            413: ApiErrorSerializer,
            500: ApiErrorSerializer,
        },
    )
    def delete(self, request, asset_id, photo_id):
        translated = None
        try:
            delete_photo(
                user_id=request.user.pk,
                asset_ref=asset_id,
                photo_ref=photo_id,
                storage=photo_storage(),
            )
        except DOMAIN_ERRORS as error:
            translated = api_error_of(error)
        # Se lanza fuera del except: el error de dominio no queda como contexto
        if translated is not None:
            raise translated

        response = Response(status=status.HTTP_204_NO_CONTENT)
        patch_cache_control(response, no_store=True)
        return response


class PublicPhotoThrottle(IpRateThrottle):
    # Un carrusel pide hasta 10 fotos por ficha: 60 fichas por minuto caben sin saltar
    rate = "600/min"
    scope = "public_photos"


class PublicAssetPhotoView(APIView):
    # Sin autenticación: la respuesta es igual para todos y la sesión no se toca
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PublicPhotoThrottle]
    # Un GET con cuerpo excesivo o troceado se rechaza, como en el resto de fotos
    limits_request_body = True
    http_method_names = ["get", "head"]

    @extend_schema(
        operation_id="getPublicAssetPhoto",
        tags=["public"],
        parameters=[
            ASSET_ID,
            PHOTO_ID,
            OpenApiParameter(
                "size",
                OpenApiTypes.STR,
                OpenApiParameter.PATH,
                enum=list(PHOTO_SIZES),
                description="Versión de la foto: grande o miniatura.",
            ),
        ],
        responses={
            (200, "image/webp"): OpenApiTypes.BINARY,
            400: ApiErrorSerializer,
            404: ApiErrorSerializer,
            405: ApiErrorSerializer,
            429: ApiErrorSerializer,
            503: ApiErrorSerializer,
        },
    )
    def get(self, request, asset_id, photo_id, size):
        asset_public_id = parse_public_id(asset_id)
        if asset_public_id is None:
            raise ApiError("invalid_parameters", {"asset_id": "asset_id_invalid"})
        photo_public_id = parse_public_id(photo_id)
        if photo_public_id is None:
            raise ApiError("invalid_parameters", {"photo_id": "photo_id_invalid"})
        version = parse_photo_size(size)
        if version is None:
            raise ApiError("invalid_parameters", {"size": "size_invalid"})
        key = visible_photo_key(
            asset_public_id=asset_public_id, photo_public_id=photo_public_id
        )
        if key is None:
            raise NotFound()
        try:
            data = read_photo(photo_storage(), key, version)
        except PhotoStorageUnavailable:
            raise ApiError("service_busy") from None
        if data is None:
            raise NotFound()
        # Bytes y no FileResponse: este pondría el nombre del fichero (la clave)
        response = HttpResponse(data, content_type="image/webp")
        patch_cache_control(response, public=True, max_age=PUBLIC_PHOTO_MAX_AGE)
        return response

    def finalize_response(self, request, response, *args, **kwargs):
        # También los errores: Session y CSRF les añadirían cookies que nadie necesita
        response = super().finalize_response(request, response, *args, **kwargs)
        return mark_response_cookieless(response)


class OwnPhotoThrottle(UserRateThrottle):
    # La tasa va en la clase: THROTTLE_RATES se lee al importar y no se puede cambiar
    rate = "300/min"
    scope = "own_photos"


class OwnAssetPhotoView(CsrfEnforcedMixin, APIView):
    # Un GET no exige token, pero la guarda del URLconf pide esta autenticación
    csrf_before_authentication = True
    # Un GET con cuerpo excesivo o troceado se rechaza, como en el resto de fotos
    limits_request_body = True
    authentication_classes = [SessionAfterCsrfAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [OwnPhotoThrottle]
    http_method_names = ["get", "head"]

    @extend_schema(
        operation_id="getOwnAssetPhoto",
        tags=["photos"],
        # La misma cookie de sesión que el resto; la clase propia no tiene esquema
        auth=[{"cookieAuth": []}],
        parameters=[
            ASSET_ID,
            PHOTO_ID,
            OpenApiParameter(
                "size",
                OpenApiTypes.STR,
                OpenApiParameter.PATH,
                enum=list(PHOTO_SIZES),
                description="Versión de la foto: grande o miniatura.",
            ),
        ],
        responses={
            (200, "image/webp"): OpenApiTypes.BINARY,
            400: ApiErrorSerializer,
            401: ApiErrorSerializer,
            403: ApiErrorSerializer,
            404: ApiErrorSerializer,
            405: ApiErrorSerializer,
            429: ApiErrorSerializer,
            503: ApiErrorSerializer,
        },
    )
    def get(self, request, asset_id, photo_id, size):
        asset_public_id = parse_public_id(asset_id)
        if asset_public_id is None:
            raise ApiError("invalid_parameters", {"asset_id": "asset_id_invalid"})
        photo_public_id = parse_public_id(photo_id)
        if photo_public_id is None:
            raise ApiError("invalid_parameters", {"photo_id": "photo_id_invalid"})
        version = parse_photo_size(size)
        if version is None:
            raise ApiError("invalid_parameters", {"size": "size_invalid"})
        # Ajeno y pausado e inexistente dan el mismo 404; ajeno y visible, 403
        access = asset_access(public_id=asset_public_id, user_id=request.user.pk)
        if access.level is AccessLevel.NOT_VISIBLE:
            raise NotFound()
        if access.level is not AccessLevel.OWNER:
            raise PermissionDenied()
        key = owned_photo_key(
            owner_id=request.user.pk,
            asset_public_id=asset_public_id,
            photo_public_id=photo_public_id,
        )
        if key is None:
            raise NotFound()
        try:
            data = read_photo(photo_storage(), key, version)
        except PhotoStorageUnavailable:
            raise ApiError("service_busy") from None
        if data is None:
            raise NotFound()
        # Bytes y no FileResponse: este pondría el nombre del fichero (la clave)
        response = HttpResponse(data, content_type="image/webp")
        # Privada: la cookie decide quién la lee y ninguna caché compartida la guarda
        patch_cache_control(response, no_store=True)
        patch_vary_headers(response, ("Cookie",))
        return response
