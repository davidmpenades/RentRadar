# Plan 012 — Búsqueda por municipio: datos y lectura pública
Spec: specs/012-municipality-search/spec.md (aprobada)

## Resumen
App nueva `places`. Una orden de gestión (`load_municipalities <ruta>`) lee el fichero NGMEP versionado, lo valida entero con un analizador puro y, si es válido, deja en una sola transacción exactamente sus municipios: inserta los nuevos, actualiza los que cambian y borra los que faltan, sin TRUNCATE. Una vista pública `GET|HEAD /api/v1/public/municipalities/?q=` valida el texto del lugar y devuelve como máximo 8 sugerencias, en el orden de RF-4, con la cita de la licencia. La vista no tiene sesión ni cookies, guarda la respuesta solo en la caché privada del navegador y tiene su propio límite de 120 por minuto por cubo de IP. `ip_bucket` pasa a `apps/core`. No hay dependencias, extensiones ni índices nuevos. La migración y el contrato tienen permiso preaprobado del responsable.

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| backend/apps/core/ip.py, tests/test_ip.py | C | (T1) `ip_bucket`, `UNKNOWN_BUCKET` e `IPV6_PREFIX`, solo con la biblioteca estándar; recibe los tests de `ip_bucket` que hoy están en apps/users/tests/test_throttling.py (líneas 50-149) | RF-7 |
| backend/apps/users/throttling.py, tests/test_throttling.py | M | (T1) importa `ip_bucket` de core, sin reexportarlo; `client_bucket` y las clases se quedan aquí | — |
| backend/apps/core/tests/test_api_import.py | M | (T1) añade `apps.core.ip` a `MODULES` | — |
| backend/apps/core/text.py, tests/test_text.py | M | (T2) `contains_control_or_format_character`: categorías Cc, Cf, Zl, Zp, Cs y Co | RF-6 |
| backend/apps/places/__init__.py, rules.py, tests/test_rules.py | C | (T2) reglas puras: constantes de la spec, separadores, `normalize_for_search`, `searchable_forms`, `search_text_of`, `folded_name`, `parse_place_text`, `is_inside_spain`, `ATTRIBUTION` | RF-4, RF-6, RF-9 |
| backend/apps/places/data/municipalities_ngmep_2026.csv | C | (T3) copia byte a byte del fichero del IGN | RF-1, RF-2 |
| backend/apps/places/data/ATTRIBUTION.txt | C | (T3) una sola línea: `NGMEP CC-BY 4.0 ign.es` | Datos de partida |
| .gitattributes | C | (T3) `backend/apps/places/data/municipalities_ngmep_2026.csv -text -diff` | Datos de partida |
| backend/apps/places/parsing.py, tests/test_parsing.py, tests/test_data_file.py, tests/files.py | C | (T3) analizador puro (bytes → filas validadas o `FileError`), huella del fichero versionado y generador de ficheros de prueba | RF-2 |
| backend/apps/places/apps.py, models.py, migrations/0001_initial.py, tests/test_models.py | C | (T4) `Municipality` con unicidad y CHECK con nombre | RF-1 |
| backend/config/settings/base.py | M | (T4) `apps.places` en `INSTALLED_APPS` | — |
| backend/apps/places/services.py, management/commands/load_municipalities.py, tests/test_load_service.py, tests/test_load_command.py | C | (T5) `load_municipalities(rows)` en una transacción; la orden lee la ruta, analiza, carga e informa | RF-1, RF-2, RF-3 |
| AGENTS.md | M | (T5) amplía la excepción de la BD de desarrollo a la orden de carga | Entorno |
| backend/apps/places/selectors.py, tests/test_selectors.py, tests/test_measurement.py | C | (T6) `suggest_municipalities(text, limit)` y medición de rendimiento | RF-4 |
| backend/apps/places/serializers.py, views.py, urls.py, tests/test_suggestions_api.py | C | (T7) lista blanca, vista y ruta | RF-4, RF-5, RF-6, RF-9 |
| backend/config/urls.py | M | (T7) monta `apps.places.urls` bajo `api/v1/` | RF-4 |
| backend/apps/places/tests/test_suggestions_headers.py | C | (T8) RF-8 con sus pruebas de mecanismo | RF-8 |
| backend/apps/places/tests/test_suggestions_throttling.py | C | (T9) RF-7 con sus pruebas de mecanismo | RF-7 |
| backend/openapi.json, frontend/src/api/schema.gen.ts, backend/apps/places/tests/test_contract.py | M/C | (T10) contrato regenerado y test que comprueba que la cita está en la descripción versionada | RF-9 |
| docs/architecture.md | M | (T1) `ip_bucket` en core; (T10) app places y su sección de API | — |

