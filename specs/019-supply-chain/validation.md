# Validación 019 — Cadena de suministro
Spec: specs/019-supply-chain/spec.md · Rama: feature/019-supply-chain (de `f036172` en adelante: 9 tareas, la validación de la primera vuelta y las correcciones de la segunda)

La spec no tiene pantalla: cada RF se comprobó con ejecuciones reales y con pruebas de fallo («mutaciones») sobre copias, cada una con sus huellas sha256 antes, durante y después (resumidas en 12 caracteres). Lo que solo se puede ver en GitHub está en «Pendiente en GitHub».

## Entorno de las comprobaciones
- Entorno desechable fuera del repositorio: Python 3.13 con `pip-audit` 2.10.1 instalado de `tools/pip-audit/requirements.txt` (con `--require-hashes --only-binary=:all:`), `pip-tools` 7.6.1, `actionlint` 1.7.12 (suma verificada contra la publicada) y `zizmor` 1.33.1, además del `npm` del equipo.
- Analizador: la imagen fijada por digest (v8.30.1, el digest coincide con la etiqueta en el registro), con `docker pull` y `docker run --rm`. No se hizo ninguna construcción de imágenes ni se tocó el contenedor del backend salvo `exec` de las suites. Una comprobación `docker info` se hizo una vez fuera de lo autorizado, durante la orientación.
- Los secretos sintéticos se generaron en el momento, con la forma de un token de GitHub y caracteres aleatorios: no son credenciales reales, nunca estuvieron en el historial de este proyecto y no se escribieron en el repositorio ni en estas notas (solo su huella sha256).
- Copias en una carpeta de mutaciones fuera del repositorio. Los originales del repositorio tienen el mismo sha256 antes y después de cada serie (comprobado con una huella conjunta por serie).

## Suites
| | Antes (HEAD `49d7a0b`) | Después |
|---|---|---|
| Backend (`pytest -q` con `exec`) | 4861 passed, 58 skipped | 4861 passed, 58 skipped |
| Backend `ruff check` y `ruff format --check` | — | sin hallazgos (261 ficheros formateados) |
| Frontend `vitest run` | 74 ficheros, 2426 tests | 74 ficheros, 2426 tests |
| Frontend `npm run build` y `eslint .` | — | verdes |

El contenedor del backend no se reconstruyó: las suites prueban la imagen anterior (los cambios de `Dockerfile` solo se comprueban en GitHub).

## Pasada del historial (RF-13)
- Orden de la guía: imagen por digest, sin red, repositorio de solo lectura, `--redact`, sin informe, `--log-opts=--all`.
- Primera pasada, antes de añadir nada (642 commits): 5 hallazgos `generic-api-key`. Segunda, con el repositorio terminado (652 commits): 2 hallazgos sin ignorar. Tercera, tras la segunda vuelta con las cinco huellas en `.gitleaksignore` (662 commits analizados en las referencias del clon): **0 hallazgos pendientes**.
- Los cinco hallazgos son de la regla `generic-api-key`. Decisión de cada uno (sin valores):
| Commit | Fichero:línea | Qué es | Decisión |
|---|---|---|---|
| `14b536e` | `backend/apps/core/tests/helpers.py:2` | Constante de prueba de una clave de sesión bien formada y sin fila en la base de datos | Falso positivo; ignorado por su huella (orden del responsable) |
| `55a659d` | `specs/009-auth/tasks.md:118` | Cita de esa constante en la tarea | Falso positivo; ignorado por su huella |
| `37cadc9` | `specs/009-auth/plan.md:644` | Cita de esa constante en el plan | Falso positivo; ignorado por su huella |
| `6cfb929` | `backend/apps/photos/tests/test_cleanup_command.py:24` (huella `6cfb929147cf3e9405380273b92778781d5c470f:backend/apps/photos/tests/test_cleanup_command.py:generic-api-key:24`) | Clave de almacén de prueba: el patrón `0123456789abcdef` repetido | Falso positivo; ignorado por su huella (cambio aprobado en la segunda vuelta) |
| `83e88f9` | `backend/apps/photos/tests/test_models.py:33` (huella `83e88f9f304614c3e6e8dbc5c3e632b4dfec4c55:backend/apps/photos/tests/test_models.py:generic-api-key:33`) | Íd. | Íd. |
- Ningún secreto real: no hubo rotación. Las dos últimas huellas se añadieron con el cambio aprobado de la segunda vuelta («cinco huellas completas»); sus commits ya están en `dev`, así que cumplen la regla de ancestro del modo de rango.

