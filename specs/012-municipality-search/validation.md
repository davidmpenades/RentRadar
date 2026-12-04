# Validación 012 — Búsqueda por municipio: datos y lectura pública
Spec: specs/012-municipality-search/spec.md · Plan: specs/012-municipality-search/plan.md · Tareas: specs/012-municipality-search/tasks.md
Rama: `feature/012-municipality-search`, sobre `dev`. Fecha de la validación: 04-12-2026. Las peticiones reales y la medición, sobre `59b8905`; las puertas, sobre `a8724cc`.
Sin pantalla: la comprobación en navegador se sustituye por peticiones reales de punta a punta (apartado «Petición real»).

## Commits
- Spec, plan y tareas: `3f0d45f`, `df9d86d`, `eecfa67` y `e8ecd34` (decisiones D-2, D-4 y D-11).
- T1 `133511b` refactor(core): move ip_bucket to core
- T2 `e387a6a` feat(places): add place text and searchable form rules
- T3 `f9ddaed` feat(places): add the NGMEP municipality file and its parser
- T4 `fa2e2d9` feat(places): add the municipality model
- T5 `d01582a` feat(places): add the municipality load command
- T6 `1068068` feat(places): add the municipality suggestion selector
- T7 `def1de8` feat(places): add the municipality suggestions endpoint
- T8 `e69fd6f` feat(places): keep suggestions private and cookieless
- T9 `9bd5bd8` feat(places): rate limit municipality suggestions
- Retirada de tests que pasaban sin implementación (cookie de sesión caducada en la T8): `c7bc506`.
- T10 `59b8905` feat(api): publish municipality suggestions in the contract
- Este registro `4bbd003`, la corrección de la sección «Municipios» de `docs/architecture.md` `451ae8e` y la vuelta de /sdd-validate `a8724cc` fix(api): document 405 and 429 for municipality suggestions.

## Carga en la base de datos de desarrollo
Con orden expresa del responsable en ese momento, desde la sesión principal. Antes de la carga la base de datos de desarrollo tenía 25 bienes de demostración (24 activos y 1 en pausa) y ningún municipio.
- `docker compose exec backend python manage.py load_municipalities apps/places/data/municipalities_ngmep_2026.csv`: «Municipios cargados: 8132. Nuevos: 8132. Cambian: 0. Dejan de estar: 0.»
- La misma orden, repetida: «Municipios cargados: 8132. Nuevos: 0. Cambian: 0. Dejan de estar: 0.» Es la idempotencia de RF-1.

## Huella del fichero versionado
- `sha256sum` del fichero de `backend/apps/places/data/`: `00784dfae9d601fd1d3cf2ac7e00e497e755922b260a103b6f01705041bb65a5`, 1 311 940 bytes. Es la `SHA256` y la `SIZE` de `apps/places/tests/test_data_file.py`: igual.
- `git cat-file blob HEAD:<ruta> | sha256sum`: la misma huella, así que git guarda los bytes sin convertir.
- `git ls-files -s`: 100644 para el CSV y para `ATTRIBUTION.txt`.
- `git check-attr text diff`: `text: unset` y `diff: unset` (los `-text -diff` de `.gitattributes`).
- `ATTRIBUTION.txt` contiene la línea `NGMEP CC-BY 4.0 ign.es`.
- `git grep -nIE '/hom[e]/'` y `git grep -nIiw` con el usuario del sistema: sin resultados, código 1 los dos (ninguna ruta del equipo en el repositorio).

## Petición real
Servidor de desarrollo con los 8 132 municipios cargados, ruta con barra final (`/api/v1/public/municipalities/`). Cada petición guardó código, cabeceras y cuerpo. Las cabeceras de seguridad comunes (`X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Cross-Origin-Opener-Policy`) salen en todas; no hay `Set-Cookie` ni `Vary` en ninguna.

| Petición | Código | `Cache-Control` | Resultado |
|---|---|---|---|
| `q=la zarza` (homónimo) | 200 | `private, max-age=60` | 5 resultados; los dos primeros, «La Zarza» de Badajoz (06162) y de Valladolid (47232), cada uno con su provincia |
| `q=aiara` (nombre doble) | 200 | `private, max-age=60` | 1 resultado: «Ayala/Aiara», Araba/Álava (01010) |
| `q=coruña` (artículo) | 200 | `private, max-age=60` | «Coruña del Conde» (empieza por el texto) antes que «A Coruña» (lo contiene tras el artículo): el orden de RF-4 |
| `q=zzzz` (sin resultados) | 200 | `private, max-age=60` | `{"results":[],"attribution":"Obra derivada de NGMEP CC-BY 4.0 ign.es"}` |
| `HEAD ?q=valencia` | 200 | `private, max-age=60` | sin cuerpo |
| `q=a` | 400 | `no-store` | `{"code":"invalid_parameters","params":{"q":"too_short"}}` |
| sin `q` | 400 | `no-store` | `{"code":"invalid_parameters","params":{"q":"required"}}` |
| `POST ?q=valencia` | 405 | `no-store` | `{"code":"method_not_allowed"}` |
| `GET /api/v1/public/municipalities?q=valencia` (sin barra) | 301 | ninguna | `Location: /api/v1/public/municipalities/?q=valencia`, como la lista pública |

Forma de cada 200: raíz con `results` y `attribution`; cada resultado, con `ine_code`, `name`, `province`, `latitude`, `longitude` y `area_hectares`, y sin `population`. Ejemplo, el cuerpo de `q=aiara`:
`{"results":[{"ine_code":"01010","name":"Ayala/Aiara","province":"Araba/Álava","latitude":43.07792083,"longitude":-3.042683621,"area_hectares":14098.25}],"attribution":"Obra derivada de NGMEP CC-BY 4.0 ign.es"}`

