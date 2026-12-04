import pytest

from apps.core.ip import ip_bucket


@pytest.mark.parametrize(
    ("address", "bucket"),
    [
        ("203.0.113.7", "203.0.113.7"),
        ("127.0.0.1", "127.0.0.1"),
        ("2001:db8:0:1::5", "2001:db8:0:1::/64"),
        ("2001:0DB8:0000:0001:0000:0000:0000:0005", "2001:db8:0:1::/64"),
        ("::1", "::/64"),
        ("fe80::1%eth0", "fe80::/64"),
        ("fe80::abcd%eth0", "fe80::/64"),
        ("fe80::1%1", "fe80::/64"),
        ("fe80::", "fe80::/64"),
        ("fe80::%eth0", "fe80::/64"),
        ("fe80::%eth1", "fe80::/64"),
        ("2001:db8:0:1::%x", "2001:db8:0:1::/64"),
    ],
)
def test_ip_bucket_groups_ipv6_by_64_and_keeps_ipv4(address, bucket):
    assert ip_bucket(address) == bucket


def test_two_addresses_of_the_same_64_share_a_bucket():
    assert ip_bucket("2001:db8:0:1::1") == ip_bucket("2001:db8:0:1:ffff:ffff::2")


def test_an_address_of_another_64_has_another_bucket():
    assert ip_bucket("2001:db8:0:1::1") != ip_bucket("2001:db8:0:2::1")
    assert ip_bucket("2001:db8:0:1::1") != ip_bucket("2001:db8:1:1::1")


def test_a_zone_is_dropped_and_the_address_groups_like_any_other():
    assert ip_bucket("fe80::1%eth0") == ip_bucket("fe80::2")
    assert ip_bucket("fe80::%eth0") == ip_bucket("fe80::%eth1") == ip_bucket("fe80::")


@pytest.mark.parametrize(
    ("mapped", "direct"),
    [
        ("::ffff:203.0.113.7", "203.0.113.7"),
        ("::FFFF:203.0.113.7", "203.0.113.7"),
        ("::ffff:cb00:7107", "203.0.113.7"),
        ("::ffff:203.0.113.7%eth0", "203.0.113.7"),
    ],
)
def test_a_mapped_ipv4_has_the_bucket_of_the_direct_ipv4(mapped, direct):
    assert ip_bucket(mapped) == ip_bucket(direct) == direct


def test_a_mapped_ipv4_is_not_grouped_by_its_64():
    assert ip_bucket("::ffff:203.0.113.7") != ip_bucket("::ffff:203.0.113.8")
    assert ip_bucket("::ffff:203.0.113.7") != "::/64"


WEIRD = [
    "",
    None,
    "unknown",
    "not an ip",
    " 203.0.113.7",
    "203.0.113.7 ",
    "203.0.113.7\n",
    "203.0.113.7/24",
    "203.0.113",
    "256.0.0.1",
    "010.0.0.1",
    "2001:db8::/64",
    "fe80::1%",
    "[2001:db8::1]",
    "\x00",
    "'; DROP TABLE users;--",
    "\u0661.\u0662.\u0663.\u0664",
    "a" * 10000,
    "1" * 10000,
    5,
    0,
    b"203.0.113.7",
    ["203.0.113.7"],
    {"a": 1},
    3.5,
]


@pytest.mark.parametrize("value", WEIRD, ids=[repr(v)[:30] for v in WEIRD])
def test_anything_that_is_not_an_address_goes_to_the_fixed_bucket(value):
    assert ip_bucket(value) == "unknown"


def test_a_very_long_zone_is_dropped_too():
    assert ip_bucket("fe80::1%" + "e" * 10000) == "fe80::/64"


def test_the_received_text_never_becomes_part_of_the_bucket():
    marker = "marker-9f3a"

    assert marker not in ip_bucket(marker)
    assert marker not in ip_bucket("fe80::1%" + marker)
    assert marker not in ip_bucket("fe80::%" + marker)
