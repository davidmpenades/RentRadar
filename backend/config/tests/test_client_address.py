import pytest
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory
from rest_framework.throttling import BaseThrottle

from config.tests.conftest import PRODUCTION_ENVIRON

PROXY = "172.30.0.2"
CLIENT = "198.51.100.7"
FORGED = "6.6.6.6"


@pytest.fixture
def behind_the_proxy(load_settings, settings):
    production = load_settings("production", **PRODUCTION_ENVIRON)
    # DRF recarga sus ajustes al cambiar REST_FRAMEWORK en la configuración viva
    settings.REST_FRAMEWORK = production.REST_FRAMEWORK


def address(**headers):
    request = APIRequestFactory().get("/", **headers)
    return BaseThrottle().get_ident(Request(request))


def test_the_limit_counts_the_address_the_proxy_saw(behind_the_proxy):
    assert address(REMOTE_ADDR=PROXY, HTTP_X_FORWARDED_FOR=CLIENT) == CLIENT


def test_an_address_the_client_forges_is_ignored(behind_the_proxy):
    forged = f"{FORGED}, {CLIENT}"

    assert address(REMOTE_ADDR=PROXY, HTTP_X_FORWARDED_FOR=forged) == CLIENT


def test_without_the_header_the_connection_address_is_used(behind_the_proxy):
    assert address(REMOTE_ADDR=CLIENT) == CLIENT


def test_production_trusts_exactly_one_proxy(load_settings):
    production = load_settings("production", **PRODUCTION_ENVIRON)

    assert production.REST_FRAMEWORK["NUM_PROXIES"] == 1


def test_the_base_settings_still_trust_no_proxy(load_settings):
    base = load_settings("base")

    assert base.REST_FRAMEWORK["NUM_PROXIES"] == 0