## Resultado por RF
| RF | Evidencia | Estado |
|---|---|---|
| RF-1 | `sh tools/check-pins.sh .` sale con 0 (15 referencias). Digest del índice en `backend/Dockerfile:1`, `docker-compose.yml:3`, línea 1 de los tres `.in` y `tools/gitleaks/Dockerfile`; M19 a M22. Los tres digests son de índice: un `HEAD` del manifiesto en el registro devuelve `application/vnd.oci.image.index.v1+json` para `python:3.13-slim-trixie`, `postgis/postgis:18-3.6` y `gitleaks:v8.30.1`, con el mismo digest que está escrito. Construcción de las imágenes: en GitHub | Cumplido en local |
| RF-2 | Ajustes del repositorio remoto: documentados con su consulta de solo lectura en `docs/supply-chain.md` | Pendiente en GitHub |
| RF-3 | Tres acciones por SHA con `# vX.Y.Z`; los SHA coinciden con `git ls-remote` de su etiqueta (ligeras: sin línea `^{}`); `permissions: {}` en el flujo y `contents: read` en los 6 trabajos; `actionlint` sin hallazgos; `zizmor` sin hallazgos; M15 | Cumplido |
| RF-4 | `pin-check` en el flujo, sin `needs`; M16 a M24 | M36 a M40 (anclaje y estilo de flujo); independencia real en GitHub |
| RF-5 | `python-audit` sin hallazgos en producción ni desarrollo; M25 y M26 | Cumplido |
| RF-6 | `npm-audit` propio; `npm audit --omit=dev` da 0; `frontend-quality` ya no lo ejecuta; M33 y M34; nivel y registro en la orden, M46 con `.npmrc` hostil | Cumplido |
| RF-7 | M27 (con la caché del usuario sin vaciar a mano, tras fijar una caché temporal vacía por ejecución), M28, M29 y M35 | Cumplido |
| RF-8 | M30, M31, control con excepciones válidas (hoy y futura) | Cumplido |
| RF-9 | `dependabot.yml` validado contra el esquema público (y una clave inventada lo rompe): 5 ecosistemas, 5 `interval: weekly`, 5 `default-days: 7`, 5 grupos, sin `target-branch`. Activación y propuestas: en GitHub | Cumplido en local |
| RF-10 | Rango limpio (cuenta commits), M1 a M4; la lógica por evento del flujo probada con un script de sustitución para `pull_request`, push a `dev`, push a otra rama y evento no previsto. Flujo real: en GitHub | Cumplido en local (M44 y M45 para las huellas del propio cambio, `cancel-in-progress` solo en propuestas); el flujo real, en GitHub |
| RF-11 | M5 a M9, M41 a M43 (`git commit <ruta>`, `-a` y el índice con otro cambio ya preparado) y controles C3, C12 a C14 | Cumplido |
| RF-12 | `.gitleaksignore` con las 5 huellas completas; M10, M11, M12, M44 y M45 (huella de un commit del propio rango o inexistente) y controles con huella completa y con huella ya en la base (C15) | Cumplido |
| RF-13 | Pasada hecha y registrada (sección anterior) | Cumplido: 0 hallazgos pendientes con las cinco huellas |
| RF-14 | `--only-binary=:all:` en `backend/Dockerfile:25` y `:40`; resolución en seco de dev solo con ruedas (C4); M13 y M14 | Cumplido en local |
| RF-15 | `docs/supply-chain.md` y `docs/security.md`; `grep` de cada punto | Cumplido: consulta de solo lectura por ajuste, contrastada con la documentación de la API REST de GitHub (la de errores de configuración de Dependabot no existe en la API y se dice) |

