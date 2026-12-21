import pytest
from django.core.cache import caches
from django.urls import get_resolver
from rest_framework.throttling import BaseThrottle

from apps.users.throttling import LoginFailureLimit
from config.tests.conftest import PRODUCTION_ENVIRON, REDIS_PASSWORD_SENTINEL

REDIS_CACHE = "django.core.cache.backends.redis.RedisCache"
ALIASES = ("default", "login", "messaging_reads", "display_name")

# Cada límite de la aplicación y el almacén que lo guarda. Un límite nuevo debe
# decidirse aquí: sin entrada, el test falla.
STORE_OF = {
    "PublicListThrottle": "default",
    "PublicAssetDetailThrottle": "default",
    "OwnAssetListThrottle": "default",
    "PublicPhotoThrottle": "default",
    "OwnPhotoThrottle": "default",
    "MunicipalitySuggestionThrottle": "default",
    "RegistrationThrottle": "default",
    "LoginIpThrottle": "login",
    "LoginFailureLimit": "login",
    "ReadAllowance": "messaging_reads",
    "DisplayNameSaveAllowance": "display_name",
}


@pytest.fixture
def in_production(load_settings, settings):
    production = load_settings("production", **PRODUCTION_ENVIRON)
    # Las cachés se reconstruyen con los ajustes de producción
    settings.CACHES = production.CACHES
    return production


def application_limits():
    # Cargar las URL importa las vistas y con ellas sus límites
    assert get_resolver().url_patterns
    found, pending = set(), list(BaseThrottle.__subclasses__())
    while pending:
        cls = pending.pop()
        pending.extend(cls.__subclasses__())
        in_application = cls.__module__.startswith("apps.") and ".tests." not in (
            cls.__module__
        )
        if in_application and getattr(cls, "scope", None):
            found.add(cls)
    return found | {LoginFailureLimit}


def store_of(cache):
    # Sin red: el cliente de Redis no conecta hasta usarse
    return cache._servers, cache._options.get("db")


def test_every_limit_of_the_application_has_a_decided_store():
    assert {cls.__name__ for cls in application_limits()} == set(STORE_OF)


def test_the_four_stores_are_redis_in_four_separate_databases(in_production):
    databases = {caches[alias]._options["db"] for alias in ALIASES}

    assert set(in_production.CACHES) == set(ALIASES)
    assert databases == {0, 1, 2, 3}
    for alias in ALIASES:
        assert in_production.CACHES[alias]["BACKEND"] == REDIS_CACHE


def test_every_limit_counts_in_redis_not_in_the_memory_of_the_process(in_production):
    for cls in application_limits():
        expected = store_of(caches[STORE_OF[cls.__name__]])
        assert store_of(cls().cache) == expected, cls.__name__


def test_the_password_travels_in_the_options_and_not_in_the_address(in_production):
    for alias in ALIASES:
        cache = in_production.CACHES[alias]
        assert cache["OPTIONS"]["password"] == REDIS_PASSWORD_SENTINEL
        assert REDIS_PASSWORD_SENTINEL not in cache["LOCATION"]


def test_redis_is_given_a_short_wait_so_that_a_failure_is_not_a_hang(in_production):
    for alias in ALIASES:
        options = in_production.CACHES[alias]["OPTIONS"]
        assert options["socket_timeout"] == 1
        assert options["socket_connect_timeout"] == 1
