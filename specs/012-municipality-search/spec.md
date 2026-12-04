# Spec 012 — Búsqueda por municipio: datos y lectura pública
Estado: implementada
Depende de: spec 006 (lista pública: formato único de errores, límite de peticiones y respuesta idéntica para cualquier visitante), spec 008 (texto buscado: recorte, longitud, caracteres de control y plegado), spec 009 y spec 015 (límites por IP con las direcciones IPv6 agrupadas por /64).
Le sigue la spec 026 (buscador en pantalla), reservada.

## Contexto y objetivo
Hoy el mapa se abre en Valencia y el visitante solo llega a otra zona arrastrándolo. La búsqueda por municipio se reparte en dos specs verticales. Esta es la de los datos: una orden de administración que carga una vez en la base de datos los municipios de España desde el fichero oficial, y una lectura pública que sugiere municipios a partir del texto que se escribe. No tiene pantalla: se comprueba con una petición real de punta a punta. La pantalla (el campo, la lista de sugerencias y el centrado del mapa) es la spec 026.

**Principio de privacidad:** lo que escribe el visitante no sale hacia terceros. No hay ningún servicio de geocodificación externo en tiempo de ejecución. Los municipios se cargan una vez desde un fichero versionado y las sugerencias se calculan en el servidor.

### La fuente: hechos verificados
Fuente: Nomenclátor Geográfico de Municipios y Entidades de Población (NGMEP) del CNIG/IGN, versión «2026» (memoria del 31-03-2026). De su paquete se usa solo la tabla de municipios, tal como la publica el IGN. Inspección del fichero real el 04-12-2026:
- **Formato:** 1 311 940 bytes, texto en ISO-8859-1 (los bytes son idénticos en Windows-1252; no es UTF-8), campos separados por «;», coma como separador decimal, líneas terminadas en CRLF, sin comillas ni marca de orden de bytes, y una cabecera de 18 columnas.
- **Filas:** 8 132 municipios, todos con 18 columnas, sin ninguna fila sin coordenadas y sin valores vacíos en las columnas que se usan.
- **Código INE:** 11 cifras, las seis últimas siempre ceros, único en todo el fichero, y sus dos primeras cifras coinciden con el código de provincia de la fila. Hay 52 provincias.
- **Nombres:** ya traen el artículo delante («A Coruña», «Las Palmas de Gran Canaria», «El Bonillo»). Ninguno está en la forma «Coruña, A». 130 son dobles y separan sus partes con «/» («Ayala/Aiara»); 3 llevan comas («Castell d'Aro, Platja d'Aro i s'Agaró»). Todos están en NFC, el más largo mide 47 caracteres, ninguno lleva caracteres de control y los caracteres no ASCII son letras latinas con tilde, diéresis o cedilla, la ñ incluida. Solo hay apóstrofos rectos.
- **Repetidos:** 17 nombres aparecen en más de una provincia (por ejemplo «La Zarza»); ningún par de nombre y provincia se repite.
- **Números:** coordenadas con coma decimal (hasta 9 decimales); la población es un entero (de 6 a 3 477 497); la superficie es positiva, con coma decimal, y sus valores caben en hectáreas (el mayor, 175 022,91, es compatible con los unos 1 750 km² de Cáceres: la unidad la fija la memoria del IGN, no se ha comprobado en el fichero).
- **Coordenadas:** longitud y latitud ETRS89 en la península, Baleares, Ceuta y Melilla y REGCAN95 en Canarias, compatibles con WGS84: no se reproyecta. Redondeadas hacia fuera a grados enteros, las de Canarias caen en longitud de −19 a −13 y latitud de 27 a 30, y las demás en longitud de −10 a 5 y latitud de 35 a 44. El punto de un municipio es el centroide de su núcleo de población principal, no el del término. La columna del origen de la coordenada no trae en esta versión ningún valor «En estudio».
- **Cabecera:** la columna de la superficie se llama SUPERFICIE, no SUPERFICIE_OFICIAL como dice la memoria. La spec usa el nombre del fichero.
- **Licencia:** Orden FOM/2807/2015: licencia de uso del IGN compatible con CC BY 4.0, que permite el uso comercial y las obras derivadas con reconocimiento. Esta spec lo cita como «NGMEP CC-BY 4.0 ign.es» junto al dato original y como «Obra derivada de NGMEP CC-BY 4.0 ign.es» en lo que se sirve, que está filtrado a los municipios, y ordenado y plegado para buscar.

## Usuarios
- **Visitante** (anónimo o con sesión): pide sugerencias de municipios. Todos reciben las mismas respuestas; no hay propietario ni recurso ajeno.
- **Operador (el responsable)**: ejecuta la orden de carga, al principio y cuando salga un nomenclátor nuevo.
- **Spec 026 (consumidora)**: usa la respuesta para centrar el mapa.

## Historias de usuario
- HU-1. Como visitante, quiero que escribir parte del nombre de un municipio devuelva sugerencias, para encontrarlo sin saber cómo está escrito exactamente.
- HU-2. Como visitante, quiero ver la provincia de cada sugerencia, para distinguir municipios que se llaman igual.
- HU-3. Como visitante, quiero encontrar un municipio de nombre doble por cualquiera de sus partes, para no tener que escribir los dos nombres.
- HU-4. Como visitante, quiero que lo que escribo no se envíe a terceros, para que nadie fuera de RentRadar sepa qué lugares busco.
- HU-5. Como operador, quiero cargar el nomenclátor con una orden que no deje la base de datos a medias si el fichero está mal, para actualizarlo sin miedo.
- HU-6. Como spec 026, quiero que cada sugerencia traiga el punto, la superficie, la provincia y el código INE, para centrar el mapa sin pedir nada más.

## Definiciones
- **Fichero de municipios**: la tabla de municipios del nomenclátor, tal como la publica el IGN, sin modificar, versionada junto al backend con una línea de cita (RNF «Datos de partida»).
- **Orden de carga**: orden de administración que recibe la ruta del fichero de municipios. No descarga nada. Está disponible en todos los entornos, porque producción también necesitará los municipios.
- **Código INE del municipio**: las 5 primeras cifras del código de 11 del fichero.
- **Código INE válido**: 11 cifras ASCII, las seis últimas ceros, y las dos primeras iguales al código de provincia de la misma fila y entre 01 y 52.
- **Municipio cargado**: lo que se guarda de cada fila: el código INE del municipio, el nombre tal como viene, el nombre de la provincia, el punto, la población y la superficie.
- **Ámbito de España**: dos rectángulos de latitud y longitud que fija el plan, uno para Canarias y otro para el resto. Un punto sobre el borde cuenta como dentro.
- **Partes de un nombre**: los trozos de un nombre compuesto separados por «/» o por «, ». Un nombre simple tiene una sola parte, él mismo.
- **Forma buscable**: el nombre entero y cada una de sus partes, con NFC y plegadas.
- **Plegado**: el de la 008 (sin mayúsculas ni tildes de las letras latinas de Europa occidental; la ñ cuenta como una letra distinta de la n), aplicado después de normalizar a NFC.
- **Texto del lugar**: lo que se envía para buscar, recortado por los extremos.
- **Sugerencia**: un municipio cargado que coincide con el texto del lugar (RF-4), con los campos de RF-5.

### Valores de esta spec
| Valor | Fijado |
|---|---|
| Mínimo de filas del fichero de municipios | 8 000 |
| Mínimo de caracteres del texto del lugar | 2, contados después de recortarlo |
| Máximo de caracteres del texto del lugar | 64, contados después de recortarlo (igual que la 008) |
| Máximo de sugerencias por respuesta | 8 |
| Límite de peticiones de sugerencias por IP | 120 por minuto, con contador propio y separado del de la lista pública |

Los demás números los fija el plan: los rectángulos del ámbito de España, la longitud máxima de los nombres, el umbral de rendimiento de la consulta y la duración de la caché privada del navegador.

## Requisitos funcionales

### Carga del nomenclátor
- RF-1: CUANDO el operador ejecuta la orden de carga con la ruta de un fichero de municipios válido, EL SISTEMA deja cargados, en una sola transacción, exactamente los municipios del fichero, uno por código INE. Un municipio cargado que no está en el fichero deja de estar cargado. Al terminar informa de cuántos municipios quedan cargados, cuántos son nuevos, cuántos cambian y cuántos dejan de estar.
  - Ejecutarla otra vez con el mismo fichero deja el mismo resultado, sin duplicados.
  - La base de datos impide por sí misma dos municipios con el mismo código INE.
  - La carga no vacía la tabla para volver a llenarla.
  - Quien pide sugerencias mientras dura la carga ve los municipios de antes o los de después, nunca una mezcla ni una lista vacía. Es una garantía de la transacción de PostgreSQL y no tiene test propio.
- RF-2: SI el fichero de municipios no es válido, ENTONCES EL SISTEMA termina con error y no cambia nada de lo ya cargado. El mensaje dice el tipo del primer fallo y, si es de una fila, su número, sin repetir el contenido del fichero. No es válido si se da cualquiera de estas condiciones:
  - no se puede leer o su cabecera no es la del formato documentado;
  - trae menos de 8 000 filas de datos;
  - una fila tiene un número de columnas distinto del de la cabecera;
  - una fila tiene un código INE que no es válido o que ya ha salido en otra fila;
  - una fila tiene un nombre de municipio o de provincia vacío, demasiado largo o con caracteres de control o de formato invisibles;
  - las coordenadas de una fila no son números finitos o caen fuera del ámbito de España;
  - la población de una fila no es un entero no negativo o su superficie no es un número positivo.
- RF-3: EL SISTEMA hace la carga sin usar la red: no descarga el fichero ni ninguna otra cosa, no consulta ningún servicio externo y recibe la ruta del fichero como argumento.

### Lectura pública de sugerencias
- RF-4: CUANDO un visitante pide sugerencias con un texto del lugar válido, EL SISTEMA devuelve como máximo 8 municipios cargados que coinciden con él. Coincide el municipio que tiene una forma buscable que, plegada, contiene el texto plegado empezando al principio de una palabra. Son separadores de palabra, como mínimo, el espacio, el guion, la barra, la coma y el apóstrofo (el plan fija el conjunto exacto). El texto con espacios en medio se compara tal cual. Si no hay ningún municipio, devuelve una lista vacía y no un error. El orden es determinista:
  1. los que tienen una forma buscable igual al texto;
  2. los que tienen una forma buscable que empieza por el texto;
  3. los demás.

  Dentro de cada grupo, de más a menos población, después por nombre plegado y por último por código INE. No devuelve ningún total. Los caracteres comodín de la base de datos y los de las expresiones regulares valen como texto literal.
- RF-5: EL SISTEMA devuelve cada sugerencia solo con estos campos: el código INE del municipio, el nombre, el nombre de la provincia, la latitud y la longitud del punto, y la superficie en hectáreas. Nunca incluye la población, el origen de la coordenada ni ningún otro dato del fichero.
- RF-6: SI el texto del lugar no es válido, ENTONCES EL SISTEMA responde con un error de entrada, sin consultar los municipios. El texto se recorta por los extremos antes de validarlo. Es inválido si falta, llega más de una vez, queda vacío al recortarlo, tiene menos de 2 o más de 64 caracteres, o contiene caracteres de control o de formato invisibles. El error usa el formato único de la 006, con un código estable por cada fallo, en inglés, y nunca incluye el valor recibido.
- RF-7: SI una misma dirección IP supera 120 peticiones de sugerencias por minuto, ENTONCES EL SISTEMA responde con el error de límite superado de la 006, con los segundos que hay que esperar. Se aplican las reglas de la RF-5 de la 006: el límite va antes de comprobar el método y de validar, cuentan las peticiones que el límite no rechaza, también las inválidas, y la IP es la de la conexión. El contador es propio: pedir sugerencias no gasta el límite de la lista pública, ni al revés. Las direcciones IPv6 se agrupan por /64, como en el registro y la entrada.
- RF-8: EL SISTEMA atiende las sugerencias sin sesión ni cookies, con la misma respuesta para cualquier visitante (como la 006), sin consultar ningún servicio externo y sin guardar la respuesta en ninguna caché compartida: solo puede guardarla la caché privada del navegador. Los errores no se guardan en ninguna caché.

### Licencia
- RF-9: EL SISTEMA incluye la cita «Obra derivada de NGMEP CC-BY 4.0 ign.es» en la respuesta de las sugerencias o en los metadatos de la API publicada (el plan elige dónde), para que la spec 026 pueda mostrarla junto a los datos.

## Requisitos no funcionales
- **Permisos (constitución, punto 5)**:
  - La lectura de sugerencias es pública y de solo lectura: el anónimo, el usuario con sesión, el propietario de bienes y el staff reciben lo mismo.
  - Admite GET y HEAD. Cualquier otro método recibe el error de método no admitido, salvo que el límite ya esté superado (RF-7).
  - No hay recurso por objeto ni detalle de un municipio, así que no hay caso de 404 ni de 403.
  - La orden de carga solo la ejecuta quien tiene acceso de administración al servidor.
- **Privacidad**:
  - El texto del lugar nunca sale hacia terceros (RF-8).
  - El texto viaja en la dirección de la petición. Hasta la spec 011 puede quedar en el log de accesos del servidor de desarrollo, en el del proxy y en lo que capture Sentry; es un riesgo aceptado, y la 011 decide qué se registra y cómo se oculta la consulta.
- **Desconfianza de la entrada (constitución, punto 6)**:
  - El texto del lugar nunca se interpreta: ni como fragmento de consulta, ni como patrón, ni como marcado. La consulta no usa expresiones regulares ni SQL escrito a mano; los comodines valen como texto literal.
  - El texto y el nombre de cada municipio se normalizan a NFC antes de plegarlos, tanto al cargar como al consultar.
  - La respuesta se compone con una lista blanca de campos fijada en el serializador, no solo en la consulta.
  - Las reglas de recorte, longitud y caracteres de control del texto son las de la 008.
  - El fichero de municipios es una entrada externa: se valida entero antes de escribir nada (RF-2).
- **Errores**: los de la lectura usan el formato único de la 006, con códigos estables en inglés, sin el valor recibido ni trazas.
- **Datos y migración**: guardar los municipios exige una migración nueva, con permiso expreso antes de crearla y de aplicarla. La migración no carga datos: los carga la orden de carga.
- **Contrato**: la lectura amplía la API pública versionada. La descripción de la API y los tipos generados del cliente se actualizan, y el control de desfase de la 006 sigue en verde. Ese cambio de contrato requiere permiso expreso antes de tocarse.
- **Datos de partida**: el fichero de municipios se versiona dentro de backend/ idéntico byte a byte al del IGN (sin cambiar su codificación, sus separadores ni sus finales de línea), con una línea de cita junto a él: «NGMEP CC-BY 4.0 ign.es». Ninguna ruta del equipo del responsable aparece en el repositorio.
- **Entorno**: la orden de carga solo se ejecuta contra la base de datos de desarrollo con orden expresa del responsable en ese momento, y solo desde la sesión principal, nunca desde un implementer. Esto amplía la excepción de AGENTS.md, que hoy solo cubre las migraciones y el comando de demostración.
- **Rendimiento**: la consulta se mide en la base de datos de test con los 8 132 municipios del fichero real, con textos de 2 caracteres, de una palabra completa y sin resultados. La medición queda en validation.md y no supera el umbral que fija el plan.
- **Dependencias (constitución, punto 1)**: ninguna nueva. Si el plan necesitara una, también una extensión de la base de datos, requiere aprobación expresa.
- **Idioma (constitución, punto 8)**: identificadores, códigos de error y nombres de ficheros, en inglés; los mensajes y la documentación, en castellano. Los nombres de municipio y de provincia se sirven como vienen en el fichero.

## Casos límite
- «valencia» y «VALENCIA» encuentran «València»; «a coruña» y «coruña» encuentran «A Coruña» (RF-4, plegado y comienzo de palabra).
- «coruna» no encuentra «A Coruña» y «logrono» no encuentra «Logroño»: la ñ es distinta de la n (riesgo aceptado).
- «ayala» y «aiara» encuentran «Ayala/Aiara»; «platja» encuentra «Castell d'Aro, Platja d'Aro i s'Agaró» (RF-4, partes y palabras).
- Los 17 nombres repetidos devuelven un municipio por provincia, cada uno con la suya (RF-4, RF-5).
- «Ea», de dos letras, se encuentra con el mínimo de 2 caracteres (RF-4, RF-6).
- Un texto de 1 carácter da error; uno de 64 se acepta y uno de 65 da error; 64 rodeados de espacios se aceptan (RF-6).
- Un texto vacío, de solo espacios, repetido, con un carácter de control o con un carácter de formato invisible da error (RF-6).
- Un texto con `%`, `_`, `\`, `.*` o comillas se busca como texto literal (RF-4).
- Un texto que coincide con más de 8 municipios devuelve los 8 primeros según el orden de RF-4, sin total.
- Ningún municipio coincide, o no hay ninguno cargado: la respuesta es una lista vacía (RF-4).
- Llega la petición 121 en un minuto desde la misma IP: error de límite superado, sin validar y sin guardarlo en ninguna caché; pedir bienes de la lista pública sigue funcionando (RF-7).
- Dos direcciones IPv6 del mismo /64 comparten contador (RF-7).
- Llega un HEAD: responde como un GET, sin cuerpo; cuenta para el límite. Llega un método de escritura u OPTIONS: error de método no admitido, salvo con el límite superado (RF-7, Permisos).
- Llega la misma petición con cookie de sesión y sin ella, o con cookies mal formadas: la misma respuesta, sin crear ni cambiar cookies (RF-8).
- La orden de carga se ejecuta dos veces con el mismo fichero: el mismo resultado, sin duplicados (RF-1).
- La orden de carga recibe un fichero con: una fila con una columna de más; un código INE repetido, que no acaba en seis ceros o con la provincia 53; un nombre con U+0007 o con U+202E; coordenadas en el Atlántico, entre la península y Canarias; otra cabecera; o 7 999 filas. Con cualquiera de ellos termina con error, dice el tipo y la fila, y lo ya cargado no cambia (RF-2).
- La carga falla a mitad por un error de la base de datos: no queda nada cambiado (RF-1).
- Una recarga con un fichero en el que dos municipios se han fusionado: el que ya no está deja de estar cargado y la orden lo cuenta (RF-1).
- Se piden sugerencias mientras dura una recarga: se ven los municipios de antes o los de después (RF-1).
- La orden de carga se ejecuta sin red: funciona igual (RF-3).

## Fuera de alcance
- El buscador en pantalla, la lista de sugerencias, el centrado del mapa, el zoom de centrado, la cita visible en la interfaz y todo lo que muestra la pantalla: es la spec 026. La 026 usará el sitio elegido por el responsable: una segunda fila «Dónde» en la barra de filtros, con sus medidas y la revalidación de la 020 en la propia 026.
- Entidades de población (pueblos, aldeas, pedanías y urbanizaciones), EATIM y comunidades jurisdiccionales.
- Descargar el nomenclátor de forma automática y programar su actualización.
- Buscar direcciones, calles o códigos postales.
- Geocodificación de terceros en tiempo de ejecución.
- Historial de búsquedas y recordar el último lugar.
- Filtrar los bienes por municipio, por provincia o por los límites del término municipal.
- Buscar provincias o comunidades autónomas como lugar.
- Corrección de erratas, búsqueda fonética y relevancia distinta del orden de RF-4.
- Impedir dos cargas a la vez y negarse a una recarga que quita pocos municipios: se aceptan como riesgo.
- Comprobar que el fichero sea regular y poner topes de bytes a su lectura: lo ejecuta el responsable.
- Una caché de contadores con tope propio, y qué registran el proxy, el servidor y Sentry con el texto buscado: son de la spec 011.

## Riesgos propuestos para aceptar
- La ñ cuenta como una letra distinta de la n, como en la 008: «logrono» no encuentra Logroño.
- El punto es el centroide del núcleo de población principal, no el del término; en municipios con varios núcleos puede no ser donde se espera.
- El texto buscado viaja en la dirección de la petición y queda en el log de accesos del servidor de desarrollo; el proxy y Sentry se tratan en la 011.
- Probando textos dentro del límite se puede descargar la lista entera de municipios: son datos públicos con licencia abierta.
- El orden por población deja deducir la población relativa entre municipios que coinciden: es un dato público del INE.
- La orden decodifica siempre como ISO-8859-1: un fichero en otra codificación pasado por otra ruta se cargaría sin aviso. El fichero versionado queda protegido por su huella.
- Dos cargas a la vez se pisan, y una recarga con un fichero de 8 000 o más filas que quite muchos municipios borra los que faltan.
- El límite por IP penaliza a quien comparte IP (NAT). En desarrollo, cada proceso cuenta por separado y los contadores viven en la caché por defecto, sin tope propio hasta la 011.
- Los municipios quedan como en la versión cargada hasta que alguien vuelva a ejecutar la orden; las fusiones y los cambios de nombre posteriores no se ven.

## Criterios de finalización
- Cada RF tiene un test automático (pytest) o una comprobación registrada en validation.md. Sin pantalla: la validación incluye una petición real de punta a punta.
- Tests de la carga con ficheros de prueba pequeños que crean los propios tests y con el fichero real versionado (8 132 filas, que debe cargarse sin error). Los de RF-2 cubren una condición de fallo cada uno.
- Tests de privacidad y seguridad, con prueba de mecanismo (rompen el código a propósito y comprueban que el test falla):
  - el límite va antes de comprobar el método y de validar, tiene contador propio, no cuenta las respuestas de límite superado, ignora X-Forwarded-For y agrupa IPv6 por /64;
  - la respuesta no crea cookies ni se declara variable por ellas, con y sin cookie de sesión y con cookies mal formadas, y la caché es privada y sin caché en los errores;
  - los comodines de la base de datos y de las expresiones regulares valen como texto literal;
  - la lista blanca de campos de cada sugerencia;
  - una carga fallida no cambia nada de lo ya cargado y la carga no vacía la tabla;
  - la orden de carga funciona con la red bloqueada.
- Tests de validación de entrada (RF-6), de coincidencia y orden (RF-4) con homónimos, nombres dobles, nombres con artículo, tildes, ñ y NFC en NFD.
- Un test que lee el fichero de municipios versionado y comprueba su huella frente a la del plan, y que la línea de cita está junto a él.
- Medición del rendimiento registrada en validation.md.
- El control de desfase entre la descripción de la API y los tipos generados, en verde.
- La migración y el cambio de contrato requieren permiso expreso antes de tocarse. Cargar municipios en la base de datos de desarrollo requiere la orden expresa del responsable en ese momento (Entorno).
- Petición real de punta a punta, tras esa carga: un homónimo, un nombre doble, un nombre con artículo, una búsqueda sin resultados y un límite superado, con la forma de la respuesta y sus cabeceras de caché registradas.
- AGENTS.md recoge la excepción ampliada a la orden de carga (Entorno).
- pytest y ruff en verde; vitest, build y eslint solo si cambian los tipos generados.

## Dudas abiertas
Ninguna. Las resuelve el plan:
- Dónde vive el fichero versionado y el nombre de la línea de cita, y cómo se evita que git cambie sus finales de línea.
- Los rectángulos del ámbito de España y la longitud máxima de los nombres.
- El conjunto exacto de separadores de palabra y cómo se guarda la forma buscable para consultarla.
- Nombre del parámetro, códigos de error nuevos y versión de la ruta.
- Dónde va la cita (RF-9), la duración de la caché privada y el umbral de rendimiento.
- Si la orden recibe el nombre de un fichero o una ruta, y cómo informa de los contadores.
