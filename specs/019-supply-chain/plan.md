# Plan 019 — Cadena de suministro
Spec: specs/019-supply-chain/spec.md (aprobada)

## Resumen
Spec sin pantalla ni API, en nueve tareas:
- sin código de la aplicación, sin migraciones y sin cambiar versiones de dependencias del backend ni del frontend: hoy las auditorías de producción dan 0 (pip-audit 2.10.1 y `npm audit --omit=dev`), así que no hay subidas previstas;
- herramientas nuevas, aprobadas en D-8: pip-audit 2.10.1 con su propio lock con hashes, la imagen de gitleaks v8.30.1 por digest y `actions/setup-python`;
- `actionlint` (y `zizmor`, si se usa) solo en el entorno desechable, fuera del repositorio;
- AGENTS.md no se toca: la guía de procedimientos es `docs/supply-chain.md`, nueva.

El plan se apoya en estas ideas:
- **Tres scripts POSIX en `tools/`** que la integración continua y el equipo ejecutan igual (reproducibilidad): `check-pins.sh` (RF-4), `scan-secrets.sh` (RF-10 a RF-12) y `audit-python.sh` (RF-5, RF-7 y RF-8). La CI solo los llama.
- **Todo lo externo, fijado.** Imágenes por digest del índice con la etiqueta delante, y acciones por SHA de commit con la versión en un comentario. `pin-check` lo comprueba en cada ejecución.
- **Seis trabajos independientes**, sin `needs` y sin `name:`, con `permissions: {}` a nivel de flujo y `contents: read` en cada trabajo: `backend-quality`, `frontend-quality`, `pin-check`, `python-audit`, `npm-audit` y `secret-scan`. Un test roto no oculta ninguna auditoría.
- **El analizador está aislado.** Corre con `docker run` sin red, con el repositorio y la raíz del contenedor de solo lectura, sin capacidades, sin nuevos privilegios, con el usuario del propietario, con redacción y sin informe. La misma imagen sirve para el gancho, la CI y la pasada del historial. Su única fuente es `tools/gitleaks/Dockerfile`.
- **El gancho es mínimo**: dos líneas que lanzan `sh tools/scan-secrets.sh staged`. Se activa a mano con `core.hooksPath`.
- **Excepciones**:
  - pip-audit: por identificador del aviso, con fecha de revisión y motivo;
  - gitleaks: solo por huella completa;
  - npm: ninguna.
- **Dependabot semanal** en cinco ecosistemas, con un grupo cada uno y 7 días de espera.
- **El analizador va primero (T1).** Desde T2, cada commit se analiza antes de hacerse (`staged`) y después (`range origin/dev HEAD`), y el commit previo de la spec queda cubierto.
- **Verificación con ejecuciones reales y mutaciones sobre copias** fuera del repositorio. Lo que solo se ve en GitHub va a una lista del responsable.

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| `tools/gitleaks/Dockerfile` | Crea (T1) | Una sola línea `FROM` con la imagen del analizador por etiqueta y digest; ancla para Dependabot | RF-1, RF-9 |
| `tools/scan-secrets.sh` | Crea (T1) | Modos `staged`, `range <base> <head>` e `image`; comprobaciones previas; `docker run` aislado | RF-10, RF-11, RF-12 |
| `.gitleaksignore` | Crea (T1) | Las huellas completas de D-4 (tres al cerrar T1, cinco desde la vuelta 2), sin comentarios ni líneas vacías | RF-12 |
| `.githooks/pre-commit` | Crea (T1) | Dos líneas, modo 100755 | RF-11 |
| `backend/Dockerfile` | Modifica (T2) | Línea 1 con digest; línea 40 con `--only-binary=:all:` | RF-1, RF-14 |
| `docker-compose.yml` | Modifica (T2) | Línea 3 con digest | RF-1 |
| `backend/requirements.in` y `backend/requirements-dev.in` | Modifica (T2) | Línea 1: la imagen de regeneración con digest. Los locks no cambian | RF-1 |
| `.github/workflows/ci.yml` | Modifica (T3 a T7) | SHA y permisos por trabajo (T3); `pin-check` (T4); `python-audit` (T5); `npm-audit` y salida del paso `Audit` de `frontend-quality` (T6); `secret-scan` (T7) | RF-3 a RF-7, RF-10 |
| `tools/check-pins.sh` | Crea (T4) | Fallo ante acción, imagen o receta de regeneración sin fijar, o configuración propia del analizador | RF-1, RF-3, RF-4 |
| `tools/pip-audit/requirements.in` y `tools/pip-audit/requirements.txt` | Crea (T5) | `pip-audit==2.10.1` y su lock con hashes (pip-tools 7.6.1 y Python 3.13) | RF-5 |
| `tools/pip-audit/exceptions.txt` | Crea (T5) | Excepciones `ID\|AAAA-MM-DD\|motivo`; nace sin entradas | RF-8 |
| `tools/audit-python.sh` | Crea (T5) | Producción bloquea; desarrollo informa; valida las excepciones | RF-5, RF-7, RF-8 |
| `docs/architecture.md` | Modifica (T6, T9) | La línea de «Puertas de CI» deja de atribuir `npm audit` a `frontend-quality` (T6); remite a la guía (T9) | RF-6, RF-15 |
| `.github/dependabot.yml` | Crea (T8) | Cinco entradas, una por ecosistema | RF-9 |
| `docs/supply-chain.md` | Crea (T9) | Guía de procedimientos | RF-2, RF-15 |
| `docs/security.md` | Modifica (T9) | «Proceso», «Cadena de suministro» y «Cadencia»; riesgo de los complementos del arnés | RF-15 |
| `specs/019-supply-chain/validation.md` | Crea (al cerrar) | Evidencia por RF, mutaciones y pasada del historial | Todos |

