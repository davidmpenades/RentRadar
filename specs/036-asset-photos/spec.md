# Spec 036 — Crear bienes con fotos, editor y WebP
Estado: borrador
Depende de: spec 005 (el bien, su servicio de escritura y la privacidad de la ubicación), spec 006 (mapa), spec 009 (sesión y CSRF), spec 010 (fotos: subida, borrado, límites y conversión), spec 012 y 026 (búsqueda de municipio), spec 023 (servir las fotos y ficha del bien), spec 027 (cuentas aprobadas), spec 028 (perfil con «Mis bienes»), spec 035 (aspecto visual).
Relacionada con: spec 021 (editor de recorte y subida: reservada y sin carpeta; esta spec la absorbe y la 021 deja de existir; las specs 010 y 028 siguen citándola y se actualizan con la implementación), spec 029 (editar textos y pausar: fuera de esta spec), spec 011 (despliegue), spec 014 (cuenta, moderación y legal).

## Contexto y objetivo
Hoy un bien solo se crea desde la consola del servidor (el servicio de la 005 y los comandos de demostración) y las fotos solo entran por la consola o por una subida sin pantalla (010) que exige un rectángulo de recorte calculado a mano. En producción hay 2 fotos para 30 anuncios. Petición del responsable, literal: «poder subir bienes e imágenes, con un pequeño editor de imágenes para ver cómo quedarán, y que se pasen a WebP». Tras esta spec el responsable sube fotos al catálogo de demostración y cualquier cuenta autorizada publica un bien con sus fotos sin tocar la consola.

La spec entrega, de la base de datos a la pantalla: un formulario para crear un bien, un editor de fotos (encuadre, giro y vista previa en la tarjeta y en la ficha), la conversión a WebP y la posibilidad de añadir o quitar fotos de un bien que ya existe. Absorbe lo que la 021 reservaba y deja fuera la edición de textos y la pausa (029).

Hechos que condicionan la spec (el origen de cada medida está en «Clarificación»):
- El servidor descodifica la foto entera para recortarla: una foto de 40 megapíxeles ocupa unos 402 MiB de memoria y tres a la vez, 1133 MiB, en un servidor de 3,8 GB con 3 procesos síncronos de un hilo.
- Safari y iOS no codifican WebP desde un lienzo (caniuse, noviembre de 2026; WebKit cerró la petición como «no se hará»): el navegador no puede garantizar WebP por sí solo.
- Lo que hoy da error interno (500) no son los formatos admitidos o rechazados, sino cualquier fallo no clasificado de la ruta de imagen (modos de color raros, errores de las bibliotecas). Un AVIF ya se rechaza con 400; los ficheros concretos que fallan no se han reproducido.
- Una cuenta puede subir 30 fotos por hora; la vista previa de la 010 también cuenta.
- No existe ninguna ruta para crear un bien ni para que su propietario vea las fotos de un bien pausado.

**Privacidad:** el contenido de una foto es público (fachadas, números de portal, rótulos) y puede revelar la dirección que la 005 protege. Las fotos guardadas no llevan metadatos (EXIF, GPS, perfil de color ni comentarios) y no se conserva el original. El formulario pide un punto exacto: solo lo ve quien lo escribe; el resto ve la zona pública de la 005.

## Usuarios
- Propietario: persona con sesión y cuenta aprobada que crea sus bienes y gestiona sus fotos.
- Responsable: propietario de la cuenta de demostración y del panel de administración; sube las fotos del catálogo.
- Visitante anónimo: ve las fotos ya publicadas (023); no escribe nada.

## Historias de usuario
- HU-1. Como propietario, quiero crear un bien con sus datos y su ubicación para publicarlo sin pedir ayuda al responsable.
- HU-2. Como propietario, quiero ver cómo quedará cada foto en la tarjeta y en la ficha antes de subirla para no publicar encuadres malos.
- HU-3. Como propietario con un móvil de muchos megapíxeles, quiero que la subida funcione sin tardar minutos ni gastar datos de más.
- HU-4. Como propietario, quiero añadir fotos a un bien que ya existe y quitar las que sobran.
- HU-5. Como responsable, quiero subir fotos a los anuncios de la demostración para que el catálogo se vea como un servicio real.
- HU-6. Como propietario, quiero que un fichero que no sirve me diga por qué y qué hacer, no un error genérico.

