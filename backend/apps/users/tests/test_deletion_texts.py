import pytest

from apps.users.deletion import DeletionSummary
from apps.users.deletion_texts import (
    deletion_lines,
    kept_line,
    quantity,
    result_message,
)


def summary(**fields):
    values = {
        "email": "a@correo.es",
        "assets": 0,
        "photos": 0,
        "messages": 0,
        "conversations_deleted": 0,
        "conversations_kept": 0,
    }
    return DeletionSummary(**{**values, **fields})


@pytest.mark.parametrize(
    ("count", "expected"),
    [(0, "0 bienes"), (1, "1 bien"), (2, "2 bienes"), (25, "25 bienes")],
)
def test_quantity_uses_the_plural_for_zero_and_for_more_than_one(count, expected):
    assert quantity(count, "bien", "bienes") == expected


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        (
            {},
            [
                "0 bienes",
                "0 fotos",
                "0 mensajes de la cuenta",
                "0 conversaciones que se quedan sin mensajes",
            ],
        ),
        (
            {"assets": 1, "photos": 1, "messages": 1, "conversations_deleted": 1},
            [
                "1 bien",
                "1 foto",
                "1 mensaje de la cuenta",
                "1 conversación que se queda sin mensajes",
            ],
        ),
        (
            {"assets": 2, "photos": 2, "messages": 2, "conversations_deleted": 2},
            [
                "2 bienes",
                "2 fotos",
                "2 mensajes de la cuenta",
                "2 conversaciones que se quedan sin mensajes",
            ],
        ),
    ],
)
def test_each_figure_carries_its_noun_in_singular_or_plural(fields, expected):
    assert deletion_lines(summary(**fields)) == expected


@pytest.mark.parametrize(
    ("count", "start"),
    [
        (0, "Se conservarán 0 conversaciones"),
        (1, "Se conservará 1 conversación"),
        (2, "Se conservarán 2 conversaciones"),
    ],
)
def test_the_kept_line_agrees_in_number(count, start):
    line = kept_line(count)

    assert line.startswith(start + " para la otra parte, con sus propios mensajes.")
    assert line.endswith("La otra parte verá «Cuenta eliminada».")


@pytest.mark.parametrize(
    ("failed", "expected"),
    [
        (0, "Cuenta eliminada."),
        (
            1,
            "Cuenta eliminada. No se ha podido borrar 1 fichero de fotos: "
            "queda para la limpieza de ficheros huérfanos.",
        ),
        (
            2,
            "Cuenta eliminada. No se han podido borrar 2 ficheros de fotos: "
            "quedan para la limpieza de ficheros huérfanos.",
        ),
    ],
)
def test_the_result_message_counts_the_files_left_behind(failed, expected):
    assert result_message(failed) == expected
