# Spec 020 — Paneles plegables
Estado: implementada
Depende de: spec 006 (mapa público, panel de resultados, controles del mapa y región de estado), spec 007 (interacción del mapa, aún sin redactar: conserva las alturas intermedias del panel y su arrastre; esta spec le quita el plegado), spec 008 (barra de filtros), spec 009 (aviso de fallo de salida) y spec 016 (aviso flotante, anillo de foco, superficies y movimiento reducido).

## Contexto y objetivo
El mapa comparte la pantalla con dos piezas fijas: la barra de filtros de la 008, que ocupa una franja sobre el mapa (108 px por debajo de 900 px de ancho, 64 px desde 900 px), y el panel de resultados de la 006, que flota sobre el mapa. Ninguna de las dos se puede quitar de en medio, y en un móvil el mapa queda pequeño:
- a 375 × 667 px el panel ocupa 267 px de los 503 de la zona del mapa (el 53 %; la 009 midió el 44 % cuando la zona incluía el espacio que hoy ocupa la barra de filtros);
- a 667 × 375 px la zona del mapa mide 211 px y el panel, 240: lo cubre entero, con el «−» del zoom y la atribución debajo. La 006 exige que la atribución sea visible en todo momento y la 016, que ningún elemento flotante tape los controles del mapa.

Esta spec deja plegar y desplegar la barra de filtros y el panel de resultados, cada uno por separado, con un círculo con un chevron montado sobre el borde de la pieza. Plegada, la pieza desaparece entera y solo queda su círculo, de modo que el mapa gana todo el espacio que ocupaba. Es una funcionalidad de interfaz: no hay cambios en el backend ni en el contrato de la API, ni se guarda nada en el navegador.

El plegado era una de las alturas del panel que la 006 y la 016 reservaban a la 007 («plegado, medio y desplegado»). Con esta spec el plegado pasa a la 020 y esas frases dejan de aplicar; la 007 conserva las alturas intermedias, el asa de arrastre, el filtro del panel por bien y la selección entre lista y mapa.

Hechos de partida que la spec fija y que la verificación en navegador confirma:
- **Plegar la barra cambia el tamaño del mapa; plegar el panel no.** La barra está en el flujo de la página, encima del mapa, así que al plegarla el contenedor del mapa crece. El panel está superpuesto al mapa, que ya ocupa todo el espacio por debajo de él: al plegarlo, el mapa no cambia de tamaño y lo que se despeja es la parte que tapaba. La «zona visible» de la 006 ya incluye la parte tapada por el panel, así que plegarlo no cambia lo que se pide a la API.
- **MapLibre observa el tamaño de su contenedor.** Con la opción por defecto (`trackResize: true`), un cambio de tamaño del contenedor lo detecta un observador que llama a `resize()` y redibuja; solo hace falta llamar a `resize()` a mano con la opción desactivada o cuando el observador no puede ver el cambio. `resize()` conserva el centro y el zoom y emite `movestart`, `move`, `resize` y `moveend`. Fuente: documentación de MapLibre GL JS consultada con Context7 (`/maplibre/maplibre-gl-js`, `src/ui/map.ts`, comentario de `Map.resize()` y `_setupResizeObserver`, y `src/camera/camera_updates.ts`). Context7 sirvió la documentación de la rama principal, no la de la versión 6.14.0 fijada (la consulta con la versión falló dos veces); el comentario de `trackResize` coincide con los tipos de `maplibre-gl` 6.14.0 instalada. El retardo del observador que cita esa documentación (50 ms) no está comprobado para la 6.14.0. RF-11 convierte la comprobación en un criterio de navegador.
- **El aviso flotante de la 016 se ancla a lo que ocupa el panel** (hoy, la altura compartida `--panel-height`) y a donde acaban los controles del mapa (`--free-top`). Plegar la barra mueve los controles del mapa sin cambiar su tamaño, y plegar el panel cambia lo que ocupa: el aviso tiene que seguir las dos cosas (RF-14).

