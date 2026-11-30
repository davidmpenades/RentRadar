from django.urls import path

from apps.photos.views import AssetPhotoListView, AssetPhotoPreviewView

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
]
