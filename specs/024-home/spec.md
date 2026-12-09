# Spec 024 — Página de inicio
Estado: aprobada
Depende de: spec 026 (buscador de municipios: esta spec lo reutiliza y separa la colocación de su lista de las medidas del mapa), spec 008 (campo de texto y botones de categoría: esta spec los reutiliza y los separa de la barra de filtros del mapa), spec 006 (mapa público, vista inicial y peticiones de bienes), spec 020 (estado inicial del plegado), spec 009 y spec 015 (barra superior, sesión, entrada y registro), spec 016 (sistema visual, anillo de foco y movimiento) y spec 012 (cita de la fuente de los municipios).
Relacionada con: spec 011 (despliegue como demostración con el registro cerrado), spec 014 (cuenta y legal) y spec 027 (registro con aprobación del responsable), que aún no existen.

## Contexto y objetivo
Hoy, quien abre RentRadar aterriza directamente en el mapa de Valencia sin saber qué es ni que es una demostración. La dirección compartida no trae descripción ni vista previa, y no hay aviso legal, privacidad ni créditos de los datos. El proyecto se desplegará primero como demostración (011), así que la primera pantalla tiene que decir qué es, qué se puede ver sin sesión, cómo pedir una cuenta de demostración y quién está detrás.

Esta spec añade una página de inicio pequeña, con un formulario de búsqueda sobre un collage de fotos. El formulario pregunta «¿Qué buscas?», con el campo de texto y los botones de categoría del mapa, y «¿Dónde?», con el buscador de municipios de la 026. Los dos se reutilizan sin duplicarlos: el mismo campo, la misma lógica y los mismos textos sirven a la página de inicio y al mapa. Elegir un municipio solo rellena el campo; el botón «Buscar» lleva al mapa con lo que esté puesto: el texto y la categoría filtran los bienes y el municipio centra el mapa. Lo que no esté puesto, el mapa lo deja como en su estado inicial. La página explica además que es una demostración, que sin iniciar sesión se ven el mapa y los bienes y que el acceso con una cuenta de demostración se da a quien lo pida, con un enlace de contacto. Termina en un pie con «Aviso legal», «Privacidad» y la línea de créditos de los municipios, y el aviso legal cita, por cortesía, a los autores de las fotos del collage. Se completan los metadatos estáticos de la página (descripción, Open Graph e icono) y se retira de ella la preconexión al servidor de teselas, para que la página de inicio no abra ninguna conexión con terceros. Las fotos del collage van dentro del repositorio y las sirve la propia aplicación. Es una funcionalidad vertical que va de la pantalla al navegador, sin cambios en el backend ni en el contrato de la API.

**Privacidad:** lo que el visitante escribe en «Dónde» solo viaja a la API de RentRadar (026, RF-13), y lo escrito en «¿Qué buscas?», solo desde el mapa y a esa misma API. Lo puesto en el formulario pasa al mapa sin ir en la dirección (D-3), no se guarda nada en el navegador y la página de inicio no se conecta con ningún tercero (D-4), tampoco para las fotos.

### Hechos de partida (leídos del repositorio el 07-12-2026; las medidas de la pantalla actual, tomadas en el navegador el mismo día)
- **Rutas.** Antes de pintar, `/` y `/map/` se sustituyen por `/map` en el historial, sin añadir entrada.
  - Existen `/map`, `/login` y `/register`. `/login/` y `/register/` se normalizan a su forma sin barra final. Cualquier otra dirección, incluida `/index.html`, muestra la página no encontrada.
  - El logo de la barra superior lleva a `/map`, igual que el enlace «Ir al mapa» de la página no encontrada.
  - Entrar o registrarse con éxito, o abrir la entrada o el registro con la sesión ya iniciada, lleva a `/map` sustituyendo la entrada del historial. Salir no cambia de página.
  - No existen página de inicio, aviso legal ni privacidad.
  - La raíz llega siempre como `/`: no hay una variante «sin barra final».
- **Marco de las páginas.** La barra superior (009) y una zona de contenido de alto fijo envuelven todas las rutas. Cada página que necesite desplazarse en vertical lo hace dentro de esa zona. Al cambiar de página, el foco pasa a la zona.
- **Buscador de la 026.** Tiene tres piezas:
  - una máquina de estados que, al elegir, pide centrar el mapa; si el mapa no está cargado, pasa a «El mapa aún no está disponible. Vuelve a elegir cuando cargue.» y no elige (026, RF-9);
  - un controlador que recibe del mapa si está listo y qué hacer al centrar;
  - el campo.

  El campo coloca su lista leyendo la zona del mapa, la atribución, el zoom y el círculo «Resultados» (026, RF-4). En una página sin mapa esas referencias no existen. Con la barra de filtros desplegada y 8 resultados, a 667 × 375 la lista mide 83 px y deja 1 opción entera.
- **Centrado (026, RF-8).** Necesita la sugerencia completa (latitud, longitud y superficie) y la zona libre de centrado, que se mide en el momento con el panel, la atribución y el zoom. El estado del buscador del mapa se crea vacío cada vez que se muestra el mapa.
- **Carga del mapa (006).** Al terminar de cargar, el mapa pide enseguida los bienes de la vista inicial (Valencia, zoom 11), con los filtros que tenga la página, vacíos al abrirla.
- **Campo de texto y categorías (008).** Viven en la barra de filtros del mapa, dentro de su formulario de búsqueda: el campo (nombre accesible «Buscar por título», marcador «Buscar…», máximo de 64 caracteres y botón «Borrar texto») y un grupo «Categorías» con 12 botones, de los que solo uno puede estar activo (pulsar el activo lo desactiva). Con algún filtro activo, el formulario muestra además «Quitar filtros». La barra tiene alto fijo: 160 px por debajo de 900 px y 120 desde 900 px (026, D-15).
- **Estado de los filtros.** El texto y la categoría viven en la página del mapa, que los crea vacíos cada vez que se muestra. Al pedir bienes, el texto se recorta y pierde los caracteres de control.
- **Imágenes.** Las únicas imágenes del repositorio son el icono de la aplicación y las doce imágenes de categoría (WebP de 144 px). No hay fotos.
- **Página estática.** Es una sola para toda la aplicación y hoy declara:
  - el título «RentRadar»;
  - el icono SVG;
  - el color de tema blanco;
  - el esquema de color claro;
  - una preconexión al servidor de teselas del mapa, un tercero, que se abre en cualquier ruta.

  No declara descripción ni Open Graph. Un test exige hoy exactamente esos metadatos, incluida la preconexión, y un solo icono.
- **Código del mapa.** Se descarga con la aplicación en cualquier ruta, sin carga diferida. Está anotado como deuda para la 011.
- **Cuentas de demostración.** El comando de demostración, que solo se ejecuta en desarrollo o en test, crea el propietario de demostración con una contraseña aleatoria en cada ejecución. No hay ninguna credencial de demostración conocida ni publicable, y esta spec no pone ninguna en el frontend ni en la construcción. El registro está abierto (009); la 011 prevé cerrarlo.
- **Cita de la fuente.** La API de municipios devuelve la cita «Obra derivada de NGMEP CC-BY 4.0 ign.es» y la 026 la muestra al pie de su lista. La 026 (D-8) deja a esta spec repetirla en los créditos.
- **Dominio e imagen.** El dominio está comprado y aún sin desplegar, y no hay imagen de portada.

