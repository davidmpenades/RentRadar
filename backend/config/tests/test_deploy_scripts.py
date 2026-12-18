import datetime
import json
import os
import re
import runpy
import stat
import subprocess
import textwrap

import pytest
from django.conf import settings
from django.core.management import get_commands

from config.env import load_production_config

DEPLOY_DIR = settings.BASE_DIR.parent / "deploy"
BIN = DEPLOY_DIR / "bin"
TODAY = datetime.date(2026, 12, 16)


def run_script(name, *args, env=None, input_text=None, cwd=None):
    environment = {"PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8", **(env or {})}
    return subprocess.run(
        ["sh", str(BIN / name), *map(str, args)],
        capture_output=True,
        text=True,
        env=environment,
        input=input_text,
        cwd=cwd,
        timeout=60,
    )


def write_stub(directory, name, body, interpreter="sh"):
    path = directory / name
    path.write_text(f"#!/usr/bin/env {interpreter}\n{textwrap.dedent(body)}")
    path.chmod(0o755)
    return path


def mode_of(path):
    return stat.S_IMODE(path.stat().st_mode)


def dump_names(directory):
    return sorted(p.name for p in directory.iterdir())


def day_file(day):
    return f"rentradar-{day.isoformat()}.dump"


# --- rotación de copias ---


@pytest.fixture
def backups(tmp_path):
    directory = tmp_path / "backups"
    directory.mkdir()
    return directory


def fill(directory, days_back):
    for age in days_back:
        (directory / day_file(TODAY - datetime.timedelta(days=age))).write_text(
            f"copia de hace {age} días"
        )


def rotate(directory, today=TODAY):
    result = run_script("backup.sh", "rotate", directory, today.isoformat())
    assert result.returncode == 0, result.stderr
    return result


def test_rotation_keeps_seven_daily_and_three_weekly_copies(backups):
    fill(backups, range(0, 50))

    rotate(backups)

    daily = [day_file(TODAY - datetime.timedelta(days=age)) for age in range(7)]
    # Dec 9, Dec 6 y Nov 29: la más reciente de cada una de las tres semanas anteriores
    weekly = [
        "rentradar-2026-12-09.dump",
        "rentradar-2026-12-06.dump",
        "rentradar-2026-11-29.dump",
    ]
    assert dump_names(backups) == sorted(daily + weekly)


def test_rotation_never_keeps_a_copy_of_28_days_or_more(backups):
    for offset in range(0, 90):
        today = TODAY + datetime.timedelta(days=offset)
        fill(backups, [0])
        (backups / day_file(today)).write_text("x")
        rotate(backups, today)
        ages = [
            (today - datetime.date.fromisoformat(name[10:20])).days
            for name in dump_names(backups)
        ]
        assert max(ages) < 28, (today, ages)
        assert len(ages) <= 7 + 3


def test_rotation_keeps_a_copy_of_27_days_and_deletes_one_of_28(backups):
    fill(backups, [27, 28, 40])

    rotate(backups)

    assert dump_names(backups) == [day_file(TODAY - datetime.timedelta(days=27))]


def test_rotation_ignores_what_is_not_a_copy_and_keeps_future_dates(backups):
    fill(backups, [60])
    (backups / "notas.txt").write_text("x")
    (backups / "rentradar-2026-13-45.dump").write_text("x")
    (backups / "rentradar-2027-01-05.dump").write_text("x")

    rotate(backups)

    assert dump_names(backups) == [
        "notas.txt",
        "rentradar-2026-13-45.dump",
        "rentradar-2027-01-05.dump",
    ]


def test_rotation_rejects_an_invalid_date(backups):
    result = run_script("backup.sh", "rotate", backups, "no-es-una-fecha")
    assert result.returncode == 2


# --- copia diaria y restauración de prueba con un docker sustituto ---


DOCKER_STUB = """
    # Registra cada llamada y simula las respuestas que usan los scripts
    echo "$*" >> "$STUB_LOG"
    case "$*" in
      *"image inspect"*)
        for missing in $STUB_MISSING; do
          case "$*" in *"$missing"*) exit 1 ;; esac
        done
        exit 0 ;;
      *"image ls"*) cat "$STUB_IMAGES" 2>/dev/null; exit 0 ;;
      *"config --images"*) echo "postgis/postgis:18-3.6@sha256:abc"; exit 0 ;;
      *pg_dump*) [ "${STUB_DUMP:-full}" = full ] && printf 'PGDMP-prueba'; exit 0 ;;
      *migrate*)
        # La etiqueta que vería el contenedor de la migración
        grep IMAGE_TAG "$RENTRADAR_ENV_DIR/compose.env" >> "$STUB_LOG"
        [ -n "${STUB_FAIL_MIGRATE:-}" ] && exit 1
        exit 0 ;;
      *rmi*) exit 0 ;;
    esac
    exit 0
"""


