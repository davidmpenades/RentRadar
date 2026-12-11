# Spec 023 — Ficha de un bien
Estado: implementada
Depende de: spec 005 (el bien, su estado y la privacidad de la ubicación), spec 006 (mapa y lista públicos), spec 010 (fotos de los bienes), spec 016 (sistema visual), spec 017 (imágenes de categoría), spec 027 (páginas legales y créditos de las fotos).
Relacionada con: spec 007 (interacción entre mapa y lista), spec 021 (editor de recorte y subida de fotos), spec 028 (perfil con sus bienes), spec 011 (despliegue).

## Contexto y objetivo
Hoy un bien solo se ve como una tarjeta de la lista (título, categoría, zona aproximada y precio) y como un círculo en el mapa. Nadie puede leer su descripción ni ver sus fotos: las fotos se guardan, pero ninguna ruta las devuelve. Esta spec entrega la ficha de un bien, de la base de datos a la pantalla.

Alcance decidido por el responsable: «al pulsar un bien en el mapa o en la lista, una ficha con carrusel de fotos, descripción, precio, etc.». La ficha lleva solo lo que fija RF-3; el «etc.» no añade nada. Después se aprobó ampliar la lista: la tarjeta de un bien con fotos enseña la miniatura de la primera (RF-1). Las fotos entran porque el carrusel no existe sin servirlas: es lo que la 010 y la 028 dejaron a esta spec, junto con la caché de las fotos de bienes pausados o borrados.

**Privacidad:** la ficha enseña lo que la 005 declara público: título, descripción, precio, categoría, fotos y la zona aproximada. No enseña ni envía nunca la ubicación exacta, la ubicación pública, el propietario, el identificador interno ni el estado del bien. Las fotos son contenido que el propietario ha decidido publicar y pueden mostrar su entorno. La ficha y las fotos son anónimas: no leen la sesión ni ponen cookies.

### Decisiones aceptadas (clarificación del 10-12-2026)
| Decisión | Elegida |
|---|---|
| D-1 ficha | Ruta hija del mapa, pintada encima de él sin desmontarlo, bajo la barra superior; una columna por debajo de 640 px y dos desde 640; lo de debajo, inerte; sin almacén para el estado del mapa |
| D-2 pulsar en el mapa | Un bien abre su ficha; varios dejan solo esos en el panel, con «Ver todos»; los círculos siguen sin foco de teclado |
| D-3 contrato | Respuesta pública nueva con título, categoría, descripción, precio, moneda, unidad, radio y fotos (identificador, ancho y alto) |
| D-4 pausado | Mismo «no encontrado» para todos, también el propietario, que lo ve en su perfil (cambio de la 005 hecho aparte) |
| D-5 fotos de demostración | Comando solo en desarrollo y pruebas, idempotente, con la carpeta como argumento |
| D-6 caché | Ficha pública 60 s; fotos públicas 300 s, sin inmutable; límite por dirección de las fotos mayor que el de la ficha |
| D-7 sin fotos | Imagen de la categoría |
| D-8 carrusel | Patrón de carrusel de las prácticas de autoría de ARIA, sin rotación automática; se detiene en los extremos; orden de subida; texto alternativo generado |
| D-9 privacidad y créditos | La política de privacidad no cambia; las fotos de demostración se acreditan en /legal |
| D-10 miniatura en la tarjeta | La tarjeta de la lista enseña la miniatura de la primera foto del bien en orden de subida; sin fotos o si falla, la imagen de la categoría; la lista pública añade el identificador de esa foto o nulo; el perfil no cambia (ampliación del 10-12-2026) |