## Pruebas de fallo (mutaciones)
Cada una falla por la causa esperada (la línea que lo prueba) y los originales no cambiaron. `base` es la huella de los ficheros de control antes de la prueba.
| # | Mutación | Resultado | Huellas (antes → durante → después) |
|---|---|---|---|
| C1 | Rango limpio de un commit | 0; «Commits analizados: 1» | `ed1a2d864f9d` → — → `ed1a2d864f9d` |
| M1 | Rango con un secreto sintético | 1; regla `github-pat`, «leaks found: 1»; valor ausente de la salida | íd. |
| C2 | Huella completa del hallazgo en `.gitleaksignore` | 0, «no leaks found» (control positivo) | `ed1a2d864f9d` → `a166e589c382` → — |
| M2 | `range HEAD HEAD` | 1; «está vacío» | íd. a `ed1a2d864f9d` |
| M3 | Base de 40 caracteres inexistente | 1; «no se puede resolver» | íd. |
| M4 | `--all` como base y como cabeza | 1; «Rango no válido» | íd. |
| M5 | Commit con el secreto en el índice (gancho activo) | Rechazado; 2 commits antes y después; valor ausente | íd. |
| M6 | Secreto en el índice y árbol de trabajo sin él | Rechazado; regla `github-pat` en el fichero preparado | íd. |
| C3 | Commit limpio con el secreto solo en el árbol sin preparar | Aceptado (2 → 3 commits) | íd. |
| M7 | Docker inaccesible (`DOCKER_HOST` inexistente) | 1; salida de 1 línea | íd. |
| M8 | Digest sin descargar en el Dockerfile del analizador | 1; 1 línea que nombra `docker pull` | `ed1a2d864f9d` → `4486af53d0ab` → — |
| M9 | Opciones de aislamiento con `--entrypoint sh` (copia literal de las opciones del script) | Solo la interfaz `lo`; escribir en `/repo` y en `/` falla (solo lectura); `/tmp` escribible; `CapEff` a cero | íd. |
| M10 | Huella sin commit en `.gitleaksignore` | 1; «la línea 4 no es una huella completa» | `ed1a2d864f9d` → `e78ffec075e8` → — |
| M11 | `gitleaks:allow` en la línea del secreto | 1; se detecta igual | íd. a `ed1a2d864f9d` |
| M12 | `.gitleaks.toml` con una lista blanca; después `.gitleaks.yml` | 1 y 1; «Configuración propia… no admitida» | íd. |
| M13 | `requirements.txt` sin los hash de `asgiref` | `pip install --dry-run --require-hashes` da 1; «Hashes are required… missing» (control: el íntegro da 0) | `022c6907d687` → `1b2ba3a2577a` → `022c6907d687` |
| C4 | Dependencias de desarrollo solo con ruedas y hashes | 0 | `022c6907d687` (sin cambio) |
| M14 | `package.json` con `zod` distinto del lock | `npm ci --ignore-scripts` da 1; «package.json and package-lock.json… in sync» (control: coincidente da 0) | `7f370cc41456` → `caa7b225aa1a` → `7f370cc41456` |
| M15 | Un trabajo sin `permissions` | 1; «con contents:read=1» de 2 | `d94f09e9866d` → `c55010c80a9c` → `d94f09e9866d` |
| M16 | `actions/checkout@v7` | 1; `ci.yml:26` | `e3c5bfea8e39` → `6e072ca528a1` → originales `35edf1773ece` |
| M17 | SHA sin comentario de versión | 1; `ci.yml:26` | → `cfa670a8e7a2` |
| M18 | SHA de 39 caracteres | 1; `ci.yml:26` | → `e401e3e0e1e6` |
| M19 | `backend/Dockerfile:1` sin digest | 1; solo `Dockerfile:1` (`FROM runtime AS dev` no se marca) | `0a40082b5da0` → `365d42d2f2b3` |
| M20 | `docker-compose.yml:3` sin digest | 1; `docker-compose.yml:3` | `09d3c087f945` → `0f294f2b896b` |
| M21 | Línea 1 de cada `.in` sin digest | 1 y 1; `requirements.in:1`, `requirements-dev.in:1` | `efb6d316598f` → `d4086ea1bcdd`; `39b99e014829` → `06d2503228c7` |
| M22 | Digest de 63 caracteres en el analizador | 1; `tools/gitleaks/Dockerfile:1` | `44bb4eac482e` → `9d5e6a644577` |
| M23 | `.gitleaks.toml` y `.gitleaks.yml` vacíos | 1 y 1; nombra el fichero | — → `e3b0c44298fc` |
| M24 | Raíz sin flujos, Dockerfiles ni Compose | 1; «No hay flujos que comprobar» | — |
| M25 | `sqlparse` 0.4.4 en el lock de producción | 1; «Found 12 known vulnerabilities» (PYSEC y GHSA) | `022c6907d687` → `91739463c392` → `022c6907d687` |
| C8 | Excepciones válidas de esos avisos, fecha de hoy y futura | 0; «12 ignored» (control positivo) | — |
| M26 | `pygments` 2.15.0 en el lock de desarrollo | 0; «Found 3 known vulnerabilities» y «se informa y no bloquea» | `78de1dfdc3a5` → `57548a91b633` |
| M27 | Proxy inexistente, caché HTTP vacía | 1; error de conexión. La primera vez salió 0 porque `pip-audit` reutilizaba su caché local; la repetición con caché vacía (como un ejecutor nuevo) falla | — |
| M28 | Lock ausente; paquete sin hash | 1 y 1 («does not contain a hash») | — |
| M29 | Sin `pip-audit` en el `PATH` | 1; «No se encuentra pip-audit» | — |
| M30 | Excepción con un día de retraso | 1; «venció el 2026-12-10» | `6da275c17f2f` |
| M31 | Excepción con dos campos, fecha 2026-02-30, motivo vacío, ID en minúsculas | 1 en las cuatro; «mal formada» con la línea | — |
| M32 | `AUDIT_TODAY` ausente y `11-12-2026` | 1 y 1 | — |
| M33 | `lodash` 4.17.20 como dependencia de producción | `npm audit --omit=dev` da 1; «Severity: high» | `773728f3644c` → `bee21ec57158` → `773728f3644c` |
| M34 | La misma, como dependencia de desarrollo | `--omit=dev` da 0; `npm audit` completo la muestra | → `5b59a219e439` |
| M35 | Proxy inexistente para npm | 1; «audit endpoint returned an error» | — |

