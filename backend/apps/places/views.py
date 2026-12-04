from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.api import ApiError
from apps.core.serializers import ApiErrorSerializer
from apps.places.rules import (
    ATTRIBUTION,
    MAX_SUGGESTIONS,
    PlaceTextError,
    parse_place_text,
)
from apps.places.selectors import suggest_municipalities
from apps.places.serializers import (
    MunicipalitySuggestionListSerializer,
    MunicipalitySuggestionSerializer,
)


class MunicipalitySuggestionView(APIView):
    # Sin autenticación: la respuesta es igual para todos y la sesión no se toca
    authentication_classes = []
    permission_classes = [AllowAny]
    http_method_names = ["get", "head"]

    @extend_schema(
        operation_id="listMunicipalitySuggestions",
        tags=["public"],
        responses={
            200: MunicipalitySuggestionListSerializer,
            400: ApiErrorSerializer,
        },
    )
    def get(self, request):
        place = parse_place_text(request.query_params.getlist("q"))
        if isinstance(place, PlaceTextError):
            raise ApiError("invalid_parameters", {"q": place.code})

        rows = suggest_municipalities(text=place.text, limit=MAX_SUGGESTIONS)
        return Response(
            {
                "results": MunicipalitySuggestionSerializer(rows, many=True).data,
                "attribution": ATTRIBUTION,
            }
        )