## Definiciones
- **Foto**: imagen asociada a un bien, guardada solo en WebP, en una versión grande y una miniatura.
- **Portada**: la primera foto del bien por orden de subida; es la de la tarjeta de la lista.
- **Encuadre**: la parte de la foto original que se conserva, con proporción fija.
- **Punto exacto / zona pública**: la ubicación que escribe el propietario y el círculo aproximado que ve el resto (005).
- **Publicar**: pasar un bien de pausado a activo, que es cuando aparece en el mapa y en la lista pública.

## Requisitos funcionales
- RF-1: CUANDO una persona con sesión envía el formulario de alta con categoría, título, descripción, precio con su unidad, ubicación y radio de privacidad válidos, EL SISTEMA crea un bien suyo en estado pausado y la lleva a añadirle fotos.
  - Criterio: el propietario es siempre la persona de la sesión (una petición con otro propietario, estado o ubicación pública se ignora o se rechaza); el bien aparece en «Mis bienes» y no en la lista pública; un doble envío no crea dos bienes.
- RF-2: SI algún campo del alta no es válido, ENTONCES EL SISTEMA no crea nada y muestra junto a cada campo erróneo un mensaje en castellano con la regla incumplida.
  - Criterio: título, descripción, precio, unidad, categoría, radio y ubicación (fuera del rango o de la zona admitida) tienen cada uno su mensaje; los errores simultáneos se ven todos; lo escrito no se pierde; los mensajes salen de códigos fijos y nunca reflejan el valor recibido.
- RF-3: CUANDO la persona elige la ubicación, EL SISTEMA le deja buscar un municipio y fijar en el mapa el punto exacto, con una indicación de la zona aproximada del radio elegido. [D-7]
  - Criterio: el punto se puede fijar solo con el teclado; sin resultados del buscador o sin mapa hay un mensaje y una salida; el punto exacto no sale de la petición de alta ni se registra.
- RF-4: CUANDO la persona elige un fichero de imagen, EL SISTEMA abre un editor con encuadre de proporción fija, giro de 90° y una vista previa del resultado en la tarjeta de la lista y en la ficha. [D-2]
  - Criterio: la vista previa muestra el mismo recorte y giro que se enviará; el encuadre no baja del mínimo de la 010; se puede cancelar o sustituir la foto antes de subirla; la orientación del fichero se respeta.
- RF-5: ANTES de enviar una foto, EL SISTEMA la recorta, la gira, la reduce y la codifica en el navegador sin metadatos; SI el navegador no puede leerla, ENTONCES EL SISTEMA lo dice sin subirla. [D-1, D-5]
  - Criterio: con la foto de más megapíxeles de las pruebas (39,8), lo enviado no pasa del lado largo fijado en D-1 y no gasta cupo de subidas; el hilo principal no sufre tareas largas (de más de 50 ms) durante la preparación en la medición con la CPU a 4× de la fase de implementación.
- RF-6: CUANDO el servidor recibe una foto, EL SISTEMA la valida, la recodifica a WebP en versión grande y miniatura, aplica la orientación que lleve y descarta todo metadato y el original.
  - Criterio: ningún formato se guarda tal cual aunque llegue ya en WebP; el fichero guardado no lleva EXIF, GPS, XMP ni perfil; un JPEG de prueba con GPS y orientación 6 sale derecho y sin etiquetas.
- RF-7: MIENTRAS se suben las fotos, EL SISTEMA las envía de una en una en el orden elegido, muestra el estado de cada una (en curso, subida o fallida) y no deja enviar dos veces la misma; el fallo de una foto no deshace el bien ni las demás.
  - Criterio: la portada es la primera de la selección que llega a subirse; si la respuesta se pierde, el sistema avisa de que la foto puede haberse guardado y no reintenta sola.
