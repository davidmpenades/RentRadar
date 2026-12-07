# Spec 024 — Página de inicio
Estado: borrador
Depende de: spec 026 (buscador de municipios: esta spec lo reutiliza y separa la colocación de su lista de las medidas del mapa), spec 006 (mapa público, vista inicial y peticiones de bienes), spec 020 (estado inicial del plegado), spec 009 y spec 015 (barra superior, sesión, entrada y registro), spec 016 (sistema visual, anillo de foco y movimiento) y spec 012 (cita de la fuente de los municipios).
Relacionada con: spec 011 (despliegue como demostración con el registro cerrado) y spec 014 (cuenta y legal), que aún no existen.

## Contexto y objetivo
Hoy, quien abre RentRadar aterriza directamente en el mapa de Valencia sin saber qué es ni que es una demostración. La dirección compartida no trae descripción ni vista previa, y no hay aviso legal, privacidad ni créditos de los datos. El proyecto se desplegará primero como demostración (011), así que la primera pantalla tiene que decir qué es, qué se puede ver sin sesión, cómo pedir una cuenta de demostración y quién está detrás.

Esta spec añade una página de inicio pequeña. Tiene la pregunta «¿Dónde buscas?» con el buscador de la 026, sin duplicarlo: el mismo campo, la misma lógica y los mismos textos sirven a la página de inicio y al mapa. Elegir un municipio lleva al mapa centrado en él. La página explica además que es una demostración, que sin iniciar sesión se ven el mapa y los bienes y que el acceso con una cuenta de demostración se da a quien lo pida, con un enlace de contacto. Termina en un pie con «Aviso legal», «Privacidad» y la línea de créditos de los municipios. Se completan los metadatos estáticos de la página (descripción, Open Graph e icono) y se retira de ella la preconexión al servidor de teselas, para que la página de inicio no abra ninguna conexión con terceros. Es una funcionalidad vertical que va de la pantalla al navegador, sin cambios en el backend ni en el contrato de la API.

**Privacidad:** lo que el visitante escribe solo viaja a la API de RentRadar (026, RF-13). El lugar elegido pasa al mapa sin ir en la dirección (D-3), no se guarda nada en el navegador y la página de inicio no se conecta con ningún tercero (D-4).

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
- **Carga del mapa (006).** Al terminar de cargar, el mapa pide enseguida los bienes de la vista inicial (Valencia, zoom 11).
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
- **Visitante** (anónimo): ve la página de inicio, busca un lugar o va al mapa, y lee la explicación, el aviso legal y la privacidad.
- **Usuario con sesión**: ve la misma página de inicio y las mismas páginas legales; solo cambia la barra superior (009). No hay propietario ni recurso ajeno.
- **Usuario con teclado o lector de pantalla**: recorre la página, el buscador y el pie sin ratón.
- **Previsualizador de enlaces** (mensajería, redes, buscadores): lee solo la página estática, sin ejecutar código.
- **Responsable**: aporta el texto del aviso legal y de la privacidad y el enlace de contacto para pedir una cuenta de demostración, y aprueba los textos de la página. No es un rol de la aplicación.

## Historias de usuario
- HU-1. Como visitante, quiero que la primera pantalla me pregunte dónde busco y me lleve al mapa de ese lugar, para no empezar arrastrando el mapa a ciegas.
- HU-2. Como visitante, quiero saber que es una demostración, qué puedo ver sin sesión y cómo pedir una cuenta de demostración, para no esperar alquileres reales.
- HU-3. Como persona que recibe un enlace, quiero ver un título y una descripción al previsualizarlo, para saber de qué trata antes de abrirlo.
- HU-4. Como visitante, quiero encontrar el aviso legal, la privacidad y los créditos de los datos, para saber quién está detrás y de dónde salen los datos.
- HU-5. Como visitante que vuelve atrás o recarga, quiero que el mapa no me lleve otra vez a un lugar que ya dejé, para que el historial se comporte como espero.

