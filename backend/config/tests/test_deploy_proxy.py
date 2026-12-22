import re
from dataclasses import dataclass, field

import pytest
from django.conf import settings

from apps.core.ip import ip_bucket
from apps.messaging.realtime.registry import MAX_PER_ADDRESS

PROXY_DIR = settings.BASE_DIR.parent / "deploy" / "proxy"
SNIPPETS = "/etc/nginx/snippets/"
SUBSTITUTIONS = {
    "PROXY_HOST": "rentradar.es",
    "PROXY_HSTS_SECONDS": "86400",
    "PROXY_REGISTRATION_OPEN": "false",
}


@dataclass
class Directive:
    name: str
    args: list[str]
    children: list["Directive"] | None = None
    quoted: list[bool] = field(default_factory=list)

    def find(self, name):
        return [d for d in self.children or [] if d.name == name]

    def walk(self):
        yield self
        for child in self.children or []:
            yield from child.walk()


def tokens(text):
    position = 0
    while position < len(text):
        char = text[position]
        if char.isspace():
            position += 1
        elif char == "#":
            position = text.find("\n", position)
            position = len(text) if position < 0 else position
        elif char in "{};":
            yield char, False
            position += 1
        elif char == '"':
            end = position + 1
            while text[end] != '"':
                end += 2 if text[end] == "\\" else 1
            yield text[position + 1 : end], True
            position = end + 1
        else:
            end = position
            while end < len(text) and text[end] not in ' \t\r\n;{}"':
                end += 1
            yield text[position:end], False
            position = end


def parse(text):
    stack = [Directive("root", [], [])]
    words, quoted = [], []
    for token, is_quoted in tokens(text):
        if is_quoted or token not in "{};":
            words.append(token)
            quoted.append(is_quoted)
            continue
        if token == "}":
            stack.pop()
            continue
        directive = Directive(words[0], words[1:], [] if token == "{" else None, quoted)
        stack[-1].children.append(directive)
        if token == "{":
            stack.append(directive)
        words, quoted = [], []
    return stack[0]


def expand(directive, template):
    # Las inclusiones se sustituyen por su contenido, como las lee nginx
    for index, child in enumerate(list(directive.children or [])):
        if child.name == "include" and child.args[0].startswith(SNIPPETS):
            snippet = parse(
                read(PROXY_DIR / "snippets" / child.args[0][len(SNIPPETS) :])
            )
            expand(snippet, template)
            directive.children[index] = Directive("included", [], snippet.children)
        elif child.name == "include" and child.args[0].endswith("conf.d/*.conf"):
            directive.children[index] = Directive("included", [], template.children)
        elif child.children is not None:
            expand(child, template)


def flatten(directive):
    for child in directive.children or []:
        if child.name == "included":
            yield from flatten(child)
        else:
            yield child


def read(path):
    return path.read_text(encoding="utf-8")


def substituted(text):
    return re.sub(
        r"\$\{(PROXY_\w+)\}", lambda match: SUBSTITUTIONS[match.group(1)], text
    )


@pytest.fixture(scope="module")
def http():
    template = parse(substituted(read(PROXY_DIR / "templates/rentradar.conf.template")))
    main = parse(read(PROXY_DIR / "nginx.conf"))
    http = main.find("http")[0]
    expand(http, template)
    expand(template, template)
    return http


@pytest.fixture(scope="module")
def servers(http):
    return [d for d in http.walk() if d.name == "server"]


def server_listening(servers, port, name=None):
    def listens(server):
        return any(
            d.name == "listen" and d.args[0].split(":")[-1].rstrip("]") == port
            for d in flatten(server)
        )

    found = [
        s
        for s in servers
        if listens(s)
        and (
            name is None
            or [name] == [d.args for d in flatten(s) if d.name == "server_name"][0]
        )
    ]
    assert len(found) == 1, (port, name)
    return found[0]


def locations(server):
    return [d for d in flatten(server) if d.name == "location"]


