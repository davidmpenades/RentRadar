class AssetNotOpenable(Exception):
    # Inexistente, no visible o no disponible: no distingue cuál
    pass


class OwnAsset(Exception):
    pass


class ConversationNotFound(Exception):
    # Inexistente, ajena o sin mensajes para el propietario: no distingue cuál
    pass


class MessageInputError(Exception):
    # Solo lleva el campo y el código: nunca el texto recibido
    def __init__(self, field: str, code: str):
        super().__init__()
        self.field = field
        self.code = code


class LimitReached(Exception):
    # Solo lleva la espera: nunca valores recibidos
    def __init__(self, wait_seconds: int):
        super().__init__()
        self.wait_seconds = wait_seconds


class ReadMarkInvalid(Exception):
    pass
