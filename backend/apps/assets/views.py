from django.core.exceptions import NON_FIELD_ERRORS
from django.utils import timezone
from django.utils.cache import patch_cache_control, patch_vary_headers
from django.views.decorators.debug import sensitive_variables
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotAuthenticated, NotFound, PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from apps.assets.filters import parse_public_query
from apps.assets.selectors import (
    AccessLevel,
    asset_access,
    assets_owned_by,
    visible_asset_detail,
    visible_assets_in_zone,
)
from apps.assets.serializers import (
    AssetCreateRequestSerializer,
    CreatedAssetSerializer,
    OwnAssetListSerializer,
    OwnAssetSerializer,
    PublicAssetDetailSerializer,
    PublicAssetListSerializer,
    PublicAssetSerializer,
)
from apps.assets.services import create_owned_asset, publish_asset
from apps.assets.zone import ZoneError
from apps.core.api import ApiError
from apps.core.csrf import CsrfEnforcedMixin, SessionAfterCsrfAuthentication
from apps.core.errors import DomainValidationError
from apps.core.middleware import mark_response_cookieless
from apps.core.request_body import read_json_object
from apps.core.serializers import ApiErrorSerializer, FieldErrorSerializer
from apps.core.throttling import IpRateThrottle
from apps.photos.rules import parse_public_id
from apps.photos.selectors import photos_of_owned_assets, photos_of_visible_asset

PUBLIC_LIST_LIMIT = 200
PUBLIC_LIST_MAX_AGE = 60
PUBLIC_DETAIL_MAX_AGE = 60
# El mismo tope que la lista pública: un solo número para las dos listas
OWN_LIST_LIMIT = PUBLIC_LIST_LIMIT
# Ocho campos con una descripción de 2000 caracteres escapados (24 KiB) caben de sobra
CREATE_MAX_BYTES = 32768


class PublicListThrottle(AnonRateThrottle):
    # La tasa va en la clase: THROTTLE_RATES se lee al importar y no se puede cambiar
    rate = "60/min"
    scope = "public_assets"


class PublicAssetDetailThrottle(IpRateThrottle):
    # Una persona abre una ficha cada pocos segundos: la misma tasa que la lista
    rate = "60/min"
    scope = "public_asset_detail"


class OwnAssetListThrottle(UserRateThrottle):
    # La tasa va en la clase: THROTTLE_RATES se lee al importar y no se puede cambiar
    rate = "60/min"
    scope = "own_assets"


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
# El error sin campo se publica con este nombre
NON_FIELD_PARAM = "non_field"


def _bound_parameter(name, description):
    return OpenApiParameter(
        name,
        OpenApiTypes.STR,
        OpenApiParameter.QUERY,
        required=True,
        description=description,
    )


def _filter_parameter(name, description):
    return OpenApiParameter(
        name,
        OpenApiTypes.STR,
        OpenApiParameter.QUERY,
        required=False,
        description=description,
    )


class PublicAssetListView(APIView):
    # Sin autenticación: la respuesta es igual para todos y la sesión no se toca
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PublicListThrottle]
    http_method_names = ["get", "head"]

    @extend_schema(
        operation_id="listPublicAssets",
        tags=["public"],
        parameters=[
            _bound_parameter("south", "Latitud del límite sur de la zona."),
            _bound_parameter("west", "Longitud del límite oeste de la zona."),
            _bound_parameter("north", "Latitud del límite norte de la zona."),
            _bound_parameter("east", "Longitud del límite este de la zona."),
            _filter_parameter(
                "category",
                "Identificador de categoría (por ejemplo, ski). Limita la lista a "
                "los bienes de esa categoría. Secuencias de letras minúsculas ASCII "
                "o dígitos separadas por un guion simple, hasta 50 caracteres. Un "
                "identificador bien formado que no corresponde a ninguna categoría "
                "da una lista vacía.",
            ),
            _filter_parameter(
                "q",
                "Texto que debe contener el título, sin distinguir mayúsculas ni las "
                "tildes de las letras latinas de Europa occidental (la ñ cuenta como "
                "una letra distinta de la n). Se recorta por los extremos; hasta 64 "
                "caracteres y sin caracteres de control. Solo se compara con el "
                "título.",
            ),
        ],
        responses={
            200: PublicAssetListSerializer,
            400: ApiErrorSerializer,
            405: ApiErrorSerializer,
            429: ApiErrorSerializer,
        },
    )
    def get(self, request):
        query = parse_public_query(dict(request.query_params.lists()))
        if isinstance(query, ZoneError):
            raise ApiError(query.code, query.params)

        rows, incomplete = visible_assets_in_zone(
            zone=query.zone, limit=PUBLIC_LIST_LIMIT, filters=query.filters
        )
        response = Response(
            {
                "results": PublicAssetSerializer(rows, many=True).data,
                "incomplete": incomplete,
            }
        )
        patch_cache_control(response, public=True, max_age=PUBLIC_LIST_MAX_AGE)
        patch_vary_headers(response, ("Accept-Encoding",))
        return response

    def finalize_response(self, request, response, *args, **kwargs):
        # También los errores: Session y CSRF les añadirían cookies que nadie necesita
        response = super().finalize_response(request, response, *args, **kwargs)
        return mark_response_cookieless(response)


