from django.urls import path

from apps.assets.views import OwnAssetListView, PublicAssetListView

urlpatterns = [
    path("public/assets/", PublicAssetListView.as_view(), name="public-asset-list"),
    path("me/assets/", OwnAssetListView.as_view(), name="own-asset-list"),
]
