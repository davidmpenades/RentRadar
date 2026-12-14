from dataclasses import dataclass

MAX_PER_USER = 5
MAX_PER_ADDRESS = 20


@dataclass(frozen=True)
class Admission:
    accepted: bool
    # Canales de la misma cuenta que ceden su sitio a la nueva conexión
    evict: list[str]


class ConnectionRegistry:
    """Conexiones vivas del proceso, con un tope por cuenta y otro por dirección."""

    def __init__(self, *, per_user=MAX_PER_USER, per_address=MAX_PER_ADDRESS):
        self._per_user = per_user
        self._per_address = per_address
        # Por orden de llegada: la primera es la más antigua
        self._connections: dict[str, tuple[int, str]] = {}

    def admit(self, user_id: int, address: str, channel: str) -> Admission:
        taken = sum(1 for _, other in self._connections.values() if other == address)
        if taken >= self._per_address:
            return Admission(accepted=False, evict=[])
        mine = [
            name for name, (owner, _) in self._connections.items() if owner == user_id
        ]
        evict = mine[: max(0, len(mine) - self._per_user + 1)]
        for name in evict:
            del self._connections[name]
        self._connections[channel] = (user_id, address)
        return Admission(accepted=True, evict=evict)

    def release(self, channel: str) -> None:
        self._connections.pop(channel, None)
