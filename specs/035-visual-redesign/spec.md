# Spec 035 — Rediseño visual
Estado: implementada

## Contexto y objetivo
La interfaz funciona, pero hoy parece una plantilla y no un producto actual. Esta spec la rediseña para que quien la vea por primera vez, sobre todo en el móvil, la tome por un producto cuidado: una dirección visual propia, una cabecera con jerarquía, una ficha que use el ancho de la pantalla grande y un solo efecto con carácter, sin pesar más ni perder accesibilidad.

La dirección elegida es la de la maqueta «Nocturno con recogida»: fondo azul noche con un solo acento ámbar, titulares en una tipografía geométrica ancha y texto en una sans humanista, campos y botones de borde fino y esquinas suaves, y una portada con la foto de un kayak a sangre que, al bajar, se recoge en una tarjeta redondeada sobre el fondo de la página. Sus valores (paleta, fuentes, radios, efecto y pin) los fija el plan en «Maqueta aprobada».

La dirección salió de comparar tres prototipos navegables medidos con datos reales y de una segunda vuelta sobre el elegido.

Línea base antes de empezar (18-12-2026): backend 6 180 pasadas y 59 omitidas; vitest 96 ficheros y 3 317 pruebas.

Peso de la aplicación en producción. Método único: `npm run build` y `gzip -9` sobre cada fichero JavaScript y CSS generado. Línea base: JavaScript principal 417 979 bytes, CSS 18 413 bytes y trabajador del mapa 143 267 bytes. Cada medida posterior usa el mismo método.

## Usuarios
- **Visitante anónimo:** quien llega a la portada, busca en el mapa y abre una ficha. Es el público principal; entra sobre todo desde el móvil.
- **Persona evaluadora de interfaz:** quien revisa el trabajo como muestra de oficio; mira primero la portada a 375 px y la ficha a 1280 px.
- **Cuenta con sesión:** ve la misma interfaz con el menú de cuenta, la campana y la mensajería; el rediseño no cambia lo que puede hacer.

## Historias de usuario
- HU-1. Como visitante en el móvil, quiero ver el nombre del producto y una acción principal clara en la cabecera para saber dónde estoy y qué hacer.
- HU-2. Como visitante, quiero que la ficha de un bien aproveche la pantalla ancha para ver la foto y los datos a la vez.
- HU-3. Como persona evaluadora, quiero que la portada tenga una identidad reconocible y un detalle de movimiento cuidado para juzgar el oficio, sin esperas ni tirones.
- HU-4. Como persona con una preferencia de movimiento reducido o con baja visión, quiero que el rediseño no empeore el contraste, el foco ni el movimiento.

## Definiciones
- **Dirección visual:** conjunto coherente de color, tipografía, espaciado, radios, forma de botones y campos y un efecto firma.
- **Tokens:** valores con nombre (color, tipografía, espaciado, radios) de los que sale todo el aspecto; ninguna pantalla usa un valor suelto.
- **Efecto firma:** el único movimiento con carácter propio de la dirección elegida: la recogida de la foto de portada en una tarjeta al desplazar la página. El pin de la portada (RF-10) es el único otro movimiento; el resto de la interfaz es sobrio.
- **Ruta móvil:** la carga de la aplicación a 375 × 667 con pantalla táctil, la de referencia de los pesos y de la lista de peticiones.
- **Portada recogida:** el estado en el que la foto de fondo ya es una tarjeta redondeada sobre el fondo de la página, con el contenido de la portada visible y la hoja del buscador debajo.
- **Hoja del buscador:** la sección de la portada que sube por encima de la foto de fondo al desplazar.
- **Rasgos de aspecto anticuado** (las causas que se quieren eliminar), con su comprobación sobre las capturas «antes» de 18-12-2026:
  - Fondo lavanda plano en todas las pantallas: **confirmado**.
  - Media ficha vacía a 1280 px: **confirmado** (la mitad inferior de la pantalla queda en blanco).
  - Bordes oscuros y gruesos (2 px) en campos y chips: **confirmado**.
  - Botones píldora con degradado y sombra: **confirmado**.
  - Iconos de categoría en 3D tipo clipart: **confirmado** (lista del mapa y ficha); se retiran de toda la interfaz (tarjetas de la lista, del perfil y de la mensajería, ficha y carrusel) junto con sus doce ficheros.
  - Cabecera sin jerarquía y sin nombre a 375 px: **confirmado** (solo el logo y dos botones del mismo peso).
  - Franja blanca bajo la foto a unos 500 px: **no confirmado** con las fotos horizontales de hoy; con una foto vertical las bandas blancas vienen dentro del fichero que genera la API, que está fuera de alcance.
- **Línea base de peso:** las tres cifras de «Contexto y objetivo», medidas con el método que allí se indica.