@pytest.fixture
def server(tmp_path):
    root = tmp_path / "server"
    for name in ("env", "state", "backups"):
        (root / name).mkdir(parents=True)
    (root / "env/compose.env").write_text(
        "IMAGE_TAG=aaaaaaa\nPUBLIC_HOST=rentradar.es\n"
    )
    (root / "state/tags").write_text("aaaaaaa\n")
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    write_stub(stubs, "docker", DOCKER_STUB)
    log = root / "calls.log"
    log.write_text("")
    environment = {
        "PATH": f"{stubs}:{os.environ['PATH']}",
        "RENTRADAR_HOME": str(root / "home"),
        "RENTRADAR_ENV_DIR": str(root / "env"),
        "RENTRADAR_STATE_DIR": str(root / "state"),
        "RENTRADAR_BACKUP_DIR": str(root / "backups"),
        "BACKUP_DATE": "2026-12-16",
        "STUB_LOG": str(log),
        "STUB_IMAGES": str(root / "images"),
        "STUB_MISSING": "",
    }
    return root, environment


def calls(root):
    # Solo la orden de compose: lo que va tras el fichero de la configuración
    lines = (root / "calls.log").read_text().splitlines()
    return [line.split("docker-compose.prod.yml ")[-1] for line in lines]


def position(commands, fragment):
    found = [i for i, line in enumerate(commands) if fragment in line]
    assert found, (fragment, commands)
    return found[0]


def test_the_backup_is_written_private_and_whole(server):
    root, environment = server

    result = run_script("backup.sh", "run", env=environment)

    assert result.returncode == 0, result.stderr
    dump = root / "backups/rentradar-2026-12-16.dump"
    assert dump.read_text() == "PGDMP-prueba"
    assert mode_of(dump) == 0o600
    assert mode_of(root / "backups") == 0o700
    assert dump_names(root / "backups") == [dump.name]


def test_an_empty_dump_is_an_error_and_leaves_nothing_behind(server):
    root, environment = server

    result = run_script("backup.sh", "run", env={**environment, "STUB_DUMP": "empty"})

    assert result.returncode == 1
    assert list((root / "backups").iterdir()) == []


def test_the_backup_rotates_after_writing(server):
    root, environment = server
    fill(root / "backups", [3, 40])

    run_script("backup.sh", "run", env=environment)

    assert dump_names(root / "backups") == [
        day_file(TODAY - datetime.timedelta(days=3)),
        day_file(TODAY),
    ]


def test_restore_check_restores_the_latest_copy_into_a_temporary_database(server):
    root, environment = server
    fill(root / "backups", [5, 1])
    stubs = root.parent / "stubs"
    write_stub(
        stubs,
        "docker",
        DOCKER_STUB.replace(
            "esac\n",
            """  *"SELECT count(*) FROM places_municipality"*) echo 8132; exit 0 ;;
      *"SELECT count(*) FROM assets_asset"*) echo 30; exit 0 ;;
      *"SELECT count(*) FROM users_user"*) echo 1; exit 0 ;;
      *"SHOW server_encoding"*) echo UTF8; exit 0 ;;
    esac\n""",
        ),
    )

    result = run_script("restore-check.sh", env=environment)

    assert result.returncode == 0, result.stderr
    assert "municipios=8132 bienes=30 cuentas=1 codificación=UTF8" in result.stdout
    commands = calls(root)
    assert position(commands, "createdb") < position(commands, "pg_restore")
    assert position(commands, "pg_restore") < position(commands, "dropdb")
    assert all("rr_restore_check_" in line for line in commands if "createdb" in line)
    assert "2026-12-15" in result.stdout


def test_restore_check_fails_and_names_what_does_not_match(server):
    root, environment = server
    fill(root / "backups", [1])
    stubs = root.parent / "stubs"
    write_stub(
        stubs,
        "docker",
        DOCKER_STUB.replace(
            "esac\n",
            """  *"SELECT count(*) FROM places_municipality"*) echo 100; exit 0 ;;
      *"SELECT count(*) FROM assets_asset"*) echo 30; exit 0 ;;
      *"SELECT count(*) FROM users_user"*) echo 5; exit 0 ;;
      *"SHOW server_encoding"*) echo SQL_ASCII; exit 0 ;;
    esac\n""",
        ),
    )

    result = run_script("restore-check.sh", env=environment)

    assert result.returncode == 1
    for fragment in ("FALLA municipios", "FALLA cuentas", "FALLA codificación"):
        assert fragment in result.stderr
    assert "FALLA bienes" not in result.stderr
    # La base temporal se borra aunque falle la comprobación
    assert any("dropdb" in line for line in calls(root))