No se tocan:
- AGENTS.md;
- el código del backend y del frontend;
- `backend/requirements*.txt` y `frontend/package*.json`;
- `.env.example`;
- `frontend/.npmrc`.

Si una tarea necesita otro fichero, se para y se avisa.

## Modelo de datos y migraciones
Ninguno. No hay `makemigrations` ni `migrate`.

## Contrato de API
No aplica: la spec no toca endpoints. El «contrato» de esta spec es el de la integración continua, descrito en «Lógica».

## Lógica
### Referencias fijadas
| Pieza | Versión legible | Referencia inmutable | Dónde |
|---|---|---|---|
| actions/checkout | v7.0.1 | 3d3c42e5aac5ba805825da76410c181273ba90b1 | ci.yml, seis trabajos |
| actions/setup-node | v7.2.0 | 8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce | ci.yml, frontend-quality |
| actions/setup-python | v7.1.0 | 6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 | ci.yml, python-audit |
| python | 3.13-slim-trixie | sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 | backend/Dockerfile:1 y línea 1 de los dos .in del backend |
| postgis/postgis | 18-3.6 | sha256:4a43e3c3e5d55b9208240fc71db543b79c638766280c625a425bd0a2390989c4 | docker-compose.yml:3 |
| ghcr.io/gitleaks/gitleaks | v8.30.1 | sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f | tools/gitleaks/Dockerfile:1 |

Formas:
- acción: `uses: <propietario>/<repo>@<40 hex> # vX.Y.Z`;
- imagen: `<nombre>:<etiqueta>@sha256:<64 hex>`;
- `FROM runtime AS dev` es una etapa interna y no se fija.

### `tools/check-pins.sh <raíz>` (T4)
- Recorre, bajo `<raíz>` y fuera de `.git` y `node_modules`:
  - `.github/workflows/*.yml` y `*.yaml`;
  - los ficheros `Dockerfile` y `Dockerfile.*`;
  - `docker-compose*.yml`, `compose*.yml` y `compose*.yaml`;
  - `backend/requirements*.in` y `tools/pip-audit/requirements.in`.
- Reglas:
  - cada línea `uses:` debe tener la forma de acción con SHA de 40 hex y comentario `# v…`; cualquier otra forma (etiqueta, rama, `docker://`, ruta local) falla;
  - cada línea `image:` (Compose o flujo) debe llevar `@sha256:` seguido de 64 hex;
  - cada `FROM` (con o sin `--platform=`) debe llevar digest, salvo que nombre una etapa declarada antes con `AS <nombre>` en el mismo fichero, o `scratch`;
  - la línea 1 de cada `.in` vigilado debe contener `docker run` y una imagen con `@sha256:` seguido de 64 hex;
  - falla si existe `.gitleaks.toml` o `.gitleaks.yml` en cualquier lugar de la raíz.
- Falla cerrado si no encuentra ningún flujo, ningún Dockerfile o ningún Compose (una raíz equivocada no puede dar verde).
- Salida: una línea `fichero:línea: motivo` por infracción y salida 1. En verde, una línea con cuántas referencias comprobó.

### `tools/scan-secrets.sh staged | range <base> <head> | image` (T1)
1. La raíz sale de `git rev-parse --show-toplevel`; fuera de un repositorio, falla.
2. Lee la imagen de `tools/gitleaks/Dockerfile`. Si hay más o menos de una línea `FROM <nombre>:<etiqueta>@sha256:<64 hex>`, falla. El modo `image` la imprime y termina; la CI la usa para el `docker pull`.
3. Comprobaciones previas, cada una con un mensaje de una línea:
   - en la raíz existe `.gitleaks.toml` o `.gitleaks.yml`: falla (N-1);
   - falta `.gitleaksignore`, o tiene una línea que no es `^[0-9a-f]{40}:[^:]+:[a-z0-9-]+:[0-9]+$`: falla (N-1). No admite líneas vacías, comentarios ni huellas sin commit;
   - `.git` no es un directorio (worktree): falla (P-4);
   - `docker info` no responde: «Docker no responde: arráncalo y repite el commit (no uses --no-verify).»;
   - `docker image inspect <imagen>` falla: «Falta la imagen del analizador: ejecuta docker pull <imagen>.».
4. Modo `range`:
   - `base` y `head` solo admiten `[A-Za-z0-9._/-]` y no empiezan por `-` (P-3);
   - `n=$(git rev-list --count base..head)`; si no resuelve o da 0, falla;
   - imprime «Commits analizados: n».
5. Ejecuta:
   ```
   docker run --rm --pull never --network none --read-only --tmpfs /tmp --cap-drop ALL \
     --security-opt no-new-privileges --user "$(id -u):$(id -g)" -v "<raíz>:/repo:ro" <imagen> \
     git --redact --no-banner --no-color --ignore-gitleaks-allow \
     --gitleaks-ignore-path /repo/.gitleaksignore <modo> /repo
   ```
   - `<modo>` es `--staged --pre-commit` en `staged` y `--log-opts=<base>..<head>` en `range`;
   - sin `--report-path`: no se escribe ningún informe;
   - cualquier salida distinta de 0 se propaga.

### `.githooks/pre-commit` (T1)
```
#!/bin/sh
exec sh tools/scan-secrets.sh staged
```
- Modo 100755 en el índice.
- Se activa con `git config core.hooksPath .githooks`, documentado y no automático.

### `tools/audit-python.sh <raíz>` (T5)
1. `AUDIT_TODAY` es obligatorio (la hora entra como parámetro):
   - con forma `AAAA-MM-DD`;
   - `date -u -d "$AUDIT_TODAY" +%F` debe devolverla igual (GNU date, dependencia declarada);
   - si falta o es inválido, falla.