## Definiciones
- **Página de inicio**: la pantalla de `/` (D-1).
- **Buscador de la 026**: el campo «Dónde», su lista, sus estados, su botón «Borrar lugar», la cita al pie y sus textos, con el comportamiento de los RF-2, RF-3, RF-5, RF-6, RF-7 y RF-13 de la 026.
- **Lugar elegido**: la sugerencia que el visitante elige en la página de inicio, con su código, nombre, provincia, latitud, longitud y superficie.
- **Llegada con lugar**: la visita a `/map` que empieza al elegir un lugar en la página de inicio y acaba al salir de `/map`.
- **Aplicar el lugar**: poner su nombre en el campo «Dónde» del mapa y centrar el mapa en él con la regla de la 026 (RF-8).
- **Mapa cargado**: el mapa existe y su estilo se ha cargado (006, RF-13; 026).
- **Páginas legales**: «Aviso legal» (`/legal`) y «Privacidad» (`/privacy`).
- **Pie**: la zona final de la página de inicio y de las páginas legales, con los enlaces legales y la línea de créditos.
- **Enlace de contacto**: el enlace con el que el visitante pide una cuenta de demostración. Lo fija el responsable; hasta entonces, en la spec figura como `[ENLACE DE CONTACTO: lo fija el responsable]` y no se inventa (D-2).
- **Anchos de verificación**: 375 × 667 y 1280 × 800, más 667 × 375, el caso apretado en altura de la 020 y la 026. La página de inicio no cambia de disposición a 900 px; si el plan la cambia, se añaden 899 y 900 px.

## Requisitos funcionales
Esta spec tiene 10 RF.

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
- RF-2: EL SISTEMA muestra en la página de inicio:
  - un título de nivel 1 «¿Dónde buscas?»;
  - debajo, el buscador de la 026, con el mismo campo, la misma lógica y los mismos textos (nombre accesible «Dónde», marcador «Municipio…», estados, «Borrar lugar», «Reintentar» y cita);
  - un enlace «Ver el mapa» que lleva a `/map` con la vista inicial.

  El campo, su lógica y sus textos existen una sola vez y los usan la página de inicio y el mapa. Separar la colocación de la lista de las medidas del mapa entra en el alcance de esta spec.
  - Criterio:
    - en la página de inicio, escribir, ver los estados, recorrer la lista con el teclado, borrar y reintentar se comportan como en la 026 (RF-2, RF-3, RF-5, RF-6 y RF-13);
    - los vitest de la máquina de estados y del campo de la 026 siguen en verde sin cambiar sus casos;
    - en el código no hay una segunda copia del campo, de su lógica ni de sus textos;
    - el enlace «Ver el mapa» mide al menos 44 px de alto.
  - Prueba: vitest del marcado de la página (título, campo con su nombre accesible y enlace); verificación en navegador con el árbol de accesibilidad y un recorrido con teclado.
- RF-3: EL SISTEMA coloca la lista de sugerencias de la página de inicio justo debajo del campo y con su ancho.
  - La lista no sale de la pantalla. Si no caben las 5 opciones y la cita, se acorta y se desplaza dentro de su zona, como en la 026.
  - Al desplazar la página con la lista abierta, la lista sigue pegada al campo.
  - En el mapa, la colocación no cambia: la 026 (RF-4) se sigue cumpliendo.
  - Criterio:
    - con 1, 5 y 8 resultados, a los tres anchos de verificación, el borde superior de la lista queda bajo el campo, a 4 px como mucho, y sus bordes izquierdo y derecho coinciden con los del campo (±1 px);
    - a 375 × 667 y a 1280 × 800, con la página sin desplazar, se ven 5 opciones y la cita;
    - a 667 × 375 la lista se acorta y se desplaza; cuántas opciones enteras deja no lo fija esta spec: se mide en la validación y se registra como límite (en el mapa actual, a ese ancho, deja 1 de 8);
    - tras desplazar la página con la lista abierta, la lista sigue bajo el campo (±1 px);
    - en el mapa, los criterios de la 026 (RF-4) se vuelven a medir a 375 × 667, 667 × 375, 1280 × 800, 899 y 900 px con la barra desplegada.
  - Prueba: vitest de la colocación sin mapa (función pura) y, sin cambiar sus casos, de la colocación en el mapa; verificación en navegador con los rectángulos.
