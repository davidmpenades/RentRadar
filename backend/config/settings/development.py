from config.env import (
    parse_bool,
    parse_port,
    read_mail_api_key,
    read_optional,
    require,
)
from config.settings.base import *  # noqa: F403
from config.settings.base import (
    build_channel_layers,
    build_database,
    smtp_email_settings,
)

# Lo lee el comando de demostración; sin este valor se niega a ejecutarse
ENVIRONMENT = "development"

_env = require(
    None,
    (
        "DJANGO_SECRET_KEY",
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD",
        "REDIS_HOST",
        "REDIS_PORT",
    ),
)

SECRET_KEY = _env["DJANGO_SECRET_KEY"]
DEBUG = parse_bool("DJANGO_DEBUG", read_optional(None, "DJANGO_DEBUG"))
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

DATABASES = build_database(
    name=_env["DB_NAME"],
    user=_env["DB_USER"],
    password=_env["DB_PASSWORD"],
    host=_env["DB_HOST"],
    port=parse_port("DB_PORT", _env["DB_PORT"]),
)

CHANNEL_LAYERS = build_channel_layers(
    _env["REDIS_HOST"], parse_port("REDIS_PORT", _env["REDIS_PORT"])
)

# Origen del servidor de Vite, que hace de proxy del canal
REALTIME_ALLOWED_ORIGINS = ("http://localhost:5173",)

# Solo con la clave el correo sale por Resend; sin ella, por la consola
_mail_api_key = read_mail_api_key(None)
if _mail_api_key:
    globals().update(smtp_email_settings(_mail_api_key))
