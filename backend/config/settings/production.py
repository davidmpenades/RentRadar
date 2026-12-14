from config.env import (
    load_production_config,
    parse_bool,
    read_mail_api_key,
    read_optional,
)
from config.log_redaction import build_production_logging
from config.settings.base import *  # noqa: F403
from config.settings.base import (
    build_database,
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

SECRET_KEY = _config.secret_key
ALLOWED_HOSTS = list(_config.allowed_hosts)

# Sin CHANNEL_LAYERS: el canal en tiempo real aún no se despliega en producción
REALTIME_ALLOWED_ORIGINS = exact_https_origins(ALLOWED_HOSTS)

DATABASES = build_database(
    name=_config.db_name,
    user=_config.db_user,
    password=_config.db_password,
    host=_config.db_host,
    port=_config.db_port,
)

# Solo con la clave el correo sale por Resend; sin ella, por la consola
_mail_api_key = read_mail_api_key(None)
if _mail_api_key:
    globals().update(smtp_email_settings(_mail_api_key))

LOGGING = build_production_logging(
    secret
    for secret in (_config.secret_key, _config.db_password, _mail_api_key)
    if secret
)