- RF-4: CUANDO el visitante elige una opción en la página de inicio (con ratón, con tacto o con Intro, incluido Intro con una petición pendiente, 026 D-4), EL SISTEMA lleva al mapa con el lugar elegido.
  - Va a la dirección `/map`, añade una entrada al historial y no recarga la página.
  - En la página de inicio nunca se muestra «El mapa aún no está disponible».
  - Criterio:
    - elegir una opción deja la dirección exactamente en `/map`, sin consulta ni fragmento;
    - la red no muestra ninguna petición nueva del documento;
    - Atrás vuelve a `/`;
    - una doble pulsación o dos Intro seguidos producen una sola navegación;
    - tras la navegación, el foco no queda en `body`.
  - Prueba: vitest de que, en la página de inicio, elegir siempre produce la navegación y nunca el estado «mapa no disponible»; verificación en navegador con la red y el historial.

### Llegada al mapa con un lugar
- RF-5: CUANDO el mapa termina de cargar en una llegada con lugar, EL SISTEMA aplica el lugar una sola vez:
  - centra el mapa con la regla de la 026 (RF-8), con la zona libre de centrado que deja el estado inicial del plegado de la 020 (RF-13);
  - el centrado es inmediato, sin el movimiento de 200 ms de la 026, porque el visitante no ha visto la vista anterior;
  - pide una sola petición de bienes, la de la zona del lugar, y no pide los de la vista inicial;
  - ninguna respuesta de la vista inicial pisa el lugar elegido: si llegara una, se descarta y no cambia ni el panel ni los círculos.

  Desde que se muestra el mapa, el campo «Dónde» enseña el nombre del lugar con la lista cerrada. La lista no se reabre al recibir el foco hasta que el visitante edite el texto (026, RF-7 y D-5).

  Solo para la llegada con lugar, esto sustituye al aviso de la 026 (RF-9). Lo que se elige en el propio mapa antes de que cargue sigue dando ese aviso.
  - Criterio:
    - con un municipio pequeño, uno mediano y Cáceres, a 375 × 667, 667 × 375 y 1280 × 800, el centro del municipio queda en el centro de la zona libre (±2 px) como en la 026 (RF-8);
    - en la red hay exactamente una petición a la API de bienes desde que se muestra el mapa hasta que queda quieto, y su cuadro contiene el lugar;
    - el panel y los círculos nunca muestran bienes de la vista inicial, ni siquiera con la respuesta de la vista inicial retrasada;
    - con el estilo del mapa retrasado, el campo muestra el nombre desde el principio y el centrado llega al cargar.
  - Prueba: vitest del arranque de la página del mapa con una llegada con lugar (estado y peticiones: se aplica una vez al estar el mapa cargado, sin petición de la vista inicial y sin que su respuesta pise el lugar), con prueba de mecanismo; verificación en navegador con la red y capturas.
- RF-6: CUANDO un lugar ya se ha aplicado o se ha descartado, EL SISTEMA no lo vuelve a aplicar. Ni recargar `/map`, ni Atrás o Adelante hasta esa entrada del historial, ni volver a `/map` por cualquier otro camino centran de nuevo en él: el mapa muestra la vista inicial con el campo «Dónde» vacío.

  El lugar se descarta, sin aplicarse:
  - si el visitante sale de `/map` antes de que el mapa cargue;
  - si edita o borra el campo «Dónde» antes de que el mapa cargue.
  - Criterio:
    - tras una llegada con lugar, recargar muestra la vista inicial y el campo vacío;
    - Atrás muestra la página de inicio con el campo vacío y la lista cerrada, y Adelante, el mapa en la vista inicial con el campo vacío;
    - con el estilo retrasado, salir antes de que cargue y volver con Adelante muestra la vista inicial;
    - en todos los casos, la dirección es `/map` sin consulta ni fragmento, y el almacenamiento local, el de sesión y las cookies no cambian.
  - Prueba: vitest de la regla (aplicar consume el lugar; salir o editar lo descarta); verificación en navegador con recarga, Atrás, Adelante y el estilo retrasado.