## Modelo de datos y migraciones
`places.Municipality`; la migración 0001_initial tiene el permiso preaprobado del responsable para crearla y aplicarla en la BD de desarrollo, solo para esta migración:
- `ine_code`: `CharField(max_length=5)`, las 5 primeras cifras. Unicidad con `UniqueConstraint(fields=["ine_code"], name="places_municipality_ine_code_unique")`, sin `unique=True`.
- `name` y `province`: `TextField`, tal como vienen.
- `location`: `PointField(geography=True, srid=4326, spatial_index=False)`. No se consulta por distancia.
- `population`: `IntegerField`. `area_hectares`: `DecimalField(max_digits=10, decimal_places=4)`.
- `search_text`: `TextField` calculado en Python: `"\n" + "\n".join(formas) + "\n"`, con las formas ya normalizadas y sin repetir.
- `name_folded`: `TextField` calculado en Python con `folded_name(name)` = `fold_for_search(NFC(name))`. Es una columna normal y no `GeneratedField`: ver D-8.
- CHECK con nombre, todos con `condition=` (no `check=`):
  - `places_municipality_ine_code_length`: longitud 5;
  - `places_municipality_name_length`: de 1 a 100;
  - `places_municipality_province_length`: de 1 a 50;
  - `places_municipality_population_range`: de 0 a 9 999 999;
  - `places_municipality_area_range`: de 0,0001 a 999 999,9999. En PostgreSQL NaN es mayor que cualquier número, así que el rango también lo rechaza;
  - `places_municipality_location_in_spain`: el punto no está vacío y, con el cast a geometry y `ST_X`/`ST_Y`, cae en uno de los dos rectángulos. Es la misma forma que `_valid_location` de assets: segunda definición, todavía sin extraer. El rango también rechaza NaN.
- `__str__` (ruff DJ008). Sin extensiones ni índices nuevos: solo el índice único. La migración no carga datos.
- Límites que fija el plan:
  - ámbito de España, con los bordes dentro: Canarias, longitud de −19 a −13 y latitud de 27 a 30; resto, longitud de −10 a 5 y latitud de 35 a 44;
  - nombre, como máximo 100 caracteres (el mayor real mide 47); provincia, como máximo 50 (el mayor real, 22).

## Contrato de API
`GET|HEAD /api/v1/public/municipalities/?q=<texto>`, con `operation_id` `listMunicipalitySuggestions` y la etiqueta `public`.
- **Permisos**: anónimo, usuario, propietario y staff reciben lo mismo. `authentication_classes = []`, `AllowAny`, `http_method_names = ["get", "head"]`. No hay recurso por objeto, así que no hay 404 ni 403.
- **Parámetro `q`**: obligatorio, una sola vez, de 2 a 64 caracteres después de NFC y del recorte. Los demás parámetros se ignoran.
- **200** `{"results": [ … ], "attribution": "Obra derivada de NGMEP CC-BY 4.0 ign.es"}`:
  - cada resultado lleva exactamente `ine_code` (cadena de 5 cifras), `name`, `province`, `latitude` y `longitude` (números) y `area_hectares` (número);
  - como máximo 8 resultados, sin total;
  - cabecera `Cache-Control: private, max-age=60`, sin `public`, `s-maxage` ni `Vary`.
- **400** `invalid_parameters` con `params.q` igual a uno de estos códigos: `required`, `repeated`, `empty`, `too_short`, `too_long` o `control_char`.
- **400** `bad_request`: más de 1 000 parámetros en la consulta (`TooManyFieldsSent`).
- **405** `method_not_allowed`.
- **429** `throttled`, con `retry_after` y `Retry-After`.
- Todos los errores salen con `Cache-Control: no-store` (lo pone `api_exception_handler`) y sin cookies. `ERROR_CODES` no cambia.
- La cita va en el cuerpo y en la descripción de la operación, que usan la misma constante. Las restricciones del parámetro se publican como `minLength`/`maxLength` si drf-spectacular acepta un esquema en crudo en `OpenApiParameter`; si no, en la descripción.
- La ruta sin barra final recibe el 301 de `APPEND_SLASH` hacia la ruta con barra, como la lista pública. La 026 usa siempre la ruta con barra.

