from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailPasswordBackend(ModelBackend):
    """Como ModelBackend, pero devuelve también la cuenta inactiva con su contraseña.

    Así la entrada distingue una cuenta pendiente de una contraseña errónea sin
    calcular un segundo hash. get_user (las sesiones) se hereda: solo admite activas.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        user_model = get_user_model()
        if username is None:
            username = kwargs.get(user_model.USERNAME_FIELD)
        if username is None or password is None:
            return None
        try:
            user = user_model._default_manager.get_by_natural_key(username)
        except user_model.DoesNotExist:
            # Un solo hash también sin cuenta: el tiempo no delata si el email existe
            user_model().set_password(password)
            return None
        if user.check_password(password):
            return user
        return None
