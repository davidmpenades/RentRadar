# Validación 019 — Cadena de suministro
Spec: specs/019-supply-chain/spec.md · Rama: feature/019-supply-chain (10 commits sobre `dev`, de `f036172` a `95d4390`, más los de validación)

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
- Primera pasada, antes de añadir nada (642 commits): 5 hallazgos `generic-api-key`. Segunda, con el repositorio terminado (652 commits): 2 hallazgos sin ignorar; los otros 3 están en `.gitleaksignore`.
- Los cinco hallazgos son de la regla `generic-api-key`. Decisión de cada uno (sin valores):
| Commit | Fichero:línea | Qué es | Decisión |
|---|---|---|---|
| `14b536e` | `backend/apps/core/tests/helpers.py:2` | Constante de prueba de una clave de sesión bien formada y sin fila en la base de datos | Falso positivo; ignorado por su huella (orden del responsable) |
| `55a659d` | `specs/009-auth/tasks.md:118` | Cita de esa constante en la tarea | Falso positivo; ignorado por su huella |
| `37cadc9` | `specs/009-auth/plan.md:644` | Cita de esa constante en el plan | Falso positivo; ignorado por su huella |
| `6cfb929` | `backend/apps/photos/tests/test_cleanup_command.py:24` (huella `6cfb929147cf3e9405380273b92778781d5c470f:backend/apps/photos/tests/test_cleanup_command.py:generic-api-key:24`) | Clave de almacén de prueba: el patrón `0123456789abcdef` repetido | Falso positivo; **no ignorado**: la lista del responsable solo lleva tres huellas. Sigue saliendo en la pasada completa |
| `83e88f9` | `backend/apps/photos/tests/test_models.py:33` (huella `83e88f9f304614c3e6e8dbc5c3e632b4dfec4c55:backend/apps/photos/tests/test_models.py:generic-api-key:33`) | Íd. | Íd. |
- Ningún secreto real: no hubo rotación. Los dos últimos no afectan a los rangos de la integración continua (esos commits ya están en `dev`). **Decisión pendiente del responsable**: añadir esas dos huellas o aceptar que la pasada trimestral sale con 2 hallazgos conocidos.

## Resultado por RF
| RF | Evidencia | Estado |
|---|---|---|
| RF-1 | `sh tools/check-pins.sh .` sale con 0 (15 referencias). Digest del índice en `backend/Dockerfile:1`, `docker-compose.yml:3`, línea 1 de los tres `.in` y `tools/gitleaks/Dockerfile`; M19 a M22. Los tres digests son de índice: un `HEAD` del manifiesto en el registro devuelve `application/vnd.oci.image.index.v1+json` para `python:3.13-slim-trixie`, `postgis/postgis:18-3.6` y `gitleaks:v8.30.1`, con el mismo digest que está escrito. Construcción de las imágenes: en GitHub | Cumplido en local |
| RF-2 | Ajustes del repositorio remoto: documentados con su consulta de solo lectura en `docs/supply-chain.md` | Pendiente en GitHub |
| RF-3 | Tres acciones por SHA con `# vX.Y.Z`; los SHA coinciden con `git ls-remote` de su etiqueta (ligeras: sin línea `^{}`); `permissions: {}` en el flujo y `contents: read` en los 6 trabajos; `actionlint` sin hallazgos; `zizmor` sin hallazgos; M15 | Cumplido |
| RF-4 | `pin-check` en el flujo, sin `needs`; M16 a M24 | Hallazgo abierto 1 (patrones sin anclar); independencia real en GitHub |
| RF-5 | `python-audit` sin hallazgos en producción ni desarrollo; M25 y M26 | Cumplido |
| RF-6 | `npm-audit` propio; `npm audit --omit=dev` da 0; `frontend-quality` ya no lo ejecuta; M33 y M34 | Hallazgo abierto 4 (`.npmrc`) |
| RF-7 | M27 (con caché vacía), M28, M29 y M35 | Cumplido |
| RF-8 | M30, M31, control con excepciones válidas (hoy y futura) | Cumplido |
| RF-9 | `dependabot.yml` validado contra el esquema público (y una clave inventada lo rompe): 5 ecosistemas, 5 `interval: weekly`, 5 `default-days: 7`, 5 grupos, sin `target-branch`. Activación y propuestas: en GitHub | Cumplido en local |
| RF-10 | Rango limpio (cuenta commits), M1 a M4; la lógica por evento del flujo probada con un script de sustitución para `pull_request`, push a `dev`, push a otra rama y evento no previsto. Flujo real: en GitHub | Hallazgo abierto 3 (huellas del propio cambio) |
| RF-11 | M5 a M9 y controles C3 | Hallazgo abierto 2 (`git commit <ruta>`) |
| RF-12 | `.gitleaksignore` con las 3 huellas; M10, M11, M12 y control con huella completa | Hallazgo abierto 3 |
| RF-13 | Pasada hecha y registrada (sección anterior) | Cumplido, con 2 hallazgos sin ignorar a decidir |
| RF-14 | `--only-binary=:all:` en `backend/Dockerfile:25` y `:40`; resolución en seco de dev solo con ruedas (C4); M13 y M14 | Cumplido en local |
| RF-15 | `docs/supply-chain.md` y `docs/security.md`; `grep` de cada punto | Hallazgo abierto 5 (consultas de los ajustes) |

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

