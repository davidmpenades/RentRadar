from django.http import QueryDict
from rest_framework.authentication import CSRFCheck, SessionAuthentication
from rest_framework.permissions import SAFE_METHODS

from apps.core.api import ApiError


def enforce_csrf(http_request):
    # Con el POST vacío, la comprobación no lee ni analiza el cuerpo
    http_request.POST = QueryDict()
    check = CSRFCheck(lambda request: None)
    check.process_request(http_request)
    reason = check.process_view(http_request, None, (), {})
    # Se lanza fuera de cualquier except y sin el motivo, que describe lo recibido
    if reason:
        raise ApiError("csrf_failed")


class CsrfEnforcedMixin:
    # Con True, el token se exige antes de autenticar y la vista debe usar
    # SessionAfterCsrfAuthentication, que ya no lo comprueba
    csrf_before_authentication = False

    # DRF solo exige el token a quien ya está autenticado; aquí también al anónimo
    def initial(self, request, *args, **kwargs):
        if self.csrf_before_authentication:
            self._enforce_csrf_if_it_changes_state(request)
            super().initial(request, *args, **kwargs)
        else:
            # Primero negociación, autenticación, permisos y límites: un 429 gana
            # al 403
            super().initial(request, *args, **kwargs)
            self._enforce_csrf_if_it_changes_state(request)

    def _enforce_csrf_if_it_changes_state(self, request):
        method = request.method.lower()
        if (
            request.method not in SAFE_METHODS
            and method in self.http_method_names
            and hasattr(self, method)
        ):
            enforce_csrf(request._request)


class SessionAfterCsrfAuthentication(SessionAuthentication):
    # El token ya lo ha exigido el mixin antes de autenticar, también al anónimo
    def enforce_csrf(self, request):
        return None

    # Con una cabecera, DRF responde 401 a quien no se autentica y no 403
    def authenticate_header(self, request):
        return "Session"
