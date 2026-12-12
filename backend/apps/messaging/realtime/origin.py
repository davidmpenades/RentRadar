ORIGIN_HEADER = b"origin"
POLICY_VIOLATION_CODE = 4403


def origin_allowed(headers, allowed) -> bool:
    # Un único Origin y exacto: ausente, «null» o repetido no se admite
    origins = [value for name, value in headers if name.lower() == ORIGIN_HEADER]
    if len(origins) != 1:
        return False
    try:
        origin = origins[0].decode("ascii")
    except UnicodeDecodeError:
        return False
    return origin in allowed


class OriginGuard:
    """Acepta y cierra con 4403 si el origen no es uno permitido; si no, pasa."""

    def __init__(self, application, allowed):
        self.application = application
        self.allowed = tuple(allowed)

    async def __call__(self, scope, receive, send):
        if origin_allowed(scope["headers"], self.allowed):
            await self.application(scope, receive, send)
            return
        # Cerrar antes de aceptar se vería en el navegador como un 1006 sin código
        await receive()
        await send({"type": "websocket.accept"})
        await send({"type": "websocket.close", "code": POLICY_VIOLATION_CODE})
