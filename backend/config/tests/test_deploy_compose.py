import ipaddress
import re

import pytest
import yaml
from django.conf import settings

COMPOSE_FILE = settings.BASE_DIR.parent / "deploy" / "docker-compose.prod.yml"
DEV_START = settings.BASE_DIR / "dev-start.sh"
OWN_IMAGE = re.compile(r"^rentradar-(backend|proxy):\$\{IMAGE_TAG:\?[^}]+\}$")
EXTERNAL_IMAGE = re.compile(r"^[\w./-]+:[\w.-]+@sha256:[0-9a-f]{64}$")
PUBLISHED_ON_PURPOSE = {
    "proxy": {"80:80", "443:443", "127.0.0.1:8081:8081"},
}
SERVICES = {"proxy", "api", "realtime", "db", "redis", "certbot"}
RUNNING = SERVICES - {"certbot"}


@pytest.fixture(scope="module")
def compose():
    return yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def services(compose):
    return compose["services"]


def option_of(command, name):
    return command[command.index(name) + 1]


def proxy_addresses(compose):
    network = compose["services"]["proxy"]["networks"]["edge"]
    return network["ipv4_address"], network["ipv6_address"]


def test_the_services_are_the_expected_ones(services):
    assert set(services) == SERVICES


def test_only_the_proxy_publishes_ports(services):
    published = {
        name: set(map(str, service["ports"]))
        for name, service in services.items()
        if "ports" in service
    }
    assert published == PUBLISHED_ON_PURPOSE


def test_the_admin_tunnel_port_is_published_on_loopback_only(services):
    tunnel = [p for p in services["proxy"]["ports"] if str(p).endswith(":8081")]
    assert tunnel == ["127.0.0.1:8081:8081"]


def test_the_data_network_is_internal_and_holds_the_database_and_redis_alone(
    compose, services
):
    assert compose["networks"]["data"]["internal"] is True
    for name in ("db", "redis"):
        assert services[name]["networks"] == ["data"]
    assert "edge" not in services["db"]["networks"]


def test_the_proxy_reaches_nothing_but_the_edge_network(services):
    assert set(services["proxy"]["networks"]) == {"edge"}


def test_the_edge_network_has_ipv6_and_the_proxy_addresses_belong_to_it(compose):
    edge = compose["networks"]["edge"]
    assert edge["enable_ipv6"] is True
    subnets = [ipaddress.ip_network(c["subnet"]) for c in edge["ipam"]["config"]]
    for address in map(ipaddress.ip_address, proxy_addresses(compose)):
        assert any(address in subnet for subnet in subnets)


def test_no_service_mounts_code_or_a_host_path(services):
    for name, service in services.items():
        for volume in service.get("volumes", []):
            source = volume.split(":")[0]
            assert not source.startswith(("/", ".", "~")), (name, volume)


def test_nothing_reloads_the_code(services):
    for name, service in services.items():
        command = service.get("command", [])
        assert "--reload" not in command, name
        assert "runserver" not in command, name


def test_every_running_service_restarts_logs_with_a_cap_and_has_a_health_check(
    services,
):
    for name in RUNNING:
        service = services[name]
        assert service["restart"] == "unless-stopped", name
        assert service["logging"]["driver"] == "json-file", name
        assert service["logging"]["options"] == {"max-size": "10m", "max-file": "3"}
        assert service["healthcheck"]["test"], name


def test_no_service_keeps_the_default_capabilities_or_can_gain_privileges(services):
    for name, service in services.items():
        assert service["cap_drop"] == ["ALL"], name
        assert "no-new-privileges:true" in service["security_opt"], name


def test_every_running_service_has_a_memory_limit_without_swap(services):
    for name in RUNNING:
        service = services[name]
        assert service["mem_limit"], name
        assert service["memswap_limit"] == service["mem_limit"], name


def test_own_images_carry_the_commit_tag_and_are_never_pulled(services):
    for name in ("proxy", "api", "realtime"):
        assert OWN_IMAGE.match(services[name]["image"]), name
        assert services[name]["pull_policy"] == "never", name


