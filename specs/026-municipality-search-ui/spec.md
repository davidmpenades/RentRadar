# Spec 026 — Buscador de municipios en la barra de filtros
Estado: implementada
Depende de: spec 006 (mapa público, zona visible, zona máxima, controles del mapa y aviso), spec 008 (barra de filtros), spec 012 (API pública de sugerencias de municipios), spec 016 (sistema visual, anillo de foco) y spec 020 (plegado de la barra y del panel; esta spec recalcula sus medidas).

## Contexto y objetivo
Hoy el mapa se abre en Valencia y el visitante solo llega a otra zona arrastrándolo. La 012 dejó cargados los 8 132 municipios de España y una lectura pública de sugerencias, sin pantalla. Esta spec es la pantalla: una segunda fila «Dónde» en la barra de filtros con un campo que sugiere municipios mientras se escribe y, al elegir uno, centra el mapa en él con un zoom que lo abarca. Es una funcionalidad vertical: del endpoint ya existente a la pantalla. No hay cambios en el backend ni en el contrato de la API.

**Privacidad:** lo que el visitante escribe solo viaja a la API de RentRadar (012, RF-8). No se usa ningún servicio de geocodificación ni de mapas de terceros para buscar, y no se guarda nada en el navegador.

### Hechos de partida (medidos el 07-12-2026 con el navegador sobre dev, sin cambios en el código)
Se miden con la barra y el panel de la 020 desplegados, salvo donde se dice. Rectángulos como x, y, ancho × alto en píxeles CSS.

| Medida | 375 × 667 | 667 × 375 | 1280 × 800 |
|---|---|---|---|
| Barra superior (009) | 0, 0, 375 × 56 | 0, 0, 667 × 56 | 0, 0, 1280 × 56 |
| Barra de filtros | 0, 56, 375 × 108 | 0, 56, 667 × 108 | 0, 56, 1280 × 64 |
| Campo de texto de la 008 | 12, 60, 351 × 48 | 12, 60, 643 × 48 | 12, 64, 376 × 48 |
| Fila de chips | 0, 108, 375 × 52 | 0, 108, 667 × 52 (contenido de 1 568 px, con desplazamiento) | 412, 57, 868 × 62 |
| Zona del mapa (lienzo) | 0, 164, 375 × 503 | 0, 164, 667 × 211 | 0, 120, 1280 × 680 |
| Atribución | 50,4, 164, 324,6 × 20 | 342,4, 164, 324,6 × 20 | 955,4, 120, 324,6 × 20 |
| Zoom («+» y «−») | 321, 194, 44 × 88 | 613, 194, 44 × 88 | 1226, 150, 44 × 88 |
| Zona pulsable del círculo «Filtros» | 0, 156, 44 × 44 | 0, 156, 44 × 44 | 400, 110, 44 × 44 |
| Zona pulsable del círculo «Resultados» (desplegado) | 165,5, 378,2, 44 × 44 | plegado: 311,5, 331, 44 × 44 | 378, 438, 44 × 44 |
| Panel | 0, 400,2, 375 × 266,8 | plegado | 0, 120, 400 × 680 |

Las capturas de estas medidas (una por ancho) están fuera del repositorio. De ellas salen:
- **Estructura de la barra** (008, por clases): por debajo de 900 px, columna de 108 px = 4 de relleno + formulario de 48 + chips de 52 + 4 de relleno; desde 900 px, una fila de 64 px con el formulario de 400 px a la izquierda y los chips a su derecha.
- **Los controles del mapa** ocupan 118 px desde el borde superior de la zona del mapa y, por debajo de 900 px, la atribución recorre todo el ancho a la derecha de x = 50. Cualquier lista que baje de la barra sobre el mapa cruza, por tanto, la atribución (ver D-1).
- **El mapa no limita el zoom** (por defecto de MapLibre, de 0 a 22); la vista inicial es zoom 11 sobre Valencia. La zona máxima de la 006 es de 6 grados cuadrados en el servidor; el cliente pide como mucho 5,5 (2 200 celdas de 0,05°) y mide ese tamaño sobre la zona visible ampliada 2 km y redondeada hacia fuera (`requestBox.ts`), no sobre la zona visible a secas.
- **Contrato de las sugerencias** (`backend/openapi.json`, `listMunicipalitySuggestions`): `GET /api/v1/public/municipalities/?q=` devuelve `{ results: [{ ine_code, name, province, latitude, longitude, area_hectares }], attribution }`. `area_hectares` figura como obligatorio en el contrato (`openapi.json` y `schema.gen.ts`); el cliente lo exige y una respuesta sin él es inválida (D-6, D-9). Errores: 400, 405 y 429, con el formato único de la 006. La descripción del contrato dice «por nombre o código INE»; la 012 solo define la búsqueda por nombre. Esta spec solo envía texto escrito por el visitante y no depende de lo que haga el servidor con dígitos.