## Requisitos funcionales
- RF-1. EL SISTEMA aplica a la portada, el mapa y la ficha una sola dirección visual definida por tokens de color, tipografía, espaciado y radios, y ninguna de ellas conserva ninguno de los rasgos de aspecto anticuado confirmados. El documento declara el esquema de color oscuro, de modo que los controles nativos y la barra del navegador no quedan en claro sobre el fondo.
- RF-2. EN toda pantalla, EL SISTEMA muestra en la cabecera el nombre del producto junto al logo también a 375 px, y distingue por forma y peso la acción principal («Registrarse») de la secundaria («Entrar»), con controles de al menos 44 px.
- RF-3. MIENTRAS el ancho de la ventana sea de 900 px o más, EL SISTEMA reparte en la ficha la foto y los datos del bien (título, categoría, precio, descripción y «Contactar») en el ancho disponible, y a 1280 × 800, con una foto y una descripción normales, ninguna zona sin contenido ni superficie mayor de una cuarta parte de la altura visible queda bajo el contenido.
- RF-4. EL SISTEMA incorpora un único efecto firma, la recogida: al desplazar la portada, la foto de fondo se reduce a una tarjeta redondeada sobre el fondo de la página y su contenido (el titular, el subtítulo «Mira qué se alquila a pocos kilómetros de ti.», el pin y las dos fotos) se desvanece antes de que la hoja del buscador lo tape; al volver arriba, el efecto se deshace. Lo desvanecido deja de recibir el foco y de leerse con un lector de pantalla.
- RF-5. MIENTRAS la preferencia de movimiento reducido esté activa, o SI el navegador no admite el efecto, EL SISTEMA muestra la portada recogida, estática y con el mismo contenido, sin animar ni reproducir nada de forma automática: el pin y los anillos quedan quietos desde el principio.
- RF-6. EL SISTEMA no supera sobre la línea base, en la ruta móvil, estos topes de peso comprimido: JavaScript +10 %, CSS +25 % y fuentes 100 kB (el total de los ficheros de las dos fuentes, solo el subconjunto latin). La aplicación no carga ningún trozo diferido para el pin. El trabajador del mapa no cambia.
- RF-7. EL SISTEMA no pide recursos nuevos a terceros: las fuentes se sirven desde el propio origen y no se añade ningún dominio externo a la aplicación (el mapa conserva los orígenes que ya usa).
- RF-8. EL SISTEMA conserva, en todas las pantallas tocadas, el contraste AA (4,5:1 en texto normal, 3:1 en texto grande y en componentes; sobre la foto de portada, el del peor píxel bajo cada línea de texto), el foco visible con 3:1 como mínimo sobre cada fondo, el uso completo con teclado y los controles de 44 px.
- RF-9. EL SISTEMA muestra en la portada el pin de la marca con tres anillos en el suelo, con la misma forma y color en todas las condiciones: el pin es una sola imagen y los anillos son elementos de la página que se animan con CSS.
- RF-10. EL SISTEMA anima con CSS el pin de la portada: el pin flota subiendo y bajando despacio (un ciclo de unos 2,4 s y un recorrido de unos 10 px a 1280 px de ancho) y el suelo responde con ondas de agua: cada vez que el pin llega abajo nace en el centro una onda, una elipse como el suelo visto en perspectiva, que se expande y se desvanece, con como máximo tres ondas a la vez. MIENTRAS la anchura sea de 900 px o más, el puntero sea fino, no haya movimiento reducido y el navegador admita el efecto de recogida (RF-5), la flotación y las ondas se repiten sin fin; en el resto de los casos duran dos ciclos, menos de 5 s, y el pin queda en reposo. Con movimiento reducido el pin y los anillos quedan quietos desde el principio (RF-5). La decisión se toma al pintar la portada con señales leídas en el navegador, que no se envían, guardan ni registran. Todo movimiento que dura más de 5 s tiene un control de pausa (RF-11).
- RF-11. MIENTRAS el pin se mueva sin fin (RF-10), EL SISTEMA lo detiene, a él y a las ondas, cuando no se ve (fuera de la pantalla, bajo la hoja del buscador o con la pestaña oculta) y ofrece un botón de icono de al menos 44 × 44 px para pausar y reanudar el movimiento. El icono dice la acción siguiente (pausa o reproducir), el nombre accesible cambia con él («Pausar la animación» mientras se mueve, «Reanudar la animación» mientras está pausado) y el botón no declara estado de pulsado. El anillo de foco aparece con el teclado y no tras un clic de ratón. Sin movimiento sin fin no hay botón.

