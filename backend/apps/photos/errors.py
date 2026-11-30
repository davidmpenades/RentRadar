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
