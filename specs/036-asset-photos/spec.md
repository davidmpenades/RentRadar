# Spec 036 — Crear bienes con fotos, editor y WebP
Estado: implementada
Depende de: spec 005 (el bien, su servicio de escritura y la privacidad de la ubicación), spec 006 (mapa), spec 009 (sesión y CSRF), spec 010 (fotos: subida, borrado, límites y conversión), spec 012 y 026 (búsqueda de municipio), spec 023 (servir las fotos y ficha del bien), spec 027 (cuentas aprobadas), spec 028 (perfil con «Mis bienes»), spec 035 (aspecto visual).
Relacionada con: spec 021 (editor de recorte y subida: reservada y sin carpeta; esta spec la absorbe y la 021 deja de existir; las specs 010, 023, 028 y 030 siguen citándola y no se modifican; la equivalencia se anota en MEMORY.md), spec 029 (editar textos y pausar: fuera de esta spec), spec 011 (despliegue), spec 014 (cuenta, moderación y legal).

## Contexto y objetivo
Hoy un bien solo se crea desde la consola del servidor (el servicio de la 005 y los comandos de demostración) y las fotos solo entran por la consola o por una subida sin pantalla (010) que exige un rectángulo de recorte calculado a mano. En producción hay 2 fotos para 30 anuncios. Petición del responsable, literal: «poder subir bienes e imágenes, con un pequeño editor de imágenes para ver cómo quedarán, y que se pasen a WebP». Tras esta spec el responsable sube fotos al catálogo de demostración y cualquier cuenta autorizada publica un bien con sus fotos sin tocar la consola.

La spec entrega, de la base de datos a la pantalla: un formulario para crear un bien, un editor de fotos (encuadre, giro y vista previa en la tarjeta y en la ficha), la conversión a WebP y la posibilidad de añadir o quitar fotos de un bien que ya existe. Absorbe lo que la 021 reservaba y deja fuera la edición de textos y la pausa (029).

Hechos que condicionan la spec (el origen de cada medida está en «Decisiones»):
- El servidor descodifica la foto entera para recortarla: una foto de 40 megapíxeles ocupa unos 402 MiB de memoria y tres a la vez, 1133 MiB, en un servidor de 3,8 GB con 3 procesos síncronos de un hilo.
- Safari y iOS no codifican WebP desde un lienzo (caniuse, noviembre de 2026; WebKit cerró la petición como «no se hará»): el navegador no puede garantizar WebP por sí solo.
- Lo que hoy da error interno (500) no son los formatos admitidos o rechazados, sino cualquier fallo no clasificado de la ruta de imagen (modos de color raros, errores de las bibliotecas). Un AVIF ya se rechaza con 400; los ficheros concretos que fallan no se han reproducido.
- Una cuenta puede subir 30 fotos por hora; la vista previa de la 010 también cuenta.
- No existe ninguna ruta para crear un bien ni para que su propietario vea las fotos de un bien pausado.

**Privacidad:** el contenido de una foto es público (fachadas, números de portal, rótulos) y puede revelar la dirección que la 005 protege. Las fotos guardadas no llevan metadatos (EXIF, GPS, perfil de color ni comentarios) y no se conserva el original. El formulario pide un punto exacto, que empieza en el centro del municipio elegido: solo lo ve quien lo escribe; el resto ve la zona pública de la 005.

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
  - Criterio: el propietario es siempre la persona de la sesión (una petición con otro propietario, estado o ubicación pública se ignora o se rechaza); el bien aparece en «Mis bienes» y no en la lista pública; mientras el alta se envía, el botón queda desactivado; si una respuesta se pierde y la persona vuelve a enviar, puede quedar un duplicado (riesgo aceptado).
- RF-2: SI algún campo del alta no es válido, ENTONCES EL SISTEMA no crea nada y muestra junto a cada campo erróneo un mensaje en castellano con la regla incumplida.
  - Criterio: título, descripción, precio, unidad, categoría, radio y ubicación (fuera del rango o de la zona admitida) tienen cada uno su mensaje; los errores simultáneos se ven todos; lo escrito no se pierde; los mensajes salen de códigos fijos y nunca reflejan el valor recibido.