## Usuarios
- **Visitante** (anónimo): ve el mapa y pliega o despliega la barra y el panel. El usuario con sesión ve exactamente lo mismo: no hay propietario ni recurso ajeno.
- **Usuario con teclado o lector de pantalla**: maneja los dos círculos sin ratón y percibe su estado.
- **Usuario cuya salida ha fallado** (009, RF-12): el aviso flotante no tapa ningún círculo ni control del mapa, esté lo que esté plegado.

## Historias de usuario
- HU-1. Como visitante en un móvil, quiero plegar el panel de resultados, para ver el mapa entero y sus controles.
- HU-2. Como visitante, quiero plegar la barra de filtros, para que el mapa gane toda su altura, sin perder de vista que hay filtros aplicados.
- HU-3. Como usuario de teclado o de lector de pantalla, quiero plegar y desplegar con un botón que anuncie su estado y no pierda el foco, y seguir oyendo los resultados con el panel plegado.
- HU-4. Como usuario cuya salida ha fallado, quiero que el aviso no tape los círculos ni los controles del mapa, para poder reintentar.

## Definiciones
- **Zona del mapa**: la parte de la zona de contenido (006) que ocupa el mapa: la que queda debajo de la barra de filtros si está desplegada, y toda la zona de contenido si está plegada.
- **Barra de filtros**: la de la 008: campo de texto, «Quitar filtros» y chips de categoría.
- **Panel**: el panel de resultados de la 006. Por debajo de 900 px ocupa la parte inferior de la zona del mapa; desde 900 px, una columna a la izquierda de 400 px.
- **Círculo**: el control que pliega y despliega una pieza. Es un círculo visible de 28 px con un chevron y un halo blanco de 2 px a su alrededor (D-14), montado sobre el borde de la pieza, con una zona pulsable de 44 × 44 px centrada en él. Hay uno para la barra y otro para el panel.
- **Chevron**: la flecha del círculo. Apunta hacia donde se pliega la pieza si está desplegada y hacia donde se despliega si está plegada.
- **Plegado / desplegado**: estados de cada pieza. Desplegada es como hoy. Plegada solo conserva su círculo (RF-5 y RF-9).
- **Controles del mapa**: el zoom («+» y «−») y la atribución, arriba a la derecha de la zona del mapa. Ocupan 118 px desde su borde superior con la barra desplegada (de 164 a 282 px en la 008).
- **Estado inicial**: el que tienen la barra y el panel cuando se muestra la página del mapa (RF-13).
- **Anchos de verificación**: 375 × 667 px (móvil vertical), 667 × 375 px (móvil apaisado, menos de 900 px de ancho) y 1280 × 800 px (escritorio), más 899 y 900 px de ancho para el cambio de disposición.

