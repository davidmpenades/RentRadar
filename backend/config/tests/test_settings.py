import pytest
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone as django_timezone

from config.settings.base import build_channel_layers, exact_https_origins
from config.tests.conftest import (
    DEVELOPMENT_ENVIRON,
    PRODUCTION_ENVIRON,
    REDIS_PASSWORD_SENTINEL,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("true", True),
        ("1", True),
        ("TRUE", True),
        ("false", False),
        ("0", False),
        ("", False),
    ],
)
def test_development_debug_follows_variable(load_settings, raw, expected):
    settings = load_settings("development", DJANGO_DEBUG=raw, **DEVELOPMENT_ENVIRON)

    assert settings.DEBUG is expected


def test_development_debug_is_off_when_variable_is_missing(load_settings):
    settings = load_settings("development", **DEVELOPMENT_ENVIRON)

    assert settings.DEBUG is False


@pytest.mark.parametrize("raw", ["true", "1"])
def test_test_environment_keeps_debug_off(load_settings, raw):
    settings = load_settings("test", DJANGO_DEBUG=raw, **DEVELOPMENT_ENVIRON)

    assert settings.DEBUG is False


@pytest.mark.parametrize("env", ["development", "test"])
def test_non_boolean_debug_names_the_variable(load_settings, env):
    with pytest.raises(ImproperlyConfigured, match="DJANGO_DEBUG"):
        load_settings(env, DJANGO_DEBUG="yes", **DEVELOPMENT_ENVIRON)


@pytest.mark.parametrize("env", ["development", "test", "production"])
def test_time_and_language_are_fixed(load_settings, env):
    environ = PRODUCTION_ENVIRON if env == "production" else DEVELOPMENT_ENVIRON
    settings = load_settings(env, **environ)

    assert settings.USE_TZ is True
    assert settings.TIME_ZONE == "UTC"
    assert settings.LANGUAGE_CODE == "es"
    assert settings.USE_I18N is True


def test_now_is_timezone_aware():
    assert django_timezone.now().tzinfo is not None


MD5_HASHER = "django.contrib.auth.hashers.MD5PasswordHasher"


def test_test_environment_uses_a_fast_password_hasher(load_settings):
    settings = load_settings("test", **DEVELOPMENT_ENVIRON)

    assert settings.PASSWORD_HASHERS == [MD5_HASHER]


@pytest.mark.parametrize("env", ["base", "production"])
def test_real_environments_keep_the_default_password_hashers(load_settings, env):
    environ = PRODUCTION_ENVIRON if env == "production" else {}
    settings = load_settings(env, **environ)

    assert not hasattr(settings, "PASSWORD_HASHERS")


@pytest.mark.parametrize("env", ["development", "test", "production"])
def test_each_environment_declares_its_own_name(load_settings, env):
    environ = PRODUCTION_ENVIRON if env == "production" else DEVELOPMENT_ENVIRON
    settings = load_settings(env, **environ)

    assert env == settings.ENVIRONMENT


def test_the_base_settings_do_not_declare_an_environment(load_settings):
    settings = load_settings("base")

    assert not hasattr(settings, "ENVIRONMENT")


REDIS_BACKEND = "channels_redis.core.RedisChannelLayer"
MEMORY_BACKEND = "channels.layers.InMemoryChannelLayer"


def test_development_channel_layer_points_to_redis(load_settings):
    settings = load_settings("development", **DEVELOPMENT_ENVIRON)

    assert settings.CHANNEL_LAYERS == {
        "default": {"BACKEND": REDIS_BACKEND, "CONFIG": {"hosts": [("redis", 6379)]}}
    }


@pytest.mark.parametrize("name", ["REDIS_HOST", "REDIS_PORT"])
def test_development_requires_the_redis_variables(load_settings, name):
    environ = {k: v for k, v in DEVELOPMENT_ENVIRON.items() if k != name}

    with pytest.raises(ImproperlyConfigured, match=name):
        load_settings("development", **environ)


