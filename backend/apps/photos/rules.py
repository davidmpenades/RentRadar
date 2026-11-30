import math
from dataclasses import dataclass
from datetime import datetime, timedelta

UPLOADS_PER_WINDOW = 30
UPLOAD_WINDOW = timedelta(hours=1)


@dataclass(frozen=True)
class WindowDecision:
    window_start: datetime
    count: int
    # None si la subida se cuenta; si no, segundos hasta que acabe la ventana
    wait_seconds: int | None


def window_decision(
    window_start: datetime, count: int, now: datetime
) -> WindowDecision:
    window_end = window_start + UPLOAD_WINDOW
    if now >= window_end:
        return WindowDecision(now, 1, None)
    if count >= UPLOADS_PER_WINDOW:
        remaining = (window_end - now).total_seconds()
        return WindowDecision(window_start, count, max(1, math.ceil(remaining)))
    return WindowDecision(window_start, count + 1, None)
