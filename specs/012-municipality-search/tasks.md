# Tareas 012 — Búsqueda por municipio: datos y lectura pública
Plan: specs/012-municipality-search/plan.md

Cada tarea es un commit atómico, en inglés, en una línea y sin firma, que deja pytest y ruff en verde. [mecanismo] marca las tareas de privacidad o seguridad con pruebas de mecanismo, hechas sobre copias con los scripts de mutación del responsable, fuera del repo. [permiso] marca las que tocan algo que pide permiso (la migración y el contrato), preaprobado por el responsable solo para esta spec.

- [x] **T1. Mover `ip_bucket` a core.** RF-7
  - Commit: `refactor(core): move ip_bucket to core`
  - `apps/core/ip.py` con `ip_bucket`, `UNKNOWN_BUCKET` e `IPV6_PREFIX`, solo con la biblioteca estándar.
  - `users/throttling.py` lo importa de core, sin reexportarlo; `client_bucket` y las clases se quedan en users.
  - Los tests de las líneas 50-149 de `apps/users/tests/test_throttling.py` pasan a `apps/core/tests/test_ip.py`.
  - `apps.core.ip` entra en `MODULES` de `test_api_import.py`.
  - docs/architecture.md: la estructura de core y las líneas de users/throttling.py, del límite de registro y del de la entrada.
  - Hecho cuando:
    - pytest y ruff están en verde, con los tests de registro y de entrada intactos;
    - ningún fichero importa `ip_bucket` desde `apps.users`;
    - la suite completa de pytest está en verde tras mover (los scripts de mutación de la 009 y la 015 no se tocan).

- [x] **T2. Carácter prohibido y reglas puras del texto y de las formas buscables.** RF-4, RF-6
  - Commit: `feat(places): add place text and searchable form rules`
  - `contains_control_or_format_character` en `apps/core/text.py` (Cc, Cf, Zl, Zp, Cs, Co).
  - `apps/places/__init__.py` y `rules.py`: constantes de la spec, `WORD_SEPARATORS`, `normalize_for_search`, `searchable_forms`, `search_text_of`, `folded_name`, `parse_place_text`, `is_inside_spain` y `ATTRIBUTION`.
  - Hecho cuando hay tests en verde:
    - de `parse_place_text`: cada código de error, 64 y 65 caracteres, espacios alrededor y NFD, con los caracteres invisibles escritos como escapes;
    - de `normalize_for_search` con resultado declarado: «aro», «d'aro», «ayala/aiara», «-aro», «a-», «--», «''», U+2019 y la ñ;
    - de las formas de «Ayala/Aiara» y de «Castell d'Aro, Platja d'Aro i s'Agaró», y de que `search_text_of` delimita con «\n»;
    - de `is_inside_spain`: bordes, Atlántico y NaN.

- [x] **T3. Fichero versionado, su cita y su analizador puro.** RF-2
  - Commit: `feat(places): add the NGMEP municipality file and its parser`
  - `backend/apps/places/data/municipalities_ngmep_2026.csv`, copiado byte a byte.
  - `ATTRIBUTION.txt` con la única línea `NGMEP CC-BY 4.0 ign.es`.
  - `.gitattributes` con la ruta del CSV y `-text -diff`.
  - `parsing.py` con `parse_municipality_file`, que devuelve las filas o `FileError(code, line)`; `tests/files.py` genera ficheros de prueba en ISO-8859-1 con CRLF.
  - Hecho cuando:
    - el test de huella está en verde: sha256 del plan, 1 311 940 bytes, 8 133 CRLF sin LF sueltos, sin BOM, cabecera exacta y cita;
    - `git ls-files -s` da 100644 y `git diff --cached` no lo convierte;
    - hay un test por condición de RF-2 (cabecera, 7 999 y 8 000 filas, columnas, INE repetido, sin seis ceros o provincia 53, U+0007, U+202E, byte 0x85, longitudes, Atlántico, números mal formados) con su código y su línea;
    - las 8 132 filas reales se analizan sin error.

- [x] **T4. Modelo, app y migración.** RF-1 · [permiso]
  - Commit: `feat(places): add the municipality model`
  - `apps.py`, `models.py` con la unicidad y los CHECK con nombre del plan, `apps.places` en `INSTALLED_APPS` y `migrations/0001_initial.py`.
  - Hecho cuando:
    - se ha generado con `makemigrations` en un contenedor sin BD (`DB_HOST` inválido), con el permiso preaprobado del responsable;
    - el SQL se ha revisado con `sqlmigrate` sobre la BD de test;
    - `test_migrations.py` está en verde;
    - los tests de BD están en verde: duplicado con el nombre de la restricción y cada CHECK rechaza (longitudes, población, superficie 0 y NaN, punto fuera de España y NaN);
    - la migración está aplicada en la BD de desarrollo con `migrate` (permiso preaprobado solo para esta migración), sin cargar ningún dato.