2. Si `pip-audit` no está en el `PATH`, falla.
3. Lee `tools/pip-audit/exceptions.txt`, que debe existir.
   - Se ignoran las líneas vacías y las que empiezan por `#`.
   - Cada una de las demás debe tener tres campos separados por `|`:
     - ID con `^[A-Z]+-[A-Za-z0-9-]+$` (PYSEC, GHSA o CVE);
     - una fecha válida;
     - un motivo no vacío.
   - Si una línea no cumple esa forma, o si la fecha es anterior a `AUDIT_TODAY` (vencida; la fecha es el último día válido), falla y nombra el ID.
   - Cada excepción válida se pasa como `--ignore-vuln <ID>`.
4. Producción (bloquea): `pip-audit --require-hashes --disable-pip --strict --progress-spinner off -r <raíz>/backend/requirements.txt <ignorados>`. Cualquier salida distinta de 0 se propaga (RF-5 y RF-7).
5. Desarrollo (informa): la misma orden, sobre `requirements-dev.txt` y sin ignorados.
   - Si sale distinto de 0, imprime «Avisos o auditoría incompleta en las dependencias de desarrollo: se informa y no bloquea.».
   - El script sigue con salida 0.

### Integración continua (T3 a T7)
Todos los trabajos comparten esto:
- `runs-on: ubuntu-latest`;
- `permissions: contents: read` (y `permissions: {}` en la raíz del flujo);
- checkout por SHA con `persist-credentials: false`;
- `timeout-minutes`;
- sin `needs` ni `name:`.

| Trabajo | Pasos | Notas |
|---|---|---|
| backend-quality | Igual que hoy | Solo cambian el checkout y los permisos |
| frontend-quality | Igual, sin `Audit` | setup-node por SHA |
| pin-check | `Check pins`: `sh tools/check-pins.sh .` | 5 min |
| python-audit | `Setup Python` (3.13, sin caché); `Install auditor`: `python -m pip install --require-hashes [--only-binary=:all: si P-2] -r tools/pip-audit/requirements.txt`; `Audit`: `AUDIT_TODAY="$(date -u +%F)" sh tools/audit-python.sh .` | `PIP_DISABLE_PIP_VERSION_CHECK=1` |
| npm-audit | `Audit production`: `npm audit --omit=dev`; `Audit development`: `npm audit` con `continue-on-error: true` | `working-directory: frontend`; sin setup-node ni instalación (D-15) |
| secret-scan | checkout con `fetch-depth: 0`; `Pull analyzer`: `docker pull "$(sh tools/scan-secrets.sh image)"`; `Scan` | El rango llega por `env:` |

Paso `Scan`, sin `${{ }}` dentro de `run:`:
```yaml
env:
  EVENT_NAME: ${{ github.event_name }}
  REF_NAME: ${{ github.ref_name }}
  PR_BASE: ${{ github.event.pull_request.base.sha }}
  PR_HEAD: ${{ github.event.pull_request.head.sha }}
  PUSH_BEFORE: ${{ github.event.before }}
  PUSH_HEAD: ${{ github.sha }}
run: |
  case "$EVENT_NAME" in
    pull_request) base="$PR_BASE"; head="$PR_HEAD" ;;
    push)
      head="$PUSH_HEAD"
      if [ "$REF_NAME" = dev ]; then base="$PUSH_BEFORE"; else base=origin/dev; fi ;;
    *) echo "Evento no previsto: $EVENT_NAME"; exit 1 ;;
  esac
  sh tools/scan-secrets.sh range "$base" "$head"
```

### Dependabot (T8)
- `version: 2`, con cinco entradas:
  - `pip`, con `directories: ["/backend", "/tools/pip-audit"]`;
  - `npm`, en `/frontend`;
  - `docker`, con `directories: ["/backend", "/tools/gitleaks"]`;
  - `docker-compose`, en `/`;
  - `github-actions`, en `/`.
- Cada entrada lleva:
  - `schedule: interval: weekly`;
  - `cooldown: default-days: 7`;
  - un grupo con `patterns: ["*"]`.
- Sin `target-branch`: sigue la rama por defecto (`dev`), como dice el caso límite de la spec.
- Un comentario en castellano explica la espera.

### Documentación (T9)
`docs/supply-chain.md`:
- qué está fijado y dónde (la tabla de arriba);
- **actualizar un digest**:
  - a mano: digest del índice, no de una arquitectura;
  - desde una propuesta: que la imagen nueva se construye en la CI y que se han leído sus notas;
  - copiar el digest de Python del Dockerfile a la línea 1 de los `.in`, porque Dependabot no lo hace;
- **actualizar un SHA**: a mano, con `git ls-remote` de la etiqueta oficial (la línea `^{}` si es anotada) y el comentario de versión; desde una propuesta;
- **gancho**:
  - activarlo en un clon nuevo (`core.hooksPath` y un `docker pull` único de la imagen);
  - no saltarlo con `--no-verify`;
  - no funciona en worktrees;
  - revisar el diff de los controles antes de cambiar a una rama ajena;
- **excepciones**:
  - pip-audit: formato, fecha y vencimiento;
  - gitleaks: solo por huella completa, con la tabla de las huellas y su motivo;
  - npm: no admite excepciones;
- **regenerar los locks**: los del backend y el del auditor;
- **ajustes del repositorio remoto** (RF-2) y sus consultas de solo lectura;
- **pasada del historial**: trimestral, con su orden;
- **lista de controles** y cómo se revisan.