### Hechos de partida (leídos del repositorio el 10-12-2026)
- **El bien ya guarda todo lo que la ficha necesita**: título (3 a 100 caracteres), descripción (20 a 2000 caracteres, con saltos de línea y tabuladores permitidos), categoría, precio con unidad (hora, día, semana o mes), radio de privacidad y estado (activo o pausado). La lista pública no devuelve la descripción.
- **La lista pública devuelve** identificador público, título, categoría (clave y nombre), precio, moneda, unidad, radio de privacidad y la ubicación pública. Solo trae bienes activos de propietarios con la cuenta activa, hasta 200. No existe ninguna petición de detalle de un bien.
- **Las fotos**: cada bien admite hasta 10. De cada una se guardan dos ficheros WebP sin metadatos: la versión grande (hasta 1600 × 1200 px; las verticales llevan franjas blancas a los lados) y una miniatura de 400 × 300 px. Cada foto tiene un identificador público y su tamaño; no tiene campo de orden ni texto alternativo. Ninguna ruta las sirve: las rutas de fotos solo suben, previsualizan y borran, y todas son del propietario.
- **Dónde viven**: en un volumen que solo monta el servicio del backend, con permisos que solo ese proceso puede leer. Servirlas desde otro proceso exigiría cambiar el volumen o los permisos (decisión de la 011).
- **Los 25 bienes de demostración no tienen fotos.** El comando de demostración no las crea y se niega a ejecutarse si el propietario de demostración ya existe.
- **Fotos de demostración aprobadas por el responsable**: seis fotos de Pexels (licencia Pexels), guardadas fuera del repositorio: cuatro de piscina (una vertical) y dos de barbacoa. Se descartó una séptima por mostrar una marca. Ningún otro bien recibe fotos.
- **La interfaz hoy** (medidas en el navegador el 10-12-2026, sin sesión, sin desplazamiento horizontal en ningún ancho):
  - Barra superior de 56 px; barra de filtros de 160 px a 375 y 667 px de ancho y de 120 px a 1280.
  - **375 × 667**: la zona del mapa mide 375 × 451 px; con el panel desplegado (267 px) quedan 184 px de mapa visibles. La primera tarjeta mide 341 × 115 px.
  - **1280 × 800**: la zona mide 1280 × 624 px; el panel ocupa 400 × 624 px y quedan 880 × 624 px de mapa libres.
  - **667 × 375**: la zona mide 667 × 159 px; el panel llega plegado y, desplegado a mano, mide 240 px de alto y sube 81 px sobre la barra de filtros.
  - La tarjeta de la lista no es pulsable. El mapa no responde a pulsaciones: los círculos son un dibujo, sin eventos ni foco de teclado.
  - Los círculos se solapan mucho (24 bienes en una zona de unos pocos kilómetros) y varios bienes pueden compartir un mismo círculo (misma celda y mismo radio).
- **Rutas existentes**: inicio, mapa, entrada, registro, `/legal`, `/privacy` y `/profile`. El estado del mapa (zona, zoom, filtros) solo vive en memoria mientras la página del mapa está montada.
- **Créditos**: `/legal` acredita hoy las ocho fotos de la portada (autor, licencia y enlace a su página).
- **El perfil** (028) lista los bienes de la cuenta, activos y pausados, sin ficha.

## Usuarios
- **Visitante, usuario con sesión y propietario**: ven lo mismo. La ficha y las fotos no distinguen quién pregunta; un bien pausado, inexistente o de un propietario desactivado da «no encontrado» a todos. El propietario ve sus bienes pausados en su perfil, no en la ficha.
- **Responsable** (personal del sitio): en esta spec es un usuario más; solo él ejecuta el comando de fotos de demostración.

## Historias de usuario
- HU-1. Como visitante, quiero pulsar un bien de la lista y ver su ficha para leer su descripción y su precio antes de decidir.
- HU-2. Como visitante, quiero pulsar un bien en el mapa y ver su ficha, o ver solo los bienes de ese punto si hay varios, para llegar a él desde donde lo he encontrado.
- HU-3. Como visitante, quiero pasar las fotos de un bien en un carrusel, con ratón, tacto o teclado, para ver cómo es.
- HU-4. Como visitante, quiero que un bien sin fotos o con una foto que no carga se vea bien igualmente, para no ver huecos ni imágenes rotas.
- HU-5. Como visitante, quiero volver de la ficha al mapa tal como lo dejé y compartir el enlace de un bien, para seguir buscando y enseñárselo a otra persona.
- HU-6. Como responsable, quiero dar fotos a dos bienes de demostración con un comando, para comprobar la ficha con datos reales.