- RF-8: SI el servidor rechaza una foto (formato no admitido, fichero corrupto, demasiado grande o con demasiados megapíxeles, modo de color no admitido o el bien ya tiene el máximo), ENTONCES EL SISTEMA responde con un código concreto de error de entrada o de límite y la interfaz dice qué hacer; nunca un error interno. [D-5]
  - Criterio: cada causa tiene su mensaje; en una batería de ficheros hostiles (HEIC, AVIF, TIFF Lab, TIFF de coma flotante, PNG de 16 bits, CMYK, GIF animado, fichero truncado) ninguna respuesta es 500; un 500 queda para fallos reales del almacén o de la base de datos.
- RF-9: SI el envío del alta o de una foto falla por causa transitoria (sin red, sesión caducada, espera por límite de tasa, servicio ocupado), ENTONCES EL SISTEMA lo explica, conserva lo escrito y la selección, y deja reintentar. [D-9, D-10]
  - Criterio: cada causa tiene su mensaje (la respuesta 429 del proxy no es JSON y se trata igual que la de la aplicación); la espera se muestra en segundos.
- RF-10: CUANDO el propietario abre un bien suyo, EL SISTEMA le enseña sus fotos y le deja añadir otras y borrar las suyas con confirmación, hasta el máximo por bien; la primera es la portada. [D-3, D-4]
  - Criterio: se llega desde «Mis bienes»; funciona con el bien pausado; al borrar la portada la siguiente lo pasa a ser; no se puede borrar la última foto de un bien activo; el responsable lo hace con los anuncios de la demostración.
- RF-11: CUANDO el propietario confirma «Publicar» en un bien pausado con al menos una foto, EL SISTEMA lo pasa a activo y se ve en el mapa; SI no tiene foto, ENTONCES no lo publica y lo explica. [D-8]
  - Criterio: la confirmación avisa de que, una vez publicado, la ubicación y el radio no se pueden cambiar; solo su propietario puede publicar.

Recuento: 11 RF (tope 15, objetivo ~8). Si hay que recortar, salen primero RF-11 (publicar, a la 029) y RF-3 (reducido a elegir solo el municipio).

## Requisitos no funcionales
- **Permisos (por objeto):** crear un bien, subir y borrar fotos y publicar exigen sesión. Anónimo con token CSRF: 401; anónimo sin token: 403 `csrf_failed`; cuenta desactivada con la sesión abierta: 401 (cuenta equivalente a anónimo). Un bien ajeno que se puede ver (activo): 403; uno que no se puede ver (pausado o inexistente): 404 uniforme. Una foto de otro bien del mismo propietario no se borra con el identificador de este. Cada recurso ajeno tiene su test.
- **Entrada no fiable:** el servidor valida tipo, rango y tamaño de todo, también de lo que el navegador ya recortó y recodificó, y no se fía de cabeceras ni del tipo declarado; el cuerpo del alta es pequeño y acotado. El frontend valida la forma de cada respuesta.
- **Concurrencia y memoria del servidor:** una subida no puede dejar sin servicio al resto de la API ni agotar la memoria, y la spec no promete un rechazo inmediato que el servidor no puede dar (D-10).
- **Límites:** máximo de fotos por bien, subidas por hora, tamaño del cuerpo y bienes por cuenta según D-3, D-6 y D-9; todo número tiene su mensaje.
- **Privacidad:** aviso visible, antes de elegir fotos, de que son públicas y no deben mostrar la dirección, el número de portal, matrículas ni personas, y de que título y descripción tampoco deben llevar teléfonos ni direcciones; las vistas que reciben el punto exacto no lo vuelcan en informes de error, registros ni respuestas.
- **Accesibilidad y móvil:** diseño desde 375 px; controles de 44 px como mínimo; encuadrar, girar, borrar, reintentar y publicar solo con teclado; foco visible; estados anunciados a lectores de pantalla; en 667 × 375 el editor se puede usar completo; contraste del punto y la zona sobre el mapa.
- **Rendimiento en el navegador:** el editor responde mientras se mueve el marco y no bloquea la interfaz (D-1).
- **Idioma:** interfaz en castellano; código, rutas y commits en inglés.

