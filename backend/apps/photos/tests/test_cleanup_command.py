import logging
import os
import re
import secrets
import time
from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from apps.photos import cleanup, selectors
from apps.photos.models import Photo
from apps.photos.storage import file_names

pytestmark = pytest.mark.django_db

COMMAND = "clean_orphan_photos"
HOUR = 3600
SENTINEL = "disk-failure-sentinel-5c1e"
KEY = "0123456789abcdef0123456789abcdef"
ROOT_ERROR = (
    "La raíz de las fotos debe ser un directorio absoluto y no un enlace simbólico."
)
AGE_ERROR = "--min-age-hours debe ser un entero de 1 o más."
FAILED_ERROR = "No se pudieron borrar todos los ficheros huérfanos."
LABELS = {
    "huérfanos",
    "borrados",
    "fallidos",
    "ignorados",
    "registros sin ficheros",
}
SUMMARY_LINE = re.compile(r"^(?P<label>[^:\d]+): (?P<count>\d+)$")


def new_key():
    return secrets.token_hex(16)


def age(path, hours):
    stamp = time.time() - hours * HOUR
    os.utime(path, (stamp, stamp), follow_symlinks=False)


def run(*args):
    out, err = StringIO(), StringIO()
    call_command(COMMAND, *args, stdout=out, stderr=err)
    return out.getvalue(), err.getvalue()


def run_refused(*args):
    # El texto del CommandError; si el comando no se niega, el test falla por aserción
    try:
        run(*args)
    except CommandError as error:
        return str(error)
    raise AssertionError("the command did not refuse to run")


def run_failed(*args):
    out, err = StringIO(), StringIO()
    try:
        call_command(COMMAND, *args, stdout=out, stderr=err)
    except CommandError as error:
        return out.getvalue(), err.getvalue(), str(error)
    raise AssertionError("the command ended without an error")


def summary(out):
    found = {}
    for line in out.splitlines():
        match = SUMMARY_LINE.match(line)
        if match and match["label"] in LABELS:
            found[match["label"]] = int(match["count"])
    return found


def orphan_lines(out):
    return [line for line in out.splitlines() if not SUMMARY_LINE.match(line)]


def expected_summary(**counts):
    base = dict.fromkeys(LABELS, 0)
    base.update({label.replace("_", " "): n for label, n in counts.items()})
    return base


@pytest.fixture
def put(storage_root):
    def build(name, *, hours, content=b"webp"):
        path = storage_root / name
        path.write_bytes(content)
        age(path, hours)
        return path

    return build


@pytest.fixture
def orphan(put):
    # Los dos ficheros de una clave sin registro, con la edad pedida
    def build(hours):
        key = new_key()
        for name in file_names(key):
            put(name, hours=hours)
        return key

    return build


@pytest.fixture
def after_listing(monkeypatch):
    # Ejecuta una acción una sola vez, en cuanto el comando termina de listar
    def install(action):
        real_scandir = os.scandir
        fired = []

        def fire():
            if not fired:
                fired.append(True)
                action()

        class Listing:
            def __init__(self, entries):
                self.entries = entries

            def __enter__(self):
                self.entries.__enter__()
                return self

            def __exit__(self, *exc_info):
                result = self.entries.__exit__(*exc_info)
                fire()
                return result

            def __iter__(self):
                return self

            def __next__(self):
                try:
                    return next(self.entries)
                except StopIteration:
                    fire()
                    raise

            def close(self):
                self.entries.close()
                fire()

        def listed(*args, **kwargs):
            return Listing(real_scandir(*args, **kwargs))

        monkeypatch.setattr(os, "scandir", listed)

    return install


# --- Modo de prueba, borrado y salida ---


def test_the_default_mode_deletes_nothing_and_lists_the_orphans(
    storage_root, orphan, stored_names
):
    key = orphan(48)

    out, err = run()

    assert stored_names() == sorted(file_names(key))
    lines = orphan_lines(out)
    assert len(lines) == 2
    assert len(set(lines)) == 2
    assert all(line.startswith(key) for line in lines)
    assert summary(out) == expected_summary(huérfanos=2)
    assert str(storage_root) not in out + err


def test_delete_removes_the_old_orphans(storage_root, orphan, stored_names, caplog):
    key = orphan(48)
    caplog.set_level(logging.DEBUG)

    out, err = run("--delete")

    assert stored_names() == []
    assert summary(out) == expected_summary(huérfanos=2, borrados=2)
    assert all(line.startswith(key) for line in orphan_lines(out))
    assert str(storage_root) not in out + err + caplog.text
    assert key not in caplog.text


def test_only_orphans_older_than_a_day_are_deleted_by_default(orphan, stored_names):
    orphan(25)
    young = orphan(23)

    out, err = run("--delete")

    assert stored_names() == sorted(file_names(young))
    assert summary(out) == expected_summary(huérfanos=2, borrados=2)