`docs/security.md`:
- «Proceso»: el alcance de una revisión de seguridad se declara, y la revisión automática solo ve el diff;
- «Cadena de suministro»: qué está hecho y qué falta;
- «Cadencia»: propuestas semanales y pasada del historial trimestral;
- riesgo de los servidores MCP y complementos del arnés sin fijar ni auditar, que se lleva a la spec del arnés.

## Interfaz
No aplica: la spec no cambia la interfaz.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| D-P1 Orden de las tareas | a) el analizador primero; b) fijación, auditorías y después secretos | a | b: cinco commits y el de la spec entrarían sin analizar, y un hallazgo en ellos obligaría a reescribir el historial | T1 es la tarea más larga |
| D-P2 Lenguaje de los scripts | a) POSIX sh, sin bashismos; b) bash; c) Python | a | b: el gancho y la CI los lanzan con `sh`. c: un intérprete y su versión en el equipo para un gancho | Validar fechas con GNU date (Linux en el equipo y en el ejecutor) |
| D-P3 Dónde vive la lógica | a) scripts en `tools/` que la CI llama; b) pasos en línea en `ci.yml`; c) un framework de ganchos | a | b: dos copias, local y CI, contra la reproducibilidad. c: una dependencia nueva que descarga ganchos de terceros | Los scripts son controles que viajan en el cambio (Riesgos) |
| D-P4 Analizador en la CI | a) la imagen por digest con `docker run`; b) la acción oficial de gitleaks; c) un binario descargado | a | b: otra acción de terceros, con licencia para organizaciones. c: un binario sin referencia inmutable ni aislamiento | Un `docker pull` por ejecución |
| D-P5 Fuente de la imagen del analizador | a) Dockerfile de una línea leído por el modo `image`; b) una variable en `ci.yml` y otra en el script | a | b: dos copias que Dependabot no actualiza a la vez | Un Dockerfile que nunca se construye |
| D-P6 Auditor de Python | a) lock propio con hashes y setup-python 3.13; b) dentro de la imagen del backend; c) la acción de pypa | a | b: construir la imagen en el trabajo y mezclar el auditor con el producto. c: otra acción | Un directorio pip más para Dependabot |
| D-P7 Fecha de las excepciones | a) `AUDIT_TODAY` obligatorio; b) `date` dentro del script | a | b: la hora no entraría como parámetro (constitución, punto 3) y no se podría probar el vencimiento sin esperar | En local hay que pasarla |
| D-P8 Auditoría de desarrollo | a) en el mismo script, informa y sale con 0; b) un paso aparte con `continue-on-error` | a | b: dos órdenes de pip-audit que pueden divergir | La salida no distingue un aviso de un fallo de red en desarrollo (no bloquea, por D-1) |
| D-P9 Descubrimiento en `pin-check` | a) búsqueda por patrones, y falla si no encuentra nada; b) lista fija de ficheros | a | b: un Dockerfile o un flujo nuevo quedaría sin vigilar | Otro tipo de fichero exige un patrón nuevo |
| D-P10 Coherencia del digest de Python | a) `pin-check` solo exige que haya digest, y la guía manda copiarlo a los `.in`; b) `pin-check` exige igualdad | a | b: cada propuesta del ecosistema docker nacería en rojo | Puede quedar en los `.in` un digest anterior: inmutable, pero desfasado |
| D-P11 Pasada del historial | a) la orden escrita en la guía, con las opciones del script; b) un cuarto modo `history` en el script | a (el diseño fija tres modos) | b: ampliar la interfaz del script sin que lo pida el diseño | Las opciones de aislamiento quedan en dos sitios. Se comparan al repetirla. Si el responsable prefiere b, es un cambio pequeño |
| D-P12 Sin pytest ni vitest | a) ejecuciones reales y mutaciones sobre copias; b) tests de shell con un framework | a | b: una dependencia nueva para probar shell. No cambia código de la aplicación | Las mutaciones se repiten a mano |

**Lo que el diseño no fijaba** (N-1 a N-3 y P-1 a P-4 aprobadas por la preaprobación de la spec, D-7: la opción más segura que no añade servicios ni cuentas):
- **N-1 (necesario para RF-12).** `scan-secrets.sh` se niega a analizar si hay configuración propia o una línea de `.gitleaksignore` que no sea huella completa. El criterio de RF-12 se prueba en un repositorio de usar y tirar solo con el script, sin `pin-check`. Si gitleaks carga solo la configuración de la raíz, o aplica una huella sin commit a cualquier commit de ese fichero, regla y línea, el secreto quedaría oculto. Coste: la regla de la configuración está en dos sitios (script y `pin-check`).
- **N-2 (necesario para RF-12).** El motivo de cada huella va en la guía y en la validación, no en un comentario de `.gitleaksignore`. El fichero solo lleva huellas completas y la validación del script es estricta.
- **N-3 (necesario para RF-9).** Una entrada por ecosistema con `directories`, para tener un solo grupo por ecosistema; con una entrada por directorio habría siete entradas y dos grupos en pip y en docker. Además, sin `target-branch`, por el caso límite de la spec.
- **P-1 (propuesta).** La línea 1 de `tools/pip-audit/requirements.in` lleva la receta de regeneración con la misma imagen de Python fijada, y `pin-check` vigila también ese `.in`. Evita que una receta sin fijar entre más adelante. Coste: en esta sesión el lock se genera en el entorno desechable con la misma versión de Python y de pip-tools, no con la receta.
- **P-2 (propuesta).** Instalar el auditor con `--only-binary=:all:`. Evita compilar desde fuente en el ejecutor. Si la resolución en seco de T5 lo rechaza, se queda sin él y se anota.
- **P-3 (propuesta).** El rango no admite argumentos que empiecen por `-`. Evita que un valor como `--all` amplíe el análisis o inyecte opciones en git.
- **P-4 (propuesta).** Un worktree se rechaza con un mensaje de una línea. Sin él, git falla dentro del contenedor con un error confuso, porque `.git` apunta a una ruta del equipo que no está montada. Alternativa descartada: montar el directorio común de git en su ruta del equipo, que amplía lo que ve el analizador.

