import pytest
from django.conf import settings as active_settings

from config.env import read_mail_api_key
from config.tests.conftest import (
    DEVELOPMENT_ENVIRON,
    PRODUCTION_ENVIRON,
    SECRET_SENTINEL,
)

KEY = "re_clave_de_prueba_con_espacio_final "
CONSOLE = "django.core.mail.backends.console.EmailBackend"
SMTP = "django.core.mail.backends.smtp.EmailBackend"
LOCMEM = "django.core.mail.backends.locmem.EmailBackend"


def test_the_key_is_empty_when_it_does_not_exist_or_is_blank():
    assert read_mail_api_key({}) == ""
    assert read_mail_api_key({"RESEND_API_KEY": "   "}) == ""


def test_the_key_is_returned_untrimmed():
    assert read_mail_api_key({"RESEND_API_KEY": KEY}) == KEY


def test_the_test_settings_use_the_in_memory_backend():
    assert active_settings.EMAIL_BACKEND == LOCMEM


@pytest.mark.parametrize(
    ("env", "environ"),
    [("development", DEVELOPMENT_ENVIRON), ("production", PRODUCTION_ENVIRON)],
)
def test_without_the_key_the_mail_goes_to_the_console(load_settings, env, environ):
    module = load_settings(env, **environ)

    assert module.EMAIL_BACKEND == CONSOLE
    assert module.EMAIL_TIMEOUT == 5
    assert not hasattr(module, "EMAIL_HOST")


@pytest.mark.parametrize(
    ("env", "environ"),
    [("development", DEVELOPMENT_ENVIRON), ("production", PRODUCTION_ENVIRON)],
)
def test_with_the_key_the_mail_goes_through_the_smtp_server_of_resend(
    load_settings, env, environ
):
    module = load_settings(env, RESEND_API_KEY=KEY, **environ)

    assert module.EMAIL_BACKEND == SMTP
    assert module.EMAIL_HOST == "smtp.resend.com"
    assert module.EMAIL_PORT == 587
    assert module.EMAIL_HOST_USER == "resend"
    assert module.EMAIL_HOST_PASSWORD == KEY
    assert module.EMAIL_USE_TLS is True


def test_the_production_logs_hide_the_key(load_settings):
    module = load_settings("production", RESEND_API_KEY=KEY, **PRODUCTION_ENVIRON)

    secrets = module.LOGGING["formatters"]["redacting"]["secrets"]
    assert KEY in secrets
    assert SECRET_SENTINEL in secrets