## Usuarios
- **Visitante** (anónimo): ve la página de inicio, busca qué y dónde o va al mapa, y lee la explicación, el aviso legal y la privacidad.
- **Usuario con sesión**: ve la misma página de inicio y las mismas páginas legales; solo cambia la barra superior (009). No hay propietario ni recurso ajeno.
- **Usuario con teclado o lector de pantalla**: recorre la página, el buscador y el pie sin ratón.
- **Previsualizador de enlaces** (mensajería, redes, buscadores): lee solo la página estática, sin ejecutar código.
- **Responsable**: aporta el texto del aviso legal y de la privacidad y el enlace de contacto para pedir una cuenta de demostración, y aprueba los textos de la página y las fotos. No es un rol de la aplicación.

## Historias de usuario
- HU-1. Como visitante, quiero que la primera pantalla me pregunte qué busco y dónde, y me lleve al mapa con eso puesto, para no empezar arrastrando el mapa a ciegas.
- HU-2. Como visitante, quiero saber que es una demostración, qué puedo ver sin sesión y cómo pedir una cuenta de demostración, para no esperar alquileres reales.
- HU-3. Como persona que recibe un enlace, quiero ver un título y una descripción al previsualizarlo, para saber de qué trata antes de abrirlo.
- HU-4. Como visitante, quiero encontrar el aviso legal, la privacidad y los créditos de los datos y de las fotos, para saber quién está detrás y de dónde salen los datos y las fotos.
- HU-5. Como visitante que vuelve atrás o recarga, quiero que el mapa no me lleve otra vez a una búsqueda que ya dejé, para que el historial se comporte como espero.
- HU-6. Como visitante, quiero ver fotos de lo que se puede alquilar en la primera pantalla, para entender de un vistazo qué es RentRadar.

## Definiciones
- **Página de inicio**: la pantalla de `/` (D-1).
- **Buscador de la 026**: el campo «Dónde», su lista, sus estados, su botón «Borrar lugar», la cita al pie y sus textos, con el comportamiento de los RF-2, RF-3, RF-5, RF-6, RF-7 y RF-13 de la 026.
- **Lugar elegido**: la sugerencia que el visitante elige en la página de inicio, con su código, nombre, provincia, latitud, longitud y superficie.
- **Lo puesto**: lo que tiene el formulario de la página de inicio al pulsar «Buscar»: el texto de «¿Qué buscas?», si no queda vacío tras recortarlo; la categoría activa; y el lugar elegido. Un texto en «¿Dónde?» sin elegir de la lista no es un lugar y impide la navegación (RF-11, D-14).
- **Llegada con búsqueda**: la visita a `/map` que empieza al pulsar «Buscar» con algo puesto en la página de inicio y acaba al salir de `/map`. Sin nada puesto no hay llegada con búsqueda: el mapa se muestra como al abrir `/map`.
- **Aplicar el lugar**: poner su nombre en el campo «Dónde» del mapa y centrar el mapa en él con la regla de la 026 (RF-8).
- **Mapa cargado**: el mapa existe y su estilo se ha cargado (006, RF-13; 026).
- **Páginas legales**: «Aviso legal» (`/legal`) y «Privacidad» (`/privacy`).
- **Pie**: la zona final de la página de inicio y de las páginas legales, con los enlaces legales y la línea de créditos.
- **Collage**: el conjunto de fotos que hace de fondo del formulario en la página de inicio (RF-12).
- **Anotación de las fotos**: el fichero junto a las fotos con el autor, la dirección de su página y la licencia de cada una (RF-12).
- **Créditos de las fotos**: la sección de `/legal` que cita a los autores de las fotos del collage, generada de la anotación de las fotos (RF-10, D-22).
- **Enlace de contacto**: el enlace con el que el visitante pide una cuenta de demostración. Lo fija el responsable; hasta entonces, en la spec figura como `[ENLACE DE CONTACTO: lo fija el responsable]` y no se inventa (D-2).
- **Anchos de verificación**: 375 × 667 y 1280 × 800, más 667 × 375, el caso apretado en altura de la 020 y la 026. La página de inicio no cambia de disposición a 900 px; si el plan la cambia, se añaden 899 y 900 px.

## Requisitos funcionales
Esta spec tiene 12 RF (D-21).

### Rutas
- RF-1: EL SISTEMA resuelve las direcciones así:
  - `/` muestra la página de inicio, sin redirigir (D-1);
  - `/map` muestra el mapa;
  - `/map/` se sustituye por `/map`, como hoy;
  - `/legal` y `/privacy` muestran las páginas legales, y `/legal/` y `/privacy/` se sustituyen por su forma sin barra final, sin añadir entrada al historial;
  - `/login`, `/register` y sus formas con barra final no cambian, y entrar o registrarse con éxito sigue llevando a `/map`;
  - cualquier otra dirección muestra la página no encontrada, también `/index.html`, `/home`, `/legal/x` y `/LEGAL`.

  El logo de la barra superior lleva a `/`. El enlace «Ir al mapa» de la página no encontrada no cambia.
  - Criterio:
    - abrir `/` muestra la página de inicio y la dirección sigue siendo `/`;
    - abrir `/map/`, `/legal/` o `/privacy/` deja la forma sin barra final y Atrás no vuelve a la forma con barra;
    - el logo lleva a `/` sin recargar la página;
    - entrar con éxito lleva a `/map`.
  - Prueba: vitest de la resolución de rutas (cada ruta nueva, sus formas con barra final y las variantes que dan 404) y de la normalización; verificación en navegador.

### Página de inicio y buscador
- RF-2: EL SISTEMA muestra en la página de inicio un único formulario de búsqueda, sobre un fondo sólido (RF-12), con:
  - un título de nivel 1 (D-9);
  - una sección de nivel 2 «¿Qué buscas?» con el campo de texto y los botones de categoría del mapa (008), con el mismo nombre accesible «Buscar por título», el mismo marcador «Buscar…», el mismo grupo «Categorías», el mismo «Borrar texto» y la misma lógica;
  - una sección de nivel 2 «¿Dónde?» con el buscador de la 026, con el mismo campo, la misma lógica y los mismos textos (nombre accesible «Dónde», marcador «Municipio…», estados, «Borrar lugar», «Reintentar» y cita);
  - el botón «Buscar» (RF-11);
  - un enlace «Ver el mapa» que lleva a `/map` con la vista inicial (D-19).

  El campo de texto, las categorías y el buscador de municipios, con su lógica y sus textos, existen una sola vez y los usan la página de inicio y el mapa. Sacar el campo de texto y las categorías de la barra de filtros del mapa, y separar la colocación de la lista de las medidas del mapa, entra en el alcance de esta spec. La página de inicio no muestra «Quitar filtros».
  - Criterio:
    - en la página de inicio, escribir en cada campo, ver los estados, recorrer la lista con el teclado, borrar, reintentar y activar o desactivar una categoría se comportan como en el mapa (008 y 026, RF-2, RF-3, RF-5, RF-6 y RF-13);
    - los vitest de la 008 y de la 026 siguen en verde sin cambiar sus casos;
    - en el código no hay una segunda copia del campo de texto, de las categorías, del buscador ni de sus textos;
    - la página tiene una sola región de búsqueda y ningún formulario dentro de otro;
    - en el mapa, la barra de filtros mide lo mismo que antes (160 px por debajo de 900 px y 120 desde 900 px) y se comporta igual;
    - el botón «Buscar» y el enlace «Ver el mapa» miden al menos 44 px de alto.
  - Prueba: vitest del marcado de la página (título, secciones, campos con sus nombres accesibles, grupo de categorías, botón y enlace) y de la barra del mapa sin cambiar sus casos; verificación en navegador con el árbol de accesibilidad y un recorrido con teclado.