## Blast radius
- `ci.yml` se reescribe en cinco tareas:
  - `frontend-quality` pierde el paso `Audit`;
  - todos los trabajos cambian sus permisos y su checkout;
  - la concurrencia y los disparadores no cambian.
- `docker-compose.yml` y `backend/Dockerfile` cambian su referencia.
  - El stack que está corriendo no cambia.
  - El próximo `docker compose up` o `build`, que se preguntan antes, puede descargar las imágenes fijadas y recrear los contenedores. El volumen de la BD se conserva.
- Ningún test lee estos ficheros: `grep` sobre `backend/**/*.py` y `frontend/src/**/*.ts` no encuentra `Dockerfile`, `docker-compose`, `requirements` ni `ci.yml`. Las suites no deberían cambiar.
- `docs/architecture.md:291` quedaría falso tras T6; se corrige en T6.
- Ramas pendientes de PR (020, 024, 026, 027 y 028): en `pull_request`, el flujo sale del commit de merge con `dev`, así que heredan los trabajos nuevos si `ci.yml` no tiene conflictos. Ninguna lo toca según sus planes.

## Riesgos
| Riesgo | Mitigación |
|---|---|
| **Orden de tareas frente a GitHub.** Los trabajos no pueden ser obligatorios por nombre hasta que existan: un ajuste prematuro deja bloqueadas las propuestas que no los ejecutan | Los ajustes de RF-2 los hace el responsable después del merge de esta spec, cuando `dev` ya ha ejecutado los seis trabajos en verde. Las comprobaciones se marcan con origen GitHub Actions |
| El analizador marca líneas de los propios documentos o del flujo, que tienen muchos hex de 40 y de 64 caracteres | Regla de redacción: ningún hex de 10 caracteres o más en la misma línea que key, token, secret o «secreto», credential, creds, auth, access, password, passwd o api, también dentro de otra palabra (ojo con `persist-credentials`). Desde T1: `staged` antes de cada commit y `range origin/dev HEAD` después. Si salta, se reescribe la línea; nunca se añade una huella sin el responsable |
| El commit de la spec se hace antes del analizador | `range origin/dev HEAD` en T1 lo cubre. Si hay un hallazgo, se para: reescribir el historial o añadir una huella lo decide el responsable |
| La imagen del analizador no está descargada en el equipo (`--pull never`) | Se comprueba con `docker image inspect` antes de T1. Si falta, un `docker pull` único que ordena el responsable |
| La imagen del analizador no trae `sh` y la prueba de aislamiento no se puede hacer | Requisito previo de T1: si no lo trae, se para y se consulta. No se inventa otra orden de Docker |
| El digest de postgis no coincide con la imagen local | El próximo `up`, que se pregunta antes, descarga y recrea el contenedor de la BD; el volumen se conserva |
| La construcción con los digests y con `--only-binary` en la etapa de desarrollo no se prueba en local (sin `docker build`) | Resolución en seco de las ruedas en T2 y construcción real en GitHub (lista del responsable) |
| Dependabot no actualiza la receta de los `.in` | La guía manda copiar el digest del Dockerfile en la propia propuesta (D-P10) |
| Dependabot propone etiquetas mayores (Python 3.14, PostGIS 19) | Las decide el revisor; las reglas `ignore` quedan fuera de alcance |
| `engine-strict=true` y el npm del ejecutor sin setup-node | Afirmación por verificar; si `npm audit` aplica `engines`, se ve en la primera ejecución en GitHub y se para |
| Worktrees con el gancho activo (las sesiones en segundo plano los usan) | P-4: mensaje de una línea; la guía lo dice. El gancho se activa solo en el checkout principal |
| El control viaja en el cambio: la CI de una propuesta ejecuta los scripts de su cabeza | Comprobaciones obligatorias por nombre, revisión explícita de `tools/`, `.githooks/`, `.gitleaksignore`, `exceptions.txt`, `ci.yml` y `dependabot.yml` (lista en la guía) |
| Una rama sin commits propios da rango vacío y `secret-scan` sale en rojo | Es el comportamiento pedido (RF-10); la guía lo explica |
| La pasada del historial da los dos falsos positivos de D-4, que no están en la lista | Se registran como falsos positivos sin valor. No afectan a los rangos de la CI, que no incluyen esos commits |
| Una excepción de pip-audit que ya no corresponde a ningún aviso sigue hasta su fecha | Aceptado: la fecha de revisión la acota |
| La orden de la pasada duplica las opciones del script (D-P11) | La guía remite al script y, al repetirla, se comparan las opciones |
| T1 es la tarea más larga (script, gancho, huellas y doce mutaciones) | Si pasa de 30 min, se para y se avisa antes de partirla |

## Estrategia de verificación
No hay tests de pytest ni de vitest: no cambia código de la aplicación (D-P12). Cada RF se comprueba con una ejecución real y con mutaciones. Las suites del backend y del frontend se ejecutan en T2 y al cerrar (constitución, punto 4).

**Entorno desechable.** Un directorio fuera del repositorio, con:
- un venv de Python 3.13 con pip-audit instalado desde `tools/pip-audit/requirements.txt` y pip-tools 7.6.1;
- `actionlint`;
- el npm del equipo.

Solo se ejecuta `docker run` del analizador. No hay `docker build` ni `docker compose`, salvo `exec` de las suites.

