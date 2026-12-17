"""Settings comunes a todos los entornos. No lee el entorno: eso es cosa de env.py."""

from collections.abc import Iterable
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

DEBUG = False

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    "rest_framework",
    "drf_spectacular",
    "apps.core",
    "apps.users",
    "apps.categories",
    "apps.assets",
    "apps.photos",
    "apps.places",
    "apps.messaging",
]

AUTH_USER_MODEL = "users.User"

# La entrada necesita ver las cuentas inactivas con su contraseña; las sesiones, no
AUTHENTICATION_BACKENDS = ["apps.users.backends.EmailPasswordBackend"]

MIDDLEWARE = [
    # El primero actúa el último al volver la respuesta, tras Session y CSRF
    "apps.core.middleware.CleanMarkedResponseMiddleware",
    # Antes que CSRF y sesión: un cuerpo excesivo se rechaza sin tocar nada más
    "apps.core.middleware.RequestBodyLimitMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# Solo el panel de administración usa plantillas: la API responde JSON
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# Los estáticos del panel; servirlos en producción es cosa del despliegue
STATIC_URL = "static/"

# 15 MiB de fichero más 16 KiB de cabeceras y delimitadores del multipart; el proxy
# del despliegue debe repetir este tope
PHOTO_REQUEST_MAX_BYTES = 15 * 1024 * 1024 + 16 * 1024

# Fuera de /app: el usuario del contenedor no puede escribir en el bind mount
PHOTO_STORAGE_ROOT = Path("/var/lib/rentradar/photos")

# La cookie CSRF debe poder leerla el frontend; la de sesión, no
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False
CSRF_USE_SESSIONS = False
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# Una cookie de sesión mal formada equivale a no tener sesión y no llega a la BD
SESSION_ENGINE = "apps.core.session_store"

# Catorce días fijos desde el inicio de sesión: no se renueva ni acaba al cerrar
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
SESSION_SAVE_EVERY_REQUEST = False
SESSION_EXPIRE_AT_BROWSER_CLOSE = False

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
    {
        "NAME": (
            "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
        ),
        "OPTIONS": {"user_attributes": ("email",)},
    },
]

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_CONTENT_NEGOTIATION_CLASS": "apps.core.negotiation.JSONOnlyNegotiation",
    "URL_FORMAT_OVERRIDE": None,
    "DEFAULT_VERSIONING_CLASS": None,
    # Sin autenticación por defecto y denegar por defecto: cada vista declara lo suyo
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_THROTTLE_CLASSES": [],
    # Sin proxy de confianza: la IP del límite es siempre REMOTE_ADDR
    "NUM_PROXIES": 0,
    "EXCEPTION_HANDLER": "apps.core.api.api_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "SCHEMA_PATH_PREFIX": r"/api/v[0-9]+",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "VERSION": "1.0.0",
}

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

USE_TZ = True
TIME_ZONE = "UTC"
LANGUAGE_CODE = "es"
USE_I18N = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# El SQL lleva email y hash como valores: se fija en INFO para que no salga al log
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "loggers": {"django.db.backends": {"level": "INFO"}},
}

CACHES = {
    # Lo mismo que el almacén implícito de Django, declarado para poder añadir otro
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
    # Aparte, para que el tráfico del mapa y del registro no expulse sus contadores
    "login": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "login-attempts",
        "OPTIONS": {"MAX_ENTRIES": 20000, "CULL_FREQUENCY": 10},
    },
    # Cada uno con su almacén: sus contadores no compiten con los del resto
    "messaging_reads": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "messaging-reads",
    },
    "display_name": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "display-name-saves",
    },
}

# Una base de Redis por almacén: vaciar uno no toca los demás
REDIS_CACHE_DATABASES = {
    "default": 0,
    "login": 1,
    "messaging_reads": 2,
    "display_name": 3,
}


# Por defecto el correo sale por la consola: sin la clave del servicio no hay envío real
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
# Por operación del socket: la petición no espera más (ver apps/users/notifications.py)
EMAIL_TIMEOUT = 5
DEFAULT_FROM_EMAIL = "RentRadar <avisos@rentradar.es>"


def smtp_email_settings(api_key: str) -> dict:
    # Servidor SMTP de Resend: el usuario es fijo y la contraseña es la clave
    return {
        "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "EMAIL_HOST": "smtp.resend.com",
        "EMAIL_PORT": 587,
        "EMAIL_HOST_USER": "resend",
        "EMAIL_HOST_PASSWORD": api_key,
        "EMAIL_USE_TLS": True,
    }


def build_database(name: str, user: str, password: str, host: str, port: int) -> dict:
    return {
        "default": {
            "ENGINE": "django.contrib.gis.db.backends.postgis",
            "NAME": name,
            "USER": user,
            "PASSWORD": password,
            "HOST": host,
            "PORT": port,
            "CONN_MAX_AGE": 0,
            "OPTIONS": {"connect_timeout": 5},
        }
    }


def build_redis_caches(host: str, port: int, password: str) -> dict:
    # Con un segundo de espera, Redis caído da un error rápido y no una petición colgada
    return {
        alias: {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": f"redis://{host}:{port}",
            "OPTIONS": {
                "db": database,
                "password": password,
                "socket_timeout": 1,
                "socket_connect_timeout": 1,
            },
        }
        for alias, database in REDIS_CACHE_DATABASES.items()
    }


def build_channel_layers(host: str, port: int, password: str | None = None) -> dict:
    # Con contraseña, el servidor se da como diccionario: la tupla no admite ninguna
    redis_host = (
        (host, port)
        if password is None
        else {"host": host, "port": port, "password": password}
    )
    return {
        "default": {
            "BACKEND": "channels_redis.core.RedisChannelLayer",
            "CONFIG": {"hosts": [redis_host]},
        }
    }


def exact_https_origins(hosts: Iterable[str]) -> tuple[str, ...]:
    # Un host con punto inicial o comodín es un patrón: nunca se convierte en origen
    return tuple(
        f"https://{host}"
        for host in hosts
        if not host.startswith(".") and "*" not in host
    )