- RF-7: SI lo que llega al mapa como lugar no tiene la forma de una sugerencia válida, ENTONCES EL SISTEMA lo ignora: muestra la vista inicial con el campo «Dónde» vacío y pide los bienes como hoy, sin aviso en pantalla ni error en consola.
  - Una sugerencia válida sigue la misma regla que la 026 (RF-13): código, nombre y provincia como texto; latitud de −90 a 90 y longitud de −180 a 180 como números finitos; superficie positiva y finita.
  - Un lugar que llegue a cualquier página que no sea el mapa también se ignora.
  - Criterio: un lugar con un campo de tipo erróneo, sin superficie, con la superficie a cero o con coordenadas fuera de rango deja el mapa en la vista inicial, el campo vacío, una petición de bienes de la vista inicial y la consola sin errores.
  - Prueba: vitest de la validación (válido, cada campo ausente, de tipo erróneo y fuera de rango).

### Demostración
- RF-8: EL SISTEMA muestra en la página de inicio, debajo del buscador, una explicación en castellano con el texto aprobado por el responsable (borrador en D-9) que dice:
  - que RentRadar es una demostración, con bienes y cuentas de ejemplo;
  - que sin iniciar sesión se ven el mapa y los bienes;
  - que el acceso con una cuenta de demostración se da a quien lo pida, con el enlace de contacto (D-2).

  El texto no promete funciones que la aplicación no tiene (alquilar, pagar, contactar, publicar bienes ni subir fotos), no muestra ni pide credenciales y no habla del registro (D-5).
  - Criterio:
    - a 1280 × 800 el texto se ve sin desplazar la página, y a 375 × 667 se alcanza desplazando;
    - el texto mostrado es el aprobado, literal, y no hay mayúsculas sostenidas;
    - el enlace de contacto es el que fijó el responsable, mide al menos 44 px de alto y se alcanza con Tab;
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
  - No se publica ningún texto inventado ni de relleno.
  - Criterio:
    - a los tres anchos, los tres elementos del pie se ven al final de la página sin cortarse;
    - los enlaces miden al menos 44 px de alto, se alcanzan con Tab y navegan sin recargar la página;
    - el pie es la región de información de la página para los lectores de pantalla;
    - la línea de créditos es la cita literal, sin «Continua»;
    - las dos páginas legales muestran el texto aportado, literal, y ningún enlace del pie lleva a la página no encontrada;
    - la página legal se desplaza en vertical dentro de la zona de contenido y la barra superior queda fija.
  - Prueba: vitest del marcado del pie y de las dos páginas (enlaces, destinos, texto literal de la cita); verificación en navegador.

## Requisitos no funcionales
- **Permisos y datos.** No hay endpoints nuevos, ni datos personales nuevos, ni cambios de contrato. El anónimo y el usuario con sesión ven las mismas páginas.
- **Privacidad y terceros (D-4).**
  - Lo escrito en el buscador solo va a la API de RentRadar (026, RF-13).
  - El lugar elegido no viaja en la dirección (D-3), así que no queda en el historial como dirección ni en los registros del servidor.
  - La página de inicio y las legales no guardan nada en el navegador: el almacenamiento local, el de sesión y las cookies no cambian.
  - Esas páginas no abren ninguna conexión con terceros ni piden recursos a terceros (fuentes, imágenes, analítica, servidor de teselas). El navegador contacta con el servidor de teselas solo cuando se muestra el mapa, y «Privacidad» lo dice (D-7).
  - La página de inicio no pide bienes ni teselas.
  - Criterio: con la caché vacía, la pestaña de red de la página de inicio, cargada y tras una búsqueda, y la de las páginas legales solo contienen el origen de la aplicación; el HTML servido no contiene ninguna preconexión ni enlace a un tercero.
