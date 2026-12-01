import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Photo(models.Model):
    # Opaco para el público: la clave primaria nunca sale de la API
    public_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    # Por cadena: la app de fotos no importa el modelo del bien
    asset = models.ForeignKey(
        "assets.Asset", on_delete=models.PROTECT, related_name="+"
    )
    # Nombra los dos ficheros; aleatoria y distinta del id público
    storage_key = models.TextField(unique=True)
    # Tamaño de la versión grande
    width = models.IntegerField()
    height = models.IntegerField()
    created_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(storage_key__regex=r"^[0-9a-f]{32}$"),
                name="photos_photo_storage_key_format",
            ),
            models.CheckConstraint(
                condition=Q(width__range=(400, 1600)),
                name="photos_photo_width_range",
            ),
            models.CheckConstraint(
                condition=Q(height__range=(300, 1200)),
                name="photos_photo_height_range",
            ),
        ]

    def __str__(self):
        return f"Photo {self.pk}"


class PhotoUploadWindow(models.Model):
    # Contador sin ficheros: no debe impedir borrar la cuenta
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    window_start = models.DateTimeField()
    count = models.IntegerField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(count__gte=0), name="photos_window_count_non_negative"
            ),
        ]

    def __str__(self):
        return f"PhotoUploadWindow {self.pk}"