## Usuarios
- **Visitante** (anónimo): escribe un lugar, elige una sugerencia y ve el mapa centrado. El usuario con sesión ve lo mismo: no hay propietario ni recurso ajeno.
- **Usuario con teclado o lector de pantalla**: maneja el campo, la lista y el borrado sin ratón y percibe los estados.
- **Visitante en móvil**: tiene el panel y el teclado virtual ocupando pantalla; la lista no puede tapar los controles del mapa.

## Historias de usuario
- HU-1. Como visitante, quiero escribir parte del nombre de un municipio y ver sugerencias con su provincia, para llegar a él sin arrastrar el mapa.
- HU-2. Como visitante, quiero que al elegir una sugerencia el mapa se centre en el municipio entero, para ver los bienes de esa zona sin ajustar el zoom.
- HU-3. Como visitante, quiero saber qué pasa mientras busco (cargando, sin resultados, demasiadas búsquedas, error), para no quedarme sin respuesta.
- HU-4. Como usuario de teclado o lector de pantalla, quiero recorrer la lista con flechas y elegir con Intro, para usar el buscador sin ratón.
- HU-5. Como visitante, quiero plegar la barra y que el buscador no estorbe, y borrar lo escrito de un toque.

## Definiciones
- **Fila «Dónde»**: la última fila de la barra de filtros, debajo de los chips: el campo de lugar y su botón de borrar.
- **Texto del lugar**: lo escrito en el campo, recortado por los extremos (012). Es **válido para buscar** con entre 2 y 64 caracteres.
- **Lista de sugerencias**: la lista desplegable bajo el campo. Muestra a la vez como máximo 5 opciones; si la API devuelve más (hasta 8), la lista se desplaza. Cierra con la cita de la fuente al pie, fuera del desplazamiento.
- **Opción**: una sugerencia, con su nombre y su provincia.
- **Cita**: la cadena `attribution` de la respuesta («Obra derivada de NGMEP CC-BY 4.0 ign.es»).
- **Círculo de igual área**: el círculo con la misma superficie que el municipio: radio = √(`area_hectares` × 0,01 km² ÷ π), centrado en el punto del municipio. Aproxima el tamaño del municipio sin conocer su forma.
- **Zona libre de centrado**: la parte de la zona del mapa que no tapan el panel desplegado (por debajo de 900 px, su franja inferior; desde 900 px, su columna de 400 px) ni los controles del mapa.
- **Zoom máximo de centrado**: el zoom que no se supera al centrar, aunque el municipio sea pequeño: 14 (D-3).
- **Cota de la zona máxima**: el zoom más bajo con el que el cuadro que la 006 pide para la zona visible (ampliado y redondeado) sigue dentro de la zona máxima menos el margen del cliente. Con un zoom menor el panel diría «Acerca el mapa para ver los bienes» y no habría petición.
- **Mapa cargado**: el mapa existe y su estilo se ha cargado (006, RF-13).
- **Anchos de verificación**: los de la 020: 375 × 667, 667 × 375 y 1280 × 800, más 899 y 900 px de ancho.

## Decisiones ya tomadas
| Decisión | Dónde queda |
|---|---|
| Sitio: segunda fila «Dónde» en la barra de filtros | RF-1 |
| Lista de hasta 5 opciones visibles con desplazamiento (la API devuelve hasta 8) y la cita al pie | RF-3 |
| La lista nunca tapa la atribución ni el zoom | RF-4 |
| Centrado por el círculo de igual área que la superficie, con zoom máximo y la cota de la zona máxima de la 006 | RF-8 |
| Una petición de bienes solo si cambia lo que se ve | RF-10 |
| Huecos: «Buscando…», borrar, no reabrir tras elegir, Intro con petición pendiente, error si el mapa no ha cargado, 429, menos de 2 caracteres sin petición | RF-2, RF-5, RF-6, RF-7, RF-9 |
| Con la barra plegada el buscador se oculta | RF-11 |
| La spec incluye el recálculo de la 020 (`--fold-bar-gap`, umbral de 522 px, aviso, `fold.test.ts`) y quita de `fold.test.ts` `expect(16 * 4)` y `FILTER_BAR.narrow` | RF-12 |