## Casos límite
- Foto vertical: según D-2 puede dejar franjas blancas en la ficha y la tarjeta; la vista previa las enseña tal cual.
- Foto con orientación 6 u 8 (móvil en vertical): se ve y se guarda derecha, sin girarla dos veces.
- Foto de 40 megapíxeles y 15 MiB, y de 48 a 50 megapíxeles (móviles recientes): el navegador la reduce y el servidor sigue sin admitir más de 40 megapíxeles por la API.
- Dos pestañas subiendo al mismo bien a la vez hasta pasar de 10 fotos: solo entran 10.
- Se pierde la conexión con la mitad de las fotos subidas: el bien existe pausado con las que llegaron.
- El navegador no codifica WebP (Safari, iOS): envía otro formato y el servidor lo convierte.
- El mismo fichero elegido dos veces son dos fotos (no se detectan duplicados).
- Título solo de espacios o con caracteres de control; precio con más de dos decimales; punto fuera de la zona admitida: errores de la 005.
- Un bien con cero fotos queda pausado y visible en «Mis bienes»; no se publica.
- Bienes de la demostración que ya están activos sin fotos o con pocas: se les pueden añadir fotos y no se puede borrar la última.
- Cuenta con más de 200 bienes: «Mis bienes» no los lista todos (tope de la 028); se evita con el máximo por cuenta de D-6.

## Fuera de alcance
- Editar los textos, la ubicación o el radio de un bien existente, pausar y volver a activar (spec 029).
- Borrar un bien (spec 014 y siguientes).
- Reordenar fotos o elegir una portada distinta de la primera.
- Texto alternativo escrito por el propietario, rotaciones libres, filtros, ajustes de color y recorte libre.
- Moderación de contenido y de textos, denuncias, antispam y pagos.
- Selección múltiple, arrastrar y soltar, cámara directa y deshacer.
- Subir fotos desde otras pantallas o adjuntos de mensajes.
- Cambiar quién puede registrarse: el registro sigue cerrado (027, 011).
- Servir AVIF o cualquier otro formato al público: se sigue sirviendo solo WebP.
- Dependencias nuevas para el editor: se hace con lo que ya hay (constitución 1).

## Criterios de finalización
- pytest, vitest, `npm run build` y `npx eslint` de lo tocado en verde; `ruff` del backend en verde.
- Cada RF con su test automático o, si es de interfaz, con su verificación en navegador registrada en `validation.md`.
- Verificación con Chrome DevTools a 375 × 667, 1280 × 800 y 667 × 375, con capturas, un recorrido solo con teclado, la consola sin errores y contraste del punto y la zona sobre el mapa.
- Petición real de punta a punta: crear un bien, subirle una foto de 40 megapíxeles y otra vertical con orientación EXIF, verlas en la tarjeta y en la ficha como WebP sin metadatos, publicarlo y verlo en el mapa; con una cuenta propietaria y otra ajena que recibe 403 y 404.
- Batería de ficheros hostiles: ninguna respuesta 500.
- Pruebas de mecanismo en los RF de permisos y privacidad (RF-1, RF-6, RF-10, RF-11): quitar el filtro por propietario o dejar pasar un metadato hace fallar un test.
- Los cambios de contrato de la API se acuerdan antes de escribir código; se regeneran el contrato publicado y los tipos del cliente y se despliegan a la vez proxy, API y cliente.

## Clarificación
Revisada con dos revisores (calidad y seguridad) el 21-12-2026 sobre la versión anterior de esta spec; los hallazgos que cambian la spec ya están recogidos en los RF de arriba y las decisiones siguen **pendientes del responsable**. Cada una lleva opciones, qué resuelve y qué cuesta cada una, y la recomendación con su motivo. Aún no se diseña la implementación.