- **Accesibilidad y móvil (constitución, punto 7).**
  - Se diseña a 375 px y se amplía.
  - Los controles miden 44 px como mínimo, todo se usa con el teclado, el foco es visible con el anillo de la 016 y los nombres accesibles están en castellano.
  - Cada página tiene un solo título de nivel 1 y sus secciones de nivel 2. Hay una región principal y, en las páginas con pie, una región de información.
  - Un recorrido con Tab va de la barra superior al buscador, al enlace «Ver el mapa», al enlace de contacto y al pie, sin trampas.
  - No hay desbordamiento horizontal a los anchos de verificación, y la consola no tiene errores.
- **Colores.** Se reutilizan los colores y las superficies de la 016, y nada se pone sobre el mapa, así que el contraste no se mide. Si el plan trae un color nuevo, se mide (4,5:1 en texto y 3:1 en elementos gráficos).
- **Movimiento.** No hay animaciones propias. El centrado de la llegada con lugar es inmediato (RF-5).
- **Idioma (constitución, punto 8).** Textos y nombres accesibles en castellano; rutas (`/legal`, `/privacy`), identificadores y ficheros en inglés.
- **Dependencias.** Ninguna nueva (constitución, punto 1), ni variables de construcción nuevas, ni ficheros binarios nuevos (D-10).

## Casos límite
- Abrir `/` con la sesión iniciada: misma página de inicio y la barra con «Salir».
- Abrir `/map` directamente: vista inicial, sin lugar; el navegador contacta con el servidor de teselas al mostrar el mapa.
- Atrás desde el mapa tras una llegada con lugar: la página de inicio con el campo vacío (RF-6).
- Salir de `/map` antes de que cargue el mapa: el lugar se descarta (RF-6).
- El estilo del mapa falla al llegar con un lugar: el lugar se aplica en la primera carga correcta de esa visita, tras «Reintentar» (020, RF-15). Si el visitante sale antes, se descarta.
- Editar o borrar el campo «Dónde» del mapa antes de que cargue: el lugar se descarta y la búsqueda sigue como en la 026 (RF-6).
- Elegir en el campo del propio mapa antes de que cargue, sin venir de la página de inicio: aviso de la 026 (RF-9), sin cambios.
- Llegar con un municipio muy grande (Cáceres): zoom de la cota, como en la 026 (RF-8).
- A 667 × 375 el panel empieza plegado (020, RF-13): la zona libre de centrado es la del panel plegado (RF-5).
- «Volver a la zona inicial» tras una llegada con lugar: lleva a la vista inicial de la 006, no al lugar.
- Doble pulsación o Intro repetido al elegir en la página de inicio: una sola navegación (RF-4).
- Desplazar la página de inicio con la lista abierta: la lista sigue pegada al campo (RF-3).
- El teclado virtual reduce la altura en la página de inicio: la lista se acorta y se desplaza (RF-3). No se mide con un teclado real.
- Fallo de salida (009) en la página de inicio o en las legales: el aviso aparece como en la entrada y el registro.
- Abrir «Ver el mapa» con un modificador (otra pestaña): el mapa en la vista inicial.
- `/index.html`, `/home`, `/legal/x` y `/LEGAL`: página no encontrada (RF-1).
- Visita sin JavaScript: la aplicación no funciona, como hoy; los metadatos sí se leen (RF-9).