## Requisitos funcionales

### Abrir la ficha
- RF-1: CUANDO una persona pulsa un bien de la lista del panel, EL SISTEMA abre la ficha de ese bien.
  - Sirve ratón, tacto y teclado; la tarjeta pasa a ser un control con nombre accesible que incluye el título, de al menos 44 px de alto.
  - Un bien con fotos muestra en su tarjeta la miniatura de su primera foto en orden de subida; sin fotos, o si la imagen no se puede cargar, la imagen de la categoría de siempre. El resto del contenido de la tarjeta no cambia.
  - La imagen de la tarjeta es decorativa (texto alternativo vacío, porque el título ya está en la tarjeta), de tamaño fijo para que la lista no salte y de carga diferida.
  - La lista pública añade a cada bien el identificador de esa primera foto, o nulo si no tiene; solo nombra fotos de bienes que la lista ya devuelve y la respuesta sigue siendo la misma para cualquier persona. Esto amplía la lista de campos de la spec 006 (RF-2).
  - El perfil no cambia.
- RF-2: CUANDO una persona pulsa en el mapa un punto que está dentro de algún círculo, EL SISTEMA abre la ficha del bien si todos los círculos del punto pertenecen a un solo bien, y si no deja en el panel solo los bienes de esos círculos, lo despliega si estaba plegado y muestra un botón «Ver todos».
  - Un punto fuera de todo círculo no hace nada.
  - «Ver todos» (de al menos 44 px) devuelve el panel a la lista completa de la zona.
  - MIENTRAS hay una selección, el panel muestra de ella solo los bienes que siguen en la última respuesta de la zona; si ninguno sigue, la selección se deshace.
  - Los círculos no son enfocables: quien usa teclado o lector de pantalla llega a los bienes por la lista del panel.

### Contenido de la ficha
- RF-3: MIENTRAS la ficha está abierta, EL SISTEMA muestra del bien su título, su categoría (nombre e imagen), su descripción completa, su precio con su unidad y el aviso de zona aproximada con su radio.
  - La descripción y el título se pintan siempre como texto, conservando los saltos de línea y sin interpretar nunca marcado; un título o una palabra larga sin espacios no desborda la ficha a ningún ancho.
  - No muestra ni recibe la ubicación exacta ni la pública, el propietario, el identificador interno ni el estado.
- RF-4: MIENTRAS el bien tiene fotos, EL SISTEMA las muestra en un carrusel en el orden en que se subieron, con una foto visible cada vez.
  - Es el patrón de carrusel de las prácticas de autoría de ARIA, sin rotación automática: región con nombre y descripción de función «carrusel», cada foto como grupo con descripción de función «diapositiva» y nombre «n de m», y una zona de anuncio educada que dice la foto visible al cambiar.
  - Con dos o más fotos hay botones «anterior» y «siguiente» de al menos 44 × 44 px, con nombre accesible y foco visible; con el foco en el carrusel, las flechas izquierda y derecha cambian de foto, y en pantallas táctiles se cambia deslizando.
  - El carrusel se detiene en los extremos: en la primera foto «anterior» y en la última «siguiente» quedan inactivos sin perder el foco ni salir del orden de tabulación.
  - Un indicador dice «Foto n de m»; cada foto lleva un texto alternativo con el título del bien y su posición. Con una sola foto no hay botones ni indicador.
  - La foto se muestra entera, sin recortar, sobre fondo claro (las verticales llevan franjas blancas); las fotos que no están a la vista no se descargan hasta que hacen falta.
  - Con el movimiento reducido pedido por la persona, el cambio de foto no se anima.