def location_with(server, pattern):
    # Con el modificador, si lo hay: «= /» y «/» son ubicaciones distintas
    found = [loc for loc in locations(server) if " ".join(loc.args) == pattern]
    assert len(found) == 1, pattern
    return found[0]


def main_server(servers):
    return server_listening(servers, "443", "rentradar.es")


def setting(block, name):
    return [d.args for d in flatten(block) if d.name == name]


def test_the_template_reads_only_variables_the_compose_gives_the_proxy():
    used = set(
        re.findall(
            r"\$\{(\w+)\}", read(PROXY_DIR / "templates/rentradar.conf.template")
        )
    )
    assert used == set(SUBSTITUTIONS)


def test_every_proxied_location_overwrites_the_forwarded_for_header(servers):
    proxied = [
        loc for s in servers for loc in locations(s) if setting(loc, "proxy_pass")
    ]
    assert len(proxied) >= 6
    for location in proxied:
        assert ["X-Forwarded-For", "$remote_addr"] in setting(
            location, "proxy_set_header"
        ), location.args


def test_no_configuration_appends_to_a_header_the_client_sent():
    for path in [PROXY_DIR / "nginx.conf", *PROXY_DIR.glob("*/*")]:
        assert "$proxy_add_x_forwarded_for" not in read(path), path


def test_the_scheme_is_fixed_and_no_other_forwarding_header_reaches_the_backend(
    servers,
):
    for server in servers:
        for location in (
            loc for loc in locations(server) if setting(loc, "proxy_pass")
        ):
            headers = {a[0]: a[1] for a in setting(location, "proxy_set_header")}
            assert headers["X-Forwarded-Proto"] == "https"
            for name in ("X-Forwarded-Host", "Forwarded", "X-Real-IP"):
                assert headers[name] == "", (location.args, name)


def test_the_big_body_limit_is_only_on_the_two_photo_routes_and_matches_the_api_cap(
    http,
):
    sizes = [(d, d.args[0]) for d in http.walk() if d.name == "client_max_body_size"]
    assert len(sizes) == 2
    general = [value for d, value in sizes if d in http.children]
    assert general == ["64k"]
    (big,) = [d for d, value in sizes if value != "64k"]
    parent = next(
        loc for loc in http.walk() if loc.name == "location" and big in flatten(loc)
    )
    assert re.fullmatch(
        r"\^/api/v1/assets/\[\^/\]\+/\(photos\|photo-preview\)/\$", parent.args[-1]
    )
    kibibytes = int(big.args[0].removesuffix("k"))
    assert kibibytes * 1024 == settings.PHOTO_REQUEST_MAX_BYTES


def test_the_two_photo_routes_match_the_urls_of_the_api():
    from django.urls import reverse

    for name in ("asset-photo-list", "asset-photo-preview"):
        path = reverse(
            name, kwargs={"asset_id": "00000000-0000-4000-8000-000000000000"}
        )
        assert re.fullmatch(r"/api/v1/assets/[^/]+/(photos|photo-preview)/", path), path


def test_requests_are_buffered_and_every_wait_has_a_limit(http, servers):
    assert setting(http, "client_header_timeout")
    assert setting(http, "client_body_timeout")
    assert setting(http, "send_timeout")
    api = location_with(main_server(servers), "/api/")
    assert setting(api, "proxy_request_buffering") == [["on"]]
    for name in ("proxy_connect_timeout", "proxy_read_timeout", "proxy_send_timeout"):
        assert setting(api, name), name


def bucket_rules(http):
    (block,) = [
        d for d in flatten(http) if d.name == "map" and d.args[1] == "$client_bucket"
    ]
    rules = [(c.name, c.args[0]) for c in block.children]
    assert rules[0] == ("default", "$binary_remote_addr")
    return [
        (re.compile(pattern[1:].replace("(?<", "(?P<")), value.lstrip("$"))
        for pattern, value in rules[1:]
    ]


def bucket_of(rules, address):
    import ipaddress

    key = ipaddress.ip_address(address).packed.decode("latin-1")
    for regex, group in rules:
        match = regex.search(key)
        if match:
            return match.group(group)
    return key