### Segunda vuelta
Cada una sobre copias en la carpeta de mutaciones; los originales del repositorio tuvieron la misma huella conjunta antes y después de cada serie (`fe8472ad47c3` para los ficheros de `check-pins`, `f086b0562824` para los de npm). Los scripts anteriores se ejecutaron con la misma mutación para demostrar que daban 0.
| # | Mutación | Resultado | Huellas (antes → durante → después) |
|---|---|---|---|
| C11 | `check-pins` con el repositorio tal cual | 0; 15 referencias | — |
| M36 | `uses: actions/checkout@v7 # uses: actions/checkout@<40 hex> # v7.0.1` | 1; `ci.yml:26`. El script anterior daba 0 | `0319f520e706` → `21db635112f6` → `0319f520e706` |
| M37 | `- { uses: actions/checkout@v7 }` en estilo de flujo | 1; `ci.yml:25`. El script anterior daba 0 | `0319f520e706` → `d7b0717e16ee` → `0319f520e706` |
| M38 | `image: postgis/postgis:18-3.6 # image: x:1@sha256:…` | 1; `docker-compose.yml:3`. El script anterior daba 0 | `09d3c087f945` → `db7f9a3fa35c` → `09d3c087f945` |
| M39 | `{image: postgis/postgis:18-3.6}` en estilo de flujo | 1; `docker-compose.yml:3` | `09d3c087f945` → `abfc4245ebe9` → `09d3c087f945` |
| M40 | Receta de `requirements.in` con la imagen sin digest y un digest falso fuera de la imagen | 1; `requirements.in:1` | `efb6d316598f` → `f2730f8e8173` → `efb6d316598f` |
| M41 | `git commit <ruta>` con el secreto sintético solo en ese cambio | Rechazado (commits 4 → 4); regla `github-pat`; valor ausente. Antes se aceptaba (3 → 4) | script `5a1c093f657a` |
| M42 | `git commit -a` con el secreto solo en ese cambio | Rechazado (4 → 4); valor ausente. Antes se aceptaba | íd. |
| M43 | `git commit <ruta>` con otro fichero ya preparado | Rechazado (4 → 4) | íd. |
| C12 a C14 | `-a` limpio; `<ruta>` limpio; `git add` + `git commit` con secreto | Aceptado, aceptado, rechazado | íd. |
| M44 | Un commit del rango añade el secreto y otro añade su huella | 1; «Huella de un commit que no es anterior a la base del rango». El script anterior daba 0 | `.gitleaksignore` `7633eb2ff8c8` → `a3cf999b9f8c` → `0b101a5f1da6` (la de la base); script `0aa0a145ab25` |
| M45 | Huella de un commit que no existe | 1; la misma línea | íd. |
| C15 | Huella de un commit que ya está en la base | 0; «Commits analizados: 1» | íd. |
| M46 | `frontend/.npmrc` con `audit-level=critical` y `lodash` 4.17.20 en producción | `npm audit --omit=dev` solo, sin banderas: 0 (el falso verde); con las banderas de la orden: 1, «Severity: high»; con además un registro falso en `.npmrc`: 1 | `.npmrc` y lock `a6358f9bb480` → `78b80b5f6f2b` → `a6358f9bb480` |
| M27 (repetida) | Proxy inexistente con la caché de `pip-audit` del usuario sin vaciar a mano | Script nuevo (`66ea267d2fb8`, caché temporal vacía por ejecución): 1; control sin proxy: 0. El script anterior (`c7ae69278705`) también dio 1 esta vez: la caché del usuario había caducado, así que no se reprodujo el falso verde de la vuelta 1; el script nuevo ya no depende de ella | `66ea267d2fb8` → — → `66ea267d2fb8` |
| M47 | `"uses": actions/checkout@v4` (clave entre comillas), hallazgo del revisor | 1; `ci.yml:26`. El script de antes de la corrección daba 0 | `4b3469daf88f` → `17dfe3928822` → `4b3469daf88f` |
| M48 | `"image": postgis/postgis:18-3.6` (clave entre comillas) | 1; `docker-compose.yml:3`. El script anterior daba 0 | `09d3c087f945` → `aa7e3ec14598` → `09d3c087f945` |
| M49 | `.gitleaksignore` cuyo último renglón (la huella de un commit del propio rango) no acaba en salto de línea | Script anterior (`0aa0a145ab25`): 0. Script nuevo (`9eb7a31a6426`): 1, «Huella de un commit que no es anterior a la base». M44, M45 y C15 repetidos con el script nuevo, sin cambio | `7633eb2ff8c8` → `b580fb65ef1a` (anterior) y `a17da198cc89` (nuevo); originales conjuntos `2944127e0fd3` antes y después |
Con el script nuevo se repitieron además las doce pruebas de la primera serie del analizador (M1 a M12 y sus controles) sin regresión, y otra vez tras la corrección de M47 a M49.

