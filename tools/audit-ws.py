"""Sondas del canal de avisos contra un despliegue: cada línea es OK o DIFIERE, la medida, lo esperado y lo obtenido.

Usa la librería websockets que ya trae la imagen del backend. Se ejecuta por la entrada estándar, en un contenedor
suelto sin base de datos:  python - <dominio> <modo>
  all     con A_EMAIL, A_PASSWORD (y los de B) en el entorno: sin sesión, sesión inventada, sesión cerrada, origen falso,
          ausente o repetido, trama del cliente y más conexiones de las permitidas
  cookie  con WS_COOKIE en el entorno (la cookie de una cuenta ya borrada): debe cerrarse con 4401
"""

import asyncio
import contextlib
import http.cookiejar
import json
import os
import sys
import urllib.request

import websockets

NO_SESSION = 4401
BAD_ORIGIN = 4403
BAD_FRAME = 4400
TOO_MANY = 4429
PER_USER = 5

domain = sys.argv[1]
mode = sys.argv[2]
base = f"https://{domain}"
url = f"wss://{domain}/ws/messaging/"


def row(label, expected, obtained):
    verdict = "OK" if expected == obtained else "DIFIERE"
    print(f"{verdict:<8} {label} | esperado={expected} | obtenido={obtained}")


def login(email, password):
    # Devuelve la cabecera Cookie de una sesión recién abierta
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.open(f"{base}/api/v1/auth/session/").read()
    token = next(cookie.value for cookie in jar if cookie.name == "csrftoken")
    body = json.dumps({"email": email, "password": password}).encode()
    request = urllib.request.Request(
        f"{base}/api/v1/auth/login/",
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-CSRFToken": token,
            "Origin": base,
        },
    )
    opener.open(request).read()
    return "; ".join(f"{cookie.name}={cookie.value}" for cookie in jar)


def logout(cookie):
    token = dict(part.split("=", 1) for part in cookie.split("; "))["csrftoken"]
    request = urllib.request.Request(
        f"{base}/api/v1/auth/logout/",
        data=b"{}",
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-CSRFToken": token,
            "Origin": base,
            "Cookie": cookie,
        },
    )
    urllib.request.urlopen(request).read()


async def attempt(headers, wait=3):
    # «cerrada CÓDIGO» si el servidor la cierra, «abierta, sin tramas» si sigue abierta y callada
    try:
        async with websockets.connect(
            url, additional_headers=headers, origin=None, open_timeout=15
        ) as socket:
            try:
                frame = await asyncio.wait_for(socket.recv(), timeout=wait)
            except TimeoutError:
                return "abierta, sin tramas"
            except websockets.ConnectionClosed:
                return f"cerrada {socket.close_code}"
            return "trama recibida"
    except websockets.InvalidStatus as error:
        return f"http {error.response.status_code}"


def with_origin(cookie=None, origin=None):
    headers = []
    if origin is not None:
        headers.append(("Origin", origin))
    if cookie is not None:
        headers.append(("Cookie", cookie))
    return headers


async def run_all():
    first = login(os.environ["A_EMAIL"], os.environ["A_PASSWORD"])
    row("sin cookie", f"cerrada {NO_SESSION}", await attempt(with_origin(origin=base)))
    invented = "sessionid=0123456789abcdef0123456789abcdef"
    row("cookie de sesion inventada", f"cerrada {NO_SESSION}", await attempt(with_origin(invented, base)))
    row("origen de otra web", f"cerrada {BAD_ORIGIN}", await attempt(with_origin(first, "https://evil.example")))
    row("sin cabecera Origin", f"cerrada {BAD_ORIGIN}", await attempt(with_origin(first)))
    # El servidor puede cortarla en el apretón de manos (HTTP 4xx) o aceptarla y cerrarla con el código de origen
    repeated = await attempt([("Origin", base), ("Origin", base), ("Cookie", first)])
    if repeated == f"cerrada {BAD_ORIGIN}" or repeated.startswith("http 4"):
        repeated = "rechazada"
    row("cabecera Origin repetida", "rechazada", repeated)
    row("sesion valida y origen correcto, sin ningun aviso", "abierta, sin tramas", await attempt(with_origin(first, base)))

    async with websockets.connect(
        url, additional_headers=with_origin(first, base), origin=None
    ) as socket:
        await socket.send("hola")
        try:
            await asyncio.wait_for(socket.recv(), timeout=5)
            obtained = "trama recibida"
        except websockets.ConnectionClosed:
            obtained = f"cerrada {socket.close_code}"
        except TimeoutError:
            obtained = "abierta"
    row("trama enviada por el cliente", f"cerrada {BAD_FRAME}", obtained)

    async with contextlib.AsyncExitStack() as stack:
        sockets = []
        for _ in range(PER_USER + 1):
            sockets.append(
                await stack.enter_async_context(
                    websockets.connect(url, additional_headers=with_origin(first, base), origin=None)
                )
            )
            await asyncio.sleep(0.5)
        await asyncio.sleep(2)
        codes = sorted(str(s.close_code) for s in sockets if s.close_code is not None)
        open_count = sum(1 for s in sockets if s.close_code is None)
        row(
            f"{PER_USER + 1} conexiones de la misma cuenta",
            f"{PER_USER} abiertas y cerradas [{TOO_MANY}]",
            f"{open_count} abiertas y cerradas [{', '.join(codes)}]",
        )

    closed = login(os.environ["A_EMAIL"], os.environ["A_PASSWORD"])
    logout(closed)
    row("sesion cerrada con logout", f"cerrada {NO_SESSION}", await attempt(with_origin(closed, base)))


async def run_cookie():
    cookie = os.environ["WS_COOKIE"]
    row("sesion de una cuenta borrada", f"cerrada {NO_SESSION}", await attempt(with_origin(cookie, base)))


print(f"# sonda=canal modo={mode}")
asyncio.run(run_all() if mode == "all" else run_cookie())