- RF-3: CUANDO la persona elige un municipio, EL SISTEMA toma su centro como punto exacto y le deja afinarlo en el mapa, con una indicación de la zona aproximada del radio elegido.
  - Criterio: el punto empieza en el centro del municipio y el mapa solo sirve para afinarlo; si el mapa no carga o la persona no usa el ratón, vale el centro y el alta se completa igual con el teclado; sin municipio elegido no se envía el alta y el campo muestra su mensaje; sin resultados del buscador hay un mensaje; el punto exacto no sale de la petición de alta ni se registra.
- RF-4: CUANDO la persona elige un fichero de imagen, EL SISTEMA abre un editor con encuadre 4:3 de tamaño variable, giro de 90° y una vista previa del resultado en la tarjeta de la lista y en la ficha.
  - Criterio: la vista previa muestra el mismo recorte y giro que se enviará; el encuadre no baja del mínimo de la 010 (400 × 300); se puede cancelar o sustituir la foto antes de subirla; la orientación del fichero se respeta; «Usar esta foto» se ve sin desplazar la página a 1280 × 800; a 667 × 375 el editor va en dos columnas y no desplaza la página; el botón de elegir fichero mide 44 px o más.
- RF-5: ANTES de enviar una foto, EL SISTEMA la recorta, la gira, la reduce a un 4:3 de 1600 × 1200 como máximo y la codifica en JPEG de calidad 0,92, sin metadatos y nunca en WebP; SI el navegador no puede leerla, ENTONCES EL SISTEMA lo dice sin subirla.
  - Criterio: con la foto de más megapíxeles de las pruebas (39,8), lo enviado es un 4:3 de 1600 × 1200 como mucho y no gasta cupo de subidas; la preparación va en un Worker y, si el navegador no ofrece lienzo fuera de pantalla, vuelve al hilo principal; el servidor es el único que produce WebP.
- RF-6: CUANDO el servidor recibe una foto, EL SISTEMA la valida, la recodifica a WebP en versión grande y miniatura, aplica la orientación que lleve y descarta todo metadato y el original.
  - Criterio: ningún formato se guarda tal cual aunque llegue ya en WebP; el fichero guardado no lleva EXIF, GPS, XMP ni perfil; un JPEG de prueba con GPS y orientación 6 sale derecho y sin etiquetas.
- RF-7: MIENTRAS se suben las fotos, EL SISTEMA las envía de una en una en el orden elegido, muestra el estado de cada una (en curso, subida o fallida) y no deja enviar dos veces la misma; el fallo de una foto no deshace el bien ni las demás.
  - Criterio: la portada es la primera de la selección que llega a subirse; si la respuesta se pierde, el sistema avisa de que la foto puede haberse guardado y no reintenta sola.
- RF-8: SI el servidor rechaza una foto (formato no admitido, fichero corrupto, demasiado grande o con demasiados megapíxeles, modo de color no admitido o el bien ya tiene el máximo), ENTONCES EL SISTEMA responde con un código concreto de error de entrada o de límite y la interfaz dice qué hacer; todo fallo de la ruta de imagen es un 400 con código, salvo la falta de memoria, que es un 503.
  - Criterio: cada causa tiene su mensaje; en una batería de ficheros hostiles (HEIC, AVIF, TIFF Lab, TIFF de coma flotante, PNG de 16 bits, CMYK, GIF animado, fichero truncado) ninguna respuesta es 500; un 500 queda para fallos reales del almacén o de la base de datos; el registro anota el tipo de la excepción y nada del contenido de la foto.