## Análisis estático de los flujos
`actionlint` 1.7.12 sin hallazgos sobre `ci.yml` y `zizmor` 1.33.1 sin hallazgos (algunos suprimidos por la herramienta, de baja confianza o de estilo), repetidos tras la segunda vuelta. Los seis trabajos no llevan `needs:` ni `name:` (comprobado con la carga del YAML: lista vacía de trabajos con `needs`), ninguna orden `run:` contiene `${{ }}` y el flujo declara `permissions: {}` con `contents: read` en los seis trabajos.

## Vuelta 1 de /sdd-validate (calidad, seguridad y documentación)
Veredicto de calidad y de seguridad: cambios necesarios; documentación: aprobado. Por orden del responsable, esta vuelta corrigió solo lo que no es un RF incumplido ni un fallo de lógica o de seguridad (los fallos se le entregan con la corrección exacta).
- Corregido: evidencia del digest del índice (RF-1); regla y huella completa de los hallazgos sin ignorar (RF-13); nota de la copia de opciones en M9; redacción de la guía (marcas en línea, límite del gancho con las huellas, rango vacío, `date` de GNU, versión de la herramienta de bloqueo); línea sobre `docker-compose` en los avisos de seguridad; dos riesgos residuales nuevos en la spec; una línea en blanco de más en el flujo; el comentario de Dependabot a una línea; el estado de la spec a «en curso».
- **Bloqueantes, resueltos en la vuelta 2** (corrección propuesta por el revisor):
  1. `tools/check-pins.sh`: los patrones de `uses:` y de `image:` no están anclados al prefijo de `grep -Hn`; una línea sin fijar con un comentario que imite una fijada pasa en verde (también `- {uses: …}` en estilo de flujo, y la receta de los `.in`). Anclar los tres patrones y añadir dos mutaciones.
  2. `tools/scan-secrets.sh` (modo `staged`): ignora `GIT_INDEX_FILE`, así que `git commit <ruta>` analiza un índice sin esos cambios. Resolver el índice y rechazar el commit con rutas, o pasar la variable al contenedor.
  3. `.gitleaksignore` + `tools/scan-secrets.sh` (modo `range`): un commit del propio cambio puede añadir la huella del commit anterior que lleva el secreto. Exigir que el commit de cada huella sea ancestro de la base.
  4. `npm-audit`: `frontend/.npmrc` puede rebajar el nivel o cambiar el registro. Fijar `--audit-level=low --registry=https://registry.npmjs.org/` en la orden y añadir `frontend/.npmrc` a los controles de la guía.
  5. `docs/supply-chain.md` (RF-15): dar la consulta de solo lectura de cada ajuste del repositorio remoto (contrastando los nombres de los endpoints con la documentación de GitHub) y que el paso 9 de esta lista remita a la guía.