- RF-3: EL SISTEMA coloca la lista de sugerencias de la página de inicio justo debajo del campo «Dónde» y con su ancho.
  - La lista no sale de la pantalla. Si no caben las 5 opciones y la cita, se acorta y se desplaza dentro de su zona, como en la 026.
  - Al desplazar la página con la lista abierta, la lista sigue pegada al campo.
  - En el mapa, la colocación no cambia: la 026 (RF-4) se sigue cumpliendo.
  - Criterio:
    - con 1, 5 y 8 resultados, a los tres anchos de verificación, el borde superior de la lista queda bajo el campo, a 4 px como mucho, y sus bordes izquierdo y derecho coinciden con los del campo (±1 px);
    - a 1280 × 800, con la página sin desplazar, se ven 5 opciones y la cita;
    - a 375 × 667, con la página sin desplazar, se ven al menos 3 opciones enteras; límite que se registra: la emulación del navegador no muestra el teclado del móvil, así que no se mide con él;
    - a 667 × 375 la lista se acorta y se desplaza; cuántas opciones enteras deja no lo fija esta spec: se mide en la validación y se registra como límite (en el mapa actual, a ese ancho, deja 1 de 8);
    - tras desplazar la página con la lista abierta, la lista sigue bajo el campo (±1 px);
    - en el mapa, los criterios de la 026 (RF-4) se vuelven a medir a 375 × 667, 667 × 375, 1280 × 800, 899 y 900 px con la barra desplegada.
  - Prueba: vitest de la colocación sin mapa (función pura) y, sin cambiar sus casos, de la colocación en el mapa; verificación en navegador con los rectángulos.
- RF-4: CUANDO el visitante elige una opción en la página de inicio (con ratón, con tacto o con Intro, incluido Intro con una petición pendiente, 026 D-4), EL SISTEMA cierra la lista, pone el nombre del municipio en el campo «Dónde», deja el foco en el campo y guarda el lugar elegido para «Buscar» (RF-11).
  - No navega, no centra nada y no pide bienes.
  - En la página de inicio nunca se muestra «El mapa aún no está disponible».
  - Editar el campo, «Borrar lugar» o borrar el texto descartan el lugar elegido.
  - Criterio:
    - elegir una opción deja la dirección en `/`, el nombre en el campo, la lista cerrada y el foco en el campo, y la red sin ninguna petición de bienes;
    - la lista no se reabre al recibir el foco hasta que se edite el texto (026, RF-7 y D-5);
    - tras elegir y editar el campo, el lugar ya no está elegido: «Buscar» no navega y muestra el aviso de RF-11.
  - Prueba: vitest de que, en la página de inicio, elegir siempre produce el lugar elegido y nunca el estado «mapa no disponible», y de que editar o borrar lo descarta; verificación en navegador con la red.

### Llegada al mapa con una búsqueda
- RF-5: CUANDO el mapa se muestra tras pulsar «Buscar» con algo puesto (llegada con búsqueda), EL SISTEMA aplica la búsqueda una sola vez:
  - el texto y la categoría puestos están en los filtros del mapa desde que se muestra: la barra los enseña (el texto en su campo, la categoría activa) y la primera petición de bienes los lleva (D-18);
  - CUANDO el mapa termina de cargar con un lugar puesto, lo centra con la regla de la 026 (RF-8), con la zona libre de centrado que deja el estado inicial del plegado de la 020 (RF-13); el centrado es inmediato, sin el movimiento de 200 ms de la 026, porque el visitante no ha visto la vista anterior;
  - pide una sola petición de bienes: la de la zona del lugar si lo hay y la de la vista inicial si no, siempre con el texto y la categoría puestos; no pide la vista inicial sin ellos;
  - ninguna respuesta de una petición distinta de esa pisa la búsqueda: si llegara una, por ejemplo la de la vista inicial sin los filtros, se descarta y no cambia ni el panel ni los círculos.

  Desde que se muestra el mapa, con un lugar puesto, el campo «Dónde» enseña su nombre con la lista cerrada. La lista no se reabre al recibir el foco hasta que el visitante edite el texto (026, RF-7 y D-5).

  Solo para la llegada con búsqueda, esto sustituye al aviso de la 026 (RF-9). Lo que se elige en el propio mapa antes de que cargue sigue dando ese aviso.
  - Criterio:
    - con un municipio pequeño, uno mediano y Cáceres, a 375 × 667, 667 × 375 y 1280 × 800, el centro del municipio queda en el centro de la zona libre (±2 px) como en la 026 (RF-8);
    - con cada combinación (solo texto, solo categoría, texto y categoría, solo lugar, y las tres cosas), en la red hay exactamente una petición a la API de bienes desde que se muestra el mapa hasta que queda quieto; su consulta lleva exactamente el texto y la categoría puestos, y su cuadro contiene el lugar si lo hay;
    - el panel y los círculos nunca muestran bienes de otra petición, ni siquiera con la respuesta de la vista inicial sin filtros retrasada;
    - con el estilo del mapa retrasado, el campo muestra el nombre del lugar y la barra el texto y la categoría desde el principio, y el centrado llega al cargar.
  - Prueba: vitest del arranque de la página del mapa con una llegada con búsqueda (estado y peticiones: el texto y la categoría entran en la primera petición, el lugar se aplica una vez al estar el mapa cargado, no hay petición de la vista inicial sin filtros y su respuesta no pisa la búsqueda), con prueba de mecanismo; verificación en navegador con la red y capturas.
