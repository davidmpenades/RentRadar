# Spec 023 — Ficha de un bien
Estado: borrador
Depende de: spec 005 (el bien, su estado y la privacidad de la ubicación), spec 006 (mapa y lista públicos), spec 010 (fotos de los bienes), spec 016 (sistema visual), spec 017 (imágenes de categoría).
Relacionada con: spec 007 (interacción entre mapa y lista), spec 021 (editor de recorte y subida de fotos), spec 028 (perfil con sus bienes), spec 011 (despliegue).

## Contexto y objetivo
Hoy un bien solo se ve como una tarjeta de la lista (título, categoría, zona aproximada y precio) y como un círculo en el mapa. Nadie puede leer su descripción ni ver sus fotos: las fotos se guardan, pero ninguna ruta las devuelve. Esta spec entrega la ficha de un bien, de la base de datos a la pantalla.

Alcance decidido por el responsable: «al pulsar un bien en el mapa o en la lista, una ficha con carrusel de fotos, descripción, precio, etc.». Esta spec toma literalmente lo que nombra (abrir desde la lista y desde el mapa, carrusel de fotos, descripción y precio). Lo que cubre el «etc.» no está decidido: queda en «Dudas abiertas» y no genera ningún requisito hasta que el responsable lo decida.

**Las fotos entran en esta spec porque el carrusel no existe sin ellas**: servirlas al público es lo que la 010 y la 028 dejaron a la «023». Lo que la 010 dejó a quien las sirva (la caché de las fotos de bienes pausados o borrados y el modo de los ficheros) se decide aquí.

**Privacidad:** la ficha enseña lo mismo que la 005 declara público: título, descripción, precio, categoría, fotos y la zona aproximada. No enseña ni envía nunca la ubicación exacta, el propietario, el identificador interno ni el estado del bien. Las fotos son contenido que el propietario ha decidido publicar y pueden mostrar su entorno.

### Hechos de partida (leídos del repositorio el 10-12-2026)
- **El bien ya guarda todo lo que la ficha necesita**: título (3 a 100 caracteres), descripción (20 a 2000 caracteres, con saltos de línea y tabuladores permitidos), categoría, precio con unidad (hora, día, semana o mes), radio de privacidad, estado (activo o pausado) y fechas. La lista pública no devuelve la descripción.
- **La lista pública devuelve** identificador público, título, categoría (clave y nombre), precio, moneda, unidad, radio de privacidad y la ubicación pública. Solo trae bienes activos de propietarios con la cuenta activa. No existe ninguna petición de detalle de un bien.
- **La 005 ya decidió** que el detalle de un bien pausado da «no encontrado» a todos salvo a su propietario, igual que un bien inexistente, y que la ubicación exacta no la recibe nadie más que el propietario (ni en el detalle). Eso no se vuelve a preguntar.
- **Las fotos**: cada bien admite hasta 10. De cada una se guardan dos ficheros WebP sin metadatos: la versión grande (hasta 1600 × 1200 px; las verticales llevan franjas blancas a los lados) y una miniatura de 400 × 300 px. Cada foto tiene un identificador público y su tamaño; no tiene campo de orden ni texto alternativo. Ninguna ruta las sirve: las rutas de fotos solo suben, previsualizan y borran, y todas son del propietario.
- **Dónde viven**: en un volumen que solo monta el servicio del backend, con permisos que solo ese proceso puede leer. Servirlas desde otro proceso exigiría cambiar el volumen o los permisos (decisión de la 011).
- **Los bienes de demostración no tienen fotos**: el comando de demostración no las crea y se niega a ejecutarse si el propietario de demostración ya existe. La prueba de punta a punta de la 010 creó y borró tres fotos en desarrollo; el estado actual de la base de desarrollo no se ha consultado (no se puede por regla) y lo confirma el responsable.
- **Material para fotos de demostración**: existen fotos con licencia anotada de la portada (ocho, de Unsplash y Pexels, de paisajes y actividades) e imágenes de categoría propias. No hay fotos de cada uno de los 25 bienes de demostración.
- **La interfaz hoy** (medidas en el navegador el 10-12-2026, sin sesión, sin desplazamiento horizontal en ningún ancho):
  - Barra superior de 56 px; barra de filtros de 160 px a 375 y 667 px de ancho y de 120 px a 1280.
  - **375 × 667**: la zona del mapa mide 375 × 451 px; con el panel desplegado (267 px, 40 % de la altura) quedan 184 px de mapa visibles sobre él. La primera tarjeta mide 341 × 115 px.
  - **1280 × 800**: la zona mide 1280 × 624 px; el panel ocupa 400 × 624 px a la izquierda y quedan 880 × 624 px de mapa libres.
  - **667 × 375**: la zona mide 667 × 159 px; el panel llega plegado y, desplegado a mano, mide 240 px de alto y sube 81 px sobre la barra de filtros.
  - La tarjeta de la lista no es pulsable (sin enlace ni botón). El mapa no responde a pulsaciones: los círculos son un dibujo, sin eventos ni foco de teclado; el cursor es el de arrastrar.
  - Los círculos se solapan mucho (24 bienes en una zona de unos pocos kilómetros) y varios bienes pueden compartir un mismo círculo (misma celda y mismo radio).
  - Dos avisos de estilo del mapa base salen en la consola; no son errores de la aplicación.
