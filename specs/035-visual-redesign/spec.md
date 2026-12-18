# Spec 035 — Rediseño visual
Estado: borrador

## Contexto y objetivo
La interfaz funciona, pero hoy parece una plantilla y no un producto actual. Esta spec la rediseña para que quien la vea por primera vez, sobre todo en el móvil, la tome por un producto cuidado: una dirección visual propia, una cabecera con jerarquía, una ficha que use el ancho de la pantalla grande y un solo efecto con carácter, sin pesar más ni perder accesibilidad.

La dirección visual concreta (paleta, pareja tipográfica, forma de botones y campos, efecto firma) queda **pendiente del clarify**, que se decide con tres prototipos navegables medidos con datos reales. Los RF fijan lo que cualquier dirección debe cumplir; el clarify elige cuál.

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
- **Efecto firma:** el único movimiento o recurso gráfico con carácter propio de la dirección elegida; el resto de la interfaz es sobrio.
- **Rasgos de aspecto anticuado** (las causas que se quieren eliminar), con su comprobación sobre las capturas «antes» de 18-12-2026:
  - Fondo lavanda plano en todas las pantallas: **confirmado**.
  - Media ficha vacía a 1280 px: **confirmado** (la mitad inferior de la pantalla queda en blanco).
  - Bordes oscuros y gruesos (2 px) en campos y chips: **confirmado**.
  - Botones píldora con degradado y sombra: **confirmado**.
  - Iconos de categoría en 3D tipo clipart: **confirmado** (lista del mapa y ficha).
  - Cabecera sin jerarquía y sin nombre a 375 px: **confirmado** (solo el logo y dos botones del mismo peso).
  - Franja blanca bajo la foto a unos 500 px: **no confirmado** con las fotos horizontales de hoy; con una foto vertical las bandas blancas vienen dentro del fichero que genera la API, que está fuera de alcance.
- **Línea base de peso:** las tres cifras de «Contexto y objetivo», medidas con el método que allí se indica.

## Requisitos funcionales
- RF-1. EL SISTEMA aplica a la portada, el mapa y la ficha una sola dirección visual definida por tokens de color, tipografía, espaciado y radios, y ninguna de ellas conserva ninguno de los rasgos de aspecto anticuado confirmados.
- RF-2. EN toda pantalla, EL SISTEMA muestra en la cabecera el nombre del producto junto al logo también a 375 px, y distingue por forma y peso la acción principal («Registrarse») de la secundaria («Entrar»), con controles de al menos 44 px.
- RF-3. MIENTRAS el ancho de la ventana sea de 900 px o más, EL SISTEMA reparte en la ficha la foto y los datos del bien (título, categoría, precio, descripción y «Contactar») en el ancho disponible, y a 1280 × 800 ninguna zona en blanco mayor de una cuarta parte de la altura visible queda bajo el contenido.
- RF-4. EL SISTEMA incorpora un único efecto firma, el de la dirección elegida, que no retrasa el uso de la pantalla: la portada permite escribir en el buscador y pulsar «Buscar» desde que se pinta.
- RF-5. MIENTRAS la preferencia de movimiento reducido esté activa, EL SISTEMA no anima ni reproduce nada de forma automática, y el efecto firma se sustituye por un equivalente estático que conserva el mismo contenido.
- RF-6. EL SISTEMA no supera sobre la línea base el tope de peso comprimido del JavaScript y del CSS. Tope: **[NECESITA ACLARACIÓN: porcentaje; la propuesta del clarify es +10 % en JavaScript y +25 % en CSS]**.
- RF-7. EL SISTEMA no pide recursos nuevos a terceros: las fuentes se sirven desde el propio origen y no se añade ningún dominio externo a la aplicación (el mapa conserva los orígenes que ya usa).
- RF-8. EL SISTEMA conserva, en todas las pantallas tocadas, el contraste AA (4,5:1 en texto normal, 3:1 en texto grande y en componentes), el foco visible con 3:1 como mínimo sobre cada fondo, el uso completo con teclado y los controles de 44 px.

## Requisitos no funcionales
- **Móvil primero:** se diseña a 375 × 667 y se amplía; se verifica a 375 × 667, 1280 × 800 y, en la barra del mapa, 667 × 375, sin errores en consola.
- **Sin cambio de comportamiento:** ninguna ruta, petición, texto de error, orden de foco ni regla de negocio cambia; los tests existentes siguen en verde sin editarse salvo los que leen un valor de estilo copiado de otro fichero.
- **Privacidad:** el rediseño no añade peticiones de terceros, almacenamiento ni cookies.
- **Licencias:** toda fuente tipográfica, foto, vídeo o icono nuevo lleva su licencia anotada por dirección web fuera del código; sin licencia anotada no entra.
- **Rendimiento:** a 375 px con la CPU del navegador ralentizada 4 veces, el recorrido portada → mapa → ficha no produce tareas largas (más de 50 ms) atribuibles al efecto firma.

## Casos límite
- Foto que no carga o bien sin foto: la ficha y las tarjetas muestran una superficie neutra de la dirección, sin icono de imagen rota ni salto de diseño.
- Título largo (100 caracteres) y precio con muchos dígitos: no desbordan la tarjeta ni la ficha a 375 px.
- Texto al 200 % y zoom de la página: el contenido sigue legible sin desplazamiento horizontal.
- Contraste forzado, transparencia reducida y modo de contraste alto: las superficies se reconocen por su contorno.
- Navegador sin soporte del efecto firma (por ejemplo, sin la capacidad que use): la pantalla queda completa y usable, sin el efecto.
- Conexión lenta: la portada se pinta con el texto y la superficie de la dirección antes de que lleguen fotos o fuentes.

## Fuera de alcance
- Lógica, API, contrato, base de datos, correos y registro (el flujo y sus pantallas; también la entrada). Heredan los tokens globales, pero no se rediseñan ni se comprueban en esta spec.
- Del mapa, solo su estilo y sus controles; no se tocan la búsqueda, los círculos de privacidad ni la carga de bienes.
- Páginas legales, contenido de los textos y copia de la interfaz (salvo la cabecera de RF-2).
- Modo oscuro, internacionalización de los textos nuevos, animaciones de página entera y cualquier recurso de pago.
- Regenerar las fotos de los bienes o cambiar cómo la API procesa las verticales.

## Criterios de finalización
- El peso cumple RF-6, medido con el método de la línea base.
- Cada RF se comprueba en el navegador a 375 × 667 y 1280 × 800 (y 667 × 375 en la barra del mapa), con capturas, consola sin errores y un recorrido solo con teclado, y queda registrado en la validación.
- El contraste de cada pareja de colores usada se calcula y se anota; el efecto firma se comprueba con movimiento reducido y con la CPU a 4×.
- vitest, build y eslint en verde; el backend no cambia.

## Dudas abiertas
- [NECESITA ACLARACIÓN] Dirección visual elegida (A, B o C del clarify) y su efecto firma.
- [NECESITA ACLARACIÓN] Tope de peso de RF-6 y si el vídeo, las fuentes y las imágenes cuentan dentro o aparte del JavaScript y el CSS.
- [NECESITA ACLARACIÓN] Si los iconos de categoría se sustituyen (con proceso, licencia y revisión nuevos) o se mantienen con otro tratamiento; hoy son doce imágenes en 3D.
- [NECESITA ACLARACIÓN] Si las bandas blancas de las fotos verticales se tratan en una spec aparte del procesado de la API.