- RF-6: CUANDO una búsqueda ya se ha aplicado o se ha descartado, EL SISTEMA no la vuelve a aplicar. Ni recargar `/map`, ni Atrás o Adelante hasta esa entrada del historial, ni volver a `/map` por cualquier otro camino ponen de nuevo el texto, la categoría ni el lugar: el mapa muestra la vista inicial con los filtros vacíos y el campo «Dónde» vacío.

  El lugar se descarta, sin aplicarse:
  - si el visitante sale de `/map` antes de que el mapa cargue;
  - si edita o borra el campo «Dónde» antes de que el mapa cargue.

  El texto y la categoría, ya puestos al mostrar el mapa, son filtros como los demás mientras el visitante siga en `/map`.
  - Criterio:
    - tras una llegada con búsqueda, recargar muestra la vista inicial con el campo de texto y «Dónde» vacíos y ninguna categoría activa;
    - Atrás muestra la página de inicio con el formulario vacío y la lista cerrada, y Adelante, el mapa en la vista inicial con todo vacío;
    - con el estilo retrasado, salir antes de que cargue y volver con Adelante muestra la vista inicial;
    - en todos los casos, la dirección es `/map` sin consulta ni fragmento, y el almacenamiento local, el de sesión y las cookies no cambian.
  - Prueba: vitest de la regla (aplicar consume la búsqueda; salir o editar «Dónde» descarta el lugar); verificación en navegador con recarga, Atrás, Adelante y el estilo retrasado.
- RF-7: SI lo que llega al mapa como búsqueda no tiene la forma válida, ENTONCES EL SISTEMA ignora la pieza inválida y aplica las demás (D-17), sin aviso en pantalla ni error en consola.
  - Un texto válido es una cadena de hasta 64 caracteres.
  - Una categoría válida es una de las 12 del mapa.
  - Un lugar válido sigue la misma regla que la 026 (RF-13): código, nombre y provincia como texto; latitud de −90 a 90 y longitud de −180 a 180 como números finitos; superficie positiva y finita.
  - Si se ignora todo, el mapa muestra la vista inicial con los filtros y el campo «Dónde» vacíos y pide los bienes como hoy.
  - Una búsqueda que llegue a cualquier página que no sea el mapa también se ignora.
  - Criterio:
    - una categoría desconocida con un texto válido deja el texto puesto y ninguna categoría activa;
    - un texto de tipo erróneo o de más de 64 caracteres deja el campo de texto vacío;
    - un lugar con un campo de tipo erróneo, sin superficie, con la superficie a cero o con coordenadas fuera de rango deja el campo «Dónde» vacío y el mapa sin centrar;
    - con todo inválido, el mapa queda en la vista inicial con todo vacío, una petición de bienes sin filtros y la consola sin errores.
  - Prueba: vitest de la validación de cada pieza (válida, ausente, de tipo erróneo y fuera de rango o de lista).

### Demostración
- RF-8: EL SISTEMA muestra en la página de inicio, debajo del buscador, una explicación en castellano con el texto aprobado por el responsable (borrador en D-9) que dice:
  - que RentRadar es una demostración, con bienes y cuentas de ejemplo;
  - que sin iniciar sesión se ven el mapa y los bienes;
  - la pregunta «¿Quieres entrar con una cuenta de demostración?» y el enlace de contacto «Pídela por LinkedIn» (D-2).

  El texto no promete funciones que la aplicación no tiene (alquilar, pagar, contactar, publicar bienes ni subir fotos), no muestra ni pide credenciales y no habla del registro (D-5).
  - Criterio:
    - a 1280 × 800 se ven, sin desplazar la página, el formulario entero y el título de la explicación, y a 375 × 667 la explicación se alcanza desplazando;
    - el texto mostrado es el aprobado, literal, y no hay mayúsculas sostenidas;
    - el enlace de contacto es el que fijó el responsable, mide al menos 44 px de alto, se alcanza con Tab y no envía la dirección de origen;
    - ni el repositorio ni el código servido contienen el correo ni la contraseña de ninguna cuenta de demostración.
  - Prueba: vitest del marcado (el texto sale del catálogo de textos y el enlace de contacto tiene el destino fijado); verificación en navegador, con una búsqueda del correo de demostración en el código servido.

### Metadatos estáticos
- RF-9: EL SISTEMA declara en la página estática, sin ejecutar código:
  - una descripción en castellano de 70 a 160 caracteres;
  - las etiquetas Open Graph de título («RentRadar», igual que el título), descripción (la misma), tipo (`website`), idioma (`es_ES`) y nombre del sitio («RentRadar»);
  - el icono SVG actual, una sola vez;

  y no declara ninguna preconexión ni recurso de terceros: se retira la preconexión al servidor de teselas (D-4). Se conservan el color de tema y el esquema de color. No se declaran la dirección ni la imagen de Open Graph (D-6), ni un icono PNG (D-10).
  - Criterio:
    - la página estática que devuelve el servidor de desarrollo a una petición real contiene esas etiquetas con esos valores y ninguna preconexión ni enlace a un tercero;
    - las etiquetas de idioma de la página siguen en castellano;
    - el mapa sigue cargando sus teselas al mostrarse.
  - Prueba: vitest que lee la página estática; se actualiza el test que hoy exige la preconexión y los metadatos actuales, para que ahora la prohíba. Verificación con una petición real a la página y con el mapa en el navegador.

### Pie y páginas legales
- RF-10: EL SISTEMA muestra un pie al final de la página de inicio y de las páginas legales (D-8) con un enlace «Aviso legal» a `/legal`, un enlace «Privacidad» a `/privacy` y la línea de créditos «Obra derivada de NGMEP CC-BY 4.0 ign.es», como texto; y muestra en `/legal` y en `/privacy` el texto que aporte el responsable para cada página (D-7).
  - El pie no se muestra en el mapa, en la entrada, en el registro ni en la página no encontrada.
  - Cada página legal tiene un título de nivel 1 («Aviso legal» o «Privacidad»), el texto, un enlace «Volver al inicio» a `/` y el pie. El texto se muestra como texto, sin interpretar marcado.
  - `/legal` muestra además, después del texto del responsable y antes de «Volver al inicio», una sección de nivel 2 «Créditos de las fotos» (D-22), generada de la anotación de las fotos (RF-12) y no escrita a mano:
    - una entrada por cada entrada de la anotación, en su orden, con el autor, un enlace a la página anotada de la foto y la licencia;
    - un texto de presentación que dice que se citan por cortesía y no dice que la licencia lo exija;
    - los datos de la anotación se muestran como texto, sin interpretar marcado.
  - `/privacy`, el pie y la página de inicio no llevan esa sección ni ninguna cita de las fotos.
  - No se publica ningún texto inventado ni de relleno en el texto del responsable.
  - Criterio:
    - a los tres anchos, los tres elementos del pie se ven al final de la página sin cortarse;
    - los enlaces miden al menos 44 px de alto, se alcanzan con Tab y navegan sin recargar la página;
    - el pie es la región de información de la página para los lectores de pantalla;
    - la línea de créditos es la cita literal, sin «Continua»;
    - las dos páginas legales muestran el texto aportado, literal, y ningún enlace del pie lleva a la página no encontrada;
    - la página legal se desplaza en vertical dentro de la zona de contenido y la barra superior queda fija;
    - `/legal` tiene la sección «Créditos de las fotos» con tantas entradas como la anotación de las fotos (8 hoy), y cada una muestra su autor, su licencia y un enlace cuyo destino es la página anotada;
    - esos enlaces miden al menos 44 px de alto, se alcanzan con Tab, llevan `rel="noreferrer"` y no se precargan;
    - el texto de presentación dice «por cortesía» y no contiene «obligatori», «obliga» ni «exig»;
    - `/privacy`, el pie y la página de inicio no tienen la sección;
    - un autor con marcado (por ejemplo `<b>`) se muestra como texto.
  - Prueba: vitest del marcado del pie y de las dos páginas (enlaces, destinos, texto literal de la cita) y de la sección de créditos: cada entrada de la anotación, leída del propio fichero y no de una copia, aparece en la sección con su autor, su licencia y su destino; no hay entradas de más; `/privacy` no la tiene; una entrada con marcado se escapa; verificación en navegador.

