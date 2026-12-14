from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    # Dirección fija y distinta de la de por defecto; no protege nada por sí sola
    path("backoffice/", admin.site.urls),
    path("api/v1/", include("apps.assets.urls")),
    path("api/v1/", include("apps.users.urls")),
    path("api/v1/", include("apps.photos.urls")),
    path("api/v1/", include("apps.places.urls")),
    path("api/v1/", include("apps.messaging.urls")),
]