- RF-5: SI el bien no tiene fotos, o una foto no se puede cargar, ENTONCES EL SISTEMA muestra en su lugar la imagen de la categoría del bien, sin el icono de imagen rota y sin dejar un hueco.
  - El fallo de una foto no impide ver el resto del carrusel ni la ficha.

### Servir los datos y las fotos
- RF-6: CUANDO se pide la ficha de un bien activo de un propietario con la cuenta activa, EL SISTEMA devuelve su título, categoría (clave y nombre), descripción, precio, moneda, unidad, radio de privacidad y sus fotos (identificador, ancho y alto), y nada más.
  - La respuesta es la misma para cualquier persona, no lee la sesión y no pone cookies.
- RF-7: CUANDO se pide una foto de un bien activo, en su versión grande o en su miniatura, EL SISTEMA la devuelve a cualquier persona, sin sesión ni cookies, tal como se guardó (WebP sin metadatos).
  - Una foto solo se devuelve con el bien al que pertenece: pedirla con el identificador de otro bien da «no encontrado».
- RF-8: SI un bien no existe, está pausado o su propietario tiene la cuenta desactivada, o la foto pedida no existe o no es de ese bien, ENTONCES EL SISTEMA responde «no encontrado» a su ficha y a sus fotos, con la misma respuesta para los cuatro casos y para todas las personas, también el propietario.
- RF-9: SI el identificador del bien o de la foto no tiene la forma de un identificador público, o se pide un tamaño de foto que no existe, ENTONCES EL SISTEMA responde con un error de entrada, sin consultar la base de datos.
- RF-10: SI una dirección supera el límite de peticiones a la ficha o a las fotos, ENTONCES EL SISTEMA responde con un error de límite superado con los segundos que hay que esperar, sin consultar el bien.
  - El límite de las fotos es mayor que el de la ficha: un carrusel pide hasta diez fotos; el plan razona los dos números.

### La ficha en pantalla
- RF-11: CUANDO se abre la ficha, EL SISTEMA la pinta encima del mapa, bajo la barra superior, en la dirección del bien dentro del mapa, sin desmontar el mapa ni perder su zona, su zoom, sus filtros ni su texto.
  - A menos de 640 px de ancho, el carrusel y el texto van en una columna; desde 640 px, en dos.
  - Lo que queda debajo (la barra de filtros, el mapa y el panel) no recibe foco ni pulsaciones ni lo lee un lector de pantalla mientras la ficha está abierta; la barra superior sigue activa.
  - El foco pasa a la ficha al abrirla; la ficha es una región con nombre y su contenido se desplaza si no cabe.
  - Abrir la dirección directamente, por enlace, muestra la ficha sobre el mapa en su vista inicial.
- RF-12: CUANDO una persona cierra la ficha (botón de cierre de 44 px, Escape o el atrás del navegador), EL SISTEMA vuelve al mapa tal como estaba, y el foco vuelve al control que la abrió.
  - Si se llegó a la ficha desde el mapa, cerrarla es volver atrás en el historial; si se entró por enlace, cerrarla lleva al mapa.
  - Si no hay control que la abrió (un círculo del mapa) o ya no existe, el foco va a la cabecera del panel.
- RF-13: SI falla la carga de la ficha, ENTONCES EL SISTEMA muestra y anuncia un mensaje en castellano para cada causa (sin conexión, el servidor tarda, error del servidor, demasiadas peticiones, respuesta que no se puede leer), con un botón «Reintentar», sin datos técnicos y sin perder el mapa ni la lista.
  - SI el bien no está disponible (RF-8), ENTONCES el mensaje lo dice con otras palabras y ofrece volver al mapa.
  - El cliente comprueba la forma de la respuesta antes de usarla.