### Botón «Buscar»
- RF-11: CUANDO el visitante pulsa «Buscar» (con ratón, con tacto o con Intro, D-16), EL SISTEMA lleva al mapa con lo que esté puesto: el texto de «¿Qué buscas?», la categoría activa y el lugar elegido.
  - Va a la dirección `/map`, añade una entrada al historial y no recarga la página.
  - El texto que viaja es el escrito, recortado por los extremos; si queda vacío, no se pone.
  - SI el campo «¿Dónde?» tiene texto, tras recortarlo, sin haber elegido de la lista, ENTONCES EL SISTEMA no navega, muestra junto al campo «Elige un municipio de la lista», lo anuncia a los lectores de pantalla y deja el foco en el campo (D-14). El aviso desaparece al editar el campo o al elegir una opción. Con el campo vacío o solo con espacios no hay aviso.
  - Lo que no esté puesto, el mapa lo deja como en su estado inicial; sin nada puesto, la vista inicial.
  - Intro en «¿Qué buscas?» equivale a «Buscar». Intro en «Dónde», con la lista abierta o con una petición pendiente (026, D-4), elige y no navega; con la lista cerrada equivale a «Buscar».
  - Criterio:
    - con algo puesto, la dirección queda exactamente en `/map`, sin consulta ni fragmento, y la red no muestra ninguna petición nueva del documento;
    - con nada puesto, la dirección queda en `/map` y el mapa en la vista inicial;
    - Atrás vuelve a `/` con el formulario vacío y la lista cerrada;
    - una doble pulsación o dos Intro seguidos producen una sola navegación;
    - Intro con la lista abierta no navega;
    - con texto sin elegir en «¿Dónde?», «Buscar» y Intro con la lista cerrada no navegan, la dirección sigue en `/`, el aviso se ve junto al campo y se anuncia, y el foco queda en el campo;
    - el aviso desaparece al editar el campo y al elegir una opción, y no aparece con el campo vacío;
    - con el texto y la categoría puestos y un texto sin elegir en «¿Dónde?», tampoco se navega;
    - tras la navegación, el foco no queda en `body`;
    - «Buscar» mide al menos 44 px de alto.
  - Prueba: vitest de la regla de lo que viaja (función pura: texto recortado, categoría, lugar elegido; un texto de lugar sin elegir bloquea la navegación y da el aviso, que se quita al editar o al elegir) y de las dos reglas de Intro; verificación en navegador con la red y el historial.

### Fondo de fotos
- RF-12: EL SISTEMA muestra en la cabecera de la página de inicio, detrás del formulario, un collage de 8 fotos, con el formulario sobre un fondo sólido.
  - Las fotos están en el repositorio, en WebP, y las sirve la propia aplicación; ninguna viene de un servidor de terceros.
  - A 1280 px el collage es una rejilla de 4 × 2 fotos que llena la cabecera sin huecos, y el formulario va en una tarjeta centrada de fondo sólido. A 375 px es una franja de 120 px de alto encima del formulario, con 4 tiras verticales, más altas que anchas, de una foto cada una. Las fotos se pueden recortar, no deformar.
  - Las fotos son decorativas: sin texto alternativo, fuera del orden de Tab y sin anunciarse. Ningún texto va directamente sobre una foto.
  - Junto a las fotos hay un fichero con el autor, la dirección de su página y la licencia de cada una, una licencia que permite usarla en una aplicación pública y comercial. Cada foto representa una de las 12 categorías del mapa, y el fichero lo anota. Ninguna foto trae personas reconocibles, marcas, rótulos ni matrículas legibles al tamaño en que se ve.
  - El formulario no se mueve cuando cargan las fotos.
  - SI una foto no carga, ENTONCES EL SISTEMA deja esa zona con el fondo sólido, sin icono de imagen rota y sin impedir el uso del formulario.
  - Criterio:
    - la página de inicio dispone 8 fotos en 4 × 2 a 1280 × 800 y 4 tiras en una franja de 120 px a 375 × 667, y el collage cubre su zona a los tres anchos de verificación;
    - con la caché vacía, la red de la página de inicio solo contiene el origen de la aplicación;
    - el peso total de las fotos servidas se mide y se registra en la validación; el objetivo es 600 KiB y, si se supera, se recomprimen las fotos (D-20);
    - cada foto tiene su anotación completa;
    - con una foto bloqueada, la zona queda sólida y sin icono de imagen rota.
  - Prueba: vitest que lee la carpeta de las fotos (8, todas WebP, anotación completa de cada una, con una categoría válida); verificación en navegador con capturas, la red y el peso medido.

## Requisitos no funcionales
- **Permisos y datos.** No hay endpoints nuevos, ni datos personales nuevos, ni cambios de contrato. El anónimo y el usuario con sesión ven las mismas páginas.
- **Privacidad y terceros (D-4).**
  - Lo escrito en «Dónde» solo va a la API de RentRadar (026, RF-13). Lo escrito en «¿Qué buscas?» solo va a esa misma API, y solo desde el mapa.
  - El texto, la categoría y el lugar elegido no viajan en la dirección (D-3), así que no quedan en el historial como dirección ni en los registros del servidor.
  - La página de inicio y las legales no guardan nada en el navegador: el almacenamiento local, el de sesión y las cookies no cambian.
  - Esas páginas no abren ninguna conexión con terceros ni piden recursos a terceros (fuentes, imágenes, analítica, servidor de teselas). Las fotos del collage se sirven desde el origen de la aplicación. El navegador contacta con el servidor de teselas solo cuando se muestra el mapa, y «Privacidad» lo dice (D-7).
  - El enlace de contacto lleva a un servicio externo solo cuando el visitante lo pulsa: no se precarga y no envía la dirección de origen.
- Los enlaces de los créditos de las fotos llevan a Unsplash o a Pexels solo cuando el visitante los pulsa: no se precargan y no envían la dirección de origen.
  - La página de inicio no pide bienes ni teselas.
  - Criterio: con la caché vacía, la pestaña de red de la página de inicio, cargada y tras una búsqueda, y la de las páginas legales solo contienen el origen de la aplicación; el HTML servido no contiene ninguna preconexión ni enlace a un tercero.
