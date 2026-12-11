from django.utils.cache import patch_cache_control, patch_vary_headers
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from apps.assets.filters import parse_public_query
from apps.assets.selectors import (
    assets_owned_by,
    visible_asset_detail,
    visible_assets_in_zone,
)
from apps.assets.serializers import (
    OwnAssetListSerializer,
    OwnAssetSerializer,
    PublicAssetDetailSerializer,
    PublicAssetListSerializer,
    PublicAssetSerializer,
)
from apps.assets.zone import ZoneError
from apps.core.api import ApiError
from apps.core.csrf import CsrfEnforcedMixin, SessionAfterCsrfAuthentication
from apps.core.middleware import mark_response_cookieless
from apps.core.serializers import ApiErrorSerializer
from apps.core.throttling import IpRateThrottle
from apps.photos.rules import parse_public_id
from apps.photos.selectors import photos_of_visible_asset

PUBLIC_LIST_LIMIT = 200
PUBLIC_LIST_MAX_AGE = 60
PUBLIC_DETAIL_MAX_AGE = 60
# El mismo tope que la lista pública: un solo número para las dos listas
OWN_LIST_LIMIT = PUBLIC_LIST_LIMIT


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
        response = Response(
            {
                "results": OwnAssetSerializer(rows, many=True).data,
                "incomplete": incomplete,
            }
        )
        patch_cache_control(response, no_store=True)
        patch_vary_headers(response, ("Cookie",))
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
