from drf_spectacular.utils import extend_schema_serializer
from rest_framework import serializers


# Listas blancas explícitas: un campo nuevo del modelo no llega a la API por accidente
class SessionUserSerializer(serializers.Serializer):
    email = serializers.CharField(read_only=True)


class SessionSerializer(serializers.Serializer):
    user = SessionUserSerializer(read_only=True, allow_null=True)


# Solo la respuesta de entrar: la sesión y su consulta no llevan el indicador
class LoginResultSerializer(serializers.Serializer):
    user = SessionUserSerializer(read_only=True)
    # Solo un booleano: ni el alias ni nada del perfil viaja al entrar
    propose_display_name = serializers.BooleanField(read_only=True)


# El registro no abre sesión: solo dice que la cuenta espera aprobación
class RegistrationPendingSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["pending_approval"], read_only=True)


# Solo describe la petición: la vista lee el cuerpo con su lector acotado.
# drf-spectacular añade «Request» al nombre: el componente queda RegistrationRequest
@extend_schema_serializer(component_name="Registration")
class RegistrationRequestSerializer(serializers.Serializer):
    email = serializers.CharField()
    password = serializers.CharField(write_only=True)


# El componente queda LoginRequest; nulos admitidos, como acepta la vista
@extend_schema_serializer(component_name="Login")
class LoginRequestSerializer(serializers.Serializer):
    email = serializers.CharField(allow_null=True)
    password = serializers.CharField(write_only=True, allow_null=True)


class RegistrationErrorSerializer(serializers.Serializer):
    code = serializers.CharField(read_only=True)
    # Sin read_only: drf-spectacular publica como obligatorio todo campo de solo lectura
    params = serializers.DictField(
        child=serializers.ListField(child=serializers.CharField()), required=False
    )


class LoginErrorSerializer(serializers.Serializer):
    code = serializers.CharField(read_only=True)
    # Sin read_only: drf-spectacular publica como obligatorio todo campo de solo lectura
    params = serializers.DictField(
        child=serializers.ListField(child=serializers.CharField()), required=False
    )


class ProfileSerializer(serializers.Serializer):
    # Vacío: la cuenta no tiene alias
    display_name = serializers.CharField(
        read_only=True, allow_blank=True, max_length=30
    )


# Solo describe la petición: la vista lee el cuerpo con su lector acotado y las
# reglas del alias dan el motivo, así que aquí no hay tope de longitud
@extend_schema_serializer(component_name="ProfileUpdate")
class ProfileUpdateRequestSerializer(serializers.Serializer):
    display_name = serializers.CharField(allow_blank=True)


# Solo da nombre propio al componente de error del perfil en el contrato
class ProfileErrorSerializer(LoginErrorSerializer):
    pass