- **Accesibilidad y móvil (constitución, punto 7).**
  - Se diseña a 375 px y se amplía.
  - Los controles miden 44 px como mínimo, todo se usa con el teclado, el foco es visible con el anillo de la 016 y los nombres accesibles están en castellano.
  - Cada página tiene un solo título de nivel 1 y sus secciones de nivel 2. Hay una región principal, en la página de inicio una sola región de búsqueda y, en las páginas con pie, una región de información.
  - Un recorrido con Tab va de la barra superior al campo de texto, a las categorías, al buscador de municipios, a «Buscar», al enlace «Ver el mapa», al enlace de contacto y al pie, sin trampas.
  - No hay desbordamiento horizontal a los anchos de verificación, y la consola no tiene errores.
- **Colores.** Se reutilizan los colores y las superficies de la 016, y nada se pone sobre el mapa. Ningún texto va directamente sobre una foto: el formulario, la explicación y el pie van sobre superficies sólidas de la 016, así que el contraste no se mide. Si el plan trae un color nuevo (por ejemplo, un velo sobre las fotos), se mide (4,5:1 en texto y 3:1 en elementos gráficos).
- **Movimiento.** No hay animaciones propias. El centrado de la llegada con búsqueda es inmediato (RF-5).
- **Idioma (constitución, punto 8).** Textos y nombres accesibles en castellano; rutas (`/legal`, `/privacy`), identificadores y ficheros en inglés.
- **Dependencias e imágenes.** Ninguna dependencia nueva (constitución, punto 1) ni variables de construcción nuevas. Se permiten imágenes nuevas, las fotos del collage (RF-12); sigue sin haber icono PNG (D-10).

## Casos límite
- Abrir `/` con la sesión iniciada: misma página de inicio y la barra con «Salir».
- Abrir `/map` directamente: vista inicial, sin búsqueda; el navegador contacta con el servidor de teselas al mostrar el mapa.
- Atrás desde el mapa tras una llegada con búsqueda: la página de inicio con el formulario vacío (RF-6, D-15).
- Salir de `/map` antes de que cargue el mapa: el lugar se descarta (RF-6).
- El estilo del mapa falla al llegar con una búsqueda: el texto y la categoría quedan en los filtros y el lugar se aplica en la primera carga correcta de esa visita, tras «Reintentar» (020, RF-15). Si el visitante sale antes, se descarta.
- Editar o borrar el campo «Dónde» del mapa antes de que cargue: el lugar se descarta y la búsqueda sigue como en la 026 (RF-6).
- Elegir en el campo del propio mapa antes de que cargue, sin venir de la página de inicio: aviso de la 026 (RF-9), sin cambios.
- Llegar con un municipio muy grande (Cáceres): zoom de la cota, como en la 026 (RF-8).
- A 667 × 375 el panel empieza plegado (020, RF-13): la zona libre de centrado es la del panel plegado (RF-5).
- «Volver a la zona inicial» tras una llegada con búsqueda: lleva a la vista inicial de la 006, no al lugar; los filtros siguen puestos.
- «Buscar» sin nada puesto: el mapa en la vista inicial, igual que «Ver el mapa» (RF-11).
- Texto escrito en «¿Dónde?» sin elegir al pulsar «Buscar»: no se navega y aparece «Elige un municipio de la lista» junto al campo (RF-11, D-14).
- Elegir un municipio y editar el campo antes de «Buscar»: el lugar elegido se pierde y el texto queda sin elegir (aviso de RF-11); si se borra, no hay lugar y «Buscar» navega sin él (RF-4).
- La lista de municipios no responde (error de red) y hay un texto sin elegir: «Buscar» no navega hasta que se borre el campo o se elija una opción (RF-11).
- Solo espacios en «¿Qué buscas?»: no cuenta como texto puesto (RF-11).
- Pulsar otra vez la categoría activa antes de «Buscar»: la quita, como en el mapa.
- Doble pulsación o Intro repetido en «Buscar»: una sola navegación (RF-11).
- Intro en «Dónde» con la lista abierta o con una petición pendiente: elige y no navega (RF-11, D-16).
- Desplazar la página de inicio con la lista abierta: la lista sigue pegada al campo (RF-3).
- El teclado virtual reduce la altura en la página de inicio: la lista se acorta y se desplaza (RF-3). No se mide con un teclado real.
- Fallo de salida (009) en la página de inicio o en las legales: el aviso aparece como en la entrada y el registro.
- Abrir «Ver el mapa» con un modificador (otra pestaña): el mapa en la vista inicial.
- `/index.html`, `/home`, `/legal/x` y `/LEGAL`: página no encontrada (RF-1).
- Una foto del collage no carga: la zona queda con el fondo sólido, sin hueco roto, y el formulario sigue funcionando (RF-12).
- Se añade, se quita o se cambia una foto en la anotación: la sección de créditos de `/legal` la sigue sin tocar ningún texto (RF-10).
- Una entrada de la anotación incompleta o con una página que no sea de Unsplash o de Pexels: no llega a la sección, porque el test de las fotos (RF-12) la rechaza antes.
- Una foto retirada de su página de origen: el enlace del crédito se queda como está; no se comprueba en tiempo de ejecución.
- Un autor con caracteres especiales o marcado: se muestra como texto (RF-10).
- Abrir un enlace de crédito con un modificador (otra pestaña): lleva a la página de la foto, sin recargar la aplicación.
- `/privacy`: sin créditos de las fotos (RF-10).
- Visita sin JavaScript: la aplicación no funciona, como hoy; los metadatos sí se leen (RF-9).

## Fuera de alcance
- Dirección y imagen de Open Graph e icono PNG: se dejan para la 011, con dominio y portada.
- Metadatos distintos por ruta o prerrenderizado: la página estática es única.
- Textos legales definitivos, borrado de cuenta y revisión legal (014).
- Credenciales de demostración en la página, en el frontend o en variables de construcción, también en la 011: el acceso se da a quien lo pida.
- La cuenta de demostración, su reinicio, los límites de subida y el cierre del registro (011).
- Enlaces compartibles a una búsqueda (dirección con el lugar, el texto o la categoría).
- Cambiar los destinos de la entrada, del registro y de la página no encontrada, que siguen llevando a `/map`.
- Pie en el mapa, en la entrada, en el registro y en la página no encontrada.
- Los créditos de las fotos en el pie, en `/privacy`, en la página de inicio, sobre las fotos o en una página propia.
- Mostrar en los créditos la foto, su categoría o su fichero, o texto sobre lo que exige cada licencia.
- Los créditos de otros recursos (tipografías, iconos, imágenes de categoría): sus licencias siguen pendientes (014).
- Comprobar en tiempo de ejecución que las páginas de las fotos siguen existiendo.
- Recordar la última búsqueda y la geolocalización del visitante.
- Cambios del buscador de municipios, del campo de texto y de las categorías más allá de separarlos de su sitio actual y de la colocación de la lista (RF-2, RF-3).
- Cambios en el backend o en el contrato.
- Carga diferida del código del mapa (011).
- Analítica, aviso de cookies (no hay cookies de seguimiento), blog, precios, preguntas frecuentes y otros idiomas.
- El registro con aprobación del responsable: será la spec 027, antes del despliegue. Esta spec no habla del registro.
- Animación o rotación del collage, fotos subidas por los usuarios y el collage en otras páginas.