## Decisiones (D-1 a D-13, de la clarificación; D-14, de la validación)
| Duda | Decisión | Dónde queda |
|---|---|---|
| D-1 recordar el estado | No se recuerda: nada en el almacenamiento del navegador | RNF «Almacenamiento» |
| D-2 estado inicial | Todo desplegado, salvo que el panel desplegado tape un control del mapa: entonces el panel empieza plegado | RF-13 |
| D-3 barra plegada | Desaparece entera; solo queda su círculo, arriba del mapa | RF-1, RF-5 |
| D-4 panel plegado desde 900 px | Desaparece entero; solo queda su círculo | RF-2, RF-9 |
| D-5 acciones con el panel plegado | No hay cabecera plegada: solo el círculo; ante un error o un vacío no se despliega solo | RF-9, RF-10 |
| D-6 filtros con la barra plegada | El círculo lleva un punto y su descripción accesible lo dice; «Quitar filtros» del panel funciona | RF-7, RF-8 |
| D-7 estado tras reintentar el estilo | El de por defecto (RF-13) | RF-15 |
| D-8 espacio mínimo liberado | Toda la altura de la barra | RF-5 |
| D-9 círculo de la barra y atribución | Por debajo de 900 px, en el extremo izquierdo del borde inferior de la barra, con la zona pulsable entera a la izquierda de donde empieza la atribución; desde 900 px, ver D-12 | RF-1 |
| D-10 aviso que no cabe | Nunca tapa un control del mapa; solo cuando la zona libre es menor que el aviso puede tapar el panel y su círculo mientras está visible | RF-14, Riesgos aceptados |
| D-11 giro de pantalla | Al cambiar el tamaño de la ventana, el panel desplegado que pasa a tapar un control del mapa se pliega; nunca se despliega solo | RF-13 |
| D-12 círculo de la barra y chips | El círculo cruza el borde inferior de la barra; ni él, con su halo y su anillo de foco (radio 18 px, D-14), ni su zona pulsable suben por encima del borde inferior de los chips, medido con las barras de desplazamiento que no ocupan sitio (el peor caso). El círculo visible queda 4 px por debajo del borde superior de su zona pulsable, con la barra desplegada y con la barra plegada (la zona no va centrada en el círculo). Por debajo de 900 px, en el extremo izquierdo (zona desde x = 0); desde 900 px, en el extremo izquierdo de la parte del mapa a la derecha de la columna (zona desde x = 400). Plegada, arriba de la zona del mapa, en el mismo x. Sustituye la posición centrada de D-9 desde 900 px | RF-1 |
| D-13 plegar la barra con el panel desplegado | El panel desplegado se pliega también cuando el tamaño de la zona del mapa cambia por plegar o desplegar la barra y pasa a tapar un control; nunca se despliega solo | RF-13 |
| D-14 contorno del círculo | Contorno de dos tonos: un halo blanco de 2 px rodea el borde del círculo (radio de 14 a 16 px), siempre visible; con foco, el anillo de la 016 se dibuja en el círculo visible, no en la zona pulsable: centrado en él, de 16 a 18 px, pegado al halo y por encima de él; el botón no lleva anillo propio. Ni el halo ni el anillo pasan del radio 18 px. Motivo: con bienes en el mapa, el borde y el anillo bajaban a 1,00:1 sobre los círculos de datos, del mismo azul, y el anillo de la zona quedaba 8 px por debajo del círculo de la barra, cuya zona no va centrada, y el círculo tapaba su parte de arriba | RF-1, RF-2, RF-4 |

## Requisitos funcionales

### Círculos
- RF-1: EL SISTEMA muestra el círculo de la barra de filtros, con la barra desplegada y con la barra plegada:
  - desplegada, el círculo cruza el borde inferior de la barra: ni el círculo visible, con su halo y su anillo de foco (radio 18 px, D-14), ni su zona pulsable suben por encima del borde inferior de los chips, de modo que la zona pulsable no va centrada en el círculo, que queda 4 px por debajo de su borde superior;
  - por debajo de 900 px, en el extremo izquierdo, con la zona pulsable desde x = 0 y entera a la izquierda de donde empieza la atribución; desde 900 px, en el extremo izquierdo de la parte del mapa a la derecha de la columna, con la zona pulsable desde x = 400;
  - plegada, la zona pulsable empieza en el borde superior de la zona del mapa y el círculo, 4 px por debajo, en el mismo x;
  - el chevron apunta hacia arriba con la barra desplegada y hacia abajo con la barra plegada.
  - Criterio: el círculo visible mide 28 px (±1) y su zona pulsable 44 × 44 px (±1), en los tres anchos de verificación y en 899 y 900 px, en los dos estados; está entero dentro de la pantalla y no tapa ningún control del mapa ni el aviso; por debajo de 900 px, el borde derecho de su zona pulsable queda a la izquierda del borde izquierdo de la atribución; la zona pulsable empieza en x = 0 por debajo de 900 px y en x = 400 (±1 px) desde 900 px; en los anchos de verificación y con la barra plegada y desplegada, la zona pulsable no corta ningún chip, ni la atribución, ni el zoom, ni la zona del círculo del panel, y el círculo visible, con su halo y su anillo, no corta ningún chip ni sale de la zona del mapa. Referencia con las medidas de la 008 (el plan las calcula de las medidas, no con estos números): por debajo de 900 px, círculo en y 160–188 y zona en y 156–200 (borde inferior de la barra en 164); desde 900 px, círculo en y 114–142 y zona en y 110–154 (borde en 120; hueco de 10 px entre los chips y el borde, el de las barras de desplazamiento que no ocupan sitio; con la fina que sí ocupa, los chips acaban en 105 y la zona no los corta); plegada, la zona empieza en el borde superior de la zona del mapa (y 56) y el círculo 4 px por debajo (y 60–88); el chevron tiene el sentido indicado; el contraste del chevron con el relleno del círculo y, en cada fondo del mapa (016), el del borde del círculo o el de su halo blanco (D-14) es de al menos 3:1.
  - Prueba: vitest del sentido del chevron por estado y del halo en `fold.css` (leído como texto); verificación en navegador de las medidas, la posición y el contraste.