**Procedimiento de cada mutación:**
1. `sha256sum` de los originales del repositorio;
2. copia en `<tmp>/copia-NN`;
3. `sha256sum` de la copia;
4. mutación;
5. `sha256sum` de la copia mutada;
6. ejecución;
7. registro de la línea de salida que prueba la causa: identificador del aviso, `fichero:línea` o mensaje;
8. borrado de la copia;
9. `sha256sum` de los originales, iguales a los del paso 1.

Una mutación cada vez. Un fallo por otra causa no cuenta: por ejemplo, un hash mal formado cuando se buscaba un aviso. Los valores de los secretos sintéticos nunca se escriben en el repositorio ni en la validación.

### Por RF
| RF | Comando en verde | Mutaciones |
|---|---|---|
| RF-1 | `sh tools/check-pins.sh .` sale con 0. `grep -c '@sha256:'` da 1 en `backend/Dockerfile`, `docker-compose.yml`, los dos `.in` del backend y `tools/gitleaks/Dockerfile` y el `.in` del auditor | M19 a M22. Construcción: en GitHub |
| RF-2 | Consultas de solo lectura (lista del responsable) | El envío directo a `dev` se rechaza (lo hace el responsable) |
| RF-3 | `actionlint .github/workflows/ci.yml` sin hallazgos. `git ls-remote https://github.com/<acción> "refs/tags/vX.Y.Z*"`: la línea `^{}` (o la única, si la etiqueta es ligera) coincide con cada SHA. `permissions: {}` en la raíz. Hay tantos trabajos como `contents: read` (seis). Todas las `uses:` con SHA y comentario | M15, M16 y M17. `zizmor` opcional |
| RF-4 | `check-pins` sale con 0 en el repositorio. `ci.yml` sin `needs:` | M16 a M24. Independencia: en GitHub |
| RF-5 | `AUDIT_TODAY=<hoy> sh tools/audit-python.sh .` sale con 0 y dice «No known vulnerabilities found» en producción | M25 y M26 |
| RF-6 | En `frontend/`, `npm audit --omit=dev` sale con 0, y `npm audit` completo informa. En `ci.yml`, `npm-audit` sin `needs` y `frontend-quality` sin `Audit` | M33 y M34. Independencia: en GitHub |
| RF-7 | — | M27, M28, M29 y M35 |
| RF-8 | `exceptions.txt` sin entradas sale con 0. Control positivo: una excepción válida del aviso de M25, con fecha igual a hoy y con fecha posterior, sale con 0 y lo lista como ignorado | M30, M31 y M32 |
| RF-9 | En `dependabot.yml`, `grep -c` da 5 en `package-ecosystem`, en `interval: weekly` y en `default-days: 7`, y hay un grupo por entrada. Se contrasta con la documentación de Dependabot (Context7) | GitHub: activo, sin errores de configuración y una propuesta por ecosistema |
| RF-10 | Repositorio de usar y tirar (`<tmp>/desechable`, con copias de `tools/scan-secrets.sh`, `tools/gitleaks/Dockerfile`, `.githooks/` y un `.gitleaksignore` con una huella completa inventada): un rango limpio sale con 0 e imprime «Commits analizados: n» con el n esperado | M1 a M4. El flujo real: repositorio privado desechable (lista del responsable) |
| RF-11 | En el repositorio de usar y tirar, con `core.hooksPath`:<br>- un commit limpio se acepta;<br>- un secreto solo en el árbol de trabajo, no en el índice, se acepta;<br>- `git ls-files -s .githooks/pre-commit` da 100755 en el repositorio real.<br>Tras las pruebas, `git status --porcelain` no muestra ficheros nuevos y `grep -rF` del valor solo lo encuentra en el fichero de la prueba | M5 a M9 |
| RF-12 | `.gitleaksignore` del repositorio solo con huellas completas. Control positivo: la huella completa del hallazgo sintético hace pasar ese rango | M10, M11 y M12 |
| RF-13 | Al cerrar: la pasada sobre el historial local, registrada con huella, regla, fichero y decisión de cada hallazgo, sin valores. Se espera la cifra de D-4: ningún hallazgo tras las cinco huellas ignoradas | — |
| RF-14 | `grep -n 'only-binary=:all:' backend/Dockerfile` da las líneas 25 y 40. En el entorno desechable, `pip install --dry-run --only-binary=:all: --require-hashes -r backend/requirements-dev.txt` sale con 0 (si no hay Python 3.13, `pip download --only-binary=:all: --python-version 3.13 --platform manylinux_2_17_x86_64 --require-hashes`) | M13 y M14 |
| RF-15 | `git grep -n` sobre `docs/supply-chain.md` y `docs/security.md` encuentra:<br>- `core.hooksPath`;<br>- `--no-verify`;<br>- `exceptions.txt`;<br>- `.gitleaksignore`;<br>- `ls-remote`;<br>- «digest del índice»;<br>- «notas»;<br>- `fork-pr` o «aprobación»;<br>- «trimestre»;<br>- «solo ve el diff»;<br>- «arnés»;<br>- «hecho» y «falta» en «Cadena de suministro» | — |