### Fotos de demostración
- RF-14: CUANDO el responsable ejecuta el comando de fotos de demostración con una carpeta de fotos, EL SISTEMA da las fotos de piscina al bien «Piscina con zona de césped» y las de barbacoa a «Barbacoa de obra con mesa», y dice cuántas fotos tenía cada uno antes.
  - Las fotos se toman por orden de nombre y se guardan con el mismo procesado que una subida.
  - Es idempotente: un bien que ya tiene fotos no se toca.
  - SI el entorno no es de desarrollo ni de pruebas, o la carpeta no existe, no tiene las fotos esperadas o alguna no es una foto válida, ENTONCES termina con un error y un mensaje fijo, sin escribir nada.
- RF-15: CUANDO se abre `/legal`, EL SISTEMA acredita las seis fotos de demostración con su autor, la licencia y el enlace a su página, junto a las de la portada.

## Requisitos no funcionales
- **Permisos por objeto** (constitución, punto 5). La ficha y las fotos son solo de lectura y anónimas; no hay respuesta «prohibido» y las cuentas no cambian lo que se ve:

  | Operación | Anónimo | Usuario con sesión | Propietario |
  |---|---|---|---|
  | Ficha o foto de un bien activo | Ve | Ve | Ve |
  | Ficha o foto de un bien pausado, inexistente o de propietario desactivado | No encontrado | No encontrado | No encontrado |
  | Foto con el identificador de otro bien | No encontrado | No encontrado | No encontrado |
  | Escribir, subir o borrar desde esta spec | No existe | No existe | No existe |

  Cada fila lleva su test, y el de la visibilidad de las fotos se comprueba con una mutación.
- **Contrato**: la ficha es una respuesta pública nueva, aprobada por el responsable el 10-12-2026, y se publica en el contrato versionado de la API. La lista pública gana un campo (el identificador de la primera foto, o nulo), aprobado el mismo día; se publica en el mismo commit que el esquema del cliente, para que la lista no quede rota entre commits.
- **Caché**: la ficha es pública y se puede guardar 60 s; las fotos, públicas y 300 s, sin marcarlas inmutables. Un bien que se pausa o una foto que se borra puede seguir viéndose hasta cinco minutos en las cachés (excepción aceptada, decisión 9 de la 010). Los errores no se guardan.
- **Desconfianza de la entrada** (constitución, punto 6): identificadores y tamaños validados por el servidor; el cliente valida la forma de la respuesta; el texto del propietario no se interpreta como marcado.
- **Privacidad de las respuestas**: sin cookies ni dependencia de la sesión; las fotos no llevan metadatos (garantizado por la 010). La política de privacidad no cambia: las fotos salen del mismo origen y no hay ningún tercero nuevo.
- **Accesibilidad y móvil** (constitución, punto 7): se diseña a 375 px; controles de 44 px, uso completo con teclado, foco visible y etiquetas accesibles. Se verifica a 375 × 667, 667 × 375 y 1280 × 800, sin errores en la consola.
- **Dependencias** (constitución, punto 1): sin librería de carrusel ni de gestos nueva.
- **Rendimiento**: el mapa no carga ninguna foto; la lista solo descarga, de forma diferida, la miniatura (400 × 300 px) de las tarjetas que se ven; de la ficha solo se descargan las fotos de la ficha abierta, y en móvil la foto que se pide es la más pequeña que cubre el ancho. La primera foto de cada bien sale en la misma consulta de la lista, sin una consulta por bien.