- **La 007** (interacción entre mapa y lista, aún sin spec) heredó del diseño original de la 006 la selección en los dos sentidos: tocar un círculo selecciona los bienes que lo contienen. Esta spec no la implementa.
- **Rutas existentes**: inicio, mapa, entrada, registro, `/legal`, `/privacy` y `/profile`. Ninguna lleva el identificador de un bien. El estado del mapa (zona, zoom, filtros) solo vive en memoria.

## Usuarios
- **Visitante** (sin sesión): ve la ficha de cualquier bien activo y sus fotos.
- **Usuario con sesión**: igual que el visitante; un bien ajeno pausado le da «no encontrado».
- **Propietario**: ve la ficha de sus propios bienes, activos o pausados.
- **Responsable** (personal del sitio): en esta spec es un usuario más.

## Historias de usuario
- HU-1. Como visitante, quiero pulsar un bien de la lista y ver su ficha para leer su descripción y su precio antes de decidir.
- HU-2. Como visitante, quiero pulsar un bien en el mapa y ver su ficha para llegar a él desde donde lo he encontrado.
- HU-3. Como visitante, quiero pasar las fotos de un bien en un carrusel, con ratón, tacto o teclado, para ver cómo es.
- HU-4. Como visitante, quiero que un bien sin fotos o con una foto que no carga se vea bien igualmente, para no ver huecos ni imágenes rotas.
- HU-5. Como propietario, quiero que mis fotos solo las vea el público mientras mi bien esté publicado, para no exponerlas si lo pauso.
- HU-6. Como visitante, quiero volver de la ficha al mapa tal como lo dejé, para seguir buscando sin empezar de cero.

## Requisitos funcionales

### Abrir la ficha
- RF-1: CUANDO una persona pulsa un bien de la lista del panel, EL SISTEMA abre la ficha de ese bien.
  - Sirve ratón, tacto y teclado (Intro o Espacio según el control); la tarjeta pasa a ser un control con nombre accesible que incluye el título, de al menos 44 px de alto.
  - Las miniaturas y demás contenido de la tarjeta no cambian en esta spec.
- RF-2: CUANDO una persona pulsa en el mapa el círculo de un bien y ese círculo pertenece a un solo bien, EL SISTEMA abre la ficha de ese bien.
  - Qué ocurre cuando el punto pulsado está en varios círculos o en un círculo que reúne varios bienes, y cómo llega a la ficha quien usa teclado o lector de pantalla desde el mapa, está sin decidir (ver «Dudas abiertas»).

