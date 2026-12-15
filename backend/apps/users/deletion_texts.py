from apps.users.deletion import DeletionSummary

REMINDER = (
    "Comprueba que la petición llegó desde el correo de esta cuenta y que la "
    "persona la ha confirmado respondiendo a tu correo. "
    "Esta acción no se puede deshacer."
)
FIGURES_NOTICE = (
    "Las cifras son las de este momento y pueden cambiar si la cuenta envía o "
    "recibe mensajes antes de que confirmes."
)
TITLE = "¿Eliminar esta cuenta?"
ACTION = "Eliminar la cuenta seleccionada"
CONFIRM = "Sí, eliminar la cuenta"
CANCEL = "No, volver"
WILL_DELETE = "Se borrarán:"
SUCCESS = "Cuenta eliminada."
FAILURE = "No se ha podido eliminar la cuenta. No se ha borrado nada."
NOTHING_SELECTED = "Selecciona una cuenta para eliminarla."
TOO_MANY = "Selecciona una sola cuenta para eliminarla."
STAFF = "Las cuentas del personal no se pueden eliminar desde el panel."
GONE = "La cuenta ya no existe."


def quantity(count, one, many):
    # El cero va en plural
    return f"{count} {one if count == 1 else many}"


def deletion_lines(summary: DeletionSummary):
    left_without_messages = summary.conversations_deleted
    verb = "se queda" if left_without_messages == 1 else "se quedan"
    return [
        quantity(summary.assets, "bien", "bienes"),
        quantity(summary.photos, "foto", "fotos"),
        f"{quantity(summary.messages, 'mensaje', 'mensajes')} de la cuenta",
        f"{quantity(left_without_messages, 'conversación', 'conversaciones')}"
        f" que {verb} sin mensajes",
    ]


def kept_line(count):
    verb = "Se conservará" if count == 1 else "Se conservarán"
    return (
        f"{verb} {quantity(count, 'conversación', 'conversaciones')} para la otra "
        "parte, con sus propios mensajes. La otra parte verá «Cuenta eliminada»."
    )


def result_message(failed_files):
    if failed_files == 0:
        return SUCCESS
    if failed_files == 1:
        return (
            f"{SUCCESS} No se ha podido borrar 1 fichero de fotos: "
            "queda para la limpieza de ficheros huérfanos."
        )
    return (
        f"{SUCCESS} No se han podido borrar {failed_files} ficheros de fotos: "
        "quedan para la limpieza de ficheros huérfanos."
    )
