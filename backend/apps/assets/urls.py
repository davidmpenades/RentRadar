from django.urls import path

from apps.assets.views import (
    OwnAssetListView,
    PublicAssetDetailView,
    PublicAssetListView,
)

urlpatterns = [
    path("public/assets/", PublicAssetListView.as_view(), name="public-asset-list"),
    path(
        "public/assets/<str:asset_id>/",
        PublicAssetDetailView.as_view(),
        name="public-asset-detail",
    ),
    path("me/assets/", OwnAssetListView.as_view(), name="own-asset-list"),
]