## Análisis estático de los flujos
`actionlint` 1.7.12 sin hallazgos sobre `ci.yml` y `zizmor` 1.33.1 sin hallazgos (algunos suprimidos por la herramienta, de baja confianza o de estilo). Los seis trabajos no llevan `needs:` ni `name:`, y ninguna orden `run:` contiene `${{ }}`.

## Vuelta 1 de /sdd-validate (calidad, seguridad y documentación)
Veredicto de calidad y de seguridad: cambios necesarios; documentación: aprobado. Por orden del responsable, esta vuelta corrigió solo lo que no es un RF incumplido ni un fallo de lógica o de seguridad (los fallos se le entregan con la corrección exacta).
- Corregido: evidencia del digest del índice (RF-1); regla y huella completa de los hallazgos sin ignorar (RF-13); nota de la copia de opciones en M9; redacción de la guía (marcas en línea, límite del gancho con las huellas, rango vacío, `date` de GNU, versión de la herramienta de bloqueo); línea sobre `docker-compose` en los avisos de seguridad; dos riesgos residuales nuevos en la spec; una línea en blanco de más en el flujo; el comentario de Dependabot a una línea; el estado de la spec a «en curso».
- **Pendiente, bloquea el cierre** (corrección exacta propuesta por el revisor):
  1. `tools/check-pins.sh`: los patrones de `uses:` y de `image:` no están anclados al prefijo de `grep -Hn`; una línea sin fijar con un comentario que imite una fijada pasa en verde (también `- {uses: …}` en estilo de flujo, y la receta de los `.in`). Anclar los tres patrones y añadir dos mutaciones.
  2. `tools/scan-secrets.sh` (modo `staged`): ignora `GIT_INDEX_FILE`, así que `git commit <ruta>` analiza un índice sin esos cambios. Resolver el índice y rechazar el commit con rutas, o pasar la variable al contenedor.
  3. `.gitleaksignore` + `tools/scan-secrets.sh` (modo `range`): un commit del propio cambio puede añadir la huella del commit anterior que lleva el secreto. Exigir que el commit de cada huella sea ancestro de la base.
  4. `npm-audit`: `frontend/.npmrc` puede rebajar el nivel o cambiar el registro. Fijar `--audit-level=low --registry=https://registry.npmjs.org/` en la orden y añadir `frontend/.npmrc` a los controles de la guía.
  5. `docs/supply-chain.md` (RF-15): dar la consulta de solo lectura de cada ajuste del repositorio remoto (contrastando los nombres de los endpoints con la documentación de GitHub) y que el paso 9 de esta lista remita a la guía.
- Opcional, sin hacer: `cancel-in-progress` desactivado en `dev`; `setup-node` para fijar el `npm` de `npm-audit`; modo desconocido de `scan-secrets.sh` validado antes de llamar a Docker; `--pids-limit` y `--memory`; excepciones de pip-audit limitadas a 90 días; `-m` en `--log-opts` por las fusiones; ampliar `pin-check` (`COPY --from`, `container:`, `Containerfile`, `# syntax=`); comparar el digest de Python entre el `Dockerfile` y los `.in`.

## Pendiente en GitHub (lista del responsable, un paso por línea)
1. La PR de la rama hacia `dev`: los seis trabajos (`backend-quality`, `frontend-quality`, `pin-check`, `python-audit`, `npm-audit`, `secret-scan`) en verde, con el enlace a la ejecución.
2. `backend-quality` construye con los digests nuevos y con `--only-binary=:all:` en la etapa de desarrollo (RF-1, RF-14).
3. `secret-scan` imprime «Commits analizados: n» en el push de la rama y en la PR (RF-10).
4. Rama desechable con un test roto y una PR a `dev` que no se integra: `frontend-quality` en rojo y los otros cinco ejecutados; se cierra y se borra (independencia de los trabajos).
5. Repositorio privado desechable con el mismo flujo: un commit con un secreto sintético deja `secret-scan` en rojo sin el valor en el log; se borra (RF-10).
6. Tras integrar la 019, regla de `dev`: propuesta obligatoria, sin empujes forzados ni borrado, también para administradores, con las seis comprobaciones obligatorias por nombre y origen GitHub Actions (RF-2).
7. Aprobación obligatoria de los flujos de propuestas de copias ajenas (RF-2).
8. Bloqueo de envíos con secretos de formatos conocidos (RF-2).
9. Consultas de solo lectura anotadas sin datos personales: `gh api repos/<propietario>/<repositorio>` (rama por defecto y `security_and_analysis`), reglas de `dev`, ajuste de copias ajenas y alertas de Dependabot.
10. Un envío directo a `dev`, sin secreto, se rechaza.
11. Dependabot activo y sin errores de configuración, con la espera de 7 días en cada ecosistema, y una propuesta de cada ecosistema cuando la haya; comprobar que acepta los locks de `pip-compile` y que mantiene el comentario de versión de las acciones (RF-9).
12. En cada clon: `git config core.hooksPath .githooks` y un `docker pull` único de la imagen del analizador.
13. Decidir si se añaden al `.gitleaksignore` las huellas de los dos falsos positivos de `photos` (RF-13).