# --- tareas programadas ---


def test_a_job_leaves_its_status_and_its_output(tmp_path):
    state = tmp_path / "estado"

    result = run_script(
        "run-job.sh",
        "copia",
        "sh",
        "-c",
        "echo hecho",
        env={"RENTRADAR_STATE_DIR": str(state)},
    )

    assert result.returncode == 0
    assert re.fullmatch(
        r"ok \d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\n",
        (state / "copia.status").read_text(),
    )
    assert (state / "copia.log").read_text() == "hecho\n"
    assert mode_of(state / "copia.status") == 0o600


def test_a_failing_job_is_recorded_with_its_code_and_a_good_run_clears_it(tmp_path):
    state = tmp_path / "estado"
    environment = {"RENTRADAR_STATE_DIR": str(state)}

    failed = run_script(
        "run-job.sh", "copia", "sh", "-c", "echo roto >&2; exit 3", env=environment
    )
    status = (state / "copia.status").read_text()

    assert failed.returncode == 3
    assert re.fullmatch(r"fail \S+ 3\n", status)
    assert "roto" in (state / "copia.log").read_text()

    run_script("run-job.sh", "copia", "true", env=environment)
    assert (state / "copia.status").read_text().startswith("ok ")


@pytest.mark.parametrize("name", ["", "../fuera", "con espacio", "Mayus", "a/b"])
def test_a_job_name_cannot_escape_the_state_directory(tmp_path, name):
    state = tmp_path / "estado"

    result = run_script(
        "run-job.sh", name, "true", env={"RENTRADAR_STATE_DIR": str(state)}
    )

    assert result.returncode == 2
    assert not state.exists() or list(state.iterdir()) == []


def test_every_job_in_the_cron_file_goes_through_run_job_and_names_real_scripts():
    lines = [
        line
        for line in (DEPLOY_DIR / "cron/rentradar").read_text().splitlines()
        if line and not line.startswith(("#", "SHELL=", "PATH="))
    ]
    assert len(lines) == 5
    names = []
    times = []
    for line in lines:
        fields = line.split(None, 6)
        assert re.fullmatch(r"[\d*,/-]+", " ".join(fields[:5]).replace(" ", "")), line
        assert fields[5] == "root"
        times.append(tuple(fields[:2]))
        command = fields[6]
        assert command.startswith("sh /opt/rentradar/bin/run-job.sh "), line
        names.append(command.split()[2])
        for script in re.findall(r"/opt/rentradar/bin/([\w-]+\.sh)", command):
            assert (BIN / script).exists(), script
    assert names == [
        "backup",
        "photo-cleanup",
        "access-logs",
        "session-cleanup",
        "certificates",
    ]
    # Ninguna tarea cae en el mismo minuto que otra
    assert len(set(times)) == len(times)


def test_the_cleanup_job_runs_a_real_command_with_a_real_option():
    assert "clean_orphan_photos" in get_commands()
    text = (DEPLOY_DIR / "cron/rentradar").read_text()
    assert "clean_orphan_photos --delete" in text


def test_the_session_job_runs_clearsessions_through_the_api_service():
    assert "clearsessions" in get_commands()
    text = (DEPLOY_DIR / "cron/rentradar").read_text()
    assert (
        "run-job.sh session-cleanup sh /opt/rentradar/bin/compose.sh run --rm api "
        "python manage.py clearsessions\n"
    ) in text


# --- secretos ---


def secrets_of(directory):
    values = {}
    for name in ("app", "db", "redis"):
        for line in (directory / f"{name}.env").read_text().splitlines():
            key, _, value = line.partition("=")
            values[f"{name}.{key}"] = value
    return values


def test_secrets_are_generated_private_and_never_printed(tmp_path):
    env_dir = tmp_path / "etc"

    result = run_script(
        "generate-secrets.sh", "rentradar.es", env={"RENTRADAR_ENV_DIR": str(env_dir)}
    )

    assert result.returncode == 0, result.stderr
    assert mode_of(env_dir) == 0o700
    for name in ("app", "db", "redis", "compose"):
        assert mode_of(env_dir / f"{name}.env") == 0o600
    values = secrets_of(env_dir)
    output = result.stdout + result.stderr
    for key in ("app.DJANGO_SECRET_KEY", "app.DB_PASSWORD", "app.REDIS_PASSWORD"):
        assert len(values[key]) >= 48, key
        assert values[key] not in output, key
    assert "insecure-" not in "".join(values.values())
    assert values["app.DB_PASSWORD"] == values["db.POSTGRES_PASSWORD"]
    assert (
        values["app.REDIS_PASSWORD"]
        == values["redis.REDIS_PASSWORD"]
        == values["redis.REDISCLI_AUTH"]
    )
    assert (
        values["app.DJANGO_SECRET_KEY"]
        != values["app.DB_PASSWORD"]
        != values["app.REDIS_PASSWORD"]
    )