### Contenido de la ficha
- RF-3: MIENTRAS la ficha está abierta, EL SISTEMA muestra del bien su título, su categoría (nombre e imagen), su descripción completa respetando los saltos de línea, su precio con su unidad y el aviso de zona aproximada con su radio.
  - El texto del bien se pinta siempre como texto, nunca como marcado, y un título o una palabra muy larga no desborda la ficha a ningún ancho.
  - No muestra ni recibe la ubicación exacta, el propietario, el identificador interno ni el estado del bien.
- RF-4: MIENTRAS el bien tiene dos o más fotos, EL SISTEMA las muestra en un carrusel en el orden en que se subieron, con una foto visible cada vez.
  - Hay controles «anterior» y «siguiente» de al menos 44 × 44 px, con nombre accesible y foco visible; con el foco en el carrusel, las flechas izquierda y derecha cambian de foto.
  - Se puede cambiar de foto deslizando con el dedo en pantallas táctiles.
  - Un indicador dice «Foto n de m» y se anuncia a los lectores de pantalla al cambiar; cada foto lleva un texto alternativo con el título del bien y su posición.
  - En la primera foto no se puede ir a la anterior y en la última no se puede ir a la siguiente, o el carrusel vuelve al otro extremo (decisión abierta).
  - Con una sola foto no hay controles ni indicador; las fotos que no están a la vista no se descargan hasta que hacen falta.
  - Con el movimiento reducido pedido por la persona, el cambio de foto no se anima.
- RF-5: SI el bien no tiene fotos, o la foto que se muestra no se puede cargar, ENTONCES EL SISTEMA muestra en su lugar la imagen de la categoría del bien, sin el icono de imagen rota y sin dejar un hueco.
  - El fallo de una foto no impide ver el resto del carrusel ni la ficha.

### Servir las fotos
- RF-6: CUANDO se pide la foto de un bien visible, en su versión grande o en su miniatura, EL SISTEMA la devuelve a cualquier persona, sin sesión, sin metadatos y con una caché que se fija en el plan.
  - Una foto solo se devuelve con el bien al que pertenece: pedirla con el identificador de otro bien da «no encontrado».
  - La caché no permite que un bien pausado o una foto borrada sigan visibles más allá del tiempo que fija el plan (decisión 9 de la 010).

### Quién ve qué
- RF-7: SI un bien no existe, está pausado o su propietario tiene la cuenta desactivada, ENTONCES EL SISTEMA responde «no encontrado» a su ficha y a sus fotos, con la misma respuesta que a un bien inexistente, a todos salvo a su propietario.
  - El propietario sí ve la ficha y las fotos de su bien pausado, y esas respuestas no se guardan en ninguna caché compartida.
  - Un anónimo y un usuario sin relación con el bien reciben lo mismo: «no encontrado», nunca «prohibido».
- RF-8: SI el identificador del bien o de la foto no tiene la forma de un identificador público, ENTONCES EL SISTEMA responde con un error de entrada, sin consultar la base de datos.

### Fallos y vuelta
- RF-9: SI falla la carga de la ficha, ENTONCES EL SISTEMA muestra y anuncia un mensaje en castellano para cada causa (sin conexión, el servidor tarda, error del servidor, demasiadas peticiones, respuesta que no se puede leer), con un botón «Reintentar», sin datos técnicos y sin perder el mapa ni la lista.
  - SI el bien ya no está disponible (RF-7), ENTONCES el mensaje lo dice con otras palabras y ofrece volver al mapa.
  - El cliente comprueba la forma de la respuesta antes de usarla.
- RF-10: CUANDO una persona cierra la ficha o vuelve atrás, EL SISTEMA la devuelve al mapa con la zona, el zoom, los filtros y el texto buscados que tenía al abrirla, y el foco vuelve al elemento que abrió la ficha.
  - Si ese elemento ya no existe (el bien salió de la zona), el foco va a la cabecera del panel.