- RF-2: EL SISTEMA muestra el círculo del panel, con el panel desplegado y con el panel plegado:
  - por debajo de 900 px, montado sobre el borde superior del panel, centrado; plegado, en el borde inferior de la zona del mapa, centrado;
  - desde 900 px, montado sobre el borde derecho de la columna; plegado, en el borde izquierdo de la zona del mapa;
  - el chevron apunta hacia abajo (hacia la izquierda desde 900 px) con el panel desplegado y hacia arriba (hacia la derecha desde 900 px) con el panel plegado.
  - Criterio: el círculo visible mide 28 px (±1) y su zona pulsable 44 × 44 px (±1), en los tres anchos de verificación y en 899 y 900 px, en los dos estados; está entero dentro de la pantalla y no tapa ningún control del mapa ni el aviso; el chevron tiene el sentido indicado; los contrastes son los de RF-1: en cada fondo del mapa (016), el del borde del círculo o el de su halo blanco (D-14).
  - Prueba: vitest del sentido del chevron por estado y por disposición; verificación en navegador de las medidas, la posición y el contraste.
- RF-3: EL SISTEMA expone cada círculo como un botón con su estado: el atributo `aria-expanded` vale `true` con la pieza desplegada y `false` con la pieza plegada, y su nombre accesible, en castellano, es «Filtros» el de la barra y «Resultados» el del panel, y no cambia con el estado.
  - Criterio: en cada combinación de estados de las dos piezas, el valor del atributo coincide con lo que se ve y los nombres son los indicados; los dos nombres son distintos entre sí.
  - Prueba: vitest del marcado renderizado en cada estado (valor de `aria-expanded` y nombre); verificación en navegador con el árbol de accesibilidad.
- RF-4: EL SISTEMA permite manejar los dos círculos solo con teclado, con foco visible y sin perder el foco:
  - Intro y Espacio pliegan y despliegan;
  - el círculo tiene el anillo de foco de la 016, centrado en el círculo visible y pegado a su halo blanco (D-14), visible sobre el mapa y sobre el cristal: en cada fondo, el anillo contra el halo es de al menos 3:1;
  - tras pulsar, el foco sigue en el mismo círculo, aunque su pieza haya desaparecido.
  - Criterio: recorrido con Tab por los círculos con cada pieza plegada y desplegada, alternando con Intro y con Espacio, sin que el foco caiga en `body`; el anillo y el halo se miden en el navegador (ni uno ni otro pasa del radio 18 px); el centro del anillo, medido por píxeles, coincide con el del círculo visible (±1 px) en los dos círculos, con su pieza desplegada y plegada; el orden de tabulación del recorrido queda registrado en la validación.
  - Prueba: verificación en navegador solo con teclado a 375 × 667 y 1280 × 800 (el teclado y el foco no se prueban con vitest); vitest de que el anillo se dibuja en el círculo visible, de que el botón no lleva anillo propio y de que el anillo queda pegado al halo en `fold.css` (leído como texto).

### Barra de filtros
- RF-5: MIENTRAS la barra de filtros está plegada, EL SISTEMA no muestra de ella más que su círculo, y el mapa ocupa toda la altura que la barra tenía.
  - Criterio: con la barra plegada no se ve el campo de texto, «Quitar filtros» ni los chips, y ni Tab ni el árbol de accesibilidad llegan a ellos; la zona del mapa gana exactamente la altura de la barra (108 px por debajo de 900 px y 64 px desde 900 px, ±1 px) en los dos anchos.
  - Prueba: verificación en navegador con el árbol de accesibilidad y las medidas de la zona del mapa.
