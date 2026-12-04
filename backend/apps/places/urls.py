from django.urls import path

from apps.places.views import MunicipalitySuggestionView

urlpatterns = [
    path(
        "public/municipalities/",
        MunicipalitySuggestionView.as_view(),
        name="public-municipality-suggestions",
    ),
]