- RF-9: SI el envío del alta o de una foto falla por causa transitoria (sin red, sesión caducada, espera por límite de tasa, servicio ocupado), ENTONCES EL SISTEMA lo explica, conserva lo escrito y la selección, y deja reintentar.
  - Criterio: cada causa tiene su mensaje (la respuesta 429 del proxy no es JSON y se trata igual que la de la aplicación); la espera se muestra en segundos hasta 90 y, desde ahí, en minutos redondeados hacia arriba.
- RF-10: CUANDO el propietario abre un bien suyo, EL SISTEMA le enseña sus fotos y le deja añadir otras y borrar las suyas con confirmación, hasta el máximo por bien; la primera es la portada.
  - Criterio: se llega desde «Mis bienes»; funciona con el bien pausado; al borrar la portada la siguiente lo pasa a ser; el responsable lo hace con los anuncios de la demostración.
- RF-11: CUANDO el propietario confirma «Publicar» en un bien pausado con al menos una foto, EL SISTEMA lo pasa a activo y se ve en el mapa; SI no tiene foto, ENTONCES no lo publica y lo explica.
  - Criterio: la confirmación avisa de que, una vez publicado, la ubicación y el radio no se pueden cambiar y dice si el punto es el centro del municipio; solo su propietario puede publicar.

Recuento: 11 RF (tope 15, objetivo ~8). Si hay que recortar, salen primero RF-11 (publicar, a la 029) y RF-3 (reducido a elegir solo el municipio).

## Requisitos no funcionales
- **Permisos (por objeto):** crear un bien, subir y borrar fotos y publicar exigen sesión. Anónimo con token CSRF: 401; anónimo sin token: 403 `csrf_failed`; cuenta desactivada con la sesión abierta: 401 (cuenta equivalente a anónimo). Un bien ajeno que se puede ver (activo): 403; uno que no se puede ver (pausado o inexistente): 404 uniforme. Una foto de otro bien del mismo propietario no se borra con el identificador de este. Cada recurso ajeno tiene su test.
- **Entrada no fiable:** el servidor valida tipo, rango y tamaño de todo, también de lo que el navegador ya recortó y recodificó, y no se fía de cabeceras ni del tipo declarado; el cuerpo del alta es pequeño y acotado. El frontend valida la forma de cada respuesta.
- **Concurrencia y memoria del servidor:** una subida no puede dejar sin servicio al resto de la API ni agotar la memoria, y la spec no promete un rechazo inmediato que el servidor no puede dar: la guarda por proceso no se agota con procesos de un hilo, y el proxy acota las subidas simultáneas por cliente a 2.
- **Límites:** máximo de fotos por bien, subidas por hora, tamaño del cuerpo y bienes por cuenta son 10 fotos por bien, 30 subidas por hora y cuenta y 50 bienes por cuenta; todo número tiene su mensaje.
- **Privacidad:** aviso visible, antes de elegir fotos, de que son públicas y no deben mostrar la dirección, el número de portal, matrículas ni personas, y de que título y descripción tampoco deben llevar teléfonos ni direcciones; las vistas que reciben el punto exacto no lo vuelcan en informes de error, registros ni respuestas.
- **Accesibilidad y móvil:** diseño desde 375 px; controles de 44 px como mínimo; encuadrar, girar, borrar, reintentar y publicar solo con teclado; foco visible; estados anunciados a lectores de pantalla; en 667 × 375 el editor se puede usar completo; contraste del punto y la zona sobre el mapa.
- **Rendimiento en el navegador:** el editor responde mientras se mueve el marco y la preparación de la foto no bloquea la interfaz.
- **Idioma:** interfaz en castellano; código, rutas y commits en inglés.