def test_the_generated_secrets_pass_the_production_validation(tmp_path):
    env_dir = tmp_path / "etc"
    run_script(
        "generate-secrets.sh", "rentradar.es", env={"RENTRADAR_ENV_DIR": str(env_dir)}
    )
    app = dict(
        line.split("=", 1) for line in (env_dir / "app.env").read_text().splitlines()
    )

    config = load_production_config(
        {
            **app,
            "DJANGO_ENV": "production",
            "DJANGO_ALLOWED_HOSTS": "rentradar.es,www.rentradar.es",
            "DJANGO_HSTS_SECONDS": "86400",
            "DB_HOST": "db",
            "DB_PORT": "5432",
            "REDIS_HOST": "redis",
            "REDIS_PORT": "6379",
        }
    )

    assert config.redis_password == app["REDIS_PASSWORD"]


def test_the_compose_environment_starts_closed_and_staged(tmp_path):
    env_dir = tmp_path / "etc"
    run_script(
        "generate-secrets.sh", "rentradar.es", env={"RENTRADAR_ENV_DIR": str(env_dir)}
    )

    compose = dict(
        line.split("=", 1)
        for line in (env_dir / "compose.env").read_text().splitlines()
    )

    assert compose["REGISTRATION_OPEN"] == "false"
    assert compose["HSTS_SECONDS"] == "86400"
    assert compose["PUBLIC_HOST"] == "rentradar.es"
    assert "pendiente" in (env_dir / "app.env").read_text()


def test_the_memory_limit_fits_the_measured_decode_peak_of_every_worker(tmp_path):
    # Pico medido de un trabajador (base y descodificación de 40 MP): 402 MiB
    measured_peak_mib = 402
    env_dir = tmp_path / "etc"
    run_script(
        "generate-secrets.sh", "rentradar.es", env={"RENTRADAR_ENV_DIR": str(env_dir)}
    )
    generated = dict(
        line.split("=", 1)
        for line in (env_dir / "compose.env").read_text().splitlines()
    )
    in_compose = re.findall(
        r"\$\{API_MEM_LIMIT:-(\d+)m\}",
        (DEPLOY_DIR / "docker-compose.prod.yml").read_text(),
    )
    workers = runpy.run_path(str(settings.BASE_DIR / "config/gunicorn.conf.py"))[
        "workers"
    ]

    assert generated["API_MEM_LIMIT"] == f"{in_compose[0]}m"
    assert set(in_compose) == {in_compose[0]}
    assert int(in_compose[0]) >= workers * measured_peak_mib * 1.15


def test_two_runs_never_share_a_secret(tmp_path):
    first, second = tmp_path / "uno", tmp_path / "dos"
    for directory in (first, second):
        run_script(
            "generate-secrets.sh",
            "rentradar.es",
            env={"RENTRADAR_ENV_DIR": str(directory)},
        )

    one, other = secrets_of(first), secrets_of(second)
    assert one["app.DJANGO_SECRET_KEY"] != other["app.DJANGO_SECRET_KEY"]
    assert one["app.DB_PASSWORD"] != other["app.DB_PASSWORD"]


def test_existing_secrets_are_never_overwritten(tmp_path):
    env_dir = tmp_path / "etc"
    environment = {"RENTRADAR_ENV_DIR": str(env_dir)}
    run_script("generate-secrets.sh", "rentradar.es", env=environment)
    before = {p.name: p.read_text() for p in env_dir.iterdir()}

    again = run_script("generate-secrets.sh", "rentradar.es", env=environment)

    assert again.returncode == 1
    assert {p.name: p.read_text() for p in env_dir.iterdir()} == before


def test_one_existing_file_stops_the_script_before_it_writes_any_other(tmp_path):
    env_dir = tmp_path / "etc"
    env_dir.mkdir()
    (env_dir / "compose.env").write_text("IMAGE_TAG=x\n")

    result = run_script(
        "generate-secrets.sh", "rentradar.es", env={"RENTRADAR_ENV_DIR": str(env_dir)}
    )

    assert result.returncode == 1
    assert dump_names(env_dir) == ["compose.env"]