## Requisitos funcionales

### Campo y lista
- RF-1: EL SISTEMA muestra en la barra de filtros una fila «Dónde» con un campo de texto, la última de la barra, en los dos diseños (por debajo de 900 px y desde 900 px): por debajo de 900 px, debajo de los chips; desde 900 px, debajo del campo de texto y de los chips (D-2).
  - El campo tiene nombre accesible «Dónde», una ayuda visible (marcador) en castellano, un máximo de 64 caracteres y `autocomplete="off"`, como el campo de la 008, para que lo escrito no entre en el historial de autocompletado del navegador (D-14); sus controles miden al menos 44 px de alto.
  - Por debajo de 900 px la fila ocupa el ancho de la barra; desde 900 px el campo ocupa la columna izquierda de 400 px, alineado con el campo de texto de la 008.
  - Altura (D-15): la fila mide 52 px (4 px de separación y el campo de 48). Por debajo de 900 px la barra pasa de 108 a 160 px (4 + 48 + 52 + 52 + 4) y la zona del mapa a 375 × 667 de 503 a 451 px. Desde 900 px la barra pasa de 64 a 120 px (64 de la fila de siempre + 52 + 4 de relleno inferior) y la zona del mapa a 1280 × 800 de 680 a 624 px (800 − 56 − 120). Son cálculos: se comprueban con captura a 1280 × 800 y a 375 × 667, y si una medida real no coincide, se corrige esta spec antes de seguir.
  - Criterio: en los cinco anchos de verificación, la fila entera está dentro de la barra, no corta el círculo «Filtros», ni el campo ni los chips de la 008; el campo mide al menos 44 px de alto; el nombre accesible es «Dónde» y distinto del del campo de la 008; la barra mide 160 px por debajo de 900 px y 120 desde 900 px (±1).
  - Prueba: vitest del marcado (nombre, longitud máxima, `autocomplete`); verificación en navegador de medidas y posición.
- RF-2: CUANDO el texto del lugar es válido para buscar, EL SISTEMA pide las sugerencias a `GET /api/v1/public/municipalities/?q=` de la API de RentRadar; con menos de 2 caracteres tras recortar, no hace ninguna petición y cierra la lista.
  - Cada cambio del texto cancela la petición anterior sin terminar y nunca muestra su respuesta; las peticiones salen tras una espera de 300 ms como mínimo desde la última pulsación, sin más lógica de ritmo (D-11); el límite superado lo cubre RF-5.
  - Al escribir y al pegar, el cliente quita del texto los caracteres de control y de formato invisibles, con la misma definición que la 012 (las categorías Unicode Cc, Cf, Zl, Zp, Cs y Co, de `backend/apps/core/text.py`); si el servidor aun así responde 400, es el error genérico de RF-5 (D-12).
  - Las peticiones usan la dirección relativa, con el texto codificado, y sin credenciales distintas de las de la sesión.
  - Criterio: escribir «va» pide una vez tras la espera de 300 ms; escribir «v» o solo espacios no pide nada y cierra la lista; escribir rápido «valencia» deja una sola petición viva y la respuesta mostrada es la del último texto; pegar un texto con U+200B (formato) o con un carácter de control lo deja sin ellos; la lista de peticiones de red solo contiene el origen de la aplicación.
  - Prueba: vitest de la regla de petición (recorte, mínimo, espera, cancelación, respuesta tardía descartada) y de la limpieza de caracteres (cada categoría); verificación en navegador con la lista de peticiones.
