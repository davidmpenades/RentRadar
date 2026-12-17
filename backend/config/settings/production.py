from pathlib import Path

from config.env import load_production_config, parse_bool, read_optional
from config.log_redaction import build_production_logging
from config.settings.base import *  # noqa: F403
from config.settings.base import (
    build_channel_layers,
    build_database,
    build_redis_caches,
    exact_https_origins,
    smtp_email_settings,
)

# Lo lee el comando de demostración; sin este valor se niega a ejecutarse
ENVIRONMENT = "production"

_config = load_production_config()

# Se valida DJANGO_DEBUG para que un valor mal formado falle también aquí,
# pero se descarta: en producción la depuración siempre está apagada.
parse_bool("DJANGO_DEBUG", read_optional(None, "DJANGO_DEBUG"))
DEBUG = False

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# El proxy termina el HTTPS: Django lo reconoce por la cabecera que el proxy fija
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = _config.hsts_seconds
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
# Sin subdominios ni precarga a propósito: no se compromete el dominio entero
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]

# Detrás de un único proxy de confianza, que sobrescribe la cabecera de reenvío
REST_FRAMEWORK = {**REST_FRAMEWORK, "NUM_PROXIES": 1}  # noqa: F405

SECRET_KEY = _config.secret_key

# El panel solo se alcanza por un túnel local: su host y origen no son públicos
ADMIN_TUNNEL_HOST = "localhost"
ADMIN_TUNNEL_ORIGIN = "http://localhost:8081"
_public_hosts = list(_config.allowed_hosts)
ALLOWED_HOSTS = [*_public_hosts, ADMIN_TUNNEL_HOST]
CSRF_TRUSTED_ORIGINS = [*exact_https_origins(_public_hosts), ADMIN_TUNNEL_ORIGIN]

# Los contadores de los límites se comparten entre los procesos de la API
CACHES = build_redis_caches(
    _config.redis_host, _config.redis_port, _config.redis_password
)

CHANNEL_LAYERS = build_channel_layers(
    _config.redis_host, _config.redis_port, password=_config.redis_password
)

# Solo los hosts públicos: el del túnel nunca es un origen válido del canal
REALTIME_ALLOWED_ORIGINS = exact_https_origins(_public_hosts)

STATIC_ROOT = Path("/var/lib/rentradar/static")

DATABASES = build_database(
    name=_config.db_name,
    user=_config.db_user,
    password=_config.db_password,
    host=_config.db_host,
    port=_config.db_port,
)

# Sin la clave no se arranca: la consola dejaría el correo de cada alta en el registro
globals().update(smtp_email_settings(_config.mail_api_key))

LOGGING = build_production_logging(
    (
        _config.secret_key,
        _config.db_password,
        _config.redis_password,
        _config.mail_api_key,
    )
)
