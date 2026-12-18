# Cadena de suministro
Guía de procedimientos de la spec 019. Qué está fijado, cómo se actualiza y qué se revisa a mano. El estado y lo pendiente están en `docs/security.md`.

## Qué está fijado y dónde
| Pieza | Referencia | Dónde |
|---|---|---|
| Imagen base del backend | `python:3.13-slim-trixie@sha256:…` | `backend/Dockerfile:1` y línea 1 de `backend/requirements.in`, `backend/requirements-dev.in` y `tools/pip-audit/requirements.in` |
| Base de datos de desarrollo | `postgis/postgis:18-3.6@sha256:…` | `docker-compose.yml:3` |
| Base de datos y Redis de producción | los mismos digests que en desarrollo | `deploy/docker-compose.prod.yml`: se actualizan a la vez que `docker-compose.yml` |
| Proxy y certificados de producción | `nginx:1.30.9-alpine@sha256:…`, `node:22.24.0-slim@sha256:…` (compila el frontend) y `certbot/certbot:v5.12.0@sha256:…` | `deploy/proxy/Dockerfile` y `deploy/docker-compose.prod.yml` |
| Imágenes propias del despliegue | `rentradar-backend:${IMAGE_TAG}` y `rentradar-proxy:${IMAGE_TAG}`, con `pull_policy: never` | `deploy/docker-compose.prod.yml` |
| Analizador de secretos | `ghcr.io/gitleaks/gitleaks:v8.30.1@sha256:…` | `tools/gitleaks/Dockerfile` (única fuente; la lee `tools/scan-secrets.sh`) |
| Acciones de la integración continua | `owner/repo@<SHA de 40 caracteres> # vX.Y.Z` | `.github/workflows/ci.yml` |
| Dependencias de Python | lock con hashes | `backend/requirements*.txt` y `tools/pip-audit/requirements.txt` |
| Dependencias de npm | `package-lock.json` y `npm ci --ignore-scripts` | `frontend/` |

De una imagen de varias arquitecturas se fija siempre el digest del índice, no el de una arquitectura. El trabajo `pin-check` (`sh tools/check-pins.sh .`) falla si queda una acción, una imagen o la receta de regeneración sin fijar, o si aparece una configuración propia del analizador de secretos.

Una excepción acotada: las dos imágenes propias del despliegue se construyen en el equipo desde el commit y se cargan en el servidor sin registro, así que no tienen digest. `check-pins.sh` las admite solo en ficheros bajo `deploy/` y solo con estos dos nombres y la etiqueta `${IMAGE_TAG}`; cualquier otra imagen sin digest sigue fallando, también en `deploy/`. Que lleven `pull_policy: never` lo comprueba un test del backend. Lo que sí queda fijado es todo lo que entra en ellas: sus imágenes base por digest y las dependencias por lock con hashes.

## Actualizar un digest
A mano:
1. Pide el digest del índice al registro (por ejemplo, un `HEAD` del manifiesto con la cabecera `Accept` de índice OCI y lee `Docker-Content-Digest`).
2. Escribe `etiqueta@sha256:digest` en el sitio de la tabla. Para Python, cópialo también a la línea 1 de los `.in`: Dependabot actualiza el `FROM`, pero no esas recetas, y `pin-check` solo exige que haya digest, no que coincidan.
3. Construye la imagen y pasa las suites antes de integrar.

Desde una propuesta de Dependabot: lee las notas de la versión nueva, comprueba que la integración continua construye la imagen y pasa en verde, y revisa el diff como cualquier otro cambio. Una propuesta que sube una etiqueta mayor (Python 3.14, PostGIS 19) la decide el revisor.

## Actualizar el SHA de una acción
A mano: `git ls-remote https://github.com/<propietario>/<acción> "refs/tags/vX.Y.Z*"`. Si la etiqueta es anotada, vale la línea que acaba en `^{}`; si es ligera, la única. Escribe el SHA y deja `# vX.Y.Z` en la misma línea. Desde una propuesta: Dependabot mantiene el comentario; léelo igualmente. Si el comentario y el SHA no coinciden, vale el SHA.

## El gancho de commit
- Activarlo en un clon nuevo: `git config core.hooksPath .githooks` y, una vez, `docker pull "$(sh tools/scan-secrets.sh image)"`. No se activa solo.
- Analiza lo preparado en el índice con el analizador por digest, sin red, con el repositorio de solo lectura y sin capacidades. No funciona en un worktree: usa el clon principal.
- Si Docker no está arrancado o falta la imagen, el commit se rechaza con una línea que dice qué hacer. No uses `--no-verify`: la integración continua repite el análisis y, si encuentra algo, ya será público y habrá que rotar.
- Antes de cambiar a una rama que no es tuya, revisa el diff de los controles (lista más abajo): el gancho de esa rama se ejecuta con tus permisos en el siguiente commit.
- El mensaje del commit no se analiza.
- Una rama de trabajo sin commits propios da un rango vacío y `secret-scan` sale en rojo: es el comportamiento pedido, no un fallo.