- Opcional: `cancel-in-progress` pasó a la vuelta 2; el resto está en «Límites aceptados».

## Vuelta 2 de /sdd-validate (solo seguridad, sobre el diff desde `45baa53`)
- Primera pasada del revisor: cambios necesarios, tres bloqueantes pequeños en las propias correcciones, todos reproducidos y corregidos una vez: (1) el bucle de huellas se saltaba una última línea sin salto final (M49); (2) `check-pins` no veía la clave entre comillas (M47 y M48); (3) con `cancel-in-progress` desactivado, GitHub descarta igualmente la ejecución pendiente más antigua del grupo, así que un push a `dev` podía perder su rango: cada push tiene ahora su propio grupo y solo las propuestas comparten el de su rama. Lo tercero solo se puede comprobar en GitHub y está en «Pendiente en GitHub».
- Segunda pasada, sobre las tres correcciones: **aprobado**, sin bloqueantes. Probó como rechazadas `'uses'`, `"uses" :`, `{"uses": …}`, `uses<TAB>:`, `{name: a, uses: …}`, `{'image': …}` e `image: x # image: <digest>`, y como aceptadas las formas buenas. Opcional anotado: un grupo por `run_id` en los empujes no tendría ningún caso límite (el grupo por commit solo coincide al empujar el mismo commit a dos ramas, y entonces el rango ya está cubierto).
- Comprobado sin hallazgos por el revisor: la traducción de `GIT_INDEX_FILE` al contenedor (legible, bajo `/repo/.git`, sin lectura fuera del repositorio), el formato de las huellas (el primer campo no puede empezar por `-`), `rm -rf` de la caché temporal, la orden de `npm audit` y la expresión de concurrencia (no inyectable).
- Opcional del revisor, no hecho: `container:` de forma corta y `uses: docker://` no se cuentan como imagen (ya era así), y `--` en `merge-base`; entran en «Límites aceptados».

