from django.urls import path

from apps.assets.views import (
    AssetCreateView,
    AssetPublishView,
    OwnAssetListView,
    PublicAssetDetailView,
    PublicAssetListView,
)

urlpatterns = [
    path("assets/", AssetCreateView.as_view(), name="asset-create"),
    path(
        "assets/<str:asset_id>/publish/",
        AssetPublishView.as_view(),
        name="asset-publish",
    ),
    path("public/assets/", PublicAssetListView.as_view(), name="public-asset-list"),
    path(
        "public/assets/<str:asset_id>/",
        PublicAssetDetailView.as_view(),
        name="public-asset-detail",
    ),
    path("me/assets/", OwnAssetListView.as_view(), name="own-asset-list"),
]
