from django.test import RequestFactory

from apps.core.throttling import IpRateThrottle


class Throttle(IpRateThrottle):
    rate = "5/min"
    scope = "probe"


class Other(IpRateThrottle):
    rate = "5/min"
    scope = "other"


def key_of(address, throttle=Throttle):
    request = RequestFactory().get("/", REMOTE_ADDR=address)
    return throttle().get_cache_key(request, view=None)


def test_two_addresses_of_the_same_ipv6_prefix_share_the_key():
    assert key_of("2001:db8:1:2::1") == key_of("2001:db8:1:2:ffff::9")


def test_another_ipv6_prefix_has_its_own_key():
    assert key_of("2001:db8:1:2::1") != key_of("2001:db8:1:3::1")


def test_ipv4_addresses_have_one_key_each():
    assert key_of("203.0.113.5") != key_of("203.0.113.6")


def test_the_key_never_carries_the_raw_ipv6_address():
    assert "ffff::9" not in key_of("2001:db8:1:2:ffff::9")


def test_the_scope_is_part_of_the_key():
    assert key_of("203.0.113.5") != key_of("203.0.113.5", Other)
