import pillow_heif
from django.apps import AppConfig


class PhotosConfig(AppConfig):
    name = "apps.photos"

    def ready(self):
        # Solo la imagen principal y dos hilos: nada de variantes extra que descodificar
        pillow_heif.register_heif_opener(
            thumbnails=False, depth_images=False, aux_images=False, decode_threads=2
        )