## Lógica
- `apps/core/ip.py`: `ip_bucket(address) -> str`, movido sin cambios.
- `apps/core/text.py`: `contains_control_or_format_character(text) -> bool` (Cc, Cf, Zl, Zp, Cs, Co). Solo la usa la 012. `filters.py` de la 008 no cambia, porque su test de pureza (apps/assets/tests/test_filters.py:331) no le deja importar core.
- `apps/places/rules.py` (puro, sin BD):
  - `WORD_SEPARATORS`: espacio, guion, barra, coma, apóstrofo recto y U+2019. `PART_SEPARATORS`: «/» y «, ».
  - `normalize_for_search(text)`, en este orden: NFC → `fold_for_search` (importado de apps/assets/folding.py) → cada separador a un espacio → se trocea por espacios y se descartan los trozos vacíos. Esto colapsa los espacios y vuelve a recortar; sin el recorte final, «-aro» quedaría « aro» y no coincidiría nunca.
  - `searchable_forms(name)`: el nombre entero y cada parte, separadas por «/» o «, », normalizadas y sin repetir.
  - `search_text_of(name)`: une las formas con «\n» y pone un «\n» delante y otro detrás. El texto del lugar nunca contiene «\n», porque es Cc y se rechaza. El nombre tampoco, porque Cc se rechaza en la carga (D-4).
  - `folded_name(name) = fold_for_search(NFC(name))`.
  - `parse_place_text(values: list[str] | None) -> SearchText | PlaceTextError` (dataclasses inmutables). Valida en este orden: falta → repetido → NFC y `strip()` → vacío → menos de 2 → más de 64 → carácter prohibido. Después normaliza. Si el resultado queda vacío (solo separadores), la respuesta es una lista vacía, no un error.
  - `is_inside_spain(longitude, latitude)` y `ATTRIBUTION`.
- `apps/places/parsing.py` (puro, sin E/S ni BD):
  - `parse_municipality_file(data: bytes) -> list[MunicipalityRow] | FileError`. `FileError(code, line)` es un valor y no se lanza.
  - Orden de las comprobaciones: cabecera → filas en orden → número de filas.
  - **Codificación**: se decodifica siempre en ISO-8859-1, que nunca falla. No se detecta un UTF-8 tomado por ISO-8859-1 (D-2): el fichero versionado lo protege su huella sha256.
  - **Lectura**: `csv.reader(io.StringIO(texto, newline=""), delimiter=";", quoting=csv.QUOTE_NONE, strict=True)`. Nunca `splitlines()`, que partiría la fila en el byte 0x85 (U+0085). La línea del error es `reader.line_num`, con la cabecera en la línea 1.
  - **Cabecera**: exactamente las 18 columnas documentadas.
  - **Columnas**: 18 en cada fila.
  - **Números**: cada uno se valida con `re.fullmatch` y clases ASCII, nunca con `int()`/`float()` directos ni con `isdigit()`:
    - código INE: `[0-9]{11}`, las seis últimas cifras `000000`, las dos primeras iguales a `COD_PROV` (`[0-9]{2}`) y entre 01 y 52, y que no haya salido antes en el fichero;
    - población: `[0-9]{1,7}`;
    - superficie: `[0-9]{1,6}(,[0-9]{1,4})?` como `Decimal` > 0;
    - coordenadas: `-?[0-9]{1,3}(,[0-9]{1,9})?`, pasadas por `Decimal` a float, y `is_inside_spain`.
  - **Nombres y provincias**: vacío, longitud por encima del tope o un carácter de las categorías Cc, Cf, Zl, Zp, Cs o Co, con la función de core de la T2 (D-4).
  - **Recuento**: como mínimo 8 000 filas.
  - Códigos de error: `header`, `column_count`, `ine_code_invalid`, `ine_code_repeated`, `name_empty`, `name_too_long`, `name_invalid_character`, `province_empty`, `province_too_long`, `province_invalid_character`, `coordinates_invalid`, `coordinates_out_of_bounds`, `population_invalid`, `area_invalid` y `too_few_rows`.
