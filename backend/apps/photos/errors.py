class UploadWindowExceeded(Exception):
    # Solo lleva la espera: nunca valores recibidos
    def __init__(self, wait_seconds: int):
        super().__init__()
        self.wait_seconds = wait_seconds