## Fuera de alcance
- Dirección y imagen de Open Graph e icono PNG: se dejan para la 011, con dominio y portada.
- Metadatos distintos por ruta o prerrenderizado: la página estática es única.
- Textos legales definitivos, borrado de cuenta y revisión legal (014).
- Credenciales de demostración en la página, en el frontend o en variables de construcción, también en la 011: el acceso se da a quien lo pida.
- La cuenta de demostración, su reinicio, los límites de subida y el cierre del registro (011).
- Enlaces compartibles a un lugar del mapa (dirección con el lugar).
- Cambiar los destinos de la entrada, del registro y de la página no encontrada, que siguen llevando a `/map`.
- Pie en el mapa, en la entrada, en el registro y en la página no encontrada.
- Recordar el último lugar y la geolocalización del visitante.
- Cambios del buscador más allá de separar la colocación de su lista (RF-3).
- Cambios en el backend o en el contrato.
- Carga diferida del código del mapa (011).
- Analítica, aviso de cookies (no hay cookies de seguimiento), blog, precios, preguntas frecuentes y otros idiomas.

## Riesgos propuestos para aceptar
- Las vistas previas de cualquier ruta son las de la página estática: el mismo título y la misma descripción, y sin imagen hasta la 011 (D-6).
- Sin la preconexión, el primer mapa puede tardar algo más en pintar las teselas; no se ha medido (D-4).
- La 011 decide la cuenta de demostración, su reinicio y los límites de subida.
- Hasta la 011, la barra superior ofrece «Registrarse» mientras la página de inicio dice que la cuenta de demostración se da a quien la pida: el texto vale en los dos casos, pero la barra y la explicación no se ajustan entre sí.
- El enlace de contacto no existe hasta que lo fije el responsable; la tarea que pinta la explicación no empieza sin él.
- El código del mapa se descarga también en la página de inicio y en las legales.
- Al recargar el mapa se pierde el lugar elegido y no hay enlaces a un lugar (D-3).
- La página no se mide con el texto ampliado al 200 %, y el teclado virtual no se mide con un teclado real.
- Cada vez que cambie lo que se ve sin sesión, el texto de la explicación se mantiene a mano.

## Decisiones de la clarificación
Cerradas por el responsable el 07-12-2026. La spec sigue en borrador hasta que apruebe la maqueta.

| Id | Duda | Decisión | Dónde queda |
|---|---|---|---|
| D-1 | La página de inicio en `/` o en otra ruta | La página de inicio en `/`; el mapa solo en `/map`; el logo lleva a `/`; la entrada, el registro y la página no encontrada siguen llevando a `/map`; la página enlaza a «Ver el mapa». El plan lista todo lo que hoy apunta a `/` (redirecciones al iniciar o cerrar sesión, enlaces, logo, tests). Coste: un paso más hasta el mapa | RF-1, RF-2 |
| D-2 | Credenciales de demostración | Ninguna credencial en el frontend ni en variables de construcción, tampoco en la 011. La página explica que es una demostración, que sin sesión se ven el mapa y los bienes y que el acceso con cuenta se da a quien lo pida, con un enlace de contacto que fija el responsable (marcador, no se inventa). Se quita todo lo que solo existía para las credenciales. «Entrar» ya está en la barra y la página no lo duplica. Coste: quien quiera probar la sesión tiene que pedir una cuenta | RF-8 |
| D-3 | Cómo viaja el lugar al mapa | Fuera de la dirección; el mecanismo lo decide el plan. Coste: sin enlaces compartibles a un lugar | RF-4 a RF-7 |
| D-4 | Preconexión al servidor de teselas | Se quita de la página estática. La página de inicio, con la caché vacía, no abre ninguna conexión con terceros (pestaña de red y HTML servido). Coste: el primer mapa puede tardar algo más | RF-9 y RNF «Privacidad» |
| D-5 | Registro abierto o cerrado | La página de inicio no habla del registro | RF-8 |
| D-6 | Dirección e imagen de Open Graph | No se declaran hasta la 011 | RF-9 |
| D-7 | Aviso legal y privacidad | Rutas `/legal` y `/privacy`. El responsable aporta el texto antes de la tarea que las pinta, que es la última del plan; si no está al llegar a ella, se para y no se pone relleno. «Privacidad» dice, al menos, que lo buscado va solo a la API propia y que el servidor de teselas se contacta al abrir el mapa | RF-10 |
| D-8 | Dónde va el pie | Solo en la página de inicio y en las legales | RF-10 |
| D-9 | Textos de la página | Borrador de abajo, pendiente de aprobar con la maqueta | RF-8, RF-9 |
| D-10 | Icono táctil PNG | Solo el SVG; el PNG, con la 011 | RF-9 |
| D-11 | RF-5 estricto | Se mantiene: ninguna respuesta de la vista inicial puede pisar el lugar elegido. El plan incluye un test del arranque de la página del mapa (estado y peticiones), demostrado con una mutación | RF-5 |
| D-12 | Número de RF | De 12 a 10 fusionando sin perder comportamiento: la explicación de demostración con el acceso a la cuenta (RF-8) y el pie con las páginas legales (RF-10) | Todos |