- RF-6: EL SISTEMA conserva los filtros aplicados y el texto escrito al plegar y desplegar la barra de filtros.
  - Criterio: con una categoría elegida y un texto escrito, tras plegar y desplegar siguen el mismo chip marcado y el mismo texto; mientras la barra está plegada, los filtros siguen aplicados a la petición de bienes y el panel sigue diciendo «con estos filtros». Un texto cuya petición aún no se ha lanzado (espera de la 008) se lanza igualmente. La selección dentro del campo y el desplazamiento de los chips no forman parte de lo que se conserva.
  - Prueba: vitest del estado de filtros al plegar; verificación en navegador con la lista de peticiones de red.
- RF-7: MIENTRAS la barra de filtros está plegada y hay filtros aplicados, EL SISTEMA muestra un punto en su círculo y su descripción accesible lo dice; sin filtros aplicados, ni punto ni descripción.
  - Criterio: con la barra plegada y una categoría elegida o un texto aplicado, el círculo lleva el punto y su descripción accesible, en castellano, dice que hay filtros aplicados, sin cambiar su nombre accesible; con la barra plegada y sin filtros, o con la barra desplegada, ni punto ni descripción; un texto de solo espacios no cuenta como filtro (008). El punto no se distingue solo por el color y su contraste con el círculo es de al menos 3:1.
  - Prueba: vitest del marcado renderizado con y sin filtros; verificación en navegador del contraste.
- RF-8: CUANDO el usuario pulsa «Quitar filtros» del panel con la barra plegada, EL SISTEMA quita los filtros y el texto, vuelve a pedir bienes (008) y retira el punto del círculo.
  - Criterio: con la barra plegada y filtros aplicados, «Quitar filtros» (visible en el panel vacío con filtros, 008) deja la petición sin filtros, el punto desaparece, y al desplegar la barra no hay chip marcado ni texto; el foco pasa a la cabecera del panel, como hoy.
  - Prueba: vitest del estado de filtros; verificación en navegador con la red.

### Panel
- RF-9: MIENTRAS el panel está plegado, EL SISTEMA no muestra de él más que su círculo, también para el teclado y los lectores de pantalla, y no hace ninguna petición por plegarlo.
  - Criterio: con el panel plegado no se ve ninguna tarjeta, ni cabecera, ni botón de acción, y el árbol de accesibilidad solo contiene su círculo y la región de estado de RF-10; plegar y desplegar el panel no genera ninguna petición a la API, ni cambia el tamaño del mapa; el mapa pinta sus teselas bajo lo que el panel tapaba.
  - Prueba: verificación en navegador con el árbol de accesibilidad, la lista de peticiones y el tamaño del lienzo.
- RF-10: MIENTRAS el panel está plegado, EL SISTEMA sigue anunciando a los lectores de pantalla cada cambio de estado (la búsqueda en curso, el número de bienes, la lista incompleta, el vacío y los errores) y no se despliega solo, tampoco ante un error o un vacío.
  - Criterio: la región de estado sigue presente con el panel plegado, visualmente oculta, y es la misma que con el panel desplegado, sin desmontarse al plegar; cada cambio de estado deja su texto en ella y se anuncia una vez por petición; plegar o desplegar no cambia su texto; tras un error de bienes con el panel plegado, el panel sigue plegado.
  - Prueba: vitest del marcado renderizado con el panel plegado y desplegado (región y texto); verificación en navegador con una petición real y otra con error simulado.

### Mapa
- RF-11: CUANDO la barra de filtros se pliega o se despliega, EL SISTEMA hace que el mapa ocupe todo el espacio que gana o pierde, sin banda vacía ni imagen estirada.
  - Criterio: con la animación terminada, el lienzo del mapa mide lo mismo que su contenedor (ancho y alto, ±1 px), el mapa pinta sus teselas hasta el borde de la zona del mapa y el centro y el zoom no cambian. Si la observación del tamaño del contenedor que documenta MapLibre (Contexto) no bastara en alguno de los anchos, el plan lo corrige y lo registra.
  - Prueba: verificación en navegador a los tres anchos, con capturas y medidas del lienzo y del contenedor.