Medidas de esta fase (Chromium 159, 16 hilos; foto de 39,8 MP, 5152 × 7728, 8,1 MiB; 3 pasadas, mediana):
| Paso | Sin ralentizar | CPU 4× |
|---|---|---|
| Decodificar | 515 ms | 521 ms (la decodificación no se ralentiza con la emulación) |
| Recortar 4:3 y reducir a 2560 px (hilo principal) | 305 ms | 1000 ms |
| Codificar JPEG 0,85 / WebP 0,8 | 69 / 452 ms | 241 / 485 ms |
| Peso a 2560 × 1920: JPEG / WebP | 893 KiB / 515 KiB | igual |
| Peso a 1600 × 1200: JPEG / WebP | 340 KiB / 210 KiB | igual |
| Tareas largas (> 50 ms) en el hilo principal por pasada | 2 (mayor, 336 ms) | 2 a 3 (mayor, 1080 ms) |
| Todo el trabajo en un Worker | — | 0 tareas largas; decodificar 505 ms, codificar JPEG/WebP 358/454 ms |
Con una foto de 24,2 MP: a 4× el hilo principal tiene 7 tareas largas en 3 pasadas (mayor, 515 ms) y en un Worker, 0. Mover el marco 40 veces seguidas en el editor, con una copia de trabajo de 2560 px, no produce ninguna tarea larga (ni a 4×). Límites de estas medidas: solo Chromium; la emulación de CPU de las herramientas de desarrollo no mide un móvil real, Safari no se ha probado y no se ha comprobado que el Worker con lienzo fuera de pantalla funcione allí.

**D-1. Dónde se convierte a WebP y si se redimensiona antes de subir.**
- a) Solo en el servidor (como hoy). Resuelve: nada nuevo. Cuesta: el servidor descodifica originales de hasta 40 MP (402 MiB por foto; con 3 procesos, hasta 1,2 GB de los 1472 MiB del contenedor) y viaja un fichero de hasta 15 MiB desde el móvil.
- b) El navegador recorta, gira, reduce y codifica (WebP si el navegador puede, JPEG si no); el servidor valida y recodifica siempre a WebP. Resuelve: el servidor recibe una imagen ya acotada (una de 1600 × 1200 son unos 1,9 MP, es decir, unas 20 veces menos que 40 MP; estimación lineal, no medida); sirve en Safari; no gasta datos del móvil. Cuesta: código de imagen en el cliente y que el servidor deje de ver el original (lo que quiere la privacidad).
- c) El navegador codifica WebP y el servidor lo guarda tal cual. Resuelve: menos trabajo del servidor. Cuesta: no existe en Safari ni iOS y obliga a confiar en bytes del cliente, lo que la constitución prohíbe.
- **Recomiendo b, con la preparación en un Worker** (con vuelta al hilo principal si no se puede) **y enviando ya el 4:3 recortado a 1600 × 1200 como mucho**. Motivo: es lo que el servidor guarda de todas formas (no se remuestrea dos veces); pesa 210 KiB en WebP o 340 KiB en JPEG frente a 515 y 893 KiB a 2560 px; en el hilo principal la preparación de una foto de 40 MP bloquea ~1 s a 4× (0 con Worker); y el contrato actual no cambia, porque el rectángulo de recorte es simplemente la imagen entera. El servidor mantiene sus topes (15 MiB, 40 MP, 10 000 px) porque la API sigue abierta a cualquier cliente.

**D-2. Editor: recorte con proporción fija, o punto focal.**
- a) Recorte de proporción fija (4:3, y opcionalmente 3:4), giro y vista previa. Resuelve: encaja con lo que el servidor ya guarda, sin migración. Cuesta: una vertical pierde parte de la imagen (en 4:3) o deja franjas blancas (en 3:4; visibles en la tarjeta y en la ficha en las capturas del prototipo).
- b) Punto focal más giro: se guarda la foto entera y cada pantalla se recorta alrededor del punto. Resuelve: las verticales sin franjas ni pérdida fija; es la propuesta del asesor. Cuesta: una columna nueva (migración), cambio de contrato en la lista y la ficha, una miniatura que el servidor recorta alrededor del punto, guardar la versión grande mayor (515 KiB a 2560 px frente a 210 KiB) y pasar el carrusel de «contener» a «cubrir».
- c) Las dos. Cuesta: la suma.
- **Recomiendo a, solo en 4:3.** Motivo: es la única que no toca datos ni contrato; las franjas blancas del 3:4 chocan con el tema oscuro y se ven en la tarjeta; el usuario ve en la vista previa qué parte de una vertical se queda. Si las verticales decepcionan, el punto focal se añade después sin deshacer nada (el recorte 4:3 actual es un caso suyo).