## Casos límite
- Foto vertical: el editor solo ofrece 4:3, así que se queda una franja horizontal de la foto; la vista previa lo enseña.
- Foto con orientación 6 u 8 (móvil en vertical): se ve y se guarda derecha, sin girarla dos veces.
- Foto de 40 megapíxeles y 15 MiB, y de 48 a 50 megapíxeles (móviles recientes): el navegador la reduce y el servidor sigue sin admitir más de 40 megapíxeles por la API.
- Dos pestañas subiendo al mismo bien a la vez hasta pasar de 10 fotos: solo entran 10.
- Se pierde la conexión con la mitad de las fotos subidas: el bien existe pausado con las que llegaron.
- El navegador no codifica WebP (Safari, iOS): envía otro formato y el servidor lo convierte.
- El mismo fichero elegido dos veces son dos fotos (no se detectan duplicados).
- Título solo de espacios o con caracteres de control; precio con más de dos decimales; punto fuera de la zona admitida: errores de la 005.
- Un bien con cero fotos queda pausado y visible en «Mis bienes»; no se publica.
- Alta enviada dos veces por una respuesta perdida: quedan dos bienes pausados, cada uno con su propia gestión.
- Bienes de la demostración que ya están activos sin fotos o con pocas: se les pueden añadir fotos; borrar la última de un bien activo se permite.
- Cuenta con 50 bienes: el alta número 51 se rechaza con su mensaje; «Mis bienes» (tope de 200 de la 028) los lista todos.

## Fuera de alcance
- Editar los textos, la ubicación o el radio de un bien existente, pausar y volver a activar (spec 029).
- Borrar un bien (spec 014 y siguientes).
- Reordenar fotos o elegir una portada distinta de la primera.
- Un 3:4 vertical con franjas blancas: el editor solo ofrece 4:3.
- Texto alternativo escrito por el propietario, rotaciones libres, filtros, ajustes de color y recorte libre.
- Moderación de contenido y de textos, denuncias, antispam y pagos.
- Selección múltiple, arrastrar y soltar, cámara directa y deshacer.
- Subir fotos desde otras pantallas o adjuntos de mensajes.
- Cambiar quién puede registrarse: el registro sigue cerrado (027, 011).
- Servir AVIF o cualquier otro formato al público: se sigue sirviendo solo WebP.
- Dependencias nuevas para el editor: se hace con lo que ya hay (constitución 1).
- Límite de altas por hora (a la lista «al abrir el registro» de MEMORY.md), contraseña temporal de la cuenta de demostración y subida del catálogo (etapa 2), y cambios en la vista previa de la 010, que se queda como está.
- Impedir borrar la última foto de un bien activo: se permite.

## Criterios de finalización
- pytest, vitest, `npm run build` y `npx eslint` de lo tocado en verde; `ruff` del backend en verde.
- Cada RF con su test automático o, si es de interfaz, con su verificación en navegador registrada en `validation.md`.
- Verificación con Chrome DevTools a 375 × 667, 1280 × 800 y 667 × 375, con capturas, un recorrido solo con teclado, la consola sin errores y contraste del punto y la zona sobre el mapa.
- Petición real de punta a punta: crear un bien, subirle una foto de 40 megapíxeles y otra vertical con orientación EXIF, verlas en la tarjeta y en la ficha como WebP sin metadatos, publicarlo y verlo en el mapa; con una cuenta propietaria y otra ajena que recibe 403 y 404.
- Batería de ficheros hostiles: ninguna respuesta 500.
- Pruebas de mecanismo en los RF de permisos y privacidad (RF-1, RF-6, RF-10, RF-11): quitar el filtro por propietario o dejar pasar un metadato hace fallar un test.
- Los cambios de contrato de la API se acuerdan antes de escribir código; se regeneran el contrato publicado y los tipos del cliente y se despliegan a la vez proxy, API y cliente.