- `apps/places/services.py`: `load_municipalities(rows) -> LoadSummary(total, added, changed, removed)`.
  - Recibe las filas ya validadas, sin ruta ni fichero.
  - Dentro de `transaction.atomic()`:
    1. Lee los existentes (código, campos y punto como (x, y)).
    2. Calcula en Python los nuevos, los que cambian (comparando también `search_text` y `name_folded`) y `removed = existentes − nuevos`.
    3. Hace `bulk_create(update_conflicts=True, unique_fields=["ine_code"], update_fields=[name, province, location, population, area_hectares, search_text, name_folded], batch_size=1000)` solo con los nuevos y los que cambian.
    4. Ejecuta `filter(ine_code__in=removed).delete()`.
  - Una segunda pasada con el mismo fichero no escribe nada y devuelve 0/0/0.
- `load_municipalities` (la orden):
  - Recibe una ruta posicional, sin opciones de red ni guarda de entorno.
  - Un solo `try/except Exception` envuelve `Path(ruta).read_bytes()`, el análisis y el servicio. El `except` solo guarda el código; el `CommandError` se lanza después del bloque, sin `__cause__` ni `__context__`, como `run_guarded`.
  - Códigos de la orden: `unreadable` (OSError), `constraint_violated` (IntegrityError, que se identifica por la clase o por `diag.constraint_name` y nunca por el mensaje), `database_error` (DatabaseError) y `unexpected_error`.
  - Mensaje de error: «Fichero de municipios no válido: <código>[, fila N].», sin ruta ni contenido.
  - Al terminar: «Municipios cargados: N. Nuevos: a. Cambian: b. Dejan de estar: c.».
- `apps/places/selectors.py`: `suggest_municipalities(*, text, limit) -> list[dict]`, solo con el ORM.
  - `starts_form = Q(search_text__contains="\n" + text)`, `starts_word = Q(search_text__contains=" " + text)` y `equals_form = Q(search_text__contains="\n" + text + "\n")`. El filtro es `starts_form | starts_word`.
  - `rank = Case(When(equals_form, then=Value(0)), When(starts_form, then=Value(1)), default=Value(2), output_field=IntegerField())`. Los mismos objetos Q sirven para la condición y para el rango.
  - Orden: `rank`, `-population`, `Collate("name_folded", "C")`, `ine_code`. Latitud y longitud con el cast a geometry, como en la lista pública. `.values(*SUGGESTION_FIELDS)` y `[:limit]`.
  - Con el texto vacío no consulta la BD. El texto que llega es exactamente el que devolvió `parse_place_text`, sin volver a normalizarlo.
- `apps/places/views.py`:
  - `MunicipalitySuggestionThrottle(SimpleRateThrottle)`: `rate = "120/min"`, `scope = "municipality_suggestions"`, `get_cache_key` = `cache_format % {scope, ip_bucket(self.get_ident(request))}`, que nunca es `None`. `NUM_PROXIES = 0` obliga a usar `REMOTE_ADDR`.
  - `MunicipalitySuggestionView`, en este orden: límite (`initial`) → método → lectura de `query_params` (un `TooManyFieldsSent` se captura y `ApiError("bad_request")` se lanza fuera del `except`) → `parse_place_text` → selector → `Response`.
  - En el 200: `patch_cache_control(response, private=True, max_age=60)`.
  - `finalize_response` aplica `mark_response_cookieless` a toda respuesta.
  - No se copia el `public` de la lista pública ni `patch_vary_headers(Accept-Encoding)` (no hay GZipMiddleware). No se añaden claves a `REST_FRAMEWORK` ni alias a `CACHES`.
- `apps/places/serializers.py`: `MunicipalitySuggestionSerializer`, la lista blanca de 6 campos; la superficie y las coordenadas son `FloatField`. `MunicipalitySuggestionListSerializer` (`results` y `attribution`) solo describe la respuesta en la documentación.