Límite superado: una serie de 125 `GET ?q=valencia` desde la misma IP:
- Las peticiones 1 a 120 de la serie: 200. La 121 y las siguientes (5 en total): 429 con `Cache-Control: no-store`, `Retry-After: 56` y el cuerpo `{"code":"throttled","retry_after":56}`.
- Las 8 peticiones de la tabla anterior ya habían caducado de la ventana de 60 s cuando empezó la serie, por eso esta cuenta desde 1.
- Justo después, `GET /api/v1/public/assets/` con una zona de Valencia: 200 con `Cache-Control: public, max-age=60`. El contador de las sugerencias no gasta el de la lista pública (RF-7).

## Rendimiento
`docker compose exec backend pytest -q --run-measurement apps/places/tests/test_measurement.py -s`, en la base de datos de test con los 8 132 municipios del fichero real, 100 peticiones por texto. Umbral del plan: mediana ≤ 20 ms y máximo ≤ 100 ms.

| Texto | Mediana | Máximo |
|---|---|---|
| `sa` | 4,66 ms | 5,57 ms |
| `valencia` | 3,09 ms | 3,26 ms |
| `zzzz` | 3,02 ms | 3,15 ms |

## RF-1 a RF-9
Los tests de cada RF están en `backend/apps/places/tests/` (y `backend/apps/core/tests/test_ip.py` para el cubo de IP).
- RF-1: `test_load_service.py` y `test_load_command.py` (recuentos, fusión, idempotencia sin escrituras, fallo a mitad que deja la tabla como estaba, claves primarias que se conservan); `test_models.py` (unicidad y CHECK). La carga real está arriba.
- RF-2: `test_parsing.py` (una condición por test, con su código y su línea; las 8 132 filas reales sin error), `test_load_command.py` (fichero malo que no cambia nada) y `test_data_file.py`.
- RF-3: `test_load_command.py`, con la red bloqueada y sin `urlopen`.
- RF-4: `test_selectors.py` (orden, máximo de 8, homónimos, nombres dobles, artículo, tildes, ñ, NFD, comodines literales), `test_rules.py` (formas buscables) y `test_suggestions_api.py`; la petición real, arriba.
- RF-5: `test_suggestions_api.py`: claves exactas de la raíz y de cada resultado, sin `population`.
- RF-6: `test_rules.py` (cada código, 64 y 65 caracteres, NFD) y `test_suggestions_api.py` (cada 400 sin el valor recibido y sin consultas).
- RF-7: `test_suggestions_throttle.py`, con reloj falso (la 121, `Retry-After`, el límite antes del 405, contador propio, X-Forwarded-For ignorado, /64, clave `unknown`) y `test_ip.py`.
- RF-8: `test_suggestions_privacy.py` (`private, max-age=60`, errores con `no-store`, sin `Set-Cookie` ni `Vary: Cookie` con cookies válidas o mal formadas, ninguna consulta a `django_session`, la misma respuesta para anónimo, usuario y staff). El caso de la cookie de sesión caducada se retiró en `c7bc506` porque pasaba sin la implementación; siguen los casos de cookies cortas, con nulos, en mayúsculas y la válida.
- RF-9: `test_suggestions_api.py` (`attribution` igual a la constante) y `test_contract.py` (el `openapi.json` versionado contiene la ruta, la cita, los límites de `q` y las respuestas 400, 405 y 429).

Las pruebas de mecanismo de las T5 a T9 se hicieron en cada tarea sobre copias, con los scripts del responsable, fuera del repositorio; aquí no se repiten.

## Puertas
Sobre `a8724cc`, el 04-12-2026, con el stack ya levantado:
- `docker compose exec backend pytest -q`: 4 569 en verde y 58 saltados.
- `ruff check .` y `ruff format --check .`: «All checks passed!» y 239 ficheros formateados.
- Control de desfase del contrato, la orden de CI (`spectacular --validate --fail-on-warn` y `diff` con `openapi.json`): sin diferencias, código 0.
- `npm run api:check`: código 0. `npx vitest run`: 1 556 tests en verde. `npm run build`: código 0, con el aviso de chunks que ya existía.
- `npx eslint src/api/schema.gen.ts`: el fichero está ignorado por la configuración; 0 errores.

## /sdd-validate
Una vuelta, con la revisión de calidad, de seguridad y de documentación hecha en la sesión principal, sin subagentes. Sin bloqueantes.
- Corregido en `a8724cc`: el contrato de la ruta no declaraba el 405 ni el 429, que la lista pública sí declara. Ahora `test_contract.py` los exige junto al 400.
- Aceptado como está: la lectura durante una recarga no tiene test (garantía de PostgreSQL, ya en la spec); el resultado de las pruebas de mecanismo de las T5 a T9 queda fuera del repositorio; la comprobación en navegador no aplica, porque la spec no tiene pantalla.
- Fuera de esta spec, para la auditoría antes de lanzar: la lista pública de la 006 no captura el límite de más de 1 000 parámetros y la `q` de la 008 acepta caracteres de formato.

## Veredicto
La spec 012 se cumple: RF-1 a RF-9 tienen test automático o una petición real registrada, el fichero versionado coincide con su huella, la carga deja 8 132 municipios y las puertas están en verde. Queda para la 026 la pantalla del buscador.