SAMPLES = [
    "203.0.113.5",
    "203.0.113.6",
    "::ffff:203.0.113.5",
    "::ffff:203.0.113.6",
    "2a01:4f8:c17:1234::1",
    "2a01:4f8:c17:1234::2",
    "2a01:4f8:c17:1234:aaaa:bbbb:cccc:dddd",
    "2a01:4f8:c17:1234:0:0:0:2",
    "2a01:4f8:c17:1235::1",
    "2a01:4f9:c17:1234::1",
    "2001:db8::1",
    "2001:db8:0:0:1::5",
    "2001:db8:0:1::5",
    "2a00::1:2:3:4:5",
    "2a00:0:0:2:2:3:4:5",
    "fe80::1",
]


def test_the_bucket_map_groups_addresses_like_the_backend_does(http):
    rules = bucket_rules(http)
    for first in SAMPLES:
        for second in SAMPLES:
            same_in_nginx = bucket_of(rules, first) == bucket_of(rules, second)
            same_in_backend = ip_bucket(first) == ip_bucket(second)
            assert same_in_nginx == same_in_backend, (first, second)


def test_entry_and_registration_are_limited_before_reaching_the_application(servers):
    main = main_server(servers)
    for pattern in (r"~ ^/api/v1/auth/register/?$", r"~ ^/api/v1/auth/login/?$"):
        location = next(loc for loc in locations(main) if " ".join(loc.args) == pattern)
        assert setting(location, "limit_req")[0][0] == "zone=entry"


def test_the_realtime_channel_limits_requests_and_connections_per_address(
    servers, http
):
    ws = location_with(main_server(servers), "/ws/")
    assert setting(ws, "limit_req")[0][0] == "zone=realtime"
    assert setting(ws, "limit_conn") == [["realtime_conn", str(MAX_PER_ADDRESS)]]
    assert ["Upgrade", "$http_upgrade"] in setting(ws, "proxy_set_header")
    assert ["Connection", "upgrade"] in setting(ws, "proxy_set_header")
    zones = {
        arg.removeprefix("zone=").split(":")[0]
        for args in setting(http, "limit_req_zone")
        for arg in args
        if arg.startswith("zone=")
    }
    assert {"entry", "realtime"} <= zones
    assert setting(http, "limit_req_status") == [["429"]]
    assert setting(http, "limit_conn_status") == [["429"]]


def test_registration_is_closed_unless_the_variable_says_true(http, servers):
    (block,) = [
        d
        for d in flatten(http)
        if d.name == "map" and d.args[1] == "$registration_closed"
    ]
    assert [(c.name, c.args[0]) for c in block.children] == [
        ("default", "1"),
        ("true", "0"),
    ]
    assert block.args[0] == "false"
    register = next(
        loc
        for loc in locations(main_server(servers))
        if loc.args[-1] == "^/api/v1/auth/register/?$"
    )
    (guard,) = register.find("if")
    assert guard.args == ["($registration_closed)"]
    assert [(d.name, d.args) for d in guard.children] == [("return", ["503"])]


def test_the_public_servers_never_serve_the_admin_panel(servers):
    for server in servers:
        if "8081" in [
            a.split(":")[-1]
            for d in flatten(server)
            if d.name == "listen"
            for a in d.args
        ]:
            continue
        for location in locations(server):
            assert "backoffice" not in " ".join(location.args)
            assert "/static" not in " ".join(location.args)
        text = " ".join(d.name + " " + " ".join(d.args) for d in server.walk())
        assert "backoffice" not in text


def test_the_admin_panel_is_reachable_only_through_the_tunnel_server(servers):
    tunnel = server_listening(servers, "8081")
    assert setting(tunnel, "server_name") == [["localhost"]]
    panel = location_with(tunnel, "/backoffice/")
    headers = {a[0]: a[1] for a in setting(panel, "proxy_set_header")}
    assert headers["Host"] == "localhost"
    assert headers["X-Forwarded-Proto"] == "https"
    assert location_with(tunnel, "/").find("return")[0].args == ["404"]
    assert not [
        d for d in flatten(tunnel) if d.name == "listen" and "[::]" in d.args[0]
    ]