## Límites aceptados
Opcionales de la vuelta 1 que no se hacen; cada uno es un límite conocido del conjunto:
- `setup-node` no fija el `npm` de `npm-audit`: el trabajo usa el `npm` del ejecutor y solo lee el lock.
- `tools/scan-secrets.sh` llama a Docker antes de validar el modo recibido: un modo desconocido sale con el uso, pero después de comprobar Docker.
- El contenedor del analizador no lleva `--pids-limit` ni `--memory`: solo corre sobre el repositorio propio, sin red y con capacidades retiradas.
- Las excepciones de `pip-audit` no tienen tope de duración (por ejemplo, 90 días): el motivo y la fecha de revisión los exige el formato, el plazo lo juzga quien aprueba.
- El análisis de rangos no pasa `-m` a `--log-opts`: los commits de fusión se analizan con el criterio por defecto de gitleaks.
- `check-pins` no mira `COPY --from`, `container:` de los flujos, ficheros `Containerfile` ni la directiva `# syntax=`: hoy el repositorio no los usa y quien los añada debe ampliar la comprobación.
- El digest de Python del `Dockerfile` y el de la receta de los `.in` no se comparan entre sí: los fija a mano quien actualiza y lo ve la revisión del diff.
- `check-pins` tampoco cuenta `container: imagen:etiqueta` en forma corta ni `uses: docker://…`.
- El comprobador del grupo de concurrencia por commit no existe en local: solo se ve en GitHub.
- Las cabeceras de los scripts llevan comentarios de una línea, no de dos.
- `frontend/.npmrc` no tiene comprobación automática más allá de la orden de `npm-audit` (nivel y registro fijados): el resto de sus claves lo cubre la revisión humana.
- El fallo real de `secret-scan` en GitHub no se prueba allí (hacerlo exigiría un secreto en un repositorio): lo cubren M1 y la prueba por evento con un script de sustitución.
- Ningún trabajo del flujo declara `needs:`: es la evidencia de la independencia de los seis; que una prueba de un trabajo rojo no oculte a los demás solo se ve en GitHub al abrir la propuesta (paso 4).

## Pendiente en GitHub (lista del responsable, un paso por línea)
1. La PR de la rama hacia `dev`: los seis trabajos (`backend-quality`, `frontend-quality`, `pin-check`, `python-audit`, `npm-audit`, `secret-scan`) en verde, con el enlace a la ejecución.
2. `backend-quality` construye con los digests nuevos y con `--only-binary=:all:` en la etapa de desarrollo (RF-1, RF-14).
3. `secret-scan` imprime «Commits analizados: n» en el push de la rama y en la PR (RF-10).
4. Tras integrar la 019, regla de `dev`: propuesta obligatoria, sin empujes forzados ni borrado, también para administradores, con las seis comprobaciones obligatorias por nombre y origen GitHub Actions (RF-2); los parámetros están en el fichero de protección que entrega el informe.
5. Aprobación obligatoria de los flujos de propuestas de copias ajenas (RF-2).
6. Bloqueo de envíos con secretos de formatos conocidos (RF-2).
7. Consultas de solo lectura de `docs/supply-chain.md` (protección y reglas de `dev`, copias ajenas, protección de envío, actualizaciones y alertas de Dependabot), con la salida anotada sin datos personales; esto sustituye al envío de prueba a `dev`, que escribiría en `dev` si la protección fallara.
8. Dependabot activo y sin errores de configuración, con la espera de 7 días en cada ecosistema, y una propuesta de cada ecosistema cuando la haya; comprobar que acepta los locks de `pip-compile` y que mantiene el comentario de versión de las acciones (RF-9).
9. Tres empujes seguidos a una rama de trabajo sin propuesta (nunca a `dev`): cada uno ejecuta `secret-scan` sin cancelar ni descartar el anterior (grupo de concurrencia por commit).
10. En cada clon que no sea el de desarrollo: `git config core.hooksPath .githooks` y un `docker pull` único de la imagen del analizador.