## Requisitos no funcionales
- **Permisos por objeto** (constitución, punto 5):

  | Operación | Anónimo | Usuario con sesión | Propietario |
  |---|---|---|---|
  | Ficha de un bien activo | Ve | Ve | Ve |
  | Ficha de un bien pausado ajeno | No encontrado | No encontrado | — |
  | Ficha de su bien pausado | — | — | Ve |
  | Foto de un bien activo | Ve | Ve | Ve |
  | Foto de un bien pausado ajeno | No encontrado | No encontrado | — |
  | Foto de su bien pausado | — | — | Ve |
  | Escribir, borrar o subir desde esta spec | No existe | No existe | No existe |

  No hay respuesta «prohibido»: el recurso o se ve o no existe. Cada fila ajena lleva su test.
- **Contrato**: la ficha necesita una respuesta pública nueva con la descripción, que hoy ninguna respuesta pública devuelve. Es un cambio de contrato de la API: se pregunta antes de fijarlo y se publica en el contrato versionado.
- **Desconfianza de la entrada** (constitución, punto 6): identificadores validados por el servidor; el cliente valida la forma de la respuesta de la ficha; el texto del propietario no se interpreta como marcado.
- **Privacidad de las respuestas**: las respuestas públicas no llevan cookies ni dependen de la sesión; las del propietario sobre un bien pausado no son compartibles. Las fotos no llevan metadatos (ya lo garantiza la 010).
- **Límite de peticiones**: la ficha y las fotos tienen un límite por dirección que se fija en el plan; un carrusel de 10 fotos no debe agotarlo con un uso normal.
- **Accesibilidad y móvil** (constitución, punto 7): se diseña a 375 px; controles de 44 px, uso completo con teclado, foco visible, la ficha como región con nombre y el foco movido al abrirla; Escape la cierra. Se verifica a 375 × 667, 667 × 375 y 1280 × 800, sin errores en la consola.
- **Dependencias** (constitución, punto 1): sin librería de carrusel ni de gestos nueva; lo que haga falta se escribe con lo que ya hay.
- **Rendimiento**: la lista y el mapa no cargan ninguna foto por esta spec; solo se descargan las de la ficha abierta.

## Casos límite
- El bien tiene 10 fotos (el máximo) o una sola (RF-4).
- Foto vertical con franjas blancas a los lados: se muestra entera, sin recortar (RF-4).
- Descripción de 2000 caracteres con saltos de línea y una palabra de 100 caracteres sin espacios (RF-3).
- Título de 100 caracteres: no desborda a 375 px (RF-3).
- El propietario pausa el bien después de que el visitante lo vio en la lista: al pulsarlo, «no encontrado» con salida al mapa (RF-7, RF-9).
- El propietario borra una foto mientras el carrusel está abierto: esa foto falla y se sustituye (RF-5).
- El bien se pausa con la ficha abierta y el visitante pasa de foto: las fotos que faltan fallan y se sustituyen (RF-5, RF-7).
- Dos pulsaciones seguidas sobre dos bienes: gana la última y la petición de la primera se descarta (RF-1, RF-9).
- La ficha se abre con el mapa a 667 × 375, donde la zona del mapa mide 159 px de alto (RF-10).
- Sin conexión a mitad del carrusel: la foto que falla se sustituye, el resto sigue (RF-5).
- Una foto grande que tarda: la ficha muestra el resto del contenido y un estado de carga de la foto, sin saltos de diseño (RF-4).
- El propietario abre su bien pausado desde un enlace con sesión y otra persona abre el mismo enlace sin sesión: la primera ve la ficha y la segunda «no encontrado» (RF-7).
- Identificador con forma válida que no corresponde a ningún bien, y con forma inválida: «no encontrado» y error de entrada respectivamente (RF-7, RF-8).

