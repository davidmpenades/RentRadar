from django.urls import include, path

urlpatterns = [
    path("api/v1/", include("apps.assets.urls")),
    path("api/v1/", include("apps.users.urls")),
    path("api/v1/", include("apps.photos.urls")),
    path("api/v1/", include("apps.places.urls")),
]
