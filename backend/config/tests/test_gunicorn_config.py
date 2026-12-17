import os
import runpy
import subprocess
import sys

import pytest
from django.conf import settings

CONFIG = settings.BASE_DIR / "config" / "gunicorn.conf.py"


@pytest.fixture(scope="module")
def conf():
    return runpy.run_path(str(CONFIG))


def test_workers_are_synchronous_with_a_single_thread(conf):
    # La guarda de descodificación de fotos solo vale bajo WSGI y sin hilos
    assert conf["worker_class"] == "sync"
    assert conf["threads"] == 1


def test_there_is_at_least_one_worker(conf):
    assert conf["workers"] >= 1


def test_requests_never_reach_a_log_line(conf):
    # La línea de petición lleva la búsqueda del usuario
    assert conf["accesslog"] is None


def test_workers_are_recycled_with_jitter(conf):
    assert 0 < conf["max_requests"] <= 1000
    assert 0 < conf["max_requests_jitter"] < conf["max_requests"]


def test_request_time_is_bounded(conf):
    assert 0 < conf["timeout"] <= 120


def test_heartbeat_file_lives_in_memory(conf):
    assert conf["worker_tmp_dir"] == "/dev/shm"


def test_there_is_no_asgi_entrypoint_for_http():
    assert not (settings.BASE_DIR / "config" / "asgi.py").exists()


def test_gunicorn_accepts_the_configuration():
    environ = {
        name: value
        for name, value in os.environ.items()
        if name not in {"DJANGO_ENV", "DJANGO_SETTINGS_MODULE"}
    }
    environ["DJANGO_ENV"] = "development"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "gunicorn",
            "--check-config",
            "-c",
            str(CONFIG),
            "config.wsgi:application",
        ],
        cwd=settings.BASE_DIR,
        env=environ,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, result.stderr