## Fuera de alcance
- Contactar al propietario, solicitar o reservar, calendario de disponibilidad, mensajes y pagos (007, 013).
- Subir, recortar, ordenar o borrar fotos; el editor (021).
- Que el propietario ordene sus fotos o escriba sus textos alternativos: la edición es de la 021.
- La miniatura en la tarjeta de la lista y en cualquier otro sitio distinto de la ficha: las tarjetas siguen con la imagen de la categoría.
- La selección en los dos sentidos entre mapa y lista y el resaltado de círculos (007).
- Mostrar el mapa dentro de la ficha, la ubicación exacta o una distancia.
- Perfil público del propietario, valoraciones, favoritos, compartir, denunciar y estadísticas.
- Pantalla completa, zoom o descarga de las fotos.
- Editar, pausar o borrar el bien desde la ficha (021).
- Fotos de los bienes de demostración (se decide en la clarificación cómo se consiguen; la herramienta que las crea no es parte de esta spec salvo que se decida lo contrario).
- Servir las fotos desde otro dominio o un almacén de objetos (011).
- Etiquetas para redes sociales, buscadores y datos estructurados.

## Criterios de finalización
- Pulsando un bien de la lista, sin sesión, se abre su ficha con descripción, precio, categoría, zona aproximada y fotos, a 375 × 667, 667 × 375 y 1280 × 800 y sin errores en la consola.
- Pulsando el círculo de un bien único en el mapa se abre la misma ficha.
- Con un bien de demostración con fotos reales servidas, el carrusel pasa de foto con ratón, teclado y deslizando, y no hay desplazamiento horizontal.
- Un bien pausado, uno inexistente y la foto de otro bien dan «no encontrado» a un anónimo, y el propietario ve el suyo pausado; cada caso con su test.
- Una petición real de punta a punta devuelve una foto con las cabeceras de caché decididas y sin metadatos.
- Cada RF tiene su test automático o su verificación en navegador registrada en la validación.

## Dudas abiertas
- [NECESITA ACLARACIÓN] Qué cubre el «etc.» del alcance: fecha de publicación, categoría ampliada, aviso de privacidad de las fotos, enlace de contacto u otro dato. Hasta que se decida, la ficha solo lleva lo de RF-3.
- [NECESITA ACLARACIÓN] Ficha como página con dirección propia que se puede compartir y abrir directamente, o como panel sobre el mapa sin dirección propia. Condiciona RF-1, RF-2, RF-10 y el caso del propietario con un enlace.
- [NECESITA ACLARACIÓN] Cómo se abre desde el mapa un círculo con varios bienes, o varios círculos solapados, y cómo llega a la ficha quien no usa ratón ni tacto (RF-2).
- [NECESITA ACLARACIÓN] Cómo llega el propietario a la ficha de un bien pausado suyo, que no sale en el mapa ni en la lista pública (RF-7): desde su perfil o con un enlace.
- [NECESITA ACLARACIÓN] Orden de las fotos y su texto alternativo: orden de subida y texto genérico (sin cambiar el modelo), o un campo nuevo con migración.
- [NECESITA ACLARACIÓN] Caché de las fotos de un bien pausado o borrado: tiempo máximo que se acepta que sigan visibles y si las fotos públicas se pueden guardar por mucho tiempo con nombres que no cambian.
- [NECESITA ACLARACIÓN] Cómo se sirven las fotos: tamaño que usa el carrusel (grande, miniatura o ambos) y desde dónde (el mismo origen que la API).
- [NECESITA ACLARACIÓN] De dónde salen las fotos de los bienes de demostración, dado que el frontend no sube y el comando actual se niega a ejecutarse si el propietario ya existe.
- [NECESITA ACLARACIÓN] Qué cambia en la política de privacidad (las fotos son públicas y el visitante solo habla con el mismo origen; no se añade ningún tercero).
- [NECESITA ACLARACIÓN] Si en los extremos del carrusel se puede seguir (vuelve al otro extremo) o se detiene (RF-4).
- [NECESITA ACLARACIÓN] Límite de peticiones de las fotos y de la ficha (RF-6 y requisitos no funcionales).