### Mutaciones
| # | Mutación (sobre copia) | Debe | RF | Tarea |
|---|---|---|---|---|
| M1 | Un rango con el secreto sintético | ≠ 0 con el hallazgo redactado; el valor no aparece en la salida (`grep -cF`) | RF-10 | T1 |
| M2 | Rango vacío (`range HEAD HEAD`) | ≠ 0, «0 commits» | RF-10 | T1 |
| M3 | Base de 40 hex inexistente | ≠ 0, rango no resoluble | RF-10 | T1 |
| M4 | `range --all HEAD` | ≠ 0 sin llamar a git (P-3; sin P-3, se anota qué hace) | RF-10 | T1 |
| M5 | Commit con el secreto en el índice | Rechazado, sin el valor en la salida | RF-11 | T1 |
| M6 | Secreto en el índice y árbol de trabajo sin él | Rechazado | RF-11 | T1 |
| M7 | `DOCKER_HOST` hacia un socket inexistente | Rechazado con una línea (`wc -l` = 1) | RF-11 | T1 |
| M8 | Copia del Dockerfile del analizador con un digest no descargado | Rechazado con una línea que nombra el `docker pull` | RF-11 | T1 |
| M9 | Las opciones del script con `--entrypoint sh`: salida a la red, escritura en `/repo` y escritura en `/` | Las tres fallan; escribir en `/tmp` funciona | RF-11 | T1 |
| M10 | `.gitleaksignore` con una huella sin commit (`fichero:regla:línea`) que cubre el hallazgo sintético | El script se niega, nombrando la línea | RF-12 | T1 |
| M11 | Marca `gitleaks:allow` en la línea del secreto | ≠ 0: se detecta igual | RF-12 | T1 |
| M12 | `.gitleaks.toml` con una lista blanca de rutas | El script se niega | RF-12 | T1 |
| M13 | `requirements.txt` sin los `--hash` de un paquete | `pip install --dry-run --require-hashes` ≠ 0 con «Hashes are required» | RF-14 | T2 |
| M14 | `package.json` con una versión cambiada sin tocar el lock | `npm ci --ignore-scripts` ≠ 0 con el mensaje de desincronización | RF-14 | T2 |
| M15 | Un trabajo sin `permissions` | Recuento de trabajos ≠ recuento de `contents: read` | RF-3 | T3 |
| M16 | `uses: actions/checkout@v7` | `pin-check` ≠ 0, `ci.yml:<línea>` | RF-3, RF-4 | T4 |
| M17 | SHA sin comentario de versión | Ídem | RF-3, RF-4 | T4 |
| M18 | SHA de 39 hex | Ídem | RF-4 | T4 |
| M19 | `backend/Dockerfile:1` sin digest | `Dockerfile:1`; `FROM runtime AS dev` no se marca | RF-1, RF-4 | T4 |
| M20 | `docker-compose.yml:3` sin digest | `docker-compose.yml:3` | RF-1, RF-4 | T4 |
| M21 | Línea 1 de cada `.in` vigilado sin digest, una cada vez | `<fichero>:1` | RF-1, RF-4 | T4 |
| M22 | Digest de 63 hex en el Dockerfile del analizador | `tools/gitleaks/Dockerfile:1` | RF-1, RF-4 | T4 |
| M23 | `.gitleaks.toml` vacío; después `.gitleaks.yml` | ≠ 0, con el fichero nombrado | RF-4 | T4 |
| M24 | Raíz sin flujos, Dockerfiles ni Compose | ≠ 0: «no hay nada que comprobar» | RF-4 | T4 |
| M25 | Lock de producción con una versión antigua con aviso (p. ej. Django 4.2.0) y un hash bien formado de 64 hex | ≠ 0 nombrando el identificador del aviso | RF-5 | T5 |
| M26 | Lock de desarrollo con una versión antigua con aviso | 0, con el aviso y la línea «se informa y no bloquea» | RF-5 | T5 |
| M27 | `HTTPS_PROXY=http://127.0.0.1:9` | ≠ 0, con el error de conexión | RF-7 | T5 |
| M28 | Lock de producción ausente; después, una línea sin hash | ≠ 0, con el mensaje de cada causa | RF-7 | T5 |
| M29 | `pip-audit` fuera del `PATH` | ≠ 0, «no se encuentra pip-audit» | RF-7 | T5 |
| M30 | Excepción con el día anterior a `AUDIT_TODAY` | ≠ 0, «vencida» con el ID | RF-8 | T5 |
| M31 | Excepción con dos campos; con fecha 2026-02-30; con el motivo vacío (una cada vez) | ≠ 0, «mal formada» con la línea | RF-8 | T5 |
| M32 | `AUDIT_TODAY` ausente; después `11-12-2026` | ≠ 0 | RF-8 | T5 |
| M33 | Dependencia de producción con aviso (lock con `npm install --package-lock-only --ignore-scripts` en la copia) | `npm audit --omit=dev` ≠ 0 nombrando el paquete y el aviso | RF-6 | T6 |
| M34 | La misma como dependencia de desarrollo | `--omit=dev` da 0; `npm audit` la muestra | RF-6 | T6 |
| M35 | Proxy inexistente para npm | ≠ 0, con el error de red | RF-7 | T6 |

### Lista del responsable en GitHub (tras el envío, un paso por línea)
1. La PR de la rama hacia `dev`: los seis trabajos en verde (enlace a la ejecución).
2. `backend-quality` construye con los digests y con `--only-binary=:all:` en la etapa de desarrollo.
3. `secret-scan`, en el push de la rama, imprime «Commits analizados: n» con los commits de la rama; en la PR, el rango base..cabeza.
4. Rama desechable con un test roto y una PR hacia `dev` que no se integra: `frontend-quality` en rojo y los otros cinco ejecutados. Después se cierra y se borra.
5. Repositorio privado desechable: un commit con un secreto sintético deja `secret-scan` en rojo sin el valor en el log. Después se borra.
6. Tras el merge, regla de `dev`:
   - propuesta obligatoria;
   - sin empujes forzados ni borrado;
   - sin excepción para administradores;
   - `backend-quality`, `frontend-quality`, `python-audit`, `npm-audit`, `pin-check` y `secret-scan` obligatorias, con origen GitHub Actions.
