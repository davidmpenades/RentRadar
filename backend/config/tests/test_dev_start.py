import re
from pathlib import Path

DEV_START = Path(__file__).resolve().parents[2] / "dev-start.sh"
# El cliente no envía nada por el canal: el tope de trama del servidor es la única
# barrera, y un valor mayor dejaría pasar tramas que nadie necesita
FRAME_LIMIT = 1024


def test_the_dev_server_caps_the_realtime_frame_size():
    sizes = re.findall(r"--ws-max-size\s+(\d+)", DEV_START.read_text())

    assert sizes == [str(FRAME_LIMIT)]
