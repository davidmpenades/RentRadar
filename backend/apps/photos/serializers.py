from rest_framework import serializers


# Lista blanca explícita: un campo nuevo del modelo no llega a la API por accidente
class PhotoSerializer(serializers.Serializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    width = serializers.IntegerField(min_value=400, max_value=1600, read_only=True)
    height = serializers.IntegerField(min_value=300, max_value=1200, read_only=True)


class PhotoErrorSerializer(serializers.Serializer):
    code = serializers.CharField(read_only=True)
    # Sin read_only: drf-spectacular publica como obligatorio todo campo de solo lectura
    params = serializers.DictField(
        child=serializers.ListField(child=serializers.CharField()), required=False
    )
    retry_after = serializers.IntegerField(min_value=1, required=False)


# Solo describe la petición: la vista lee el formulario con su lector acotado
class PhotoUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    crop_left = serializers.IntegerField(min_value=0)
    crop_top = serializers.IntegerField(min_value=0)
    crop_width = serializers.IntegerField(min_value=0)
    crop_height = serializers.IntegerField(min_value=0)


class PhotoPreviewSerializer(serializers.Serializer):
    file = serializers.FileField()
