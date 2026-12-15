import math
import re
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from apps.assets.models import AssetStatus
from apps.photos.rules import parse_public_id

MESSAGES_PER_WINDOW = 20
MESSAGE_WINDOW = timedelta(seconds=60)
CONVERSATIONS_PER_WINDOW = 10
CONVERSATION_WINDOW = timedelta(hours=24)

PAGE_DEFAULT = 30
PAGE_MAX = 50
INBOX_PAGE = 30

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


def other_party_gone(*, interested_id: int | None, owner_id: int | None) -> bool:
    # La superviviente conserva una de las dos claves; la nula es la cuenta borrada
    return interested_id is None or owner_id is None


def availability_for(role: str, *, status: str, owner_active: bool) -> str:
    if role == "owner":
        return "active" if status == AssetStatus.ACTIVE else "paused"
    if role == "interested":
        # Pausado y propietario inactivo dan lo mismo: no se revela cuál es
        usable = status == AssetStatus.ACTIVE and owner_active
        return "available" if usable else "unavailable"
    raise ValueError("role_unknown")


_PAGE_LIMIT = re.compile(r"[0-9]{1,2}")


def parse_page_limit(values: Sequence[str]) -> int:
    # Una lista, para que un parámetro repetido se vea y se rechace
    if not values:
        return PAGE_DEFAULT
    if len(values) > 1 or _PAGE_LIMIT.fullmatch(values[0]) is None:
        raise ValueError("limit_invalid")
    limit = int(values[0])
    if not 1 <= limit <= PAGE_MAX:
        raise ValueError("limit_invalid")
    return limit


_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_ONE_MICROSECOND = timedelta(microseconds=1)
# Los dígitos de los microsegundos, un punto y el UUID canónico
_INBOX_CURSOR = re.compile(r"([0-9]{1,17})\.([0-9a-f-]{36})")


def encode_inbox_cursor(activity_at: datetime, public_id: uuid.UUID) -> str:
    return f"{(activity_at - _EPOCH) // _ONE_MICROSECOND}.{public_id}"


def parse_inbox_cursor(raw: str) -> tuple[datetime, uuid.UUID] | None:
    matched = _INBOX_CURSOR.fullmatch(raw)
    if matched is None:
        return None
    public_id = parse_public_id(matched.group(2))
    if public_id is None:
        return None
    return _EPOCH + int(matched.group(1)) * _ONE_MICROSECOND, public_id