def test_the_access_log_has_no_query_referer_or_agent_and_the_error_log_is_critical(
    http,
):
    (log_format,) = setting(http, "log_format")
    fields = " ".join(log_format[1:])
    for forbidden in (
        "$request ",
        '$request"',
        "$args",
        "$query_string",
        "$request_uri",
        "$http_",
        "$is_args",
    ):
        assert forbidden not in fields + " ", forbidden
    assert "$uri" in fields
    assert len(setting(http, "access_log")) == 1
    assert setting(http, "access_log")[0][0].startswith(
        "/var/log/rentradar/access-$log_day"
    )
    assert setting(http, "error_log") == []
    # El error_log está en el contexto principal, fuera de http
    main = parse(read(PROXY_DIR / "nginx.conf"))
    assert main.find("error_log")[0].args == ["/dev/stderr", "crit"]


def test_http_goes_to_https_and_www_goes_to_the_bare_domain(servers):
    port_80 = server_listening(servers, "80")
    assert location_with(port_80, "/").find("return")[0].args == [
        "301",
        "https://rentradar.es$request_uri",
    ]
    assert location_with(port_80, "/.well-known/acme-challenge/").find("root")
    www = server_listening(servers, "443", "www.rentradar.es")
    assert www.find("return")[0].args == ["301", "https://rentradar.es$request_uri"]


def test_an_unknown_name_gets_no_certificate(servers):
    default = next(
        s
        for s in servers
        if any("default_server" in d.args for d in flatten(s) if d.name == "listen")
        and any("443" in d.args[0] for d in flatten(s) if d.name == "listen")
    )
    assert setting(default, "ssl_reject_handshake") == [["on"]]


def test_hsts_comes_from_the_variable_and_no_location_defines_headers(servers):
    main = main_server(servers)
    assert main.find("add_header") and main.find("add_header")[0].args == [
        "Strict-Transport-Security",
        "max-age=86400",
        "always",
    ]
    for server in servers:
        for location in locations(server):
            assert not setting(location, "add_header"), location.args
    for snippet in ("proxy-api.conf",):
        assert "proxy_hide_header Strict-Transport-Security" in read(
            PROXY_DIR / "snippets" / snippet
        )


def test_only_the_application_pages_and_the_build_files_are_served(servers):
    main = main_server(servers)
    fallback = location_with(main, "/")
    assert setting(fallback, "try_files") == [["$uri", "=404"]]
    pages = [
        loc
        for loc in locations(main)
        if setting(loc, "try_files") == [["/index.html", "=404"]]
    ]
    assert {loc.args[-1] for loc in pages if loc.args[0] == "="} == {
        "/",
        "/map",
        "/map/",
        "/register",
        "/register/",
        "/login",
        "/login/",
        "/legal",
        "/legal/",
        "/privacy",
        "/privacy/",
        "/profile",
        "/profile/",
        "/profile/assets/new",
        "/profile/assets/new/",
        "/messages",
        "/messages/",
    }
    assert {loc.args[-1] for loc in pages if loc.args[0] == "~"} == {
        "^/map/assets/[^/]+/?$",
        "^/messages/[^/]+/?$",
        "^/profile/assets/[^/]+/?$",
    }


def test_long_cache_only_for_the_hashed_files_and_compression_only_for_the_build(
    servers,
):
    main = main_server(servers)
    assert setting(location_with(main, "/assets/"), "expires") == [["1y"]]
    for location in locations(main):
        if location.args[-1] != "/assets/":
            assert setting(location, "expires") != [["1y"]], location.args
    for location in locations(main):
        proxied = bool(setting(location, "proxy_pass"))
        assert not (proxied and setting(location, "gzip")), location.args
    assert setting(location_with(main, "/assets/"), "gzip") == [["on"]]


SECURITY_HEADERS = [
    ["X-Content-Type-Options", "nosniff", "always"],
    ["X-Frame-Options", "DENY", "always"],
    ["Referrer-Policy", "same-origin", "always"],
]