## Excepciones
- **Auditoría de Python** (`tools/pip-audit/exceptions.txt`): una línea `ID|AAAA-MM-DD|motivo`. La fecha es el último día en que vale; pasada, o con la línea mal formada, falla el trabajo `python-audit`. Solo para producción; las dependencias de desarrollo informan sin fallar.
- **Auditoría de npm**: no admite excepciones. Se corrige o se sustituye la dependencia.
- **Análisis de secretos** (`.gitleaksignore`): solo por huella completa (`commit:fichero:regla:línea`), nunca por ruta ni por regla, sin comentarios ni líneas vacías. El script se niega a analizar con otra cosa o con una configuración propia; las marcas `gitleaks:allow` en línea se ignoran. En el gancho el hallazgo no lleva commit, así que una huella no lo desbloquea: se reescribe la línea; si no es posible, el responsable autoriza ese único commit con `--no-verify` y la huella completa se añade antes del envío. Añadir una huella es un cambio de control y lo aprueba el responsable. Hoy hay cinco, todas de valores inventados. Tres de la spec 009: la constante de prueba de una clave de sesión «bien formada y sin fila en la base de datos» en `backend/apps/core/tests/helpers.py:2`, y su copia en `specs/009-auth/tasks.md:118` y `specs/009-auth/plan.md:644`. Dos de la spec de fotos: claves de almacén sintéticas (la cadena `0123456789abcdef` repetida) en `backend/apps/photos/tests/test_cleanup_command.py:24` y `backend/apps/photos/tests/test_models.py:33`. En el rango de una propuesta, cada huella debe apuntar a un commit anterior a la base: una huella añadida por el propio cambio no vale y el análisis sale en rojo.

## Regenerar locks
Los del backend y el del auditor se regeneran con la orden de la línea 1 de su `.in`, sin `--no-index`, y se revisa el diff antes del commit (un hash cambiado a la vez que su paquete deja un lock consistente: solo lo ve una persona). La herramienta de bloqueo se instala sin hashes al regenerar: riesgo aceptado. Un lock regenerado por Dependabot puede diferir en anotaciones de los generados aquí (otra versión de la herramienta): se revisa el diff igualmente. Los scripts usan `date -d` de GNU, que hay en Linux y en el ejecutor de la integración continua.

## Controles: se revisan como tales
Un cambio en cualquiera de estos ficheros puede desactivar una protección y se revisa antes de integrarlo: `.github/workflows/ci.yml`, `.github/dependabot.yml`, `tools/` (los scripts de comprobación y las sondas de la auditoría de seguridad, el Dockerfile del analizador y las excepciones de la auditoría), `.githooks/`, `.gitleaksignore` y `frontend/.npmrc` (la orden de `npm-audit` fija el nivel y el registro y prevalece sobre él, pero el resto de sus claves no tiene comprobación automática: lo cubre la revisión). El flujo de una propuesta lo ejecuta su propia cabeza, así que lo que lo protege son las comprobaciones obligatorias por nombre: un trabajo borrado deja su comprobación pendiente y bloquea la integración.

## Ajustes del repositorio remoto (los hace el propietario)
Se activan después de integrar la 019, cuando `dev` ya ha ejecutado los seis trabajos; antes, bloquearían propuestas que no los ejecutan. Cada uno se comprueba con una consulta de solo lectura, contrastada con la documentación de la API REST de GitHub, y el resultado se anota sin datos personales. `<propietario>` y `<repositorio>` son los del remoto.
1. Regla de `dev`: propuesta obligatoria; sin empujes forzados ni borrado; también para administradores; comprobaciones `backend-quality`, `frontend-quality`, `python-audit`, `npm-audit`, `pin-check` y `secret-scan` obligatorias, con origen GitHub Actions.
   - `gh api repos/<propietario>/<repositorio>/branches/dev/protection` (protección clásica de rama): se espera `required_status_checks.checks` con los seis nombres y el mismo `app_id` (el de GitHub Actions), `enforce_admins.enabled` verdadero, `required_pull_request_reviews` presente, `allow_force_pushes.enabled` y `allow_deletions.enabled` falsos.
   - `gh api repos/<propietario>/<repositorio>/rules/branches/dev`: lista las reglas activas que aplican a `dev` si se usa un conjunto de reglas en lugar de la protección clásica (o además). Vacío con la protección clásica es normal.
2. Aprobación de una persona con permiso de escritura antes de ejecutar los flujos de propuestas de copias ajenas.
   - `gh api repos/<propietario>/<repositorio>/actions/permissions/fork-pr-contributor-approval`: se espera `approval_policy` igual a `all_external_contributors` (los otros valores documentados son `first_time_contributors_new_to_github` y `first_time_contributors`, más laxos).
3. Bloqueo de envíos con secretos de formatos conocidos (protección de envío).
   - `gh api repos/<propietario>/<repositorio> --jq '.security_and_analysis.secret_scanning_push_protection.status'`: se espera `enabled`. El bloque `security_and_analysis` solo lo ve quien administra el repositorio; si sale vacío, la consulta no prueba nada.
4. Dependabot activo, sin errores de configuración y con la espera de 7 días visible en cada ecosistema.
   - `gh api repos/<propietario>/<repositorio>/automated-security-fixes`: se espera `enabled` verdadero y `paused` falso (actualizaciones de seguridad). Un 404 significa que no están activadas.
   - `gh api repos/<propietario>/<repositorio>/dependabot/alerts --jq 'length'`: alertas abiertas, para anotar la cifra.
   - La documentación de la API REST no ofrece una consulta para los errores de configuración ni para la espera de 7 días de las actualizaciones de versiones: se ven en la pestaña de Dependabot del grafo de dependencias, y la espera está en `.github/dependabot.yml`. Se anota qué se miró en la interfaz.

## Pasada del historial
Cada trimestre y tras actualizar el analizador. Solo ve las referencias del clon local; no ve propuestas cerradas ni ramas borradas. Con las opciones de aislamiento de `tools/scan-secrets.sh`, la imagen de `sh tools/scan-secrets.sh image`, `--redact`, sin informe y `--log-opts=--all`. Se registra cuántos hallazgos hubo y qué se decidió de cada uno, sin valores. Un secreto real se rota y se anota qué y cuándo; borrarlo del historial no lo invalida.