@pytest.mark.parametrize("raw", ["0", "65536", "63_79", "redis"])
def test_development_rejects_an_invalid_redis_port(load_settings, raw):
    with pytest.raises(ImproperlyConfigured, match="REDIS_PORT"):
        load_settings("development", **{**DEVELOPMENT_ENVIRON, "REDIS_PORT": raw})


def test_test_environment_uses_the_in_memory_channel_layer(load_settings):
    environ = {
        k: v for k, v in DEVELOPMENT_ENVIRON.items() if not k.startswith("REDIS_")
    }
    settings = load_settings("test", **environ)

    assert settings.CHANNEL_LAYERS == {"default": {"BACKEND": MEMORY_BACKEND}}


def test_the_base_settings_declare_no_channel_layer(load_settings):
    settings = load_settings("base")

    assert not hasattr(settings, "CHANNEL_LAYERS")


def test_production_channel_layer_points_to_redis_with_its_password(load_settings):
    settings = load_settings("production", **PRODUCTION_ENVIRON)

    assert settings.CHANNEL_LAYERS == {
        "default": {
            "BACKEND": REDIS_BACKEND,
            "CONFIG": {
                "hosts": [
                    {
                        "host": "sentinel-redis-host",
                        "port": 6379,
                        "password": REDIS_PASSWORD_SENTINEL,
                    }
                ]
            },
        }
    }


def test_build_channel_layers_gets_the_host_and_port_as_given():
    layers = build_channel_layers("cache.internal", 6380)

    assert layers["default"]["CONFIG"]["hosts"] == [("cache.internal", 6380)]


def test_build_channel_layers_adds_the_password_when_there_is_one():
    layers = build_channel_layers("cache.internal", 6380, password="s3cret")

    assert layers["default"]["CONFIG"]["hosts"] == [
        {"host": "cache.internal", "port": 6380, "password": "s3cret"}
    ]


def test_development_allows_only_the_vite_origin(load_settings):
    settings = load_settings("development", **DEVELOPMENT_ENVIRON)

    assert settings.REALTIME_ALLOWED_ORIGINS == ("http://localhost:5173",)


def test_test_environment_allows_only_the_test_client_origin(load_settings):
    settings = load_settings("test", **DEVELOPMENT_ENVIRON)

    assert settings.REALTIME_ALLOWED_ORIGINS == ("http://testserver",)


def test_production_origins_are_the_exact_https_hosts(load_settings):
    settings = load_settings("production", **PRODUCTION_ENVIRON)

    assert settings.REALTIME_ALLOWED_ORIGINS == ("https://rentradar.example",)


def test_production_adds_the_tunnel_host_without_making_it_an_origin(load_settings):
    settings = load_settings("production", **PRODUCTION_ENVIRON)

    assert settings.ALLOWED_HOSTS == ["rentradar.example", ".example.com", "localhost"]
    assert not any(
        "localhost" in origin for origin in settings.REALTIME_ALLOWED_ORIGINS
    )


def test_the_base_settings_declare_no_realtime_origins(load_settings):
    settings = load_settings("base")

    assert not hasattr(settings, "REALTIME_ALLOWED_ORIGINS")


@pytest.mark.parametrize(
    ("hosts", "expected"),
    [
        (["rentradar.example"], ("https://rentradar.example",)),
        (["a.example", "b.example"], ("https://a.example", "https://b.example")),
        ([".example.com"], ()),
        (
            ["a.example", ".example.com", "b.example"],
            ("https://a.example", "https://b.example"),
        ),
        (["*"], ()),
        (["*.example.com"], ()),
        (
            ["203.0.113.7", "[2001:db8::1]"],
            ("https://203.0.113.7", "https://[2001:db8::1]"),
        ),
        ([], ()),
    ],
)
def test_exact_https_origins_never_admit_a_subdomain_pattern(hosts, expected):
    assert exact_https_origins(hosts) == expected