@pytest.mark.parametrize(
    "domain", ["", "sin-punto", "Mayus.es", "a b.es", "../x.es", ".es", "es.", "a..es"]
)
def test_an_invalid_domain_writes_nothing(tmp_path, domain):
    env_dir = tmp_path / "etc"

    result = run_script(
        "generate-secrets.sh", domain, env={"RENTRADAR_ENV_DIR": str(env_dir)}
    )

    assert result.returncode != 0
    assert not env_dir.exists()


# --- orden del despliegue ---


def test_a_deploy_backs_up_stops_migrates_and_starts_in_that_order(server):
    root, environment = server

    result = run_script("server-deploy.sh", "bbbbbbb", env=environment)

    assert result.returncode == 0, result.stderr
    commands = calls(root)
    order = [
        position(commands, "pg_dump"),
        position(commands, "stop api realtime"),
        position(commands, "run --rm api python manage.py migrate"),
        position(commands, "run --rm api python manage.py collectstatic"),
        position(commands, "up -d"),
    ]
    assert order == sorted(order)
    assert "IMAGE_TAG=bbbbbbb" in (root / "env/compose.env").read_text()
    assert (root / "state/tags").read_text() == "aaaaaaa\nbbbbbbb\n"
    assert "AVISO: las migraciones no se deshacen" in result.stdout
    assert (root / "backups/rentradar-2026-12-16.dump").exists()


def test_the_new_tag_is_written_before_the_migration_runs(server):
    root, environment = server

    run_script("server-deploy.sh", "bbbbbbb", env=environment)

    lines = (root / "calls.log").read_text().splitlines()
    assert "IMAGE_TAG=bbbbbbb" in lines
    seen_by_migration = lines.index("IMAGE_TAG=bbbbbbb")
    assert seen_by_migration < next(
        i for i, line in enumerate(lines) if "collectstatic" in line
    )


def test_a_failed_migration_starts_the_previous_version_again(server):
    root, environment = server

    result = run_script(
        "server-deploy.sh", "bbbbbbb", env={**environment, "STUB_FAIL_MIGRATE": "1"}
    )

    assert result.returncode == 1
    assert "IMAGE_TAG=aaaaaaa" in (root / "env/compose.env").read_text()
    commands = calls(root)
    assert position(commands, "up -d") > position(commands, "migrate")
    assert not any("collectstatic" in line for line in commands)
    assert (root / "state/tags").read_text() == "aaaaaaa\n"


def test_a_database_image_that_changes_needs_the_flag_and_stops_nothing_without_it(
    server,
):
    root, environment = server
    environment["STUB_MISSING"] = "postgis"

    refused = run_script("server-deploy.sh", "bbbbbbb", env=environment)

    assert refused.returncode == 1
    assert "--allow-db-recreate" in refused.stderr
    assert not any("stop api realtime" in line for line in calls(root))
    # La copia ya está hecha cuando pide el permiso
    assert (root / "backups/rentradar-2026-12-16.dump").exists()

    allowed = run_script(
        "server-deploy.sh", "bbbbbbb", "--allow-db-recreate", env=environment
    )
    assert allowed.returncode == 0, allowed.stderr


def test_a_missing_image_stops_before_touching_anything(server):
    root, environment = server
    environment["STUB_MISSING"] = "rentradar-proxy:bbbbbbb"

    result = run_script("server-deploy.sh", "bbbbbbb", env=environment)

    assert result.returncode == 1
    assert "Falta la imagen rentradar-proxy:bbbbbbb" in result.stderr
    commands = calls(root)
    assert not any(
        word in line for line in commands for word in ("stop", "pg_dump", "migrate")
    )


@pytest.mark.parametrize("tag", ["", "../x", "ABC", "xyz1234", "-rf"])
def test_an_invalid_tag_is_refused(server, tag):
    root, environment = server

    result = run_script("server-deploy.sh", *([tag] if tag else []), env=environment)

    assert result.returncode != 0
    assert (root / "calls.log").read_text() == ""


def test_only_the_last_three_images_are_kept_and_they_are_removed_by_name(server):
    root, environment = server
    (root / "state/tags").write_text("1111111\n2222222\n3333333\n")
    images = [
        f"rentradar-{name}:{tag}"
        for tag in ("0000000", "1111111", "2222222", "3333333", "4444444")
        for name in ("backend", "proxy")
    ]
    (root / "images").write_text("\n".join(images) + "\n")

    run_script("server-deploy.sh", "4444444", env=environment)

    removed = {
        line.split("rmi ")[-1]
        for line in (root / "calls.log").read_text().splitlines()
        if "rmi " in line
    }
    assert removed == {
        f"rentradar-{n}:{t}"
        for t in ("0000000", "1111111")
        for n in ("backend", "proxy")
    }


