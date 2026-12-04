from rest_framework import serializers


class MunicipalitySuggestionSerializer(serializers.Serializer):
    # Lista blanca explícita: un campo nuevo del modelo no llega a la API por accidente
    ine_code = serializers.CharField(read_only=True)
    name = serializers.CharField(read_only=True)
    province = serializers.CharField(read_only=True)
    latitude = serializers.FloatField(read_only=True)
    longitude = serializers.FloatField(read_only=True)
    # Número y no cadena: quien centra el mapa calcula el zoom sin convertir
    area_hectares = serializers.FloatField(read_only=True)


# Solo describe la respuesta en la documentación de la API
class MunicipalitySuggestionListSerializer(serializers.Serializer):
    results = MunicipalitySuggestionSerializer(many=True, read_only=True)
    attribution = serializers.CharField(read_only=True)