## Casos límite
- El bien tiene 10 fotos (el máximo), 4, 2, una sola o ninguna (RF-4, RF-5).
- Foto vertical con franjas blancas a los lados: se muestra entera, sin recortar (RF-4).
- Descripción de 2000 caracteres con saltos de línea y una palabra de 100 caracteres sin espacios; título de 100 caracteres a 375 px (RF-2).
- El propietario pausa el bien después de que el visitante lo vio en la lista: al pulsarlo, «no encontrado» con salida al mapa (RF-8, RF-13).
- El propietario borra una foto o pausa el bien con el carrusel abierto: las fotos que faltan fallan y se sustituyen por la imagen de la categoría (RF-5, RF-8).
- La dirección de la ficha lleva un identificador que no es un UUID: la ficha dice «no disponible», con salida al mapa y sin hacer ninguna petición; nunca ofrece «Reintentar» (RF-13).
- La miniatura de una tarjeta no carga (foto borrada o bien pausado desde que se pidió la lista): la tarjeta pasa a la imagen de la categoría, sin icono de imagen rota y sin cambiar de tamaño (RF-1).
- Dos pulsaciones seguidas sobre dos bienes: gana la última y la petición de la primera se descarta (RF-1, RF-13).
- Punto del mapa en dos círculos de bienes distintos, o en un círculo compartido por dos bienes: panel con ellos (RF-2). Punto en el círculo de un bien único que se solapa con el de otro: panel con los dos (RF-2).
- Una selección activa y el mapa se mueve, o cambia un filtro: el panel conserva de la selección solo lo que sigue en la respuesta (RF-2).
- La ficha abierta a 667 × 375, donde bajo la barra quedan 319 px de alto: dos columnas con desplazamiento (RF-11).
- Abrir la ficha por enlace y cerrarla: lleva a la vista inicial del mapa (RF-12).
- Identificador con forma válida que no corresponde a ningún bien, y con forma inválida: «no encontrado» y error de entrada respectivamente (RF-8, RF-9).
- Sin conexión a mitad del carrusel: la foto que falla se sustituye y el resto sigue (RF-5).
- Un fichero de foto con el nombre esperado que no es una imagen: el comando termina sin escribir (RF-14).

## Fuera de alcance
- Contactar al propietario, solicitar o reservar, calendario de disponibilidad, mensajes y pagos (007, 013).
- Subir, recortar, ordenar o borrar fotos, y que el propietario escriba textos alternativos: el editor es de la 021.
- La miniatura en cualquier sitio distinto de la ficha y de la tarjeta de la lista: el perfil sigue como está.
- La selección entre mapa y lista más allá de RF-2 (resaltado de círculos, selección desde la tarjeta, teclado sobre el mapa): 007.
- La ficha de un bien pausado para su propietario: lo ve en su perfil, que no cambia.
- Mostrar el mapa dentro de la ficha, la ubicación exacta o una distancia; la fecha de publicación y cualquier dato que no esté en RF-3.
- Perfil público del propietario, valoraciones, favoritos, botón de compartir, denunciar y estadísticas.
- Pantalla completa, zoom o descarga de las fotos; rotación automática del carrusel.
- Servir las fotos desde otro dominio o un almacén de objetos (011).
- Etiquetas para redes sociales, buscadores y datos estructurados.
- Fotos de demostración para otros bienes; subirlas por la API o desde el navegador.

## Criterios de finalización
- Pulsando un bien de la lista, sin sesión, se abre su ficha con descripción, precio, categoría, zona aproximada y fotos, a 375 × 667, 667 × 375 y 1280 × 800, sin errores en la consola y sin desplazamiento horizontal.
- En la lista, la tarjeta de la piscina y la de la barbacoa muestran su foto, y las demás la imagen de su categoría, a 375 × 667 y 1280 × 800.
- Pulsando el círculo de un bien único en el mapa se abre la misma ficha; con varios, el panel muestra solo esos y «Ver todos» lo deshace.
- Con el bien de piscina (4 fotos, una vertical) el carrusel pasa de foto con ratón, teclado y deslizando; con una sola foto (respuesta sustituida en el navegador) no hay botones; con un bien sin fotos se ve la imagen de la categoría; un bien pausado da «no encontrado»; sin red, el mensaje con «Reintentar». Recorrido con Tab pulsado de verdad.
- Un bien pausado, uno inexistente y la foto de otro bien dan «no encontrado» a un anónimo, y el test de la visibilidad de las fotos se prueba con una mutación.
- Una petición real de punta a punta devuelve una foto con la caché decidida y sin metadatos.
- Cada RF tiene su test automático o su verificación en navegador registrada en la validación.

## Dudas abiertas
Ninguna.