def test_the_minimum_age_can_be_changed(orphan, stored_names):
    orphan(2)
    young = orphan(0.5)

    run("--delete", "--min-age-hours", "1")

    assert stored_names() == sorted(file_names(young))


@pytest.mark.parametrize("hours", ["0", "-3"])
def test_a_minimum_age_below_one_hour_is_refused_and_touches_nothing(
    orphan, stored_names, hours
):
    old, recent = orphan(48), orphan(0.5)

    message = run_refused("--delete", "--min-age-hours", hours)

    assert message == AGE_ERROR
    assert stored_names() == sorted(file_names(old) + file_names(recent))


# --- Frontera de la antigüedad ---

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


def candidate(name_key, mtime):
    return (f"{name_key}-large.webp", mtime.timestamp())


def test_a_file_with_exactly_the_minimum_age_is_kept():
    cutoff = NOW - timedelta(hours=24)
    exact = candidate("a" * 32, cutoff)
    older = candidate("b" * 32, cutoff - timedelta(seconds=1))
    newer = candidate("c" * 32, cutoff + timedelta(seconds=1))

    found = cleanup.find_orphans(
        [exact, older, newer], set(), now=NOW, min_age_hours=24
    )

    assert set(found) == {older[0]}


def test_find_orphans_leaves_the_files_with_a_record_and_uses_the_given_age():
    referenced = candidate("a" * 32, NOW - timedelta(hours=48))
    two_hours = candidate("b" * 32, NOW - timedelta(hours=2))

    assert cleanup.find_orphans(
        [referenced, two_hours], {"a" * 32}, now=NOW, min_age_hours=1
    ) == [two_hours[0]]
    assert (
        cleanup.find_orphans(
            [referenced, two_hours], {"a" * 32}, now=NOW, min_age_hours=24
        )
        == []
    )


# --- Qué se conserva (cada prueba lleva un huérfano antiguo de control) ---


def test_referenced_files_are_kept(
    make_stored_photo, orphan, storage_root, stored_names
):
    orphan(48)
    photo = make_stored_photo()
    names = sorted(file_names(photo.storage_key))
    for name in names:
        age(storage_root / name, 48)

    run("--delete")

    assert stored_names() == names


def test_a_file_is_kept_when_only_its_sibling_is_missing(
    make_photo, orphan, put, stored_names
):
    orphan(48)
    photo = make_photo()
    large = file_names(photo.storage_key)[0]
    put(large, hours=48)

    run("--delete")

    assert stored_names() == [large]


def test_names_that_do_not_fit_the_pattern_are_kept(orphan, put, stored_names):
    orphan(48)
    ignored = [
        "notes.txt",
        f"{KEY.upper()}-large.webp",
        f"{KEY[:31]}-large.webp",
        f"{KEY}0-large.webp",
        f"{KEY}-medium.webp",
        f"{KEY}-large.webp.tmp",
        f".{KEY}-large.webp",
        f"{KEY}-large.WEBP",
        f"{KEY}-large.webp\n",
        f"x{KEY}-thumb.webp",
    ]
    for name in ignored:
        put(name, hours=48)

    out, err = run("--delete")

    assert stored_names() == sorted(ignored)
    assert summary(out) == expected_summary(huérfanos=2, borrados=2, ignorados=10)


def test_subfolders_are_not_entered_and_are_not_deleted(storage_root, orphan):
    control = orphan(48)
    nested = storage_root / "nested"
    nested.mkdir()
    inside = nested / file_names(new_key())[0]
    inside.write_bytes(b"webp")
    age(inside, 48)
    folder = storage_root / file_names(new_key())[1]
    folder.mkdir()
    (folder / "content").write_bytes(b"content")

    out, err = run("--delete")

    assert inside.read_bytes() == b"webp"
    assert (folder / "content").read_bytes() == b"content"
    assert not any((storage_root / name).exists() for name in file_names(control))
    assert summary(out) == expected_summary(huérfanos=2, borrados=2, ignorados=2)


def test_symlinks_are_neither_followed_nor_deleted(storage_root, tmp_path, orphan):
    control = orphan(48)
    outside = tmp_path / "outside"
    outside.mkdir()
    target = outside / "target.webp"
    target.write_bytes(b"outside")
    age(target, 48)
    to_file = storage_root / file_names(new_key())[0]
    to_file.symlink_to(target)
    dangling = storage_root / file_names(new_key())[1]
    dangling.symlink_to(outside / "missing.webp")
    to_folder = storage_root / file_names(new_key())[0]
    to_folder.symlink_to(outside, target_is_directory=True)
    for link in (to_file, dangling, to_folder):
        age(link, 48)

    out, err = run("--delete")

    assert all(link.is_symlink() for link in (to_file, dangling, to_folder))
    assert target.read_bytes() == b"outside"
    assert not any((storage_root / name).exists() for name in file_names(control))
    assert summary(out) == expected_summary(huérfanos=2, borrados=2, ignorados=3)