def test_deploying_the_same_commit_again_does_not_repeat_it_in_the_history(server):
    root, environment = server
    (root / "state/tags").write_text("aaaaaaa\nbbbbbbb\n")
    (root / "env/compose.env").write_text("IMAGE_TAG=bbbbbbb\n")

    result = run_script("server-deploy.sh", "bbbbbbb", env=environment)

    assert result.returncode == 0, result.stderr
    assert (root / "state/tags").read_text() == "aaaaaaa\nbbbbbbb\n"


def test_a_rollback_returns_to_the_previous_tag_and_drops_the_bad_one(server):
    root, environment = server
    (root / "state/tags").write_text("aaaaaaa\nbbbbbbb\n")
    (root / "env/compose.env").write_text("IMAGE_TAG=bbbbbbb\n")

    result = run_script("server-deploy.sh", "--rollback", env=environment)

    assert result.returncode == 0, result.stderr
    assert "IMAGE_TAG=aaaaaaa" in (root / "env/compose.env").read_text()
    assert (root / "state/tags").read_text() == "aaaaaaa\n"
    assert "AVISO: las migraciones no se deshacen" in result.stdout
    assert any(line.endswith("up -d") for line in calls(root))
    assert not any("migrate" in line for line in calls(root))


def test_a_rollback_without_a_previous_version_is_refused(server):
    _, environment = server

    result = run_script("server-deploy.sh", "--rollback", env=environment)

    assert result.returncode == 1


def test_the_first_deployment_prepares_the_data_and_starts_nothing_public(server):
    root, environment = server
    (root / "state/tags").unlink()

    result = run_script("server-deploy.sh", "ccccccc", "--first", env=environment)

    assert result.returncode == 0, result.stderr
    commands = calls(root)
    assert position(commands, "up -d --wait db redis") < position(commands, "migrate")
    assert position(commands, "migrate") < position(commands, "collectstatic")
    assert position(commands, "collectstatic") < position(
        commands, "load_municipalities"
    )
    assert not any(line.endswith("up -d") for line in commands)
    assert not any("pg_dump" in line for line in commands)
    assert (root / "state/tags").read_text() == "ccccccc\n"


def test_a_deploy_without_history_asks_for_the_first_run(server):
    root, environment = server
    (root / "state/tags").unlink()

    result = run_script("server-deploy.sh", "ccccccc", env=environment)

    assert result.returncode == 1
    assert "--first" in result.stderr


def test_the_tag_in_the_compose_environment_is_replaced_not_duplicated(server):
    root, environment = server

    run_script("server-deploy.sh", "bbbbbbb", env=environment)

    text = (root / "env/compose.env").read_text()
    assert text.count("IMAGE_TAG=") == 1
    assert "PUBLIC_HOST=rentradar.es" in text
    assert mode_of(root / "env/compose.env") == 0o600


# --- ningún script destruye datos ni lleva datos del equipo ---


SCRIPTS = sorted(BIN.glob("*.sh"))


def test_there_are_the_expected_scripts():
    assert {p.name for p in SCRIPTS} == {
        "backup.sh",
        "compose.sh",
        "deploy.sh",
        "generate-secrets.sh",
        "post-check.sh",
        "restore-check.sh",
        "rollback.sh",
        "run-job.sh",
        "server-deploy.sh",
    }


@pytest.mark.parametrize(
    "script", SCRIPTS + [DEPLOY_DIR / "cron/rentradar"], ids=lambda p: p.name
)
def test_no_script_deletes_volumes_prunes_or_takes_the_stack_down(script):
    text = re.sub(r"#.*", "", script.read_text())
    assert "--volumes" not in text
    assert not re.search(r"\bprune\b", text)
    assert not re.search(r"compose\S*\s+down\b|\bdown\s+-v\b", text)
    assert "rm -rf /" not in text