## Requisitos no funcionales
- **Móvil primero:** se diseña a 375 × 667 y se amplía; se verifica a 375 × 667, 1280 × 800 y 667 × 375 en portada, mapa y ficha, sin errores nuevos en consola.
- **Sin cambio de comportamiento:** ninguna ruta, petición, texto de error, orden de foco ni regla de negocio cambia; los tests existentes siguen en verde sin editarse, salvo los que leen un valor de estilo copiado de otro fichero (el esquema de color del documento), los de los iconos de categoría, que se borran con ellos, y las aserciones de una clase, un tamaño o un fichero que un RF de esta spec cambia, que se borran y se comprueban en el navegador.
- **Pantallas heredadas:** entrada, registro, mensajería, perfil, páginas legales y de error heredan los tokens globales y no se rediseñan; se comprueba que siguen legibles, con contraste AA y foco visible, a 375 y a 1280 px.
- **Privacidad:** el rediseño no añade peticiones de terceros, almacenamiento ni cookies; el estado del botón de pausa vive solo en la página.
- **Licencias:** toda fuente, foto o icono nuevo lleva su licencia anotada con autor y dirección de origen; la licencia de las fuentes (OFL) vive en el repositorio junto a ellas; el pin es de creación propia. Sin licencia anotada no entra. La compilación conserva los avisos de licencia de las dependencias que entran en el JavaScript.
- **Dependencias:** las nuevas (las dos fuentes) con versión exacta, sin rangos, y los pines de dependencias en verde.
- **Rendimiento:** a 375 px con la CPU del navegador ralentizada 4 veces, el recorrido portada → mapa → ficha no produce tareas largas (más de 50 ms) atribuibles al efecto firma, y la portada permite escribir en el buscador y pulsar «Buscar» desde que se pinta.

## Casos límite
- Foto que no carga o bien sin foto: la ficha, el carrusel y las tarjetas muestran una superficie neutra de la dirección con la inicial en mayúscula del nombre de su categoría en castellano (decorativa para los lectores de pantalla), sin icono de imagen rota ni salto de diseño; una categoría desconocida deja la superficie sin letra.
- Foto de portada lenta o que no carga: la portada se lee sobre el fondo azul noche con el contraste AA del texto.
- Fuente que no llega: el texto se muestra con una fuente del sistema y se reajusta sin ocultarlo.
- Ficha a 900, 1280 y 1920 px, con foto vertical, sin foto, con una sola foto, título de 100 caracteres o descripción muy larga: se reparte sin desbordar.
- Portada con el foco dentro de lo que se desvanece, recarga o navegación atrás con la página ya desplazada, y 667 × 375 apaisado: el contenido sigue usable y el foco no queda en un elemento invisible.
- Título largo (100 caracteres) y precio con muchos dígitos: no desbordan la tarjeta ni la ficha a 375 px.
- Texto al 200 % y zoom de la página: el contenido sigue legible sin desplazamiento horizontal.
- Contraste forzado, transparencia reducida y modo de contraste alto: las superficies se reconocen por su contorno y el texto de la portada sigue legible; el pin es decorativo.
- Navegador sin soporte del efecto firma: la portada recogida, completa y usable (RF-5).
- Conexión lenta: la portada se pinta con el texto y la superficie de la dirección antes de que lleguen fotos o fuentes.
- Pin con movimiento sin fin: al pausarlo, al salir de la pantalla o al ocultar la pestaña se detienen a la vez el pin y las ondas, y una pausa pulsada se conserva aunque el pin salga y vuelva a verse. Si cambian la anchura, el puntero o la preferencia de movimiento con la página abierta, la decisión no se revisa hasta recargar.

## Fuera de alcance
- Lógica, API, contrato, base de datos, correos y registro (el flujo y sus pantallas; también la entrada). Heredan los tokens globales y solo se comprueban como indica «Pantallas heredadas».
- Del mapa, solo su estilo y sus controles; no se tocan la búsqueda, los círculos de privacidad ni la carga de bienes.
- Páginas legales, contenido de los textos y copia de la interfaz (salvo la cabecera de RF-2 y el subtítulo de la portada de RF-4).
- Un selector de tema claro u oscuro, internacionalización de los textos nuevos, animaciones de página entera y cualquier recurso de pago.
- El mensaje de la pantalla de registro mientras el registro está cerrado (irá en un cambio aparte) y las bandas blancas de las fotos verticales, que vienen del procesado de la API.
- Imágenes nuevas: los iconos de categoría se retiran y no se sustituyen por otros.
- Regenerar las fotos de los bienes o cambiar cómo la API procesa las verticales.
- Una versión tridimensional del pin o cualquier librería de gráficos para ella: el pin es una imagen que se anima con CSS. El ahorro de datos del navegador ya no decide nada, porque no hay descarga que evitar.

## Criterios de finalización
- El peso cumple RF-6, medido con el método de la línea base, y consta en la validación.
- Cada RF se comprueba, con test automático si es lógica o contrato y en el navegador si es de interfaz, a 375 × 667, 1280 × 800 y 667 × 375 en portada, mapa y ficha, con capturas, consola sin errores nuevos y un recorrido solo con teclado, y queda registrado en la validación.
- Que ninguna carga pide un trozo de JavaScript del pin se demuestra con la lista de peticiones de red a 375 × 667 (con y sin movimiento reducido) y a 1280 × 800, y que `dist` no contiene la librería del 3D.
- El contraste de cada pareja de colores usada se calcula sobre lo que se ve y se anota; la recogida se comprueba con movimiento reducido y con la CPU a 4×; el pin y su botón de pausa, con un ratón real y con teclado; la pasada de las pantallas heredadas queda registrada.
- vitest, build y eslint en verde y los pines de dependencias en verde; el backend no cambia.

## Dudas abiertas
Ninguna. La licencia y el autor de la foto de portada constan en la anotación de fotos del repositorio (autor, página de origen y licencia Unsplash).