# El mixin no exige token porque solo hay métodos seguros, pero la guarda del
# URLconf lo pide con esta autenticación
class OwnAssetListView(CsrfEnforcedMixin, APIView):
    csrf_before_authentication = True
    # Con esta clase el anónimo recibe 401 y no 403, y la sesión no se toca
    authentication_classes = [SessionAfterCsrfAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [OwnAssetListThrottle]
    http_method_names = ["get", "head"]

    @extend_schema(
        operation_id="listOwnAssets",
        tags=["assets"],
        # La misma cookie de sesión que el resto; la clase propia no tiene esquema
        auth=[{"cookieAuth": []}],
        responses={
            200: OwnAssetListSerializer,
            401: ApiErrorSerializer,
            405: ApiErrorSerializer,
            429: ApiErrorSerializer,
        },
    )
    def get(self, request):
        # El propietario sale siempre de la sesión, nunca de la petición
        rows, incomplete = assets_owned_by(
            owner_id=request.user.pk, limit=OWN_LIST_LIMIT
        )
        photos = photos_of_owned_assets(
            owner_id=request.user.pk,
            asset_public_ids=[row["public_id"] for row in rows],
        )
        results = [{**row, "photos": photos.get(row["public_id"], [])} for row in rows]
        response = Response(
            {
                "results": OwnAssetSerializer(results, many=True).data,
                "incomplete": incomplete,
            }
        )
        patch_cache_control(response, no_store=True)
        patch_vary_headers(response, ("Cookie",))
        return response


def _params_of(error):
    return {
        NON_FIELD_PARAM if field == NON_FIELD_ERRORS else field: codes
        for field, codes in error.message_dict.items()
    }


def create_error_of(error):
    params = _params_of(error)
    # La cuenta que desaparece entre autenticar y bloquear es una sesión que ya no vale
    if "owner" in params:
        return NotAuthenticated()
    if params == {"non_field": ["asset_limit_reached"]}:
        return ApiError("asset_limit_reached")
    return ApiError("invalid_fields", params)


class AssetCreateView(CsrfEnforcedMixin, APIView):
    # El token se exige antes de autenticar y el cuerpo se lee con su propio lector
    csrf_before_authentication = True
    authentication_classes = [SessionAfterCsrfAuthentication]
    permission_classes = [IsAuthenticated]
    parser_classes = []
    http_method_names = ["post"]

    @extend_schema(
        operation_id="createAsset",
        tags=["assets"],
        # La misma cookie de sesión que el resto; la clase propia no tiene esquema
        auth=[{"cookieAuth": []}],
        parameters=[CSRF_HEADER],
        request={"application/json": AssetCreateRequestSerializer},
        responses={
            201: CreatedAssetSerializer,
            400: FieldErrorSerializer,
            401: ApiErrorSerializer,
            403: ApiErrorSerializer,
            405: ApiErrorSerializer,
            409: ApiErrorSerializer,
            413: ApiErrorSerializer,
        },
    )
    # Todas las variables: el cuerpo trae el punto exacto
    @sensitive_variables()
    def post(self, request):
        fields = read_json_object(request._request, max_bytes=CREATE_MAX_BYTES)
        translated = None
        try:
            # El propietario sale siempre de la sesión, nunca de la petición
            asset = create_owned_asset(
                now=timezone.now(), owner_id=request.user.pk, fields=fields
            )
        except DomainValidationError as error:
            translated = create_error_of(error)
        # Se lanza fuera del except: el error de dominio no queda como contexto
        if translated is not None:
            raise translated

        response = Response(
            CreatedAssetSerializer({"public_id": asset.public_id}).data,
            status=status.HTTP_201_CREATED,
        )
        patch_cache_control(response, no_store=True)
        return response


def publish_error_of(error):
    params = _params_of(error)
    # El bien que desaparece entre comprobar el acceso y bloquearlo ya no es visible
    if params == {"asset": ["asset_not_found"]}:
        return NotFound()
    if params == {"non_field": ["photos_required"]}:
        return ApiError("photos_required")
    return ApiError("invalid_fields", params)


class AssetPublishView(CsrfEnforcedMixin, APIView):
    # El token se exige antes de autenticar; publicar no lee cuerpo, y un cuerpo
    # excesivo o troceado se rechaza antes de llegar aquí
    csrf_before_authentication = True
    limits_request_body = True
    authentication_classes = [SessionAfterCsrfAuthentication]
    permission_classes = [IsAuthenticated]
    http_method_names = ["post"]

    @extend_schema(
        operation_id="publishAsset",
        tags=["assets"],
        # La misma cookie de sesión que el resto; la clase propia no tiene esquema
        auth=[{"cookieAuth": []}],
        parameters=[ASSET_ID, CSRF_HEADER],
        request=None,
        responses={
            204: None,
            400: FieldErrorSerializer,
            401: ApiErrorSerializer,
            403: ApiErrorSerializer,
            404: ApiErrorSerializer,
            405: ApiErrorSerializer,
            409: ApiErrorSerializer,
            413: ApiErrorSerializer,
        },
    )
    def post(self, request, asset_id):
        public_id = parse_public_id(asset_id)
        if public_id is None:
            raise ApiError("invalid_fields", {"asset": ["asset_id_invalid"]})
        # Ajeno y pausado e inexistente dan el mismo 404; ajeno y visible, 403
        access = asset_access(public_id=public_id, user_id=request.user.pk)
        if access.level is AccessLevel.NOT_VISIBLE:
            raise NotFound()
        if access.level is not AccessLevel.OWNER:
            raise PermissionDenied()
        translated = None
        try:
            publish_asset(now=timezone.now(), asset_id=access.asset_id)
        except DomainValidationError as error:
            translated = publish_error_of(error)
        # Se lanza fuera del except: el error de dominio no queda como contexto
        if translated is not None:
            raise translated

        response = Response(status=status.HTTP_204_NO_CONTENT)
        patch_cache_control(response, no_store=True)
        return response


class PublicAssetDetailView(APIView):
    # Sin autenticación: la respuesta es igual para todos y la sesión no se toca
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PublicAssetDetailThrottle]
    http_method_names = ["get", "head"]

    @extend_schema(
        operation_id="getPublicAssetDetail",
        tags=["public"],
        parameters=[
            OpenApiParameter(
                "asset_id",
                OpenApiTypes.STR,
                OpenApiParameter.PATH,
                description="Identificador público del bien (UUID en minúsculas).",
            )
        ],
        responses={
            200: PublicAssetDetailSerializer,
            400: ApiErrorSerializer,
            404: ApiErrorSerializer,
            405: ApiErrorSerializer,
            429: ApiErrorSerializer,
        },
    )
    def get(self, request, asset_id):
        public_id = parse_public_id(asset_id)
        if public_id is None:
            raise ApiError("invalid_parameters", {"asset_id": "asset_id_invalid"})
        row = visible_asset_detail(public_id=public_id)
        # Pausado, de propietario desactivado e inexistente: el mismo 404 para todos
        if row is None:
            raise NotFound()
        photos = photos_of_visible_asset(asset_public_id=public_id)
        response = Response(PublicAssetDetailSerializer({**row, "photos": photos}).data)
        patch_cache_control(response, public=True, max_age=PUBLIC_DETAIL_MAX_AGE)
        patch_vary_headers(response, ("Accept-Encoding",))
        return response

    def finalize_response(self, request, response, *args, **kwargs):
        # También los errores: Session y CSRF les añadirían cookies que nadie necesita
        response = super().finalize_response(request, response, *args, **kwargs)
        return mark_response_cookieless(response)