- RF-3: EL SISTEMA muestra la lista de sugerencias bajo el campo, con las opciones en el orden que devuelve la API.
  - Cada opción muestra el nombre y la provincia (los 17 nombres repetidos se distinguen por la provincia); la zona pulsable de cada opción mide 44 px de alto como mínimo.
  - Se ven como máximo 5 opciones; con 6 a 8, la lista se desplaza dentro de su zona y la opción activa se mantiene a la vista.
  - Al pie, fuera de la zona que se desplaza, aparece la cita de la respuesta, siempre que la lista esté abierta con resultados.
  - La lista es un cuadro combinado accesible (campo con `role="combobox"`, lista con `role="listbox"`, opciones con `role="option"`, opción activa anunciada) y se maneja con teclado: flecha abajo y arriba mueven la opción activa, Intro elige, Escape cierra la lista sin borrar el texto, y la lista se cierra cuando el foco sale del conjunto que forman el campo, «Borrar lugar» y la lista; con la lista abierta, Tab pasa del campo a «Reintentar» si está (D-16).
  - Criterio: con 8 resultados, 5 opciones a la vista y las 3 restantes alcanzables con el desplazamiento y con las flechas; la cita visible al pie sin desplazar; recorrido solo con teclado sin que el foco salga del campo mientras la lista está abierta; los nombres de municipio se muestran como texto, sin interpretar marcado.
  - Prueba: vitest del reductor de la lista (opción activa, límites, cierre) y del marcado con roles; verificación en navegador con el árbol de accesibilidad y un recorrido con teclado.
- RF-4: EL SISTEMA coloca la lista de modo que nunca tape la atribución ni el zoom del mapa, ni el aviso flotante, y que no corte la zona pulsable de ningún círculo de la 020 (D-1).
  - Por debajo de 900 px la lista empieza a 24 px del borde superior de la zona del mapa, por debajo de la atribución, a la derecha de x = 48 (sin cortar el círculo «Filtros») y acaba a 8 px a la izquierda del zoom; desde 900 px empieza bajo el campo «Dónde», dentro de la columna de 400 px y sin llegar a la zona pulsable del círculo «Resultados».
  - Si el espacio libre es menor que las 5 opciones y la cita, la lista se acorta y se desplaza (en 667 × 375 caben menos opciones a la vez).
  - Criterio: con la lista abierta, en los cinco anchos, con la barra desplegada y con 1, 3, 5 y 8 resultados, el rectángulo de la lista no corta el de la atribución ni el del zoom (medidos con el navegador); el borde de la lista no sale de la pantalla.
  - Prueba: vitest de la función pura que calcula la altura disponible y el número de opciones a la vista; verificación en navegador con los rectángulos.

### Estados
- RF-5: EL SISTEMA muestra el estado de la búsqueda dentro de la lista y lo anuncia a los lectores de pantalla (región de estado):
  - mientras hay una petición sin terminar, «Buscando…»;
  - con una respuesta con resultados, su número («1 municipio» o «N municipios»), solo anunciado a los lectores de pantalla (D-17);
  - con una respuesta sin resultados, «No hay municipios con ese nombre»;
  - con el límite superado (429), un aviso que indica cuántos segundos esperar (`retry_after` de la respuesta, validado) y que no tapa el campo; no se reintenta solo;
  - con cualquier otro fallo (sin conexión, 400, 405, forma de respuesta inválida), un aviso genérico en castellano con la opción de reintentar, sin mostrar el texto de error del servidor;
  - con menos de 2 caracteres, ningún estado ni petición.
  - Criterio: cada estado se ve y se anuncia una vez por petición; un 429 simulado muestra los segundos; cortando la red aparece el aviso genérico y «Reintentar» pide de nuevo; no hay traza ni valor recibido en pantalla.
  - Prueba: vitest del reductor del estado de la búsqueda por cada resultado de la petición; verificación en navegador con una petición real, una sin resultados, un 429 y la red cortada.
- RF-6: EL SISTEMA muestra un botón de borrar en el campo mientras tiene texto.
  - Al pulsarlo, vacía el campo, cierra la lista, cancela la petición pendiente, devuelve el foco al campo y no mueve el mapa; con el campo vacío, el botón no está.
  - Criterio: zona pulsable de 44 × 44 px; nombre accesible «Borrar lugar»; tras pulsarlo, el foco está en el campo y la lista cerrada; la red no recibe ninguna petición nueva.
  - Prueba: vitest del reductor del campo (borrar vacía, cancela y cierra); verificación en navegador de medidas, foco y red.

### Elegir y centrar
- RF-7: CUANDO el visitante elige una opción (con ratón, tacto, o con Intro sobre la opción activa), EL SISTEMA cierra la lista, pone el nombre del municipio en el campo, centra el mapa (RF-8) y deja el foco en el campo, y la lista no se reabre hasta que el visitante edite el texto.
  - Intro sin opción activa: si la lista tiene resultados, elige la primera; si hay una petición pendiente, espera a la respuesta y elige la primera opción solo si el texto no ha cambiado; si se edita o se borra antes, no elige (D-4).
  - El campo conserva el nombre elegido hasta que el visitante lo edite, aunque mueva el mapa (D-5).
  - Criterio: tras elegir, el campo muestra el nombre, la lista está cerrada y no se reabre al recibir el foco ni al llegar una respuesta tardía; al teclear de nuevo vuelve a buscar.
  - Prueba: vitest del reductor (elegir cierra y bloquea la reapertura hasta editar; respuesta tardía descartada); verificación en navegador.
