class UploadWindowExceeded(Exception):
    # Solo lleva la espera: nunca valores recibidos
    def __init__(self, wait_seconds: int):
        super().__init__()
        self.wait_seconds = wait_seconds


class PhotoInputError(Exception):
    # Solo lleva el campo y el código: nunca valores recibidos
    def __init__(self, field: str, code: str):
        super().__init__()
        self.field = field
        self.code = code


# Errores del servicio de subida: sin HTTP y sin valores recibidos
class AssetNotVisible(Exception):
    pass


class NotTheOwner(Exception):
    pass


class PhotoLimitReached(Exception):
    pass


class PhotoNotFound(Exception):
    pass


class ServiceBusy(Exception):
    pass


class InternalPhotoError(Exception):
    pass


class PhotoStorageUnavailable(Exception):
    # El almacén no pudo leer un fichero que sí existe: permisos, disco o ruta
    pass