- RF-12: CUANDO la barra de filtros se pliega o se despliega, EL SISTEMA vuelve a pedir bienes para la zona visible nueva (006, RF-9), una sola vez por pulsación.
  - Criterio: contadas las peticiones a la API una vez terminadas la animación y la espera de la 006: una por pulsación (la respuesta puede servirse de la caché del cuadro), con el movimiento normal y con el reducido; el cuadro pedido cubre la zona visible nueva y las tarjetas son las de los círculos de esa zona. Si la zona nueva es demasiado grande o sale de ±85 de latitud, el panel muestra «Acerca el mapa para ver los bienes» y no hay petición (006, RF-12).
  - Prueba: vitest de la regla de petición con un cambio de zona; verificación en navegador con la lista de peticiones de red.

### Estado inicial y cambios de tamaño
- RF-13: CUANDO se muestra la página del mapa, EL SISTEMA muestra la barra y el panel desplegados, salvo que el panel desplegado tape un control del mapa: en ese caso el panel empieza plegado. CUANDO cambia el tamaño de la zona del mapa, por la ventana o por plegar o desplegar la barra, y el panel desplegado pasa a tapar un control del mapa, EL SISTEMA lo pliega; nunca lo despliega solo.
  - Regla: por debajo de 900 px, el panel desplegado tapa un control del mapa si su altura es mayor que la altura de la zona del mapa menos lo que ocupan los controles (118 px). Desde 900 px el panel es una columna a la izquierda y no los tapa. Con las medidas de hoy (barra superior de 56 px, barra de filtros de 108 px, panel de `max(40 % del alto, 240 px)`), el panel empieza plegado por debajo de 900 px de ancho cuando el alto de la pantalla es menor de 522 px. El plan calcula el umbral con esas mismas medidas, no con un número fijo: si cambia la altura del panel, la de la barra o la extensión de los controles, cambia el umbral. «Pasa a tapar» es el cambio de no tapar a tapar: un panel que ya tapaba un control porque el visitante lo desplegó no se pliega por un cambio de tamaño que lo siga tapando.
  - Criterio: a 375 × 667 y a 1280 × 800, barra y panel desplegados; a 667 × 375, panel plegado y barra desplegada, sin ningún control del mapa tapado; con 899 px de ancho, 521 px de alto el panel empieza plegado y con 522 px de alto desplegado. Al pasar de 375 × 667 a 667 × 375 con el panel desplegado, el panel se pliega; al volver a 375 × 667 sigue plegado; con el panel desplegado por el visitante a 667 × 375, un cambio de tamaño que lo siga tapando no lo pliega. A 899 × 450, con la barra plegada y el panel desplegado, desplegar la barra pliega el panel; volver a plegar la barra no lo despliega.
  - Prueba: vitest de la regla con las medidas de arriba y en el límite (521 y 522 px de alto) y de sus transiciones (de no tapar a tapar pliega; de tapar a tapar no cambia; de tapar a no tapar no despliega), y de la secuencia de 899 × 450 (barra plegada y panel desplegado, desplegar la barra, volver a plegarla); verificación en navegador a los tres anchos y en el límite, con las medidas de los rectángulos, girando de 375 × 667 a 667 × 375 y de vuelta, y a 899 × 450 desplegando y plegando la barra.