- RF-8: CUANDO se elige un municipio, EL SISTEMA centra el mapa en su punto con el zoom más alto que cumpla las tres condiciones siguientes:
  1. el círculo de igual área cabe entero en la zona libre de centrado, con 8 px de margen (D-7);
  2. no supera el zoom máximo de centrado (14, D-3);
  3. no baja de la cota de la zona máxima: ningún centrado deja el panel en «Acerca el mapa para ver los bienes».
  - La condición 3 gana a la 1 (D-10): si un círculo no cabe sin pasar de la cota, se muestra con la cota aunque no quepa. Con los datos reales y las disposiciones medidas (el mayor, Cáceres con 175 022,91 ha, pide 286 celdas frente al máximo de 2 200) ningún municipio la alcanza, así que esta regla se verifica solo en vitest.
  - El punto del municipio queda en el centro de la zona libre de centrado, no en el del mapa, para no quedar bajo el panel desplegado ni bajo los controles.
  - El movimiento es de 200 ms como mucho; con movimiento reducido pedido por el usuario es inmediato (016).
  - Criterio: con un municipio pequeño (zoom máximo), uno mediano (el círculo toca los bordes de la zona libre, con un margen de 8 px) y uno muy grande (cota), a 375 × 667 con el panel desplegado y plegado, a 667 × 375 y a 1280 × 800, el centro del municipio queda en el centro de la zona libre (±2 px) y su círculo no sale de ella salvo en el caso de la cota; el panel nunca muestra «Acerca el mapa» tras centrar.
  - Prueba: vitest de la función pura de centrado (radio desde las hectáreas, zoom por condición, orden de prioridad, límites en cada condición y zona libre sin sitio); verificación en navegador con capturas.
- RF-9: SI el mapa no está cargado cuando se elige una opción (cargando; con el estilo fallido no hay barra, 020 RF-15), ENTONCES EL SISTEMA no mueve nada, mantiene el texto y muestra en la lista un aviso en castellano de que el mapa aún no está disponible; la opción puede volver a elegirse cuando cargue.
  - Criterio: con el estilo del mapa retrasado (el mapa aún cargando), elegir una opción muestra el aviso y no hay error en consola; cuando el mapa carga, volver a elegirla centra el mapa. Con el estilo fallido la barra no se muestra (020, RF-15) y, tras «Reintentar» con éxito, vuelve con la lista cerrada y el texto conservado (D-18).
  - Prueba: vitest de la regla (mapa no cargado → aviso, sin centrado); verificación en navegador con el estilo bloqueado.
- RF-10: CUANDO el mapa queda quieto tras centrar, EL SISTEMA pide los bienes de la zona visible nueva con las reglas de la 006 y no hace ninguna petición si el cuadro pedido es el mismo que el de la petición anterior; elegir una opción no genera más de una petición de bienes.
  - Criterio: contadas las peticiones a la API de bienes tras terminar el movimiento y la espera de la 006: una al centrar en un municipio fuera de la zona visible y ninguna al elegir uno cuyo cuadro pedido coincide con el actual; las tarjetas del panel son las de los círculos de la zona nueva.
  - Prueba: vitest de la regla de petición con y sin cambio de cuadro; verificación en navegador con la lista de red.

### Plegado y recálculo de la 020
- RF-11: MIENTRAS la barra de filtros está plegada (020), EL SISTEMA no muestra la fila «Dónde», cierra la lista, cancela cualquier petición de sugerencias pendiente y conserva el texto escrito y el municipio elegido al desplegarla.
  - Criterio: con la barra plegada ni el campo ni la lista están en pantalla ni en el árbol de accesibilidad ni se alcanzan con Tab; al desplegarla, el campo muestra el mismo texto con la lista cerrada y sin petición; plegar con la lista abierta no deja el foco en `body` (pasa al círculo «Filtros»).
  - Prueba: vitest del estado (plegar cierra y cancela, conserva el texto); verificación en navegador.