# --- Raíz ---


def symlinked_root(tmp_path, monkeypatch):
    real = tmp_path / "real"
    real.mkdir()
    (real / file_names(new_key())[0]).write_bytes(b"webp")
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    return link, real


def relative_root(tmp_path, monkeypatch):
    real = tmp_path / "photos"
    real.mkdir()
    (real / file_names(new_key())[0]).write_bytes(b"webp")
    monkeypatch.chdir(tmp_path)
    return Path("photos"), real


def file_root(tmp_path, monkeypatch):
    root = tmp_path / "a-file"
    root.write_bytes(b"webp")
    return root, None


def missing_root(tmp_path, monkeypatch):
    return tmp_path / "missing", None


@pytest.mark.parametrize("args", [[], ["--delete"]])
@pytest.mark.parametrize(
    "build_root", [symlinked_root, relative_root, file_root, missing_root]
)
def test_it_refuses_a_root_that_is_unsafe(
    tmp_path, monkeypatch, settings, build_root, args
):
    root, protected = build_root(tmp_path, monkeypatch)
    settings.PHOTO_STORAGE_ROOT = root
    before = sorted(os.listdir(protected)) if protected else None

    message = run_refused(*args)

    assert message == ROOT_ERROR
    assert before == (sorted(os.listdir(protected)) if protected else None)


# --- Carreras ---


def test_a_record_created_after_listing_keeps_its_file(
    make_photo, orphan, put, after_listing, stored_names
):
    orphan(48)
    key = new_key()
    for name in file_names(key):
        put(name, hours=48)
    after_listing(lambda: make_photo(storage_key=key))

    run("--delete")

    assert stored_names() == sorted(file_names(key))


def test_a_file_that_turns_into_a_symlink_after_listing_is_not_deleted(
    storage_root, tmp_path, orphan, put, after_listing
):
    control = orphan(48)
    outside = tmp_path / "outside.webp"
    outside.write_bytes(b"outside")
    age(outside, 48)
    name = file_names(new_key())[0]
    put(name, hours=48)

    def swap():
        (storage_root / name).unlink()
        (storage_root / name).symlink_to(outside)

    after_listing(swap)

    run("--delete")

    assert (storage_root / name).is_symlink()
    assert outside.read_bytes() == b"outside"
    assert not any((storage_root / n).exists() for n in file_names(control))


def test_a_file_touched_after_listing_is_not_deleted(
    orphan, put, after_listing, stored_names
):
    orphan(48)
    name = file_names(new_key())[0]
    path = put(name, hours=48)
    after_listing(lambda: os.utime(path, None))

    run("--delete")

    assert stored_names() == [name]


# --- Registros sin ficheros ---


@pytest.mark.parametrize("args", [[], ["--delete"]])
def test_records_without_files_are_only_counted(
    make_photo, orphan, put, stored_names, args
):
    control = orphan(48)
    old = timezone.now() - timedelta(hours=48)
    make_photo(created_at=old)
    only_thumb = make_photo(created_at=old)
    thumb = file_names(only_thumb.storage_key)[1]
    put(thumb, hours=48)
    complete = make_photo(created_at=old)
    for name in file_names(complete.storage_key):
        put(name, hours=48)
    make_photo(created_at=timezone.now() - timedelta(hours=1))
    kept = sorted([thumb, *file_names(complete.storage_key)])

    out, err = run(*args)

    assert Photo.objects.count() == 4
    expected = kept if "--delete" in args else sorted([*kept, *file_names(control)])
    assert stored_names() == expected
    assert summary(out).get("registros sin ficheros") == 2


def test_storage_keys_created_before_a_cutoff_are_strictly_before(make_photo):
    cutoff = NOW
    before = make_photo(created_at=cutoff - timedelta(seconds=1)).storage_key
    make_photo(created_at=cutoff)
    make_photo(created_at=cutoff + timedelta(seconds=1))

    found = selectors.storage_keys_created_before(cutoff)

    assert set(found) == {before}


def test_storage_keys_created_before_runs_one_query(django_assert_num_queries):
    with django_assert_num_queries(1):
        list(selectors.storage_keys_created_before(NOW))


# --- Fallos ---