@pytest.mark.parametrize(
    "script", SCRIPTS + [DEPLOY_DIR / "cron/rentradar"], ids=lambda p: p.name
)
def test_no_script_carries_a_destination_an_address_or_a_path_of_the_equipment(script):
    text = script.read_text()
    assert not re.search(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", text)
    # Con clases de caracteres, para que este fichero no contenga lo que busca
    for forbidden in (
        r"/hom[e]/",
        r"~[/]",
        r"[.]ssh",
        r"ubuntu@",
        r"id_(?:rsa|ed25519)",
        r"scratch[p]ad",
    ):
        assert not re.search(forbidden, text), forbidden


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_every_script_stops_on_the_first_error_and_on_unset_variables(script):
    text = script.read_text()
    assert re.search(r"^set -eu?$|^set -u$", text, re.M), script.name


def test_the_deploy_and_rollback_scripts_need_a_destination_and_never_guess_one():
    for name in ("deploy.sh", "rollback.sh"):
        result = run_script(name, env={})
        assert result.returncode == 2, name
        assert "Falta el destino" in result.stderr


# --- comprobación posterior ---


CURL_STUB = """
    import json, os, sys
    args = sys.argv[1:]
    url = args[-1]
    table = json.load(open(os.environ["STUB_TABLE"]))
    entry = table["curl"].get(url, {"code": 404})
    if "-w" in args:
        fmt = args[args.index("-w") + 1]
        out = fmt.replace("%{http_code}", str(entry["code"]))
        out = out.replace("%{redirect_url}", entry.get("redirect", ""))
        sys.stdout.write(out)
    elif "-o" not in args:
        sys.stdout.write(entry.get("body", ""))
"""
NC_STUB = """
    for last; do :; done
    case " $STUB_OPEN_PORTS " in *" $last "*) exit 0 ;; esac
    exit 1
"""
OPENSSL_STUB = """
    case "$1" in
      s_client) echo certificado ;;
      x509)
        # Como openssl: sale bien si el certificado dura más que los segundos pedidos
        for seconds; do :; done
        [ "$seconds" -le $(( ${STUB_CERT_DAYS_LEFT:-20} * 86400 )) ] && exit 0
        exit 1 ;;
    esac
"""
SSH_STUB = """
    case "$*" in
      *"ss -ltnH"*) printf '%s' "$STUB_LISTENING" ;;
      *rentradar-jobs*) printf '%s' "$STUB_TASKS" ;;
    esac
"""
HOST = "ejemplo.test"
ASSET_ID = "11111111-1111-4111-8111-111111111111"
PHOTO_ID = "22222222-2222-4222-8222-222222222222"
PHOTO_URL = f"/api/v1/public/assets/{ASSET_ID}/photos/{PHOTO_ID}/thumb/"
LIST_URL = f"https://{HOST}/api/v1/public/assets/?south=39.40&west=-0.45&north=39.55&east=-0.30"


def healthy_table():
    ok = {"code": 200}
    return {
        "curl": {
            f"https://{HOST}/": ok,
            f"https://{HOST}/map": ok,
            f"https://{HOST}/privacy": ok,
            f"https://{HOST}/legal": ok,
            LIST_URL: {
                "code": 200,
                "body": json.dumps(
                    {
                        "results": [
                            {
                                "public_id": "11111111-1111-4111-8111-111111111111",
                                "photo_id": None,
                            },
                            {
                                "public_id": "11111111-1111-4111-8111-111111111111",
                                "photo_id": "22222222-2222-4222-8222-222222222222",
                            },
                        ],
                        "incomplete": False,
                    }
                ),
            },
            f"https://{HOST}{PHOTO_URL}": ok,
            f"https://{HOST}/backoffice/": {"code": 404},
            f"https://{HOST}/api/../backoffice/login/": {"code": 404},
            f"https://{HOST}/%62ackoffice/login/": {"code": 404},
            f"https://{HOST}/api/v1/..%2f..%2fbackoffice/login/": {"code": 404},
            f"http://{HOST}/": {"code": 301, "redirect": f"https://{HOST}/"},
            f"https://www.{HOST}/": {"code": 301, "redirect": f"https://{HOST}/"},
        }
    }


LISTENING = "".join(
    f"LISTEN 0 4096 {address} 0.0.0.0:*\n"
    for address in ("0.0.0.0:22", "0.0.0.0:80", "[::]:443", "127.0.0.1:8081")
)
TASKS = "backup ok 2026-12-16T03:17:01Z\nphoto-cleanup ok 2026-12-16T03:43:01Z\n"


@pytest.fixture
def outside(tmp_path):
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    write_stub(stubs, "curl", CURL_STUB, "python3")
    write_stub(stubs, "nc", NC_STUB)
    write_stub(stubs, "openssl", OPENSSL_STUB)
    write_stub(stubs, "ssh", SSH_STUB)
    table = tmp_path / "table.json"
    table.write_text(json.dumps(healthy_table()))
    environment = {
        "PATH": f"{stubs}:{os.environ['PATH']}",
        "STUB_TABLE": str(table),
        "STUB_OPEN_PORTS": "",
        "STUB_LISTENING": LISTENING,
        "STUB_TASKS": TASKS,
    }

    def change(update):
        data = json.loads(table.read_text())
        update(data["curl"])
        table.write_text(json.dumps(data))

    return environment, change


def post_check(environment, ssh=False):
    extra = {"RENTRADAR_SSH": "servidor"} if ssh else {}
    return run_script("post-check.sh", HOST, env={**environment, **extra})


def test_everything_in_place_passes_and_says_so(outside):
    environment, _ = outside

    result = post_check(environment, ssh=True)

    assert result.returncode == 0, result.stdout
    assert "Comprobación posterior correcta." in result.stdout
    assert "FALLA" not in result.stdout


FAILURES = {
    "la portada": (
        lambda t: t.__setitem__(f"https://{HOST}/", {"code": 502}),
        "https://ejemplo.test/ responde 200",
    ),
    "privacidad": (
        lambda t: t.__setitem__(f"https://{HOST}/privacy", {"code": 404}),
        "/privacy responde 200",
    ),
    "aviso legal": (
        lambda t: t.__setitem__(f"https://{HOST}/legal", {"code": 500}),
        "/legal responde 200",
    ),
    "la lista": (
        lambda t: t.__setitem__(LIST_URL, {"code": 500, "body": ""}),
        "la lista pública de bienes responde 200",
    ),
    "la foto": (
        lambda t: t.__setitem__(f"https://{HOST}{PHOTO_URL}", {"code": 404}),
        "una foto responde 200",
    ),
    "el panel": (
        lambda t: t.__setitem__(f"https://{HOST}/backoffice/", {"code": 200}),
        "/backoffice/ no responde 200",
    ),
    "rodeo con puntos": (
        lambda t: t.__setitem__(
            f"https://{HOST}/api/../backoffice/login/", {"code": 200}
        ),
        "rodeo /api/../backoffice/",
    ),
    "rodeo codificado": (
        lambda t: t.__setitem__(f"https://{HOST}/%62ackoffice/login/", {"code": 200}),
        "rodeo /%62ackoffice/",
    ),
    "http sin redirigir": (
        lambda t: t.__setitem__(f"http://{HOST}/", {"code": 200}),
        "http:// redirige a https://",
    ),
    "http a otro sitio": (
        lambda t: t.__setitem__(
            f"http://{HOST}/", {"code": 301, "redirect": "https://otro.test/"}
        ),
        "http:// redirige a https://",
    ),
    "www sin redirigir": (
        lambda t: t.__setitem__(f"https://www.{HOST}/", {"code": 200}),
        "www redirige",
    ),
}


@pytest.mark.parametrize("failure", FAILURES)
def test_each_failed_check_makes_the_script_fail_and_names_it(outside, failure):
    environment, change = outside
    update, label = FAILURES[failure]
    change(update)

    result = post_check(environment)

    assert result.returncode == 1
    assert (
        f"FALLA {label}" in result.stdout
        or f"FALLA {label}" in result.stdout.replace("  - ", "")
    )
    assert "Comprobación posterior fallida:" in result.stdout
    assert "Comprobación posterior correcta." not in result.stdout


@pytest.mark.parametrize("port", [5432, 6379, 8000, 8001, 8081])
def test_a_port_that_answers_from_outside_fails_the_check(outside, port):
    environment, _ = outside
    environment["STUB_OPEN_PORTS"] = str(port)

    result = post_check(environment)

    assert result.returncode == 1
    assert f"FALLA el puerto {port} no responde desde fuera" in result.stdout


def test_a_certificate_close_to_expiry_fails_the_check(outside):
    environment, _ = outside
    environment["STUB_CERT_DAYS_LEFT"] = "10"

    result = post_check(environment)

    assert result.returncode == 1
    assert "FALLA el certificado dura más de 14 días" in result.stdout


def test_a_public_listener_on_the_server_fails_the_check(outside):
    environment, _ = outside
    environment["STUB_LISTENING"] += "LISTEN 0 4096 0.0.0.0:6379 0.0.0.0:*\n"

    result = post_check(environment, ssh=True)

    assert result.returncode == 1
    assert "FALLA el servidor escucha en público en el puerto 6379" in result.stdout


def test_a_task_that_failed_last_time_shows_up_in_the_check(outside):
    environment, _ = outside
    environment["STUB_TASKS"] += "access-logs fail 2026-12-16T04:05:01Z 1\n"

    result = post_check(environment, ssh=True)

    assert result.returncode == 1
    assert "FALLA la última ejecución de la tarea access-logs" in result.stdout
    assert "tarea backup" not in result.stdout


def test_the_server_side_checks_only_run_with_a_destination(outside):
    environment, _ = outside
    environment["STUB_LISTENING"] += "LISTEN 0 4096 0.0.0.0:6379 0.0.0.0:*\n"

    assert post_check(environment, ssh=False).returncode == 0