- RF-12: EL SISTEMA recalcula las medidas de la 020 que dependen de la altura de la barra de filtros, con la fila «Dónde» añadida, sin números copiados a mano:
  - `--fold-bar-gap` (hueco entre el borde de la última fila y el de la barra) y la posición del círculo «Filtros» se recalculan según qué fila queda abajo: con la fila «Dónde» abajo, el hueco es el de su relleno inferior (4 px, en los dos diseños, frente a los 8 y 10 px de hoy); el círculo sigue sin cortar ningún campo ni chip en los cinco anchos y en los dos estados (020, RF-1, D-12);
  - la zona del mapa que gana la barra plegada pasa a 160 px por debajo de 900 px y a 120 px desde 900 px (020, RF-5);
  - el umbral por debajo de 900 px de ancho a partir del cual el panel empieza plegado sube con la altura nueva de la barra (hoy 522 px de alto con una barra de 108 px; con una fila nueva de 52 px, el cálculo da 574 px: es un cálculo, no una medida, y el plan lo confirma con la altura real de la fila). La regla de `coversMapControls` ya recibe la altura de la zona del mapa leída de la página, así que no cambia; lo que cambia son las medidas de los tests y de esta spec (020, RF-13);
  - el aviso flotante (020, RF-14) sigue anclado a donde acaban los controles del mapa, que baja lo que crece la barra;
  - `fold.test.ts` deja de afirmar `expect(16 * 4).toBe(FILTER_BAR.wide)` y deja de definir `FILTER_BAR.narrow`; la altura de la barra se lee de las clases de `FilterBar` y no se copia en el test; lo que quede sin uso tras quitarlo se quita también;
  - `foldState.test.ts` también copia la altura de la barra (`FILTER_BAR_NARROW_PX`, `FILTER_BAR_WIDE_PX`) y el 521 y el 522 de alto: se recalculan con la altura nueva y no se dejan como números copiados.
  - Criterio: a 375 × 667 (zona del mapa de 451 px con la barra de 160 px) y a 1280 × 800 (barra de 120 px y zona del mapa de 624 px, con captura) el panel sigue empezando desplegado y sin tapar ningún control; con 899 px de ancho, el panel empieza plegado en el alto límite del umbral nuevo y desplegado un píxel por encima; el círculo «Filtros» mantiene 28 px visibles y 44 × 44 de zona, sin cortar el campo «Dónde»; el aviso, provocado como en la 016, no corta ningún control del mapa; los vitest de la 020 y los nuevos, en verde.
  - Prueba: vitest de la regla del umbral con las medidas nuevas y en el límite, y de `fold.css` leído como texto; verificación en navegador a los cinco anchos, con los dos estados de la barra, y capturas.

### Privacidad y entrada
- RF-13: EL SISTEMA no envía el texto del lugar a ningún servicio que no sea la API de RentRadar, no lo guarda en el navegador (ni almacenamiento local, ni de sesión, ni cookies) y valida la forma de la respuesta antes de usarla.
  - La respuesta se valida con un esquema estricto de los campos usados: `results` (hasta 8 elementos), `ine_code`, `name`, `province`, `latitude` (de −90 a 90) y `longitude` (de −180 a 180) como números finitos, sin rectángulos de España (D-13), `area_hectares` obligatorio, positivo y finito (D-6), y `attribution` como texto; una respuesta que no encaja se trata como fallo (RF-5), nunca se usa a medias.
  - Criterio: las peticiones de red de una sesión de búsqueda solo van al origen de la aplicación; tras buscar, elegir y borrar, el almacenamiento local y el de sesión siguen vacíos y las cookies no cambian; una respuesta con un campo de tipo erróneo, sin `area_hectares`, con coordenadas fuera de rango o con más de 8 resultados muestra el aviso de RF-5.
  - Prueba: vitest del esquema (válida, cada campo con un tipo erróneo, fuera de rango, de más y de menos) y de la petición (dirección relativa, texto codificado, sin credenciales cruzadas), con prueba de mecanismo; verificación en navegador del almacenamiento y de la red.