### Textos de la página (D-9)
Borrador para aprobar con la maqueta. El responsable los aprueba o los edita antes de la tarea que los pinta.
- Título de la sección: «Esto es una demostración».
- Primer párrafo: «RentRadar es una demostración de una plataforma de alquiler de bienes entre particulares y profesionales. Los bienes y las cuentas son de ejemplo: aquí no se alquila, no se paga ni se contacta con nadie.»
- Segundo párrafo: «Sin iniciar sesión puedes ver el mapa y los bienes de ejemplo: busca un municipio y mira los de esa zona. Cada bien aparece en una zona aproximada, no en su dirección exacta.»
- Tercer párrafo: «El acceso con una cuenta de demostración se da a quien lo pida.»
- Enlace: «Pide una cuenta de demostración» → `[ENLACE DE CONTACTO: lo fija el responsable]`.
- Descripción de la página estática (RF-9): «Demostración de RentRadar: busca un municipio de España y mira en el mapa bienes de ejemplo en alquiler entre particulares y profesionales.»

## Dudas abiertas
Ninguna. Antes de implementar, el responsable aporta: la aprobación de la maqueta y de los textos de D-9, el enlace de contacto (antes de la tarea que pinta la explicación) y el texto de las páginas legales (antes de la última tarea del plan).

## Criterios de finalización
- Los tests de vitest, `npm run build` y `npx eslint` de los ficheros tocados, en verde.
- Cada RF con su test automático o, si es de interfaz, su verificación en navegador registrada en `validation.md`.
- Verificación con Chrome DevTools a 375 × 667, 667 × 375 y 1280 × 800, con capturas, un recorrido solo con teclado y la consola sin errores.
  - Se mide de nuevo la lista del mapa (026, RF-4) también a 899 y 900 px.
  - El contraste no se mide, porque no hay colores nuevos ni nada sobre el mapa, salvo que el plan traiga un color nuevo.
- Una petición real de punta a punta, con la red inspeccionada y la caché vacía:
  - la página de inicio no abre ninguna conexión con terceros;
  - se busca un municipio en la página de inicio y se elige;
  - el mapa queda centrado en él, con una sola petición de bienes y la dirección `/map`;
  - recargar y Atrás o Adelante no vuelven a centrar;
  - la página estática servida trae los metadatos de RF-9 y ninguna preconexión.
- Los textos de D-9 están aprobados y el enlace de contacto fijado antes de la tarea que los pinta; el texto de las páginas legales, aportado antes de la última tarea del plan.
- `git diff` de la rama sin cambios en `backend/`, en `backend/openapi.json`, en los tipos generados ni en `package.json` y su fichero de bloqueo.
- Pruebas de mecanismo: solo en RF-5 (la respuesta de la vista inicial no pisa el lugar elegido). Ningún RF guarda ni envía datos personales: el lugar es un municipio público que no sale del navegador y no hay credenciales en el frontend.
