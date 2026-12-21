from django.urls import path

from apps.photos.views import (
    AssetPhotoListView,
    AssetPhotoPreviewView,
    AssetPhotoView,
    OwnAssetPhotoView,
    PublicAssetPhotoView,
)

urlpatterns = [
    # str y no uuid: un identificador mal formado debe llegar a la vista y dar su 400
    path(
        "assets/<str:asset_id>/photos/",
        AssetPhotoListView.as_view(),
        name="asset-photo-list",
    ),
    path(
        "assets/<str:asset_id>/photo-preview/",
        AssetPhotoPreviewView.as_view(),
        name="asset-photo-preview",
    ),
    path(
        "assets/<str:asset_id>/photos/<str:photo_id>/",
        AssetPhotoView.as_view(),
        name="asset-photo",
    ),
    path(
        "me/assets/<str:asset_id>/photos/<str:photo_id>/<str:size>/",
        OwnAssetPhotoView.as_view(),
        name="own-asset-photo",
    ),
    path(
        "public/assets/<str:asset_id>/photos/<str:photo_id>/<str:size>/",
        PublicAssetPhotoView.as_view(),
        name="public-asset-photo",
    ),
]