### Aviso flotante
- RF-14: EL SISTEMA mantiene el aviso flotante de la 016 sin tapar ningún control del mapa, esté lo que esté plegado, y sin tapar ningún círculo salvo cuando la zona libre es menor que el aviso:
  - su límite superior baja a donde acaban los controles del mapa, también cuando plegar o desplegar la barra los desplaza;
  - por debajo de 900 px, queda justo encima del panel y de su círculo, o del círculo del panel si el panel está plegado;
  - desde 900 px, queda a la derecha de la columna y de su círculo, o del círculo del panel si el panel está plegado;
  - SI la zona libre (la que hay entre los controles del mapa y el panel con su círculo) es menor que el aviso, ENTONCES el aviso empieza justo debajo de los controles y puede tapar el panel y su círculo mientras está visible, como la 016 ya admitía con el panel.
  - Criterio: con el aviso visible, en los tres anchos de verificación y en las cuatro combinaciones de barra y panel, el rectángulo del aviso no corta ningún control del mapa y, mientras la zona libre sea mayor o igual que el aviso, tampoco la zona pulsable de ningún círculo, medidos con la animación terminada; con la zona libre menor que el aviso (hoy, 375 × 667 con todo desplegado y 667 × 375) el aviso puede cubrir el panel y su círculo y sigue sin cubrir ningún control del mapa. Con la barra plegada o desplegada, el borde superior de la zona del aviso coincide con el inferior de los controles más 8 px.
  - Prueba: vitest de las funciones puras de anclaje que fije el plan; verificación en navegador con el aviso provocado cortando la red de la salida, como en la 016.

### Fallos
- RF-15: SI el estilo del mapa no carga (006, RF-13), ENTONCES EL SISTEMA no muestra la barra, el panel ni sus círculos, y si el foco estaba en un círculo lo pasa a «Reintentar»; CUANDO el reintento funciona, vuelven con el estado inicial de RF-13, no con el que tenían.
  - Criterio: con el estilo fallido no hay ningún círculo en pantalla ni en el árbol de accesibilidad y el foco no cae en `body`; tras un «Reintentar» con éxito, los círculos están y funcionan, con el estado que daría un arranque nuevo, aunque antes de fallar hubiera algo plegado.
  - Prueba: vitest de la regla del estado inicial tras el reintento; verificación en navegador con el estilo bloqueado.

## Requisitos no funcionales
- **Permisos y datos**: la spec no añade endpoints, ni datos personales, ni cambios de contrato. Los tipos generados y `openapi.json` no cambian. El anónimo y el usuario ven lo mismo.
- **Almacenamiento**: no se guarda nada en el navegador (ni almacenamiento local, ni de sesión, ni cookies nuevas): el estado de plegado vive solo mientras la página del mapa está abierta y no se recuerda al salir de ella ni al recargar. Criterio: tras plegar y desplegar ambas piezas, el almacenamiento local y el de sesión siguen vacíos y las cookies no cambian. Prueba: verificación en navegador.
- **Accesibilidad y móvil (constitución, punto 7)**: se diseña a 375 px y se amplía. La zona pulsable de cada círculo mide 44 × 44 px (el círculo visible, 28 px); uso completo con teclado, foco visible y nombres accesibles (RF-1 a RF-4). Contraste de al menos 3:1 para el chevron y el punto, que son elementos gráficos (RF-1, RF-2, RF-7).
- **Movimiento**: plegar y desplegar se anima durante 200 ms como mucho; con movimiento reducido pedido por el usuario no hay animación y el cambio es inmediato (016). Las medidas de RF-1 a RF-14 se toman con la animación terminada: la animación en sí no se mide.
- **Rendimiento**: plegar la barra no provoca más de una petición de bienes (RF-12); plegar el panel, ninguna (RF-9).
- **Idioma (constitución, punto 8)**: los textos y los nombres accesibles, en castellano; el código, los identificadores y los ficheros, en inglés.
- **Dependencias**: ninguna nueva. Las pruebas usan vitest y el navegador, sin herramientas de DOM nuevas.