7. Aprobación obligatoria de los flujos de las propuestas de copias ajenas.
8. Bloqueo de envíos con secretos (protección de envío).
9. Consultas de solo lectura, con salida anotada sin datos personales:
   - `gh api repos/<propietario>/<repositorio>`: rama por defecto y `security_and_analysis`;
   - las reglas o la protección de `dev`;
   - el ajuste de aprobación de copias ajenas;
   - las alertas de Dependabot.
10. Un empuje directo a `dev` se rechaza.
11. Dependabot activo, sin errores de configuración, con la espera visible en cada ecosistema y una propuesta de cada uno cuando la haya.

### Al cerrar (no son tareas)
- **Pasada del historial (RF-13).** Con las opciones de aislamiento del script, la imagen de `sh tools/scan-secrets.sh image` y `git … --gitleaks-ignore-path /repo/.gitleaksignore /repo`:
  - sin `--log-opts`, si gitleaks recorre por defecto todas las referencias; si no, con `--log-opts=--all`;
  - se anota qué forma se usó y se registra en la validación, sin valores.
- `specs/019-supply-chain/validation.md` recorre RF-1 a RF-15 con la evidencia, las mutaciones M1 a M35 (con la línea de salida de cada una) y la lista de GitHub.
- Las suites, en verde: `docker compose exec backend pytest -q`, ruff, `npx vitest run` y `npm run build`.

## Afirmaciones no verificadas
Se comprueban con Context7, con la documentación oficial o con una ejecución antes de la tarea que las usa.
- **Dependabot:**
  - con locks de pip-compile: detecta la cabecera, regenera con hashes y sin `--no-index`, que aparece en la cabecera de los locks del backend, y respeta `--allow-unsafe` si el lock del auditor lo usa;
  - `directories` en una entrada, con un solo grupo que reúne los dos directorios en una propuesta;
  - `cooldown: default-days` en los cinco ecosistemas;
  - el ecosistema `docker-compose` existe y actualiza `image:` con digest;
  - el ecosistema `docker` actualiza a la vez etiqueta y digest con etiquetas como `3.13-slim-trixie` y `18-3.6`, y no toca los comentarios de los `.in`;
  - `github-actions` mantiene el comentario de versión;
  - sin `target-branch`, las propuestas van a la rama por defecto.
- **gitleaks 8.30.1:**
  - `git --staged --pre-commit` analiza solo el índice;
  - funciona con `/repo` de solo lectura, raíz de solo lectura y `/tmp` en memoria, y sin `HOME` escribible (si no, `-e HOME=/tmp`);
  - git en el contenedor acepta el repositorio por tener el mismo UID (`safe.directory`);
  - carga solo `.gitleaks.toml` de la raíz, y quizá `.gitleaks.yml`;
  - aplica una huella sin commit como global;
  - `--redact` sin valor redacta al 100 %;
  - sale con 1 ante hallazgos;
  - `--log-opts` recibe `base..head` como un solo argumento;
  - sin `--log-opts` recorre todas las referencias;
  - la imagen trae `sh` (requisito de T1);
  - la imagen está descargada en el equipo.
- **actions/checkout v7.0.1 con `fetch-depth: 0`:**
  - en pull_request extrae el commit de merge y tiene `base.sha` y `head.sha`, también desde una copia ajena;
  - en push existe `origin/dev`;
  - `github.event.before` existe en los push a `dev`.
- **Comprobaciones obligatorias por nombre:**
  - un trabajo sin `name:` ni matriz publica su comprobación con el id del trabajo;
  - las de push y las de pull_request comparten nombre;
  - la regla admite fijar como origen GitHub Actions;
  - se pueden escribir nombres que aún no se han ejecutado.
- **npm:**
  - `npm audit` funciona sin `node_modules`, solo con el lock;
  - `engine-strict` no le afecta con el npm del ejecutor;
  - un proxy inexistente da salida distinta de 0;
  - `npm ci --dry-run` no comprueba la sincronía, así que M14 usa `npm ci` real en la copia;
  - `continue-on-error` deja el trabajo en verde.
- **pip-audit 2.10.1:**
  - `--disable-pip` no descarga nada (M25 vale con un hash inventado bien formado);
  - `--strict` falla si no puede auditar;
  - un proxy inexistente da salida distinta de 0;
  - `--ignore-vuln` se puede repetir y acepta PYSEC, GHSA y CVE;
  - un ID ignorado que no aparece no da error.
- **pip:**
  - el lock del auditor necesita o no a `pip` con hash (pip-api depende de pip; si hace falta, `--allow-unsafe` al compilar);
  - todas sus dependencias tienen rueda (P-2).
- **Equipo:** hay Python 3.13 para el entorno desechable; si no, `pip download --python-version 3.13`.
- **API de GitHub:** las rutas de solo lectura de la lista (reglas de rama, aprobación de copias ajenas y alertas de Dependabot).

## Skills que aplican
- `sdd`: flujo, plantillas, una tarea cada vez y validación.
- `django-drf`: solo su regla de los locks (con hashes, regenerados sin `--no-index` y con el diff revisado antes del commit).
- Context7 para gitleaks, Dependabot, actions/checkout, actions/setup-python, pip-audit y npm audit, antes de la tarea que los usa.

Comandos:
- en el entorno desechable: `sh tools/check-pins.sh <raíz>`, `AUDIT_TODAY=<AAAA-MM-DD> sh tools/audit-python.sh <raíz>`, `actionlint` y `npm audit`;
- en el repositorio: `sh tools/scan-secrets.sh staged` y `sh tools/scan-secrets.sh range origin/dev HEAD`;
- el stack no se levanta, para ni reinicia sin preguntar.