def public_servers(servers):
    return [
        server_listening(servers, "80"),
        server_listening(servers, "443", "www.rentradar.es"),
        main_server(servers),
    ]


def test_every_public_server_sets_the_three_security_headers_once(servers):
    for server in public_servers(servers):
        added = setting(server, "add_header")
        for header in SECURITY_HEADERS:
            assert added.count(header) == 1, (header, server.args)


def test_the_application_headers_are_hidden_so_they_leave_once(servers):
    hidden = [[header[0]] for header in SECURITY_HEADERS]
    for server in public_servers(servers):
        proxied = [loc for loc in locations(server) if setting(loc, "proxy_pass")]
        for location in proxied:
            for header in hidden:
                assert header in setting(location, "proxy_hide_header"), (
                    location.args,
                    header,
                )


def zone_rates(http):
    # Peticiones por minuto de cada zona de límite, leídas de «rate=NNNr/m»
    rates = {}
    for args in setting(http, "limit_req_zone"):
        zone = next(a for a in args if a.startswith("zone=")).split("=")[1]
        rate = next(a for a in args if a.startswith("rate="))
        rates[zone.split(":")[0]] = int(re.fullmatch(r"rate=(\d+)r/m", rate)[1])
    return rates


def per_minute(rate):
    count, _, unit = rate.partition("/")
    assert unit == "min", rate
    return int(count)


def test_the_api_limit_sits_above_every_per_minute_limit_of_the_application(
    http, servers
):
    from apps.assets.views import PublicAssetDetailThrottle, PublicListThrottle
    from apps.messaging.views import ReadAllowance
    from apps.photos.views import PublicPhotoThrottle
    from apps.places.views import MunicipalitySuggestionThrottle

    application = [
        per_minute(throttle.rate)
        for throttle in (
            PublicListThrottle,
            PublicAssetDetailThrottle,
            PublicPhotoThrottle,
            ReadAllowance,
            MunicipalitySuggestionThrottle,
        )
    ]
    api = location_with(main_server(servers), "/api/")
    assert setting(api, "limit_req")[0][0] == "zone=api"
    assert zone_rates(http)["api"] > max(application)


def test_photo_uploads_have_their_own_stricter_limit_per_address(http, servers):
    upload = next(
        loc
        for loc in locations(main_server(servers))
        if loc.args[-1].startswith("^/api/v1/assets/")
    )
    assert setting(upload, "limit_req")[0][0] == "zone=uploads"
    rates = zone_rates(http)
    assert rates["uploads"] < rates["api"]


def test_photo_uploads_are_limited_to_two_simultaneous_per_address(http, servers):
    upload = next(
        loc
        for loc in locations(main_server(servers))
        if loc.args[-1].startswith("^/api/v1/assets/")
    )
    assert setting(upload, "limit_conn") == [["uploads_conn", "2"]]
    limited = [
        loc
        for server in servers
        for loc in locations(server)
        if any(args[0] == "uploads_conn" for args in setting(loc, "limit_conn"))
    ]
    assert limited == [upload]
    zones = [
        args
        for args in setting(http, "limit_conn_zone")
        if "zone=uploads_conn:5m" in args
    ]
    assert zones == [["$client_bucket", "zone=uploads_conn:5m"]]
    assert setting(http, "limit_conn_status") == [["429"]]


def test_the_asset_routes_without_photos_stay_under_the_general_body_limit(
    http, servers
):
    from django.urls import reverse

    upload = next(
        loc
        for loc in locations(main_server(servers))
        if loc.args[-1].startswith("^/api/v1/assets/")
    )
    pattern = re.compile(upload.args[-1])
    nil = "00000000-0000-4000-8000-000000000000"
    outside = [
        reverse("asset-create"),
        reverse("asset-publish", kwargs={"asset_id": nil}),
        reverse(
            "own-asset-photo",
            kwargs={"asset_id": nil, "photo_id": nil, "size": "thumb"},
        ),
    ]
    for path in outside:
        assert not pattern.match(path), path