## Casos límite
- Pulsaciones muy rápidas: el estado final es el de la última pulsación y `aria-expanded` coincide con lo que se ve (vitest de la lógica del estado con una secuencia de pulsaciones).
- El visitante gira el móvil o cruza los 900 px: la disposición cambia (006) y el círculo cambia de borde; el plegado de cada pieza se conserva, salvo que el panel desplegado pase a tapar un control del mapa: entonces se pliega (RF-13).
- Plegar la barra con un texto aún sin lanzar, con una petición en vuelo o con el mapa sin cargar: el texto se lanza igualmente (RF-6), la petición en vuelo se sustituye por la nueva (RF-12) y, sin mapa cargado, no hay petición hasta que cargue (006).
- El panel está plegado y llega un error o un vacío: sigue plegado y lo anuncia (RF-10).
- No hay bienes en la zona o el mapa aún no ha cargado: los círculos funcionan igual.
- Con el panel plegado, un fallo de bienes y un fallo de salida pueden anunciarse a la vez (dos regiones de estado, que ya coinciden hoy): no cambia con esta spec.
- Plegar el panel desde un círculo que tiene el foco: el foco sigue en el círculo (RF-4).
- El radio de 18 px del halo y del anillo del círculo de la barra no sube por encima del borde inferior de los chips (con las barras de desplazamiento que no ocupan sitio, el peor caso) ni de la zona del mapa: el círculo queda 4 px por debajo del borde superior de su zona (D-12); la comprobación de navegador mide esas distancias en los cinco anchos y en los dos estados.

## Fuera de alcance
- Alturas intermedias del panel, asa de arrastre y gestos táctiles (007).
- Filtro del panel por bien, selección entre lista y mapa y agrupación de círculos del mapa (007).
- Recordar el estado entre visitas o entre páginas.
- Plegar la barra superior de la 009 o cualquier otra pieza.
- Cambiar el mapa, las peticiones, los filtros o el contrato de la API.
- Atajos de teclado globales para plegar.
- Verificación con texto ampliado al 200 % o zoom del navegador: no se mide en esta spec.
- Editar las frases de la 006 y la 016 que reservan el plegado a la 007.
- Cambiar el relleno, el color del borde, el tamaño del círculo (28 px) o su zona pulsable (44 px), y el anillo de la 016 más allá de dibujarlo en el círculo y pegarlo al halo (D-14).
- Qué pasa cuando el panel desplegado cubre el círculo de la barra a 667 × 375 (z-index), que se decide aparte.

## Riesgos aceptados
- Con la zona libre menor que el aviso (hoy, 375 × 667 con todo desplegado y 667 × 375), el aviso cubre el panel y su círculo mientras está visible (RF-14).
- Plegar o desplegar la barra anuncia «Buscando bienes…» y el número de bienes a los lectores de pantalla, por una acción que no es una búsqueda; es lo mismo que ya ocurre al mover el mapa.
- Con el panel plegado, un error de bienes y un fallo de salida pueden anunciarse a la vez (dos regiones de estado, que ya coinciden hoy).
- Al plegar la barra se pierden la selección dentro del campo y el desplazamiento de los chips; el texto y los filtros se conservan (RF-6).
- El texto ampliado al 200 % y el zoom del navegador no se miden en esta spec.
- Las frases de la 006 y la 016 que reservan el plegado a la 007 siguen sin editar.
- Las medidas de navegador (RF-9, RF-11, RF-12 y RF-14) no tienen un test automático que las vigile: solo su lógica pura lo tiene.

## Criterios de finalización
- Los tests de vitest, `npm run build` y `npx eslint` de los ficheros tocados, en verde.
- Cada RF con su test automático o, si es de interfaz, su verificación en navegador registrada en `validation.md`.
- Verificación con el MCP de Chrome DevTools a 375 × 667, 667 × 375 y 1280 × 800, y a 899 y 900 px de ancho: RF-1 a RF-15, con las medidas de los círculos (RF-1, RF-2), de los controles del mapa (RF-13), del lienzo (RF-11), de las peticiones de red (RF-9, RF-12) y del aviso (RF-14), un recorrido solo con teclado y la consola sin errores.
- `git diff` de la rama sin cambios en `backend/`, en `backend/openapi.json`, en los tipos generados ni en `package.json` y su fichero de bloqueo.
- Almacenamiento local y de sesión vacíos tras plegar y desplegar (RNF «Almacenamiento»).
- Pruebas de mecanismo: ninguna, porque la spec no toca privacidad ni seguridad.

## Dudas abiertas
Ninguna.
