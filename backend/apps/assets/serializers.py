from rest_framework import serializers

from apps.photos.rules import MAX_PHOTOS_PER_ASSET


class PublicAssetSerializer(serializers.Serializer):
    # Lista blanca explícita: un campo nuevo del modelo no llega a la API por accidente
    public_id = serializers.UUIDField(read_only=True)
    title = serializers.CharField(read_only=True)
    category_slug = serializers.CharField(source="category__slug", read_only=True)
    category_name = serializers.CharField(source="category__name", read_only=True)
    price = serializers.DecimalField(max_digits=8, decimal_places=2, read_only=True)
    currency = serializers.CharField(read_only=True)
    price_unit = serializers.CharField(read_only=True)
    privacy_radius = serializers.IntegerField(read_only=True)
    latitude = serializers.FloatField(read_only=True)
    longitude = serializers.FloatField(read_only=True)
    # Primera foto en orden de subida, para la miniatura de la tarjeta
    photo_id = serializers.UUIDField(read_only=True, allow_null=True)


# Solo describe la respuesta en la documentación de la API
class PublicAssetListSerializer(serializers.Serializer):
    results = PublicAssetSerializer(many=True, read_only=True)
    incomplete = serializers.BooleanField(read_only=True)


class OwnAssetSerializer(serializers.Serializer):
    # Lista blanca explícita: sin ubicación, radio, propietario ni id interno
    public_id = serializers.UUIDField(read_only=True)
    title = serializers.CharField(read_only=True)
    category_slug = serializers.CharField(source="category__slug", read_only=True)
    category_name = serializers.CharField(source="category__name", read_only=True)
    price = serializers.DecimalField(max_digits=8, decimal_places=2, read_only=True)
    currency = serializers.CharField(read_only=True)
    price_unit = serializers.CharField(read_only=True)
    # Texto y no opciones: un enum aquí chocaría con el del registro en el contrato
    status = serializers.CharField(read_only=True)


# Solo describe la respuesta en la documentación de la API
class OwnAssetListSerializer(serializers.Serializer):
    results = OwnAssetSerializer(many=True, read_only=True)
    incomplete = serializers.BooleanField(read_only=True)


class PublicAssetPhotoSerializer(serializers.Serializer):
    public_id = serializers.UUIDField(read_only=True)
    width = serializers.IntegerField(read_only=True)
    height = serializers.IntegerField(read_only=True)


class PublicAssetDetailSerializer(serializers.Serializer):
    # Lista blanca explícita: sin ubicación, propietario, estado ni ids internos
    title = serializers.CharField(read_only=True)
    category_slug = serializers.CharField(source="category__slug", read_only=True)
    category_name = serializers.CharField(source="category__name", read_only=True)
    description = serializers.CharField(read_only=True)
    price = serializers.DecimalField(max_digits=8, decimal_places=2, read_only=True)
    currency = serializers.CharField(read_only=True)
    price_unit = serializers.CharField(read_only=True)
    privacy_radius = serializers.IntegerField(read_only=True)
    # ListField y no many=True: solo su validador de longitud llega al contrato como
    # maxItems
    photos = serializers.ListField(
        child=PublicAssetPhotoSerializer(),
        read_only=True,
        max_length=MAX_PHOTOS_PER_ASSET,
    )