## Riesgos propuestos para aceptar
- Las vistas previas de cualquier ruta son las de la página estática: el mismo título y la misma descripción, y sin imagen hasta la 011 (D-6).
- Sin la preconexión, el primer mapa puede tardar algo más en pintar las teselas; no se ha medido (D-4).
- La 011 decide la cuenta de demostración, su reinicio y los límites de subida.
- Hasta la 011, la barra superior ofrece «Registrarse» mientras la página de inicio dice que la cuenta de demostración se da a quien la pida: el texto vale en los dos casos, pero la barra y la explicación no se ajustan entre sí.
- El enlace de contacto no existe hasta que lo fije el responsable; la tarea que pinta la explicación no empieza sin él.
- El código del mapa se descarga también en la página de inicio y en las legales.
- Al recargar el mapa se pierde la búsqueda y no hay enlaces a una búsqueda (D-3).
- La página no se mide con el texto ampliado al 200 %, y el teclado virtual no se mide con un teclado real.
- Cada vez que cambie lo que se ve sin sesión, el texto de la explicación se mantiene a mano.
- El registro con aprobación del responsable será una spec propia (027) antes del despliegue; la 024 no habla del registro.
- Las fotos son de terceros, con la licencia de Unsplash o de Pexels; si una licencia cambiara o una foto se retirara, se sustituye.
- Los créditos de las fotos se dan por cortesía: esta spec no revisa jurídicamente las licencias de Unsplash y de Pexels (revisión legal, 014). Si una licencia exigiera la cita, bastaría esta sección solo tras esa revisión.
- «Privacidad» no está obligada a mencionar los enlaces de los créditos (llevan a un servicio externo solo al pulsarlos, como el de contacto); lo decide el responsable al aportar el texto.
- La sección de créditos crece con la anotación sin límite propio; con 8 fotos cabe en la página.
- Con la API de municipios caída, un texto sin elegir impide «Buscar» hasta que se borre el campo (D-14).
- Atrás y recargar vacían el formulario (D-15).
- La página de inicio pesa más por las fotos (objetivo de 600 KiB, RF-12); no se mide en una red lenta.
- El enlace de contacto lleva a un servicio externo, solo al pulsarlo; «Privacidad» lo dice (D-7).
- La página de inicio no ofrece «Quitar filtros»: el texto se borra con «Borrar texto» y la categoría se quita pulsándola otra vez.
- Sacar el campo de texto y las categorías de la barra del mapa puede alterar su aspecto: se mide de nuevo (RF-2).

## Decisiones de la clarificación
Cerradas por el responsable el 07-12-2026. El responsable aprobó la spec entera tras ver la maqueta.

| Id | Duda | Decisión | Dónde queda |
|---|---|---|---|
| D-1 | La página de inicio en `/` o en otra ruta | La página de inicio en `/`; el mapa solo en `/map`; el logo lleva a `/`; la entrada, el registro y la página no encontrada siguen llevando a `/map`; la página enlaza a «Ver el mapa». El plan lista todo lo que hoy apunta a `/` (redirecciones al iniciar o cerrar sesión, enlaces, logo, tests). Coste: un paso más hasta el mapa | RF-1, RF-2 |
| D-2 | Credenciales de demostración | Ninguna credencial en el frontend ni en variables de construcción, tampoco en la 011. La página explica que es una demostración, que sin sesión se ven el mapa y los bienes y que el acceso con cuenta se da a quien lo pida, con un enlace de contacto que fija el responsable (marcador, no se inventa). Se quita todo lo que solo existía para las credenciales. «Entrar» ya está en la barra y la página no lo duplica. Coste: quien quiera probar la sesión tiene que pedir una cuenta | RF-8 |
| D-3 | Cómo viaja lo puesto al mapa | Fuera de la dirección; el mecanismo lo decide el plan. Coste: sin enlaces compartibles a una búsqueda | RF-4 a RF-7, RF-11 |
| D-4 | Preconexión al servidor de teselas | Se quita de la página estática. La página de inicio, con la caché vacía, no abre ninguna conexión con terceros (pestaña de red y HTML servido). Coste: el primer mapa puede tardar algo más | RF-9 y RNF «Privacidad» |
| D-5 | Registro abierto o cerrado | La página de inicio no habla del registro | RF-8 |
| D-6 | Dirección e imagen de Open Graph | No se declaran hasta la 011 | RF-9 |
| D-7 | Aviso legal y privacidad | Rutas `/legal` y `/privacy`. El responsable aporta el texto antes de la tarea que las pinta, que es la última del plan; si no está al llegar a ella, se para y no se pone relleno. «Privacidad» dice, al menos, que lo buscado va solo a la API propia, que el servidor de teselas se contacta al abrir el mapa y que el enlace de contacto lleva a un servicio externo | RF-10 |
| D-8 | Dónde va el pie | Solo en la página de inicio y en las legales | RF-10 |
| D-9 | Textos de la página | Borrador de abajo, pendiente de aprobar con la maqueta | RF-8, RF-9 |
| D-10 | Icono táctil PNG | Solo el SVG; el PNG, con la 011 | RF-9 |
| D-11 | RF-5 estricto | Se mantiene: ninguna respuesta de la vista inicial, ni la de una petición sin los filtros de la llegada, puede pisar el lugar elegido. El plan incluye un test del arranque de la página del mapa (estado y peticiones), demostrado con una mutación | RF-5 |
| D-12 | Número de RF | De 12 a 10 fusionando sin perder comportamiento: la explicación de demostración con el acceso a la cuenta (RF-8) y el pie con las páginas legales (RF-10) | Todos |

### Decisiones del cambio de alcance
Aprobadas con la maqueta. Cada una lleva su recomendación; el resto de lo aceptado como riesgo está en «Riesgos propuestos para aceptar».

