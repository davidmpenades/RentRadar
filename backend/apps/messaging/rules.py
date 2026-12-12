import math
from datetime import datetime, timedelta

MESSAGES_PER_WINDOW = 20
MESSAGE_WINDOW = timedelta(seconds=60)
CONVERSATIONS_PER_WINDOW = 10
CONVERSATION_WINDOW = timedelta(hours=24)

# «MSG» en ASCII: separa estos bloqueos de los de otras partes de la aplicación
MESSAGING_LOCK_NAMESPACE = 0x4D534700
_USER_ID_BITS = 31


def limit_wait(
    oldest_in_window: datetime | None,
    count: int,
    now: datetime,
    window: timedelta,
    maximum: int,
) -> int | None:
    # None si aún cabe uno más; si no, segundos hasta que salga el más antiguo
    if count < maximum:
        return None
    remaining = (oldest_in_window + window - now).total_seconds()
    return max(1, math.ceil(remaining))


def sender_lock_key(user_id: int) -> int:
    # Cabe en el entero con signo de 64 bits que admite el bloqueo consultivo
    if not 0 <= user_id < 1 << _USER_ID_BITS:
        raise ValueError("user_id_out_of_range")
    return (MESSAGING_LOCK_NAMESPACE << 32) | user_id
