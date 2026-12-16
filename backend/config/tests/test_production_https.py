import os
import subprocess
import sys

import pytest
from django.conf import settings as django_settings

from config.tests.conftest import PRODUCTION_ENVIRON, VALID_ENVIRON

HTTPS_SETTINGS = (
    "SECURE_SSL_REDIRECT",
    "SECURE_PROXY_SSL_HEADER",
    "SECURE_HSTS_SECONDS",
    "SECURE_HSTS_INCLUDE_SUBDOMAINS",
    "SECURE_HSTS_PRELOAD",
    "SESSION_COOKIE_SECURE",
    "CSRF_COOKIE_SECURE",
)


@pytest.fixture
def production(load_settings):
    return load_settings("production", **PRODUCTION_ENVIRON)


@pytest.fixture
def behind_the_proxy(production, settings, client):
    # Lo que carga producción, aplicado a la configuración viva del cliente de pruebas
    for name in HTTPS_SETTINGS:
        setattr(settings, name, getattr(production, name))
    settings.ROOT_URLCONF = "config.tests.urls"
    settings.ALLOWED_HOSTS = ["example.com"]
    client.raise_request_exception = False
    return client


def test_a_plain_http_request_is_sent_to_https(behind_the_proxy):
    response = behind_the_proxy.get("/only-get/", headers={"host": "example.com"})

    assert response.status_code == 301
    assert response["Location"] == "https://example.com/only-get/"


def test_a_request_the_proxy_marks_as_https_is_served_with_hsts(behind_the_proxy):
    response = behind_the_proxy.get(
        "/only-get/",
        headers={"host": "example.com", "x-forwarded-proto": "https"},
    )

    assert response.status_code == 200
    assert response["Strict-Transport-Security"] == "max-age=86400"


def test_hsts_never_covers_subdomains_nor_preload(production):
    assert production.SECURE_HSTS_INCLUDE_SUBDOMAINS is False
    assert production.SECURE_HSTS_PRELOAD is False


@pytest.mark.parametrize("seconds", ["86400", "2592000", "31536000"])
def test_hsts_follows_the_variable(load_settings, seconds):
    module = load_settings(
        "production", **{**PRODUCTION_ENVIRON, "DJANGO_HSTS_SECONDS": seconds}
    )

    assert int(seconds) == module.SECURE_HSTS_SECONDS


def test_the_proxy_header_is_the_one_nginx_sets(production):
    assert production.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")


def test_csrf_trusts_the_public_hosts_and_the_tunnel_origin(production):
    assert production.CSRF_TRUSTED_ORIGINS == [
        "https://rentradar.example",
        "http://localhost:8081",
    ]


def test_the_tunnel_host_is_allowed_but_is_not_a_realtime_origin(production):
    assert "localhost" in production.ALLOWED_HOSTS
    assert production.REALTIME_ALLOWED_ORIGINS == ("https://rentradar.example",)


def test_static_files_are_collected_outside_the_code(production):
    assert str(production.STATIC_ROOT) == "/var/lib/rentradar/static"


def test_check_deploy_has_no_warnings_besides_the_two_silenced_ones(production):
    assert production.SILENCED_SYSTEM_CHECKS == ["security.W005", "security.W021"]
    environ = {"PATH": os.environ["PATH"], **VALID_ENVIRON}
    result = subprocess.run(
        [sys.executable, "manage.py", "check", "--deploy"],
        cwd=django_settings.BASE_DIR,
        env=environ,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, result.stderr
    assert "no issues (2 silenced)" in result.stderr + result.stdout
