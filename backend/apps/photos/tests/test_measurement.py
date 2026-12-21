import json
import math
import os
import random
import statistics
import subprocess
import sys
import threading
import time

import pytest
from PIL import Image, features

pytestmark = [pytest.mark.measurement, pytest.mark.django_db]

LIMIT_BYTES = 15_728_640
WIDTH, HEIGHT = 8000, 5000
PIXELS = 40_000_000
REPETITIONS = 5
ROUNDS = 3
TOKEN = "a1B2c3D4" * 4
SEED = 20261201
# Máximo medido (2,26 s) por 1,5, redondeado hacia arriba al segundo
THRESHOLD_SECONDS = 4
SINGLE_PEAK_LIMIT_MB = 640
PAIR_PEAK_LIMIT_MB = 1300
CEILING_SECONDS = 20

# Bloque de la textura: cuanto menor, más detalle y más bytes
BLOCK = {
    "jpeg": 10,
    "png": 3.4,
    "tiff": 6,
    "tiff_o6": 4.5,
    "webp": 4.5,
    "gif": 6,
    "heic": 3.5,
    "png_rgba": 4.0,
    "tiff_gray16": 4.5,
    "jpeg_cmyk": 48,
    "jpeg_prepared": 3,
    "jpeg_portrait": 10,
}
QUALITY = {
    "jpeg": 95,
    "webp": 80,
    "heic": 60,
    "jpeg_cmyk": 90,
    "jpeg_prepared": 92,
    "jpeg_portrait": 95,
}
# Ficheros de otro tamaño que el peor caso de 8000 × 5000: el JPEG que prepara el
# navegador y una foto vertical de cámara de 39,8 MP
SHAPES = {"jpeg_prepared": (1600, 1200), "jpeg_portrait": (5152, 7728)}

UPLOAD_KINDS = [
    "jpeg",
    "png",
    "tiff",
    "tiff_o6",
    "webp",
    "gif",
    "bmp",
    "heic",
    "png_rgba",
    "tiff_gray16",
    "jpeg_cmyk",
]
PREVIEW_KINDS = ["tiff", "tiff_o6", "bmp", "heic", "tiff_gray16"]
CROPS = {
    "horizontal": {
        "crop_left": 0,
        "crop_top": 0,
        "crop_width": 6667,
        "crop_height": 5000,
    },
    "vertical": {
        "crop_left": 0,
        "crop_top": 0,
        "crop_width": 3750,
        "crop_height": 5000,
    },
}
CONTENT_TYPES = {
    "jpeg": "image/jpeg",
    "png": "image/png",
    "tiff": "image/tiff",
    "tiff_o6": "image/tiff",
    "webp": "image/webp",
    "gif": "image/gif",
    "bmp": "image/bmp",
    "heic": "image/heic",
    "png_rgba": "image/png",
    "tiff_gray16": "image/tiff",
    "jpeg_cmyk": "image/jpeg",
}
EXTENSIONS = {
    "tiff_o6": "tiff",
    "png_rgba": "png",
    "tiff_gray16": "tiff",
    "jpeg_cmyk": "jpg",
}


# --- Generación de los ficheros (se ejecuta en un subproceso) ---


def _texture(size, block, resample):
    rng = random.Random(SEED)
    columns, rows = math.ceil(size[0] / block), math.ceil(size[1] / block)
    small = Image.frombytes("RGB", (columns, rows), rng.randbytes(columns * rows * 3))
    return small.resize(size, resample)


def _blocks(mode, channels, block, resample):
    # Bloques de bytes aleatorios en el modo dado, ampliados a 8000 × 5000
    rng = random.Random(SEED)
    columns, rows = math.ceil(WIDTH / block), math.ceil(HEIGHT / block)
    small = Image.frombytes(
        mode, (columns, rows), rng.randbytes(columns * rows * channels)
    )
    return small.resize((WIDTH, HEIGHT), resample)


def _cmyk_profile():
    # En el subproceso no está en el camino de importación la aplicación, solo este
    # directorio
    try:
        from apps.photos.tests.images import cmyk_profile
    except ImportError:
        from images import cmyk_profile
    return cmyk_profile()