## Interfaz
Sin pantalla: la hace la 026. Esta spec se valida con una petición real de punta a punta tras cargar los municipios en la BD de desarrollo. Esa carga solo se hace con orden expresa del responsable y desde la sesión principal, y forma parte de la validación, no de las tareas.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| D-1 Capas | a) todo en la orden y en la vista; b) reglas, analizador, servicio, selector, vista y orden separados | b | Probar la validación del fichero y del texto sin BD; la ruta y la red entran como parámetro | Más módulos |
| D-2 Codificación | a) decodificar siempre en ISO-8859-1; b) rechazar si es UTF-8 estricto con bytes ≥ 0x80; c) detección heurística | a (decisión del responsable) | Detectar la codificación: la huella sha256 del fichero versionado ya detecta cualquier cambio | Un UTF-8 pasado a la orden por otra ruta se cargaría como «Ãº» sin error; lo ejecuta el responsable |
| D-3 Lectura | a) `splitlines()` y `split(";")`; b) `csv.reader` con `QUOTE_NONE`, `strict` y `StringIO(newline="")` | b | U+0085 (byte 0x85) partiría una fila; el número de fila sería falso | Ninguno |
| D-4 Caracteres de nombres y provincias | a) rechazo por categorías Unicode (Cc, Cf, Zl, Zp, Cs, Co), como dice RF-2; b) lista explícita de caracteres permitidos | a (decisión del responsable) | Rechazar un nomenclátor futuro con un carácter nuevo, como «·» | No detecta una codificación de un byte distinta de ISO-8859-1; lo cubre la huella del fichero versionado |
| D-5 Carácter prohibido del texto | a) ampliar `filters.py` de la 008; b) función nueva en core solo para la 012 | b | No cambia la 008; su test de pureza lo impide | La 008 sigue aceptando Cf en `q`: incoherencia anotada para un /sdd-change |
| D-6 Separadores y normalización | a) solo el espacio; b) espacio, guion, barra, coma, apóstrofo recto y U+2019, colapsados y recortados después | b | «d'aro», «aiara» y «-aro» encuentran lo esperado | NBSP no es separador |
| D-7 Cómo se guardan las formas | a) tabla de formas aparte; b) `ArrayField`; c) un `TextField` con delimitadores «\n» y `contains`; d) pg_trgm | c | Sin JOIN, sin extensión ni índice nuevo; comienzo de forma o de palabra con un solo `LIKE` escapado | Escaneo secuencial de 8 132 filas (medido en T6) |
| D-8 `name_folded` | a) `GeneratedField` con `translate()` como `title_folded`; b) columna normal calculada con `fold_for_search(NFC(name))` | b | La spec pliega después de NFC y `translate()` no normaliza; no hay que comprobar si `GeneratedField` admite `update_conflicts`; misma función que el texto | Solo la carga la mantiene (es la única vía de escritura) |
| D-9 Consulta | a) regex o SQL escrito a mano; b) `contains` con `Case/When` desde los mismos Q | b | Los comodines valen como texto literal (el ORM escapa `%`, `_` y `\`); el rango no se desfasa del filtro | Ninguno |
| D-10 Escritura de la carga | a) TRUNCATE y volver a insertar; b) borrar todo e insertar; c) upsert de nuevos y cambiados y `DELETE … IN` de los que faltan | c | Ni lista vacía ni mezcla para el lector; una recarga igual no escribe nada | Lee los 8 132 existentes y los compara en Python |
| D-11 Prueba de «antes o después» | a) solo el fallo a mitad; b) una conexión con las sentencias anotadas por COMMIT; c) dos conexiones | a (decisión del responsable) | Tocar la guarda de red de los tests (una segunda conexión lanza `NetworkBlockedError`, test_database_platform.py:207-215) y un test de aislamiento | Que los lectores vean los municipios de antes o los de después es garantía de la transacción de PostgreSQL: queda anotado, sin test |
| D-12 Errores de la orden | a) `str(exc)`; b) `raise … from None` dentro del `except`; c) código y fila guardados en el `except` y `CommandError` lanzado después | c | `from None` deja `__context__` con el valor; c es la convención de `run_guarded` | Ninguno |
| D-13 Límite | a) heredar de `AnonRateThrottle`; b) `SimpleRateThrottle` con `ip_bucket` | b | Limita también a quien tiene sesión, agrupa IPv6 por /64 y la clave nunca es `None` | Contadores en la caché por defecto (300 entradas, compartidas) hasta la 011 |
| D-14 Caché | a) `public` como la lista; b) `private, max-age=60`; c) `no-store` | b | Ninguna caché compartida guarda la respuesta (RF-8) | El navegador puede servir una sugerencia de hasta 60 s después de una recarga |
| D-15 Dónde va la cita | a) solo en los metadatos; b) en el cuerpo y en la descripción, con la misma constante | b | La 026 la tiene junto a los datos sin otra petición | Unos 40 bytes por respuesta |
| D-16 Sitio de `ip_bucket` | a) places importa de users; b) módulo nuevo `apps/core/ip.py`, sin reexportarlo | b | Places no depende de users | Hay que mover los tests; los scripts de mutación del responsable de la 009 y la 015 no se tocan y tras mover se ejecuta la suite completa |
| D-17 Plegado | a) moverlo a core ahora; b) importar apps/assets/folding.py | b | No toca assets ni su test de importaciones | Deuda: se extrae a core en el tercer uso |
| D-18 Fichero y huella | a) huella en plan.md leída por el test; b) huella como constante del test, que el plan repite | b | El contenedor solo monta `backend/` y no ve `specs/` | La copia del plan se coteja en la validación con `sha256sum` |
| D-19 Superficie en JSON | a) cadena (como `price`); b) `DecimalField(coerce_to_string=False)`; c) número con `FloatField` | c | La 026 calcula el zoom sin convertir; `COERCE_DECIMAL_TO_STRING` no se puede tocar (test_api_settings.py) | Pierde la exactitud decimal, que es irrelevante en hectáreas |
| D-20 Más de 1 000 parámetros | a) dejar el 400 HTML de Django; b) capturar `TooManyFieldsSent` y responder `bad_request` | b | Sin `no-store` ni marca, el 400 HTML puede salir con un `Set-Cookie` de borrado | Hay que leer `query_params` en un `try` |
| D-21 Ámbito en la BD | a) solo en el analizador; b) también como CHECK con los dos rectángulos | b | Ninguna escritura fuera de España ni NaN | Cambiar los rectángulos exige otra migración |
| D-22 Ruta y parámetro | `/api/v1/public/municipalities/` con `q` | — | Coherente con la lista pública y con la 008 | — |
| D-23 Umbral de rendimiento | mediana ≤ 20 ms y máximo ≤ 100 ms por texto, en 30 ejecuciones del selector sobre las 8 132 filas en la BD de test | — | Un escaneo secuencial que creciera sin control | Si se supera: índice o pg_trgm, con aprobación |

## Blast radius
- **T1**: apps/users/throttling.py y apps/users/tests/test_throttling.py (el import y los tests que se mueven).
  - apps/users/tests/test_login_throttling.py y apps/users/views.py importan `client_bucket`, que no cambia: tienen que seguir en verde.
  - apps/core/tests/test_api_import.py.
  - Los scripts de mutación del responsable, fuera del repo, de la 009 y la 015 no se tocan (decisión del responsable); tras T1 se ejecuta la suite completa.
- **T2**: apps/core/text.py y apps/core/tests/test_text.py. `filters.py` de la 008 y apps/assets/tests/test_filters.py no se tocan.
- **T4**: config/settings/base.py (`INSTALLED_APPS`).
  - config/tests/test_api_settings.py solo exige `rest_framework` y `drf_spectacular` y no cambia `REST_FRAMEWORK`.
  - config/tests/test_migrations.py exige que exista la 0001.
  - apps/assets/tests/test_architecture.py recorre `apps/`: places no puede importar `Asset`, `services` de assets ni `get_model("assets")`. Importar `folding` está permitido.
- **T7**: config/urls.py.
- **T8 y T9**: config/tests/test_cache_settings.py (`CACHES` no cambia) y config/tests/test_api_settings.py.
- **T10**: backend/openapi.json y el control de desfase de CI (.github/workflows/ci.yml). frontend/src/api/schema.gen.ts y `npm run api:check`. vitest, build y eslint se ejecutan, porque los tipos generados cambian.
- **Sin cambios**: apps/assets/folding.py y los tests de assets que lo importan (test_folding.py, test_filters.py). Dockerfile y .dockerignore tampoco: `COPY . /app` incluye `data/` y no se excluyen los csv.

## Riesgos
| Riesgo | Mitigación |
|---|---|
| `bulk_create(update_conflicts)` no admite `PointField(geography)` | Un test de T5 lo comprueba con `CaptureQueriesContext`; alternativa: `bulk_create` de los nuevos y `bulk_update` de los que cambian |
| Contadores en la caché por defecto (300 entradas, compartidas con la lista pública): la expulsión reinicia un contador | Riesgo aceptado hasta la 011 |
| El 301 de `APPEND_SLASH` sale sin `Cache-Control` y lleva `q` en `Location` | Igual que la 006; la 026 usa la ruta con barra; documentado en architecture.md |
| La lista pública de la 006 tiene el mismo hueco de `TooManyFieldsSent` y la 008 acepta Cf en `q` | Hallazgos anotados para un /sdd-change de la 006 y otro de la 008; no se tocan aquí |
| Los scripts de mutación de la 009 y la 015 apuntan a `ip_bucket` en users | No se tocan (decisión del responsable); suite completa tras T1 |
| La orden decodifica siempre como ISO-8859-1 y un UTF-8 pasado por otra ruta se cargaría sin aviso | Riesgo aceptado (D-2); la huella protege el fichero versionado |
| git cambia los finales de línea del CSV | `.gitattributes` con `-text`; test de CRLF y de huella |
| El texto buscado queda en el log de accesos | Riesgo aceptado por la spec; lo decide la 011 |
| Tests lentos con el fichero real | Pocos tests de BD con él; la mayoría, con filas pequeñas |

## Estrategia de tests
| RF | Cómo se verifica (pytest / validación) |
|---|---|
| RF-1 | T5:<br>- servicio con filas pequeñas: deja exactamente las del fichero; recuentos de nuevos, cambian (también un cambio solo de punto o de forma) y dejan de estar; fusión de dos municipios; segunda pasada con 0/0/0 y sin escrituras;<br>- unicidad en la BD (`IntegrityError` con `places_municipality_ine_code_unique`, en T4);<br>- [mecanismo] fallo a mitad con `connection.execute_wrapper`, en el segundo lote y en el DELETE: la tabla queda como estaba (`transaction=True, serialized_rollback=True`);<br>- [mecanismo] la carga no vacía la tabla: las claves primarias de los municipios que no cambian se conservan tras recargar;<br>- sin test de aislamiento entre lectores y carga: es garantía de PostgreSQL (D-11);<br>- el SQL del upsert lleva `ON CONFLICT ("ine_code")` y escribe `location`;<br>- la orden con el fichero real: 8 132 cargados y la segunda vez 0/0/0. |
| RF-2 | T3, analizador puro, un test por condición de RF-2 y de los casos límite:<br>- cabecera distinta, 7 999 filas (rechazo) y 8 000 (acepta), columna de más;<br>- código INE repetido, sin seis ceros o de la provincia 53;<br>- nombre con U+0007 o con U+202E, el byte 0x85 (`name_invalid_character` en su línea, no `column_count`), nombre de 101 caracteres;<br>- punto en el Atlántico, coordenada no numérica, población negativa, superficie 0;<br>- cada uno con su código y su número de línea;<br>- las 8 132 filas reales se analizan sin error.<br>T5, la orden: un fichero malo por condición no cambia nada de lo cargado; el mensaje no lleva el centinela del campo malo ni la ruta (stdout, stderr y caplog); un error de BD simulado con un centinela tampoco lo deja ver; `__cause__` y `__context__` son `None`. |
| RF-3 | T5: [mecanismo] la orden termina bien con la guarda de red de conftest activa (mutación: una llamada a `urlopen` la hace fallar); recibe la ruta como argumento. |
| RF-4 | T2 (puro), resultado declarado de `normalize_for_search`:<br>- «aro» → «aro», «d'aro» → «d aro», «ayala/aiara» → «ayala aiara»;<br>- «-aro» → «aro»; «a-» → «a»; «--» y «''» → «» (lista vacía);<br>- NFD → NFC; la ñ se mantiene.<br>T6, selector con filas pequeñas: orden por rango, población, nombre plegado y código INE; como máximo 8; homónimos con su provincia; «ayala», «aiara», «platja», «aro» y «d'aro»; «a coruña» y «coruña» encuentran A Coruña y «coruna» no; «Ea»; un texto vacío no consulta la BD.<br>[mecanismo] `%`, `_`, `\`, `.*` y comillas se buscan literalmente (mutación: `__regex` o un LIKE sin escapar).<br>T6, también contra el fichero real: València, La Zarza y Ea.<br>T7, el mismo contrato por HTTP. |
| RF-5 | T7: [mecanismo] claves exactas de cada resultado y de la raíz, sin total; el selector devuelve solo los 6 campos (mutaciones: añadir `population` en el serializer y en `.values`). |
| RF-6 | T2: `parse_place_text` con falta, repetido, vacío, solo espacios, 1 carácter, 64 aceptado, 65 rechazado, 64 con espacios alrededor, NFD que queda en 1 carácter, Cc, Cf (U+202E, U+200B), Zl, Zp y Co; los caracteres invisibles se escriben con escapes.<br>T7: 400 `invalid_parameters` con su código, sin el valor recibido y sin consultar la BD (`django_assert_num_queries(0)`). |
| RF-7 | T9, [mecanismo]:<br>- el límite va antes del 405 y de validar;<br>- cuentan las inválidas y HEAD; las rechazadas no cuentan ni alargan la espera;<br>- contador propio frente a la lista pública, en los dos sentidos;<br>- se ignora X-Forwarded-For;<br>- dos IPv6 del mismo /64 comparten contador;<br>- clave `..._unknown` sin `REMOTE_ADDR`, nunca `None`;<br>- 429 con `retry_after`, `Retry-After` y `no-store`. |
| RF-8 | T8, [mecanismo]:<br>- el 200 lleva exactamente `private` y `max-age=60`; HEAD igual y sin cuerpo;<br>- 400, 405 y el 400 de más de 1 000 parámetros, con JSON, `no-store` y sin `Set-Cookie`;<br>- sin `Set-Cookie` ni `Vary: Cookie` con una cookie de sesión válida, caducada o mal formada (`raw_cookie_header`);<br>- ninguna consulta a `django_session`;<br>- la misma respuesta para anónimo, usuario y staff. |
| RF-9 | T7: `attribution` igual a `ATTRIBUTION`. T10: openapi.json contiene la ruta y la cita (test que lee el fichero versionado). |
| Datos de partida | T3, test que lee el fichero versionado: sha256 `00784dfae9d601fd1d3cf2ac7e00e497e755922b260a103b6f01705041bb65a5` (constante del test, que este plan repite), 1 311 940 bytes, 8 133 CRLF y ningún LF suelto, sin BOM, cabecera exacta y ATTRIBUTION.txt con su única línea. |
| Rendimiento | T6: `@pytest.mark.measurement`, que solo se ejecuta con `--run-measurement`; el resultado se lleva a validation.md. |
| Punta a punta | Validación: tras la carga con orden expresa, un homónimo, un nombre doble, uno con artículo, uno sin resultados y un límite superado, con el cuerpo y las cabeceras registrados. |

## Afirmaciones no verificadas
- Que `PointField(geography=True)` funcione con `bulk_create(update_conflicts=True)`, y que una `UniqueConstraint` sin `unique=True` valga como destino de `ON CONFLICT`. Lo cierra un test de T5. Con la D-8 ya no hace falta comprobar `GeneratedField` con `update_conflicts`.
- El tope de 65 535 parámetros por sentencia de PostgreSQL. Lotes de 1 000 × 8 y un `IN` de hasta 8 132 valores quedan por debajo.
- Que HEAD se resuelva con `get` (`View.setup`). Lo respalda el test de HEAD de la lista pública.
- Que `contains` escape la barra invertida además de `%` y `_`. Lo cierran un test y una mutación de T6.
- El tope de 300 entradas de la caché local por defecto (lo fija test_cache_settings.py) y que ahí bastan los contadores de las dos vistas públicas.
- La fórmula de la cita del IGN («NGMEP CC-BY 4.0 ign.es» y «Obra derivada de …»): comprobada por el responsable en la página oficial del producto en el Centro de Descargas del CNIG.
- La documentación de DRF consultada fue la de la rama principal, no la de la 3.18.3 fijada.
- Que leer `query_params` con más de 1 000 parámetros lance `TooManyFieldsSent` y que, sin capturarlo, salga un 400 HTML sin `no-store` ni marca. T8 lo comprueba antes de capturarlo.
- Que drf-spectacular acepte un esquema en crudo en `OpenApiParameter` para `minLength`/`maxLength`.
- Que un lector vea los municipios de antes o los de después durante la carga: garantía de la transacción de PostgreSQL, sin test (D-11).
- Que comparar el punto como (x, y) sea exacto. Lo respalda `test_geography_round_trip_returns_the_same_float`.
- Que el rango de un CHECK rechace un NaN en `numeric`, como ya pasa en float. Lo cierra un test de T4.
- Que la unidad de SUPERFICIE sea la hectárea. Lo dice la memoria del IGN y la spec no lo comprobó en el fichero.

## Skills que aplican
- sdd
- django-drf
