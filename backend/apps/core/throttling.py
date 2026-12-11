from rest_framework.throttling import SimpleRateThrottle

from apps.core.ip import ip_bucket


class IpRateThrottle(SimpleRateThrottle):
    # Cada clase hija trae su tasa (THROTTLE_RATES se lee al importar); cuenta por IP
    def get_cache_key(self, request, view):
        # Sin proxy de confianza, el identificador es REMOTE_ADDR
        return self.cache_format % {
            "scope": self.scope,
            "ident": ip_bucket(self.get_ident(request)),
        }