| Id | Duda | Decisión (recomendada) | Dónde queda |
|---|---|---|---|
| D-13 | Qué viaja con «Buscar» y cómo | El texto de «¿Qué buscas?», la categoría y el lugar elegido, fuera de la dirección y de un solo uso (D-3); el mecanismo lo decide el plan. Lo que no esté puesto, el mapa lo deja como en su estado inicial. Coste: sin enlaces compartibles a una búsqueda | RF-4 a RF-7, RF-11 |
| D-14 | Texto escrito en «¿Dónde?» y sin elegir al pulsar «Buscar» | No se navega y aparece junto al campo «Elige un municipio de la lista»; se quita al editar el campo o al elegir. Alternativas descartadas: ignorar el texto (se llega a la vista inicial habiendo escrito otro municipio) o elegir la primera opción como hace Intro con la lista abierta. Coste: un estado más en el formulario, y con la API de municipios caída hay que borrar el campo para poder buscar | RF-11 |
| D-15 | Volver a la página de inicio | El formulario vuelve vacío con Atrás y al recargar. Alternativa: recordar lo puesto en memoria durante la visita. Coste: se pierde lo escrito; a favor, no se conserva nada y es coherente con RF-6 | RF-6, RF-11 |
| D-16 | Intro | En «¿Qué buscas?» equivale a «Buscar». En «Dónde», con la lista abierta o con una petición pendiente elige (026, D-4) y nunca envía; con la lista cerrada equivale a «Buscar». Alternativa: que Intro nunca envíe. Coste: más casos que probar | RF-11 |
| D-17 | Una pieza inválida en la llegada | Se ignora solo esa pieza y se aplican las demás. Alternativa: ignorar toda la llegada. Coste: una llegada aplicada a medias, solo posible con datos que no vienen del visitante | RF-7 |
| D-18 | Orden de la llegada | El texto y la categoría están en los filtros del mapa desde que se muestra y entran en la primera petición; el lugar se aplica al terminar de cargar. Alternativa: pedir primero sin filtros y filtrar después (dos peticiones y respuestas que se pisan). Coste: ordenar el arranque del mapa | RF-5 |
| D-19 | «Ver el mapa» junto a «Buscar» | Se mantiene: es el único camino que se abre en otra pestaña, y «Buscar» sin nada puesto hace lo mismo. Alternativa: quitarlo. Coste: dos caminos al mismo sitio | RF-2 |
| D-20 | Fotos del fondo | 8, dentro del repositorio, en WebP y servidas por la aplicación, con autor, dirección y licencia anotados junto a ellas; objetivo de 600 KiB en total, que se mide en la validación y, si se supera, se recomprimen las fotos (no es condición de parada); ningún texto sobre una foto y el formulario sobre fondo sólido. Alternativa: servirlas desde Unsplash o Pexels (una conexión con un tercero que rompe D-4). Coste: peso en el repositorio y en la página | RF-12 |
| D-21 | Número de RF | 12 RF, dentro del tope de 15; D-12 (10 RF) queda superada por este alcance. Alternativa: partir en dos specs, que no hace falta mientras el total no pase de 15 | Todos |
| D-22 | Dónde van los créditos de las fotos y qué dicen | En `/legal`, en una sección «Créditos de las fotos» generada de la anotación de las fotos, y no en el pie; se citan por cortesía y el texto no dice que sea obligatorio. Ordenado por el responsable. Alternativas descartadas: una línea en el pie (mezcla la cita obligatoria de los municipios con otra de cortesía y crece con cada foto); la página de inicio (ningún texto sobre las fotos y la página ya es larga); un texto escrito a mano (se desfasa de la anotación). Coste: los créditos solo se ven tras entrar en `/legal`; el RF-10 pasa a cubrir también esta sección, sin RF nuevo | RF-10 |

### Textos de la página (D-9)
Borrador para aprobar con la maqueta. El responsable los aprueba o los edita antes de la tarea que los pinta.
- Título de nivel 1: «Busca bienes en alquiler».
- Secciones del formulario: «¿Qué buscas?» y «¿Dónde?»; botón «Buscar».
- Aviso de un lugar sin elegir (RF-11): «Elige un municipio de la lista».
- Título de la sección de la explicación: «Esto es una demostración».
- Primer párrafo: «RentRadar es una demostración de una plataforma de alquiler de bienes entre particulares y profesionales. Los bienes y las cuentas son de ejemplo: aquí no se alquila, no se paga ni se contacta con nadie.»
- Segundo párrafo: «Sin iniciar sesión puedes ver el mapa y los bienes de ejemplo: busca un municipio y mira los de esa zona. Cada bien aparece en una zona aproximada, no en su dirección exacta.»
- Tercer párrafo: «¿Quieres entrar con una cuenta de demostración?»
- Enlace: «Pídela por LinkedIn» → `[ENLACE DE CONTACTO: lo fija el responsable]`.
- Créditos de las fotos (RF-10, D-22), borrador por aprobar con la tarea que lo pinta:
  - título de nivel 2: «Créditos de las fotos»;
  - presentación: «Las fotos del fondo de la página de inicio son de estas personas. Se citan por cortesía.»;
  - cada entrada: el autor como enlace a la página de la foto, seguido de la licencia entre paréntesis.
- Descripción de la página estática (RF-9): «Demostración de RentRadar: busca un municipio de España y mira en el mapa bienes de ejemplo en alquiler entre particulares y profesionales.»

## Dudas abiertas
- [NECESITA ACLARACIÓN] Fotos sustitutas del collage (RF-12): autor, página, licencia y categoría de cada una, aprobadas antes de la tarea que las incorpora.

La maqueta y los textos de D-9 están aprobados. El responsable aporta aún el destino del enlace de contacto (antes de la tarea que pinta la explicación) y el texto de las páginas legales (antes de la última tarea del plan).

## Criterios de finalización
- Los tests de vitest, `npm run build` y `npx eslint` de los ficheros tocados, en verde.
- Cada RF con su test automático o, si es de interfaz, su verificación en navegador registrada en `validation.md`.
- Verificación con Chrome DevTools a 375 × 667, 667 × 375 y 1280 × 800, con capturas, un recorrido solo con teclado y la consola sin errores.
  - Se mide de nuevo la lista del mapa (026, RF-4) también a 899 y 900 px, y la barra de filtros del mapa (160 px por debajo de 900 px y 120 desde 900 px).
  - El contraste no se mide, porque no hay colores nuevos, ningún texto va directamente sobre una foto y nada se pone sobre el mapa, salvo que el plan traiga un color nuevo.
- Una petición real de punta a punta, con la red inspeccionada y la caché vacía:
  - la página de inicio, fotos incluidas, no abre ninguna conexión con terceros;
  - se escribe un texto, se activa una categoría, se busca y se elige un municipio en la página de inicio y se pulsa «Buscar»;
  - el mapa queda centrado en el municipio, con el texto y la categoría puestos, con una sola petición de bienes que lleva ese texto y esa categoría, y la dirección `/map`;
  - recargar y Atrás o Adelante no vuelven a aplicar la búsqueda;
  - la página estática servida trae los metadatos de RF-9 y ninguna preconexión.
- Los textos de D-9 están aprobados y el enlace de contacto fijado antes de la tarea que los pinta; el texto de las páginas legales, aportado antes de la última tarea del plan.
- Las fotos están aprobadas antes de la tarea que las incorpora; el fichero de anotaciones trae autor, dirección y licencia de cada una, y el peso total servido se mide y se registra en la validación (objetivo de RF-12, D-20).
- `git diff` de la rama sin cambios en `backend/`, en `backend/openapi.json`, en los tipos generados ni en `package.json` y su fichero de bloqueo; los únicos ficheros binarios nuevos son las fotos del collage.
- Pruebas de mecanismo: solo en RF-5 (ninguna respuesta que no sea la de la llegada pisa la búsqueda). Ningún RF guarda ni envía datos personales: el lugar es un municipio público que no sale del navegador, el texto es el mismo que el mapa ya envía a la API de RentRadar y no hay credenciales en el frontend.