def test_every_other_image_is_pinned_by_digest(services):
    for name in ("db", "redis", "certbot"):
        assert EXTERNAL_IMAGE.match(services[name]["image"]), name


def test_the_api_runs_gunicorn_with_its_configuration_file(services):
    command = services["api"]["command"]
    assert command[0] == "gunicorn"
    assert option_of(command, "--config") == "config/gunicorn.conf.py"
    assert command[-1] == "config.wsgi:application"


def test_the_realtime_channel_is_one_process_with_the_development_limits(services):
    command = services["realtime"]["command"]
    assert command[0] == "uvicorn"
    assert "--workers" not in command
    development = DEV_START.read_text(encoding="utf-8")
    for option in ("--ws", "--ws-max-size", "--ws-ping-interval", "--ws-ping-timeout"):
        assert option_of(command, option) == re.search(
            rf"{re.escape(option)} (\S+)", development
        ).group(1)
    assert option_of(command, "--ws-max-size") == "1024"
    assert "--no-access-log" in command


def test_only_the_proxy_is_trusted_to_set_the_client_address_and_scheme(
    compose, services
):
    addresses = ",".join(proxy_addresses(compose))
    assert option_of(services["realtime"]["command"], "--forwarded-allow-ips") == (
        addresses
    )
    assert services["api"]["environment"]["FORWARDED_ALLOW_IPS"] == addresses
    assert "--proxy-headers" in services["realtime"]["command"]


def test_the_backend_runs_as_the_unprivileged_user_with_fault_handler(services):
    for name in ("api", "realtime"):
        assert services[name]["user"] == "10001:10001"
        assert services[name]["environment"]["PYTHONFAULTHANDLER"] == "1"
        assert services[name]["environment"]["DJANGO_ENV"] == "production"


def test_the_photos_volume_belongs_to_the_api(services):
    mounts = services["api"]["volumes"]
    assert "photos-data:/var/lib/rentradar/photos" in mounts
    assert "admin-static:/var/lib/rentradar/static" in mounts
    assert services["proxy"]["volumes"].count(
        "admin-static:/var/lib/rentradar/static:ro"
    )


def test_secrets_come_from_files_outside_the_repository_not_from_the_compose(services):
    for name in ("api", "realtime", "db", "redis"):
        files = services[name]["env_file"]
        assert all(f.startswith("${ENV_DIR:-/etc/rentradar}/") for f in files), name
    text = COMPOSE_FILE.read_text(encoding="utf-8")
    assert not re.search(r"(PASSWORD|SECRET_KEY|API_KEY)\s*:\s*\S", text)


def test_redis_requires_a_password_without_persistence_or_eviction(services):
    command = services["redis"]["command"][-1]
    assert '--requirepass "$$REDIS_PASSWORD"' in command
    assert '--save ""' in command and "--appendonly no" in command
    assert "--maxmemory-policy noeviction" in command


def test_a_missing_required_variable_stops_compose(services):
    assert "${IMAGE_TAG:?" in services["api"]["image"]
    text = COMPOSE_FILE.read_text(encoding="utf-8")
    for variable in ("PUBLIC_HOST", "HSTS_SECONDS"):
        assert "${" + variable + ":?" in text


def test_certbot_only_runs_on_demand_and_publishes_nothing(services):
    assert services["certbot"]["profiles"] == ["tools"]
    assert "ports" not in services["certbot"]


def test_the_proxy_gets_only_the_variables_its_template_reads(services):
    environment = services["proxy"]["environment"]
    assert environment["NGINX_ENVSUBST_FILTER"] == "^PROXY_"
    assert {k for k in environment if k.startswith("PROXY_")} == {
        "PROXY_HOST",
        "PROXY_HSTS_SECONDS",
        "PROXY_REGISTRATION_OPEN",
    }
    assert environment["PROXY_REGISTRATION_OPEN"] == "${REGISTRATION_OPEN:-false}"