**D-3. Tope de fotos por bien, portada y borrado.**
- a) Mantener 10 por bien, portada = primera subida, borrado propio con confirmación, sin reordenar, y no poder borrar la última foto de un bien activo. Resuelve: la invariante «activo implica foto» sin añadir columnas. Cuesta: quien quiere otra portada borra y vuelve a subir.
- b) Añadir reordenar o «hacer portada». Cuesta: una columna (migración) y un contrato nuevo.
- c) Permitir borrar la última foto de un bien activo. Cuesta: un bien público sin foto que no se puede pausar hasta la 029.
- **Recomiendo a.** Motivo: la 010 ya fija 10 por bien y el borrado existe; la regla de la última foto evita un estado que esta spec no puede deshacer; reordenar es un lujo cuando subir es de una en una y en orden.

**D-4. Añadir fotos a un bien ya creado, y cómo las ve el propietario.**
- a) Sí, con lista de las fotos propias en «Mis bienes» y una lectura de imagen solo para el propietario (también con el bien pausado). Resuelve: los 30 anuncios de la demostración pueden recibir fotos y el editor enseña lo que ya hay. Cuesta: ampliar la respuesta de «Mis bienes» (cambio de contrato) y una ruta nueva de lectura de imágenes (hoy solo se sirven las de bienes visibles).
- b) Solo en el alta: los 30 anuncios existentes se quedan sin fotos. Cuesta: no cumple la razón de la spec.
- c) Sin mostrar las fotos ya subidas (solo un recuento). Cuesta: un editor que no deja ver lo que se borra.
- **Recomiendo a.** Motivo: sin ella la petición del responsable no se cumple, y borrar una foto sin verla no es usable. Además hay que decidir quién sube a los anuncios de la demostración, cuya cuenta se creó sin contraseña: recomiendo que el responsable fije una contraseña larga y aleatoria a esa cuenta solo mientras sube las fotos y la deje inutilizable después (operación del servidor, fuera de esta spec, que pide su autorización). Se descarta un permiso especial del personal sobre bienes ajenos, porque rompe la autorización por objeto.

**D-5. Qué se responde a HEIC, AVIF y modos raros.**
- a) Como hoy: formatos admitidos por contenido en el servidor y cualquier fallo no clasificado es 500. Cuesta: el 500 que audita el responsable.
- b) El servidor traduce todo fallo de la ruta de imagen a un 400 con código (`file_corrupt` o `file_format_unsupported`); el 500 se reserva para el almacén y la base de datos; el editor solo envía lo que el navegador sabe leer y, si no puede (HEIC en Chrome y Firefox), dice «exporta la foto a JPG o PNG» sin subirla ni gastar cupo. Cuesta: cambiar la clasificación de errores de la 010 y los tests que fijan `internal_error` (las pruebas de fallos, de ocupación y de borrado).
- c) Quitar HEIC, BMP y TIFF del servidor. Cuesta: un cambio de contrato y perder la vista previa de la 010.
- **Recomiendo b.** Motivo: es la única que cumple «nunca 500» sin retirar formatos. Se deja la vista previa de la 010 sin tocar (el editor ya no la usa; retirarla es una decisión para el plan). Lo que da 500 hoy no se ha reproducido: por el código, AVIF se rechaza con 400 antes de descodificar y el 500 sale de cualquier excepción no clasificada (modos de color raros en la conversión, errores de las bibliotecas, falta de memoria). La batería de ficheros hostiles de RF-8 lo fija con tests.

**D-6. Quién puede crear bienes con el registro cerrado.**
- a) Cualquier cuenta activa con sesión (hoy hay dos y las nuevas entran por aprobación manual), con un máximo de bienes por cuenta y un límite de altas por hora. Resuelve: la aprobación ya es el filtro. Cuesta: un tope nuevo (el servicio de alta no cuenta bienes).
- b) Un permiso explícito de «puede publicar». Cuesta: una migración y gestionarlo en el panel sin usuarios que lo necesiten aún.
- c) Solo el personal. Cuesta: nadie más puede publicar nunca.
- **Recomiendo a, con un máximo de 50 bienes por cuenta y 10 altas por hora (cifras a confirmar).** Motivo: sin tope, una cuenta aprobada llena la base de datos de bienes pausados que «Mis bienes» (200 como mucho) ya no puede mostrar; la demostración tiene 30, por eso 50 y no menos.

