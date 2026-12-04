from django.core.exceptions import TooManyFieldsSent
from django.utils.cache import patch_cache_control
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from apps.core.api import ApiError
from apps.core.ip import ip_bucket
from apps.core.middleware import mark_response_cookieless
from apps.core.serializers import ApiErrorSerializer
from apps.places.rules import (
    ATTRIBUTION,
    MAX_SUGGESTIONS,
    MAX_TEXT_LENGTH,
    MIN_TEXT_LENGTH,
    PlaceTextError,
    parse_place_text,
)
from apps.places.selectors import suggest_municipalities
from apps.places.serializers import (
    MunicipalitySuggestionListSerializer,
    MunicipalitySuggestionSerializer,
)

SUGGESTIONS_MAX_AGE = 60


class MunicipalitySuggestionThrottle(SimpleRateThrottle):
    # La tasa va en la clase: THROTTLE_RATES se lee al importar y no se puede cambiar
    # No hereda de AnonRateThrottle: quien ya tiene sesión también queda limitado
    rate = "120/min"
    scope = "municipality_suggestions"

    def get_cache_key(self, request, view):
        # Sin proxy de confianza, el identificador es REMOTE_ADDR
        return self.cache_format % {
            "scope": self.scope,
            "ident": ip_bucket(self.get_ident(request)),
        }


class MunicipalitySuggestionView(APIView):
    # Sin autenticación: la respuesta es igual para todos y la sesión no se toca
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [MunicipalitySuggestionThrottle]
    http_method_names = ["get", "head"]

    @extend_schema(
        operation_id="listMunicipalitySuggestions",
        tags=["public"],
        description=(
            "Sugerencias de municipios de España por nombre o código INE, "
            f"hasta {MAX_SUGGESTIONS}. {ATTRIBUTION}."
        ),
        parameters=[
            OpenApiParameter(
                name="q",
                location=OpenApiParameter.QUERY,
                required=True,
                type={
                    "type": "string",
                    "minLength": MIN_TEXT_LENGTH,
                    "maxLength": MAX_TEXT_LENGTH,
                },
                description="Texto a buscar; se admite una sola vez.",
            )
        ],
        responses={
            200: MunicipalitySuggestionListSerializer,
            400: ApiErrorSerializer,
            405: ApiErrorSerializer,
            429: ApiErrorSerializer,
        },
    )
    def get(self, request):
        # Django corta la lectura con más de 1000 parámetros; el error va fuera del try
        try:
            values = request.query_params.getlist("q")
        except TooManyFieldsSent:
            values = None
        if values is None:
            raise ApiError("bad_request")

        place = parse_place_text(values)
        if isinstance(place, PlaceTextError):
            raise ApiError("invalid_parameters", {"q": place.code})

        rows = suggest_municipalities(text=place.text, limit=MAX_SUGGESTIONS)
        response = Response(
            {
                "results": MunicipalitySuggestionSerializer(rows, many=True).data,
                "attribution": ATTRIBUTION,
            }
        )
        # Privada: solo el navegador la guarda, nunca una caché compartida
        patch_cache_control(response, private=True, max_age=SUGGESTIONS_MAX_AGE)
        return response

    def finalize_response(self, request, response, *args, **kwargs):
        # También los errores: Session y CSRF les añadirían cookies que nadie necesita
        response = super().finalize_response(request, response, *args, **kwargs)
        return mark_response_cookieless(response)