## Decisiones
Revisada con dos revisores (calidad y seguridad) el 21-12-2026 y decidida por el responsable el mismo día. Cada una lleva la opción elegida y lo que evita.
| Decisión | Elegida | Qué evita |
|---|---|---|
| D-1 conversión | El navegador recorta, gira y reduce a un 4:3 de 1600 × 1200 como máximo, en un Worker (con vuelta al hilo principal si no hay lienzo fuera de pantalla) y manda siempre JPEG de calidad 0,92; el servidor valida y es el único que hace WebP | Descodificar en el servidor originales de 40 MP (402 MiB cada uno), la ausencia de WebP en Safari y confiar en bytes del cliente |
| D-2 editor | Recorte 4:3 fijo con giro y vista previa en lista y ficha; sin 3:4 | Una migración y un cambio de contrato (punto focal) y las franjas blancas del 3:4 |
| D-3 fotos | 10 por bien, portada = primera, borrado con confirmación, sin reordenar; se puede borrar la última de un bien activo | Una columna y un contrato de orden |
| D-4 bien existente | Fotos propias en «Mis bienes» y lectura de imagen solo para el propietario; la contraseña temporal de la cuenta de demostración es de la etapa 2 | Dejar los 30 anuncios sin fotos y un permiso del personal sobre bienes ajenos |
| D-5 errores de imagen | Todo fallo de la ruta de imagen es un 400 con código y el registro anota solo el tipo de la excepción; la falta de memoria es un 503 | El 500 por excepciones no clasificadas |
| D-6 quién crea | Cualquier cuenta activa, con tope de 50 bienes por cuenta; el límite de altas por hora queda para cuando se abra el registro | Una migración de permisos y cuentas que llenan «Mis bienes» |
| D-7 ubicación | Buscar municipio y fijar el punto en el mapa, con la zona como círculo ilustrativo | Duplicar en el cliente la regla de la zona pública |
| D-12 sin mapa | Al elegir el municipio el punto empieza en su centro y el mapa solo sirve para afinarlo; sin mapa o sin ratón vale el centro y el alta se completa con el teclado; la confirmación de publicar dice si el punto es el centro | Que un mapa caído impida crear bienes |
| D-13 doble envío | El alta sigue respondiendo 201; el botón se desactiva mientras se envía; el duplicado por respuesta perdida es un riesgo aceptado | Una heurística de duplicados o una columna de idempotencia |
| D-8 publicar | «Publicar» una vez, con al menos una foto y confirmación que avisa del bloqueo de ubicación y radio | Una creación que no sirve a nadie salvo al responsable |
| D-9 cupo | Se mantienen 30 subidas por hora y cuenta | Más descodificación posible por cuenta |
| D-10 concurrencia | La spec dice que la guarda por proceso no se agota y el proxy limita a 2 las subidas simultáneas por cliente | Prometer un rechazo inmediato que no existe |
| D-11 vista previa de la 010 | Se queda sin cambios | Retirar una ruta publicada |

Medidas de la fase de prototipos (Chromium 159, 16 hilos; foto de 39,8 MP, 5152 × 7728, 8,1 MiB; mediana de 3 pasadas): recortar y reducir en el hilo principal tarda 305 ms (1000 ms con la CPU a 4×); codificar JPEG 69 ms (241) y WebP 452 ms (485); a 1600 × 1200 pesan 340 KiB en JPEG y 210 KiB en WebP; en un Worker no hay tareas largas en el hilo principal. Límites: solo Chromium; la emulación de CPU no es un móvil real; Safari no se ha probado.

**Aceptado como riesgo:**
- Un duplicado por respuesta perdida es posible, tanto en el alta como en una foto (sin clave de idempotencia): el criterio de RF-7 avisa en vez de prometer evitarlo y el botón del alta se desactiva solo mientras se envía.
- Título y descripción con teléfonos o direcciones: sin moderación hasta la 014; solo el aviso.
- Ficheros huérfanos si falla la confirmación o caduca la petición: la limpieza diaria existe en el despliegue.
- Cachés públicas de 60 s (lista y ficha) y 300 s (fotos): una foto borrada puede verse unos minutos.
- Un bien publicado con la ubicación equivocada no se corrige hasta la 029.
- Bibliotecas de imagen en C expuestas a cualquier cuenta aprobada: su revisión sigue pendiente de la auditoría antes de lanzar.
- Safari y móviles reales sin probar.

## Dudas abiertas
Ninguna.
