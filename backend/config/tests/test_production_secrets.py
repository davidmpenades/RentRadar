import pytest

from config.tests.conftest import (
    MAIL_KEY_SENTINEL,
    PRODUCTION_ENVIRON,
    REDIS_PASSWORD_SENTINEL,
)
from config.tests.test_production import assert_refused, run_check

SMTP = "django.core.mail.backends.smtp.EmailBackend"


@pytest.mark.parametrize("variable", ["RESEND_API_KEY", "REDIS_PASSWORD"])
@pytest.mark.parametrize("value", [None, "", "   "])
def test_production_does_not_start_without_the_secret(variable, value):
    result = run_check(**{variable: value})

    assert_refused(result, variable)


@pytest.mark.parametrize("password", ["corta", "insecure-" + "r" * 30])
def test_production_refuses_a_weak_redis_password(password):
    result = run_check(REDIS_PASSWORD=password)

    assert_refused(result, "REDIS_PASSWORD")
    assert password not in result.stderr


@pytest.mark.parametrize("variable", ["REDIS_HOST", "REDIS_PORT"])
def test_production_does_not_start_without_the_redis_address(variable):
    result = run_check(**{variable: None})

    assert_refused(result, variable)


def test_production_always_mails_through_resend(load_settings):
    module = load_settings("production", **PRODUCTION_ENVIRON)

    assert module.EMAIL_BACKEND == SMTP
    assert module.EMAIL_HOST_PASSWORD == MAIL_KEY_SENTINEL


def test_the_production_logs_hide_the_redis_password_and_the_mail_key(load_settings):
    module = load_settings("production", **PRODUCTION_ENVIRON)

    secrets = module.LOGGING["formatters"]["redacting"]["secrets"]
    assert REDIS_PASSWORD_SENTINEL in secrets
    assert MAIL_KEY_SENTINEL in secrets