- [x] **T5. Servicio y orden de carga.** RF-1, RF-2, RF-3 · [mecanismo]
  - Commit: `feat(places): add the municipality load command`
  - `services.py` con `load_municipalities(rows)` y `LoadSummary`.
  - `management/commands/load_municipalities.py`: recibe la ruta, sin guarda de entorno; el error es un código y una fila y se lanza fuera del `except`.
  - AGENTS.md: la excepción de la BD de desarrollo cubre también la orden de carga, solo con orden expresa del usuario en ese momento y solo desde la sesión principal.
  - Hecho cuando hay tests en verde de:
    - recuentos, fusión, idempotencia (0/0/0 sin escrituras) y cambio solo de punto o de forma;
    - que, si la carga falla a mitad, la tabla queda como estaba, y que las claves primarias de los municipios que no cambian se conservan tras recargar (no hay test de aislamiento: es garantía de PostgreSQL);
    - el SQL del upsert con `ON CONFLICT` y `location`;
    - el fichero real: 8 132 la primera vez y 0/0/0 la segunda;
    - un fichero malo por condición, que no cambia nada;
    - centinelas que no aparecen en la salida ni en los logs, y `__cause__`/`__context__` a `None`.
  - Pruebas de mecanismo:
    - escribir antes de validar o quitar el `atomic` hace fallar el test del fallo a mitad;
    - borrar todo e insertar hace fallar el test de las claves primarias conservadas;
    - una llamada a `urlopen` hace fallar el test con la red bloqueada.

- [x] **T6. Selector de sugerencias y medición.** RF-4 · [mecanismo]
  - Commit: `feat(places): add the municipality suggestion selector`
  - `selectors.py` con `suggest_municipalities(*, text, limit)`, solo con el ORM: `contains`, y `Case/When` desde los mismos Q.
  - `tests/test_measurement.py` con el marcador `measurement`.
  - Hecho cuando:
    - hay tests en verde de orden, rango, población, nombre plegado y código INE; máximo de 8; homónimos, nombres dobles, artículo, tildes, ñ y NFD; «Ea»; texto vacío sin consulta; y unos pocos contra el fichero real;
    - la mutación que cambia `contains` por `__regex` o por un LIKE sin escapar hace fallar los tests de `%`, `_`, `\`, `.*` y comillas;
    - `pytest --run-measurement` da una mediana ≤ 20 ms y un máximo ≤ 100 ms en «sa», «valencia» y «zzzz», con el resultado anotado para validation.md.

- [x] **T7. Vista, serializer y ruta.** RF-4, RF-5, RF-6, RF-9 · [mecanismo]
  - Commit: `feat(places): add the municipality suggestions endpoint`
  - `serializers.py` con la lista blanca de 6 campos y el serializer de documentación.
  - `views.py` con `MunicipalitySuggestionView`: sin autenticación, `AllowAny`, GET y HEAD, `ApiError("invalid_parameters", {"q": código})`, y `results` más `attribution`.
  - `urls.py` y su montaje en `config/urls.py`.
  - Hecho cuando hay tests en verde de:
    - el 200 con las claves exactas de la raíz y de cada resultado;
    - cada 400 de `q` sin el valor recibido y sin consultas;
    - la cita en el cuerpo.
  - La mutación que añade `population` al serializer o a `.values` hace fallar los tests de la lista blanca.

- [x] **T8. Caché privada y respuesta sin cookies.** RF-8 · [mecanismo]
  - Commit: `feat(places): keep suggestions private and cookieless`
  - `patch_cache_control(private=True, max_age=60)` en el 200 y `finalize_response` con `mark_response_cookieless`.
  - Captura de `TooManyFieldsSent`, comprobada primero sin capturarlo, con `ApiError("bad_request")` lanzado fuera del `except`.
  - Hecho cuando hay tests en verde de:
    - el 200 y HEAD con `private` y `max-age` exactos;
    - 400, 405 y el de más de 1 000 parámetros con JSON y `no-store`;
    - ningún `Set-Cookie` ni `Vary: Cookie` con una cookie de sesión válida, caducada o mal formada;
    - ninguna consulta a `django_session`;
    - la misma respuesta para anónimo, usuario y staff.
  - Pruebas de mecanismo: `public=True`, quitar `finalize_response` y quitar la captura hacen fallar sus tests.

- [x] **T9. Límite propio de 120 por minuto.** RF-7 · [mecanismo]
  - Commit: `feat(places): rate limit municipality suggestions`
  - `MunicipalitySuggestionThrottle(SimpleRateThrottle)` con `rate`, `scope` y `get_cache_key` con `ip_bucket`, sin claves nuevas en `REST_FRAMEWORK` ni en `CACHES`.
  - Hecho cuando hay tests en verde, con reloj falso, de:
    - la petición 121 con 429, `retry_after`, `Retry-After` y `no-store`;
    - el límite antes del 405 y de validar;
    - las peticiones que cuentan: inválidas, HEAD y OPTIONS; las rechazadas no cuentan;
    - el contador propio frente a la lista pública, en los dos sentidos;
    - X-Forwarded-For ignorado; el /64 compartido; la clave `unknown` sin `REMOTE_ADDR`.
  - Cada mutación tiene su test que falla: el límite dentro de `get`, anotar las rechazadas, `get_ident` sin cubo, X-Forwarded-For, clave `None` y el scope de la lista pública.

- [x] **T10. Contrato regenerado y documentación de la app.** RF-9 · [permiso]
  - Commit: `feat(api): publish municipality suggestions in the contract`
  - `extend_schema` con `operation_id`, la etiqueta, `q` (con `minLength`/`maxLength` o en la descripción) y `ATTRIBUTION` en la descripción.
  - `backend/openapi.json` y `frontend/src/api/schema.gen.ts` regenerados.
  - `tests/test_contract.py` lee el openapi.json versionado.
  - docs/architecture.md: la app places, la carga y su API pública, con el 301 de `APPEND_SLASH`.
  - Hecho cuando:
    - el contrato se regenera con el permiso preaprobado del responsable;
    - pytest y ruff están en verde;
    - la generación con `--validate --fail-on-warn` y el `diff` del control de desfase están limpios;
    - `npm run api:check`, `npx vitest run`, `npm run build` y `npx eslint` de los ficheros tocados están en verde.