**D-7. Cómo se elige la ubicación.**
- a) Buscar un municipio y fijar el punto en el mapa, con la zona del radio como círculo ilustrativo centrado en el punto (el punto público lo calcula el servidor). Resuelve: el punto exacto que pide la 005. Cuesta: teselas de un tercero (el proveedor ve la zona consultada) y accesibilidad del punto con teclado.
- b) Solo el municipio: el punto es su centro. Cuesta: bienes del mismo municipio apilados en una misma celda.
- c) Escribir latitud y longitud. Cuesta: inusable.
- **Recomiendo a.** Motivo: la aplicación es un mapa y la 005 existe para esto; no se calcula la zona exacta en el cliente (duplicaría una regla del servidor). Si resulta pesado, b es el recorte de RF-3.

**D-8. Publicar.**
- a) RF-11: «Publicar» una vez, con una foto como mínimo y confirmación. Cuesta: sin pausa (029) es irreversible, y al publicar la ubicación y el radio quedan bloqueados.
- b) Dejarlo a la 029 y seguir activando por consola. Cuesta: la creación no sirve a nadie salvo al responsable.
- **Recomiendo a, con la confirmación que avisa del bloqueo.** Motivo: sin publicar la spec no entrega nada visible. Si el responsable prefiere no abrir un camino sin vuelta atrás, b es lícita y sale RF-11.

**D-9. Límite horario y carga del catálogo.**
- a) Mantener las 30 subidas por hora y cuenta de la 010, que cuenta antes de leer el fichero (todo rechazo del servidor gasta cupo; los que detecta el navegador, no). Cuesta: unas 90 fotos del catálogo llevan unas 3 horas.
- b) Subir el límite. Cuesta: más descodificación posible por cuenta.
- c) Contar solo las fotos guardadas. Cuesta: dejar sin freno el trabajo de los rechazos.
- **Recomiendo a.** Motivo: protege un servidor de 3 procesos; la preparación en el navegador evita gastar cupo en lo que se detecta antes; el responsable puede repartir el catálogo en sesiones.

**D-10. Concurrencia de las subidas.**
- a) Decirlo claro: la guarda de descodificación por proceso nunca se agota (procesos síncronos de un hilo), así que la cuarta subida espera en cola hasta 60 s; contar con que, con la reducción del navegador, cada descodificación dura poco. Cuesta: tres subidas lentas pueden dejar la API sin atender.
- b) Además, limitar en el proxy a 2 subidas simultáneas por cliente. Cuesta: un cambio de despliegue del proxy (que se despliega aparte).
- **Recomiendo a y b.** Motivo: la spec no debe prometer un rechazo inmediato que no existe, y el proxy es el único sitio donde se acota sin tocar los procesos.

**Aceptado como riesgo** (el plan los trata o se documentan):
- Un duplicado por respuesta perdida es posible (sin clave de idempotencia); el criterio de RF-7 avisa en vez de prometer evitarlo.
- Texto de título y descripción con teléfonos o direcciones: sin moderación hasta la 014; solo el aviso.
- Ficheros huérfanos si falla la confirmación o caduca la petición: la limpieza diaria existe en el despliegue; su documentación se contradice y se corrige en el plan.
- Cachés públicas de 60 s (lista y ficha) y 300 s (fotos): una foto borrada puede verse unos minutos.
- Un bien publicado con la ubicación equivocada no se corrige hasta la 029.
- Bibliotecas de imagen en C (HEIC, TIFF, WebP, color) expuestas a cualquier cuenta aprobada: su revisión sigue pendiente de la auditoría antes de lanzar.
- Código existente afectado, a tratar en el plan: test de arquitectura de escritura de bienes, importaciones cruzadas entre las apps de bienes y fotos, rutas del proxy y del cliente (la prueba de rutas fija 15 exactas y 2 con identificador), tests de 40 MP y de errores internos, comandos de demostración, borrado de cuenta con más fotos.
- Safari y móviles reales sin probar en esta fase.

## Dudas abiertas
- [NECESITA ACLARACIÓN] D-1 a D-10: decisión del responsable sobre cada recomendación.