def generate(kind, path):
    block = BLOCK.get(kind)
    if kind == "bmp":
        bits = random.Random(SEED).randbytes((WIDTH // 8) * HEIGHT)
        Image.frombytes("1", (WIDTH, HEIGHT), bits).save(path, "BMP")
    elif kind == "gif":
        columns, rows = math.ceil(WIDTH / block), math.ceil(HEIGHT / block)
        rng = random.Random(SEED)
        small = Image.frombytes("P", (columns, rows), rng.randbytes(columns * rows))
        small.putpalette(rng.randbytes(768))
        small.resize((WIDTH, HEIGHT), Image.Resampling.NEAREST).save(path, "GIF")
    elif kind == "png_rgba":
        _blocks("RGBA", 4, block, Image.Resampling.NEAREST).save(path, "PNG")
    elif kind == "tiff_gray16":
        image = _blocks("I;16", 2, block, Image.Resampling.NEAREST)
        image.save(path, "TIFF", compression="tiff_adobe_deflate")
    elif kind == "jpeg_cmyk":
        image = _blocks("CMYK", 4, block, Image.Resampling.BICUBIC)
        image.save(path, "JPEG", quality=QUALITY[kind], icc_profile=_cmyk_profile())
    elif kind in ("jpeg", "jpeg_prepared", "jpeg_portrait"):
        size = SHAPES.get(kind, (WIDTH, HEIGHT))
        image = _texture(size, block, Image.Resampling.BICUBIC)
        image.save(path, "JPEG", quality=QUALITY[kind])
    elif kind == "png":
        _texture((WIDTH, HEIGHT), block, Image.Resampling.NEAREST).save(path, "PNG")
    elif kind == "tiff":
        image = _texture((WIDTH, HEIGHT), block, Image.Resampling.NEAREST)
        image.save(path, "TIFF", compression="tiff_adobe_deflate")
    elif kind == "tiff_o6":
        from PIL import TiffImagePlugin

        # Guardada de lado y con orientación 6: la imagen orientada mide 8000 × 5000
        image = _texture((HEIGHT, WIDTH), block, Image.Resampling.NEAREST)
        directory = TiffImagePlugin.ImageFileDirectory_v2()
        directory[274] = 6
        image.save(path, "TIFF", compression="tiff_adobe_deflate", tiffinfo=directory)
    elif kind == "webp":
        image = _texture((WIDTH, HEIGHT), block, Image.Resampling.BICUBIC)
        image.save(path, "WEBP", quality=QUALITY[kind], method=1)
    elif kind == "heic":
        import pillow_heif

        pillow_heif.register_heif_opener()
        image = _texture((WIDTH, HEIGHT), block, Image.Resampling.BICUBIC)
        image.save(path, "HEIF", quality=QUALITY[kind])
    else:
        raise SystemExit(f"tipo desconocido: {kind}")


def build_file(kind, tmp_path):
    path = tmp_path / f"worst-case.{EXTENSIONS.get(kind, kind)}"
    started = time.perf_counter()
    done = subprocess.run(
        [sys.executable, __file__, kind, str(path)],
        capture_output=True,
        text=True,
        timeout=3600,
    )
    seconds = time.perf_counter() - started
    assert done.returncode == 0, done.stderr[-2000:]
    size = path.stat().st_size
    with Image.open(path) as image:
        dimensions = image.size
    print(f"FICHERO {kind}: {size} bytes, {dimensions}, generado en {seconds:.1f} s")
    assert size <= LIMIT_BYTES, f"{kind}: {size} bytes supera {LIMIT_BYTES}"
    expected = math.prod(SHAPES.get(kind, (WIDTH, HEIGHT)))
    assert dimensions[0] * dimensions[1] == expected, f"{kind}: {dimensions}"
    return path


# --- Lecturas del proceso ---


def _status_kb(field):
    with open("/proc/self/status") as handle:
        for line in handle:
            if line.startswith(field + ":"):
                return int(line.split()[1])
    return 0


def _reset_peak():
    # Pone VmHWM al RSS actual; si no se puede escribir, esa lectura se omite
    try:
        with open("/proc/self/clear_refs", "w") as handle:
            handle.write("5")
    except OSError:
        return False
    return True


class _Sampler(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.peak_kb = 0
        self.stop_flag = threading.Event()

    def run(self):
        while not self.stop_flag.is_set():
            self.peak_kb = max(self.peak_kb, _status_kb("VmRSS"))
            time.sleep(0.01)


def _measure(call):
    reset = _reset_peak()
    before_kb = _status_kb("VmRSS")
    sampler = _Sampler()
    sampler.start()
    wall_started, cpu_started = time.perf_counter(), time.process_time()
    result = call()
    wall = time.perf_counter() - wall_started
    cpu = time.process_time() - cpu_started
    sampler.stop_flag.set()
    sampler.join()
    sampler.peak_kb = max(sampler.peak_kb, _status_kb("VmRSS"))
    return {
        "result": result,
        "wall": wall,
        "cpu": cpu,
        "peak_mb": max(sampler.peak_kb - before_kb, 0) / 1024,
        "hwm_reset_mb": (max(_status_kb("VmHWM") - before_kb, 0) / 1024)
        if reset
        else None,
    }


def _first_line(path, prefix):
    with open(path) as handle:
        for line in handle:
            if line.startswith(prefix):
                return line.split(":", 1)[1].strip()
    return "?"


def _environment():
    import pillow_heif

    with open("/proc/loadavg") as handle:
        load = handle.read().strip()
    memory_kb = int(_first_line("/proc/meminfo", "MemTotal").split()[0])
    print(
        "ENTORNO "
        f"nproc={len(os.sched_getaffinity(0))} "
        f"cpu={_first_line('/proc/cpuinfo', 'model name')!r} "
        f"memoria_total_mb={memory_kb // 1024} "
        f"Pillow={Image.__version__} pillow-heif={pillow_heif.__version__} "
        f"libheif={pillow_heif.libheif_info()['libheif']} "
        f"libjpeg_turbo={features.version('libjpeg_turbo')}"
    )
    print(f"CARGA (/proc/loadavg) {load}")


def _rounded(values):
    return [round(value, 2) for value in values]


def _report(case, size, samples, final_hwm_mb, *, pair_rule=False):
    walls = [sample["wall"] for sample in samples]
    cpus = [sample["cpu"] for sample in samples]
    peaks = [sample["peak_mb"] for sample in samples]
    hwms = [s["hwm_reset_mb"] for s in samples if s["hwm_reset_mb"] is not None]
    limit = PAIR_PEAK_LIMIT_MB if pair_rule else SINGLE_PEAK_LIMIT_MB
    flags = []
    if max(peaks) > limit or (hwms and max(hwms) > limit):
        flags.append("REGLA DE MEMORIA SUPERADA")
    if max(walls) > CEILING_SECONDS:
        flags.append("MÁS DE 20 s")
    lines = [
        f"MEDICION {case} bytes={size}",
        f"  primera: pared={walls[0]:.2f} s cpu={cpus[0]:.2f} s "
        f"pico_propio={peaks[0]:.0f} MB",
        f"  pared: todas={_rounded(walls)} "
        f"mediana={statistics.median(walls):.2f} máx={max(walls):.2f} s",
        f"  cpu: mediana={statistics.median(cpus):.2f} máx={max(cpus):.2f} s",
        f"  pico propio (muestreador VmRSS): máx={max(peaks):.0f} MB "
        f"todas={_rounded(peaks)}",
        f"  pico con VmHWM reiniciado: {_rounded(hwms) if hwms else 'no disponible'}",
        f"  VmHWM final del proceso: {final_hwm_mb:.0f} MB",
        f"  marcas: {flags or 'ninguna'}",
    ]
    print("\n".join(lines))
    return max(walls)


# --- Casos ---


@pytest.mark.parametrize("kind", UPLOAD_KINDS)
def test_the_measurement_file_fits_the_limit(kind, tmp_path):
    path = build_file(kind, tmp_path)

    assert path.stat().st_size <= LIMIT_BYTES


def test_the_cmyk_file_carries_a_profile_that_converts(tmp_path):
    import io

    from PIL import ImageCms

    path = build_file("jpeg_cmyk", tmp_path)

    with Image.open(path) as image:
        assert image.mode == "CMYK"
        profile = image.info["icc_profile"]
    converted = ImageCms.profileToProfile(
        Image.new("CMYK", (4, 4)),
        ImageCms.ImageCmsProfile(io.BytesIO(profile)),
        ImageCms.createProfile("sRGB"),
        outputMode="RGB",
    )
    assert converted.mode == "RGB"


@pytest.fixture
def worst_case_client(owner_client, asset, storage_root):
    return owner_client, asset


def _encoded(fields, name, content, content_type):
    from django.core.files.uploadedfile import SimpleUploadedFile
    from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart

    data = {**fields, "file": SimpleUploadedFile(name, content, content_type)}
    return encode_multipart(BOUNDARY, data), MULTIPART_CONTENT


@pytest.mark.parametrize("crop", list(CROPS))
@pytest.mark.parametrize("kind", UPLOAD_KINDS)
def test_upload_worst_case(kind, crop, tmp_path, worst_case_client):
    client, asset = worst_case_client
    path = build_file(kind, tmp_path)
    content = path.read_bytes()
    body, content_type = _encoded(CROPS[crop], path.name, content, CONTENT_TYPES[kind])
    url = f"/api/v1/assets/{asset.public_id}/photos/"
    _environment()

    def upload():
        response = client.generic(
            "POST", url, body, content_type, headers={"X-CSRFToken": TOKEN}
        )
        assert response.status_code == 201, response.content[:300]

    samples = [_measure(upload) for _ in range(REPETITIONS)]
    worst = _report(
        f"subida {kind} {crop}", len(content), samples, _status_kb("VmHWM") / 1024
    )

    assert worst <= THRESHOLD_SECONDS, f"{worst:.2f} s frente a {THRESHOLD_SECONDS} s"


PREPARED_CROPS = {
    "jpeg_prepared": {
        "crop_left": 0,
        "crop_top": 0,
        "crop_width": 1600,
        "crop_height": 1200,
    },
    "jpeg_portrait": {
        "crop_left": 0,
        "crop_top": 0,
        "crop_width": 5152,
        "crop_height": 3864,
    },
}


@pytest.mark.parametrize("kind", list(PREPARED_CROPS))
def test_upload_of_a_prepared_or_portrait_jpeg(kind, tmp_path, worst_case_client):
    client, asset = worst_case_client
    path = build_file(kind, tmp_path)
    content = path.read_bytes()
    body, content_type = _encoded(
        PREPARED_CROPS[kind], path.name, content, CONTENT_TYPES["jpeg"]
    )
    url = f"/api/v1/assets/{asset.public_id}/photos/"
    _environment()

    def upload():
        response = client.generic(
            "POST", url, body, content_type, headers={"X-CSRFToken": TOKEN}
        )
        assert response.status_code == 201, response.content[:300]

    samples = [_measure(upload) for _ in range(ROUNDS)]
    _report(f"subida {kind}", len(content), samples, _status_kb("VmHWM") / 1024)
    median_peak = statistics.median(sample["peak_mb"] for sample in samples)
    print(
        f"  pico mediano de {kind}: {median_peak:.0f} MB "
        f"(regla de {SINGLE_PEAK_LIMIT_MB} MB por descodificación)"
    )


@pytest.mark.parametrize("kind", PREVIEW_KINDS)
def test_preview_worst_case(kind, tmp_path, worst_case_client):
    client, asset = worst_case_client
    path = build_file(kind, tmp_path)
    content = path.read_bytes()
    body, content_type = _encoded({}, path.name, content, CONTENT_TYPES[kind])
    url = f"/api/v1/assets/{asset.public_id}/photo-preview/?size=2048"
    _environment()

    def preview():
        response = client.generic(
            "POST", url, body, content_type, headers={"X-CSRFToken": TOKEN}
        )
        assert response.status_code == 200, response.content[:300]
        assert response["Content-Type"] == "image/jpeg"

    samples = [_measure(preview) for _ in range(REPETITIONS)]
    worst = _report(
        f"vista previa {kind} 2048", len(content), samples, _status_kb("VmHWM") / 1024
    )

    assert worst <= THRESHOLD_SECONDS, f"{worst:.2f} s frente a {THRESHOLD_SECONDS} s"


def _two_at_once(job):
    barrier = threading.Barrier(2)
    walls = [0.0, 0.0]

    def run(index):
        barrier.wait()
        started = time.perf_counter()
        job()
        walls[index] = time.perf_counter() - started

    threads = [threading.Thread(target=run, args=(index,)) for index in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return walls


def _two_decodes(operation, kind, tmp_path):
    from apps.photos.imaging import identify, render_photo, render_preview
    from apps.photos.rules import CropBox, check_crop

    content = build_file(kind, tmp_path).read_bytes()
    crop = CropBox(
        **{k.removeprefix("crop_"): v for k, v in CROPS["horizontal"].items()}
    )
    _environment()

    def job():
        identified = identify(content)
        try:
            if operation == "photo":
                render_photo(
                    identified, crop, check_crop(crop, identified.oriented_size)
                )
            else:
                render_preview(identified, 2048)
        finally:
            identified.image.close()

    samples = []
    for _ in range(ROUNDS):
        sample = _measure(lambda: _two_at_once(job))
        sample["wall"] = max(sample["result"])
        samples.append(sample)
    per_thread = [_rounded(sample["result"]) for sample in samples]
    print(f"  tiempos por hilo en cada ronda: {per_thread}")
    worst = _report(
        f"dos descodificaciones a la vez {operation} {kind}",
        len(content),
        samples,
        _status_kb("VmHWM") / 1024,
        pair_rule=True,
    )
    return worst


@pytest.mark.parametrize("kind", UPLOAD_KINDS)
def test_two_photo_decodes_at_once(kind, tmp_path):
    worst = _two_decodes("photo", kind, tmp_path)

    assert worst <= THRESHOLD_SECONDS, f"{worst:.2f} s frente a {THRESHOLD_SECONDS} s"


@pytest.mark.parametrize("kind", PREVIEW_KINDS)
def test_two_preview_decodes_at_once(kind, tmp_path):
    worst = _two_decodes("preview", kind, tmp_path)

    assert worst <= THRESHOLD_SECONDS, f"{worst:.2f} s frente a {THRESHOLD_SECONDS} s"


if __name__ == "__main__":
    generate(sys.argv[1], sys.argv[2])
    print(json.dumps({"kind": sys.argv[1]}))
