from django.conf import settings
from django.http import HttpResponse
from django.utils.cache import cc_delim_re, patch_cache_control
from rest_framework.renderers import JSONRenderer

from apps.core.request_body import declared_length


def mark_response_cookieless(response):
    response.cookieless = True
    return response


class CleanMarkedResponseMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        # Solo el True exacto: una marca truthy cualquiera no basta para borrar cookies
        if getattr(response, "cookieless", False) is True:
            response.cookies.clear()
            self._remove_cookie_from_vary(response)
        return response

    @staticmethod
    def _remove_cookie_from_vary(response):
        if "Vary" not in response:
            return
        tokens = [token.strip() for token in cc_delim_re.split(response["Vary"])]
        tokens = [token for token in tokens if token and token.lower() != "cookie"]
        if tokens:
            response["Vary"] = ", ".join(tokens)
        else:
            del response["Vary"]


class RequestBodyLimitMiddleware:
    # Solo las vistas con limits_request_body: el resto decide su tope más adelante
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        view_class = getattr(view_func, "view_class", None)
        if getattr(view_class, "limits_request_body", False) is not True:
            return None
        # Bajo WSGI un cuerpo troceado llega vacío y no se puede medir
        if (
            "HTTP_TRANSFER_ENCODING" in request.META
            or declared_length(request) > settings.PHOTO_REQUEST_MAX_BYTES
        ):
            # Los mismos bytes que da una vista de DRF con este error
            response = HttpResponse(
                JSONRenderer().render({"code": "payload_too_large"}),
                content_type="application/json",
                status=413,
            )
            patch_cache_control(response, no_store=True)
            return response
        return None