def test_a_failing_delete_does_not_stop_the_rest_and_leaks_nothing(
    storage_root, orphan, stored_names, monkeypatch, caplog
):
    bad, good = orphan(48), orphan(48)
    real_unlink = os.unlink

    def failing(path, *args, **kwargs):
        if str(path).startswith(bad):
            raise OSError(f"{SENTINEL} {storage_root}/{path}")
        return real_unlink(path, *args, **kwargs)

    monkeypatch.setattr(os, "unlink", failing)
    caplog.set_level(logging.DEBUG)

    out, err, message = run_failed("--delete")

    assert message == FAILED_ERROR
    assert stored_names() == sorted(file_names(bad))
    assert summary(out) == expected_summary(huérfanos=4, borrados=2, fallidos=2)
    everything = out + err + message + caplog.text
    assert SENTINEL not in everything
    assert str(storage_root) not in everything
    assert good not in caplog.text
    assert bad not in caplog.text
    # Un registro ERROR por fichero fallido, solo con la clase y sin traza
    records = [record for record in caplog.records if record.name == "apps.photos"]
    assert len(records) == 2
    assert all(record.levelno == logging.ERROR for record in records)
    assert all("OSError" in record.getMessage() for record in records)
    assert all(record.exc_info is None for record in records)


# --- Ficheros que desaparecen mientras corre el comando


class Vanishing:
    # Una entrada del listado cuyo fichero ya no existe cuando se le pide el stat
    def __init__(self, entry):
        self._entry = entry

    def __getattr__(self, attribute):
        return getattr(self._entry, attribute)

    def stat(self, *, follow_symlinks=True):
        raise FileNotFoundError(self._entry.name)


@pytest.fixture
def vanishing_before_stat(monkeypatch):
    # Los ficheros con ese prefijo desaparecen entre el listado y su stat
    def install(prefix):
        real_scandir = os.scandir

        class Listing:
            def __init__(self, entries):
                self.entries = entries

            def __enter__(self):
                self.entries.__enter__()
                return self

            def __exit__(self, *exc_info):
                return self.entries.__exit__(*exc_info)

            def __iter__(self):
                for entry in self.entries:
                    yield Vanishing(entry) if entry.name.startswith(prefix) else entry

        monkeypatch.setattr(
            os,
            "scandir",
            lambda *args, **kwargs: Listing(real_scandir(*args, **kwargs)),
        )

    return install


@pytest.fixture
def root_fd(storage_root):
    descriptor = cleanup.open_root(storage_root)
    yield descriptor
    os.close(descriptor)


def error_records(caplog):
    return [
        record
        for record in caplog.records
        if record.name == "apps.photos" and record.levelno >= logging.ERROR
    ]


def test_a_file_that_is_gone_before_its_stat_is_skipped(root_fd, caplog):
    caplog.set_level(logging.DEBUG)
    name = file_names(new_key())[0]

    outcome = cleanup.delete_orphan(root_fd, name, time.time())

    assert outcome == cleanup.SKIPPED
    assert error_records(caplog) == []


def test_a_file_that_is_gone_before_its_unlink_is_skipped(
    storage_root, root_fd, put, monkeypatch, caplog
):
    caplog.set_level(logging.DEBUG)
    name = file_names(new_key())[0]
    put(name, hours=48)
    real_unlink = os.unlink

    def gone_meanwhile(path, *args, **kwargs):
        real_unlink(path, *args, **kwargs)
        raise FileNotFoundError(path)

    monkeypatch.setattr(os, "unlink", gone_meanwhile)

    outcome = cleanup.delete_orphan(root_fd, name, time.time() - 24 * HOUR)

    assert outcome == cleanup.SKIPPED
    assert error_records(caplog) == []


def test_a_file_that_is_gone_after_listing_does_not_fail_the_command(
    storage_root, orphan, after_listing, stored_names
):
    key = orphan(48)
    gone = storage_root / file_names(key)[0]
    after_listing(gone.unlink)

    out, err = run("--delete")

    assert summary(out) == expected_summary(huérfanos=2, borrados=1)
    assert stored_names() == []


def test_a_file_that_is_gone_before_its_stat_is_not_a_candidate(
    root_fd, orphan, vanishing_before_stat
):
    gone, kept = orphan(48), orphan(48)
    vanishing_before_stat(gone)

    candidates, ignored = cleanup.list_candidates(root_fd)

    assert sorted(name for name, _ in candidates) == sorted(file_names(kept))
    assert ignored == 0


def test_a_file_that_is_gone_before_its_stat_does_not_stop_the_listing(
    orphan, vanishing_before_stat, stored_names
):
    gone = orphan(48)
    orphan(48)
    vanishing_before_stat(gone)

    out, err = run("--delete")

    assert summary(out) == expected_summary(huérfanos=2, borrados=2)
    assert stored_names() == sorted(file_names(gone))


# --- Selector ---


def test_existing_storage_keys_returns_only_the_keys_with_a_record(
    make_photo, django_assert_num_queries
):
    known = make_photo().storage_key
    unknown = new_key()

    with django_assert_num_queries(1):
        found = set(selectors.existing_storage_keys([known, unknown]))

    assert found == {known}