## Requisitos no funcionales
- **Permisos y datos**: sin endpoints nuevos, sin datos personales nuevos y sin cambios de contrato: `backend/openapi.json` y los tipos generados no cambian. El anónimo y el usuario ven lo mismo.
- **Accesibilidad y móvil (constitución, punto 7)**: se diseña a 375 px y se amplía. Controles de 44 px como mínimo, uso completo con teclado, foco visible con el anillo de la 016 y etiquetas accesibles. Verificación en navegador a 375 y 1280 px, sin errores en consola.
- **Movimiento**: las animaciones duran 200 ms como mucho; con movimiento reducido no las hay (016).
- **Rendimiento**: una petición de sugerencias viva a la vez (RF-2); a lo sumo una petición de bienes por elección (RF-10).
- **Idioma (constitución, punto 8)**: los textos y nombres accesibles, en castellano; código, identificadores y ficheros, en inglés.
- **Dependencias**: ninguna nueva (constitución, punto 1). El esquema se escribe con la biblioteca de validación que ya usa el cliente y la lista, con el marcado propio.
- **Cita de la fuente**: la cita se muestra siempre que se muestran sugerencias (RF-3); con la lista cerrada no es obligatoria.

## Casos límite
- Texto de 1 carácter, de solo espacios o borrado hasta quedar con 1: ni petición ni estado, lista cerrada (RF-2).
- Texto de 64 caracteres: se acepta; el campo no deja escribir el 65 (RF-1).
- Municipios con nombres dobles («Ayala/Aiara») o con comas («Castell d'Aro, Platja d'Aro i s'Agaró»): se muestran enteros; el nombre largo se corta con puntos suspensivos sin tapar la provincia (RF-3).
- Un homónimo («La Zarza»): se distingue por la provincia (RF-3).
- La respuesta llega tras escribir otra cosa o tras elegir: se descarta (RF-2, RF-7).
- Elegir el mismo municipio dos veces seguidas: el mapa se centra igual y no hay petición de bienes si el cuadro es el mismo (RF-8, RF-10).
- El visitante arrastra el mapa después de elegir: el campo conserva el nombre hasta que se edite (D-5).
- Plegar el panel o girar el móvil con la lista abierta: la lista se recoloca o se cierra sin tapar controles (RF-4); la zona libre de centrado cambia con el panel (RF-8).
- El teclado virtual del móvil reduce la altura disponible: la lista se acorta y se desplaza (RF-4); no se mide con teclado real en esta spec (riesgo aceptado).
- Municipio muy grande (Cáceres): el zoom es la cota y el panel sigue mostrando bienes (RF-8).
- Respuesta sin `area_hectares`, o con uno no positivo o no finito: respuesta inválida y error genérico (RF-5, RF-13, D-6).

## Fuera de alcance
- Buscar direcciones, calles, códigos postales, provincias, comunidades o entidades de población.
- Marcador o contorno del municipio en el mapa; filtrar los bienes por municipio (012).
- Historial de búsquedas y recordar el último lugar; geolocalización del visitante.
- Cambios en la API o en la carga de municipios (012).
- La home (spec 024), que reutiliza este buscador.
- Cambiar el plegado de la 020 más allá del recálculo de RF-12.

## Riesgos propuestos para aceptar
- La ñ cuenta como letra distinta de la n (012): «logrono» no encuentra Logroño.
- El punto del municipio es el centroide de su núcleo principal, no el del término: el centrado puede no coincidir con lo que el visitante espera; el círculo de igual área aproxima el tamaño, no la forma.
- El texto buscado queda en el registro de accesos del servidor de desarrollo y del proxy hasta la spec 011 (012).
- El teclado virtual no se mide con un teclado real.
- Las medidas nuevas de la barra y la lista se verifican en el navegador y no tienen test automático que las vigile; solo la lógica pura y lo leído de `fold.css`.

## Decisiones de la clarificación
Todas cerradas con la aprobación de la spec. D-1 a D-10 son las recomendaciones de las dudas del borrador, con el coste que se acepta.

| Id | Duda | Decisión | Dónde queda |
|---|---|---|---|
| D-1 | Colocación de la lista frente a la atribución, el zoom y el círculo «Filtros» | Bajo la atribución, a 24 px del borde de la zona del mapa, a la izquierda del zoom con 8 px de margen y, por debajo de 900 px, a la derecha de x = 48. Coste: la lista queda separada del campo y a 667 × 375 caben 2 o 3 opciones | RF-4 |
| D-2 | Orden de las filas | «Dónde» es la última fila: debajo de los chips por debajo de 900 px y debajo del campo y de los chips desde 900 px; el hueco del círculo «Filtros» se recalcula. Coste: `--fold-bar-gap` baja de 8 y 10 px a 4 px | RF-1, RF-12 |
| D-3 | Zoom máximo de centrado | 14. Con 15 un municipio pequeño pierde el contexto; con 13 se ven cuadros mayores | RF-8 |
| D-4 | Intro con una petición pendiente y sin opción activa | Espera a la respuesta y elige la primera opción si el texto no ha cambiado. Coste: un estado más en el reductor, que se cancela al editar o al borrar | RF-7 |
| D-5 | El campo y el mapa | El campo conserva el nombre elegido hasta que se edite. Coste: puede decir «Cáceres» con el mapa en otro sitio | RF-7 |
| D-6 | Sin `area_hectares` | El contrato lo exige y el esquema estricto lo rechaza: una respuesta sin él es inválida y acaba en error genérico; no hay rama de zoom por defecto. Coste: un fallo del servidor en ese campo deja sin buscador hasta que se corrija | RF-13 |
| D-7 | Zona libre y margen | Centrar en la zona libre con 8 px de margen. Coste: depende de las medidas de la 020 | RF-8 |
| D-8 | Cita | Solo al pie de la lista; la 024 la repite en sus créditos | RF-3 |
| D-9 | Contrato de la 012 | El contrato ya marca `area_hectares` como obligatorio: no se toca; el cliente lo exige (D-6) y busca solo por nombre. La descripción «por nombre o código INE» de la operación, que promete más de lo que hace, es un /sdd-change de la 012, aparte | RF-13 |
| D-10 | Cota de la zona máxima frente al círculo | La cota gana: un municipio muy grande se muestra con la cota aunque su círculo no quepa | RF-8 |
| D-11 | Ritmo de las peticiones | Espera de 300 ms como mínimo desde la última pulsación, sin más lógica; el 429 lo cubre RF-5 | RF-2 |
| D-12 | Caracteres de control y de formato en el campo | El cliente los quita al escribir y al pegar, con la definición de la 012; si el servidor aun así responde 400, error genérico | RF-2 |
| D-13 | Rangos del esquema | Sin rectángulos de España: tipos, números finitos y rangos de latitud y longitud; no hay test que lea un origen | RF-13 |
| D-14 | Autocompletado del navegador | `autocomplete="off"` en el campo «Dónde» | RF-1 |
| D-15 | Altura de la barra con la fila nueva | 160 px por debajo de 900 px y 120 desde 900 px, con el cálculo en RF-1; se comprueba con captura a 1280 × 800 y a 375 × 667 | RF-1, RF-12 |
| D-16 | Teclado y «Reintentar» | La lista se cierra cuando el foco sale del conjunto campo, «Borrar lugar» y lista, no con cualquier Tab: así «Reintentar» se alcanza con el teclado | RF-3 |
| D-17 | Anuncio con resultados | Una región de estado oculta anuncia «N municipios»; el texto visible no cambia | RF-5 |
| D-18 | RF-9 con el estilo fallido | No puede darse (la barra no se muestra); se verifica con el estilo retrasado | RF-9 |

## Dudas abiertas
Ninguna.

Aceptado como riesgo (sin decisión): teclado virtual sin medir; un solo idioma; sin caché propia de sugerencias más allá de la del navegador (012: `private, max-age=60`); 13 RF, por debajo del tope de 15 y por encima del objetivo de 8, porque cada uno trae su prueba y fusionarlos quitaría trazabilidad; dos avisos de la consola (no errores) del estilo del mapa de terceros (`highway-shield-non-us` y `highway-shield-us-interstate`), que ya salen sin cambios en el código.

## Criterios de finalización
- Los tests de vitest, `npm run build` y `npx eslint` de los ficheros tocados, en verde.
- Cada RF con su test automático o, si es de interfaz, su verificación en navegador registrada en `validation.md`.
- Verificación con Chrome DevTools a 375 × 667, 667 × 375 y 1280 × 800, y a 899 y 900 px: medidas de la fila, de la lista, de los círculos de la 020 y del aviso; capturas; recorrido solo con teclado; consola sin errores. Contraste solo si la spec trae colores nuevos o pone algo sobre el mapa (la lista se pone sobre el mapa: se mide).
- Una petición real de punta a punta: buscar un homónimo, un nombre doble y una búsqueda sin resultados, elegir y comprobar el centrado y la petición de bienes.
- `git diff` de la rama sin cambios en `backend/`, en `backend/openapi.json`, en los tipos generados ni en `package.json` y su fichero de bloqueo.
- Pruebas de mecanismo: solo en RF-13 (el texto no sale hacia terceros).
