# Spec 010 — Fotos de los bienes
Estado: implementada
Depende de: spec 005 (bien, propietario, estado `active`/`paused` y la regla de «fotos sin metadatos»), spec 009 (sesión, protección CSRF y formato de errores) y constitución, puntos 5 y 6.

## Contexto y objetivo
Hoy cada bien se muestra con la imagen genérica de su categoría porque no existen fotos reales. Esta spec entrega la base de «publicar con fotos»: que el propietario de un bien pueda subirle fotos, encuadrarlas y borrarlas, y que el sistema las convierta en un formato único, con una proporción y un tamaño acotados y sin los datos personales que traen los móviles (sobre todo la ubicación GPS). La publicación del bien y su pantalla serán la spec 021.

La subida es un punto de entrada de ficheros de desconocidos que además consume CPU, y el EXIF puede delatar la dirección exacta del anunciante, que la 005 protege. Por eso la spec fija qué se acepta, qué se rechaza antes de gastar recursos, cuánto puede subir una cuenta, qué sale siempre y que el fichero original nunca queda en disco.

Incluye: subir una foto a un bien propio con un rectángulo de recorte, obtener una vista previa de los formatos que el navegador no muestra, validar el fichero y el rectángulo, normalizar la imagen (orientación, recorte, color, metadatos, formato y tamaños), guardarla, borrar una foto propia, limitar las subidas por cuenta y aplicar los permisos de propietario. No incluye mostrar las fotos ni ordenarlas (ver Fuera de alcance).

## Usuarios
- **Propietario del bien**: sube, encuadra y borra fotos de sus bienes, activos o pausados.
- **Usuario con sesión que no es propietario**: no puede subir, borrar ni previsualizar fotos de bienes ajenos.
- **Anónimo**: no puede hacer nada de esto.
- **Staff y superusuario**: sin permisos especiales; se tratan como cualquier usuario según sean propietarios o no del bien.
- **Desarrollador del equipo**: comprueba los límites y la privacidad con ficheros fabricados.

## Historias de usuario
- HU-1. Como propietario, quiero subir las fotos tal como salen de mi móvil o de mi ordenador, en los formatos habituales, para no tener que convertirlas antes.
- HU-2. Como propietario, quiero que mis fotos salgan sin datos ocultos como mi ubicación, y que el sistema no guarde el fichero original, para no revelar mi dirección sin querer.
- HU-3. Como propietario, quiero que una foto hecha con el móvil girado se vea derecha, para no tener que corregirla.
- HU-4. Como propietario, quiero elegir qué parte de la foto se muestra, también si la foto es vertical, para que el bien se vea bien en todas las tarjetas.
- HU-5. Como propietario, quiero ver mi foto antes de encuadrarla aunque el navegador no sepa mostrar su formato, para poder elegir el recorte.
- HU-6. Como propietario, quiero un aviso claro cuando una foto no se admite, para saber qué cambiar.
- HU-7. Como propietario, quiero borrar una foto mía, para corregir un error o cambiarla por otra.
- HU-8. Como propietario, quiero que nadie más pueda añadir, borrar ni previsualizar fotos de mis bienes.
- HU-9. Como desarrollador, quiero que una imagen enorme o malformada, o una avalancha de subidas, se rechace antes de consumir memoria o CPU, para que una sola cuenta no tumbe el servidor.

## Definiciones
- **Foto**: imagen asociada a un bien, con una versión grande y una miniatura.
- **Versión grande**: la imagen normalizada que verá el público en el detalle. **Miniatura**: la versión pequeña para listas y tarjetas.
- **Lado largo**: la mayor de las dos dimensiones de una imagen.
- **Imagen orientada**: la imagen con su orientación ya aplicada. En un HEIC manda la transformación que lleva el contenedor; en el resto de formatos, la orientación EXIF si la hay.
- **Rectángulo de recorte**: la zona de la imagen orientada que el propietario elige mostrar. Lo envía el navegador junto con el fichero, como esquina superior izquierda, anchura y altura, en píxeles enteros de la imagen orientada. Las coordenadas son siempre píxeles de la imagen orientada completa: la vista previa solo sirve para dibujar, y el navegador convierte la escala antes de enviarlas.
- **Recorte horizontal**: rectángulo de proporción 4:3 (la anchura mide 4/3 de la altura). **Recorte vertical**: rectángulo de proporción 3:4 (la altura mide 4/3 de la anchura). Medida de la proporción, con una tolerancia de un píxel: un rectángulo es horizontal si |anchura − 4/3 × altura| ≤ 1, y vertical si |altura − 4/3 × anchura| ≤ 1.
- **Relleno neutro**: las franjas laterales que el sistema añade a un recorte vertical, a ambos lados y centrado, hasta completar la proporción 4:3, de color blanco.
- **Vista previa**: copia en JPEG de una imagen en un formato que el navegador puede no mostrar, que el sistema devuelve sin guardarla, para que el propietario elija el recorte.
- **Megapíxeles**: anchura × altura en píxeles, dividido entre 1 000 000, calculado con las dimensiones que declara el fichero.
- **Metadatos**: todo dato del fichero que no es la imagen (EXIF, incluido el GPS, XMP, IPTC, comentarios, miniaturas incrustadas, perfil de color y datos del programa que lo creó). Las dimensiones de la propia imagen no son metadatos.
- **Foto a medias**: un registro de foto al que le falta alguna de sus dos versiones.
- **Fichero huérfano**: un fichero guardado que ningún registro de foto referencia.
- **Subida contada**: toda subida de un usuario con sesión que supera la comprobación de permisos, aunque después se rechace o falle, y cada petición de vista previa que supere la comprobación de permisos. Las rechazadas por permisos no cuentan, y el borrado tampoco.
- **Propietario**: el usuario que figura como dueño del bien (005); sale siempre de la sesión.

### Valores de esta spec
| Valor | Fijado |
|---|---|
| Fotos por bien | 10 como máximo |
| Fotos por petición | 1 |
| Peso máximo del fichero | 15 MiB (15 728 640 bytes) |
| Tope del cuerpo de la petición | 15 MiB más una cabecera pequeña (el valor exacto, del plan) |
| Tamaño máximo de la imagen | 40 megapíxeles (40 000 000 píxeles) |
| Lado largo máximo de la imagen de entrada | 10 000 px |
| Descodificaciones simultáneas por proceso | 2 |
| Formatos de entrada | JPEG, PNG, WebP, GIF, HEIC, BMP y TIFF (AVIF no) |
| Formatos con vista previa | HEIC, BMP y TIFF |
| Proporción de la foto guardada | 4:3 |
| Tamaño mínimo del recorte | 400 × 300 px en horizontal, 300 × 400 px en vertical |
| Lado largo máximo de la versión grande | 1600 px (1600 × 1200), sin agrandar |
| Lado largo de la miniatura | 400 px (400 × 300), sin agrandar |
| Lado largo de la vista previa | 1024 o 2048 px, según el parámetro; por defecto 1024 |
| Salida | WebP, sRGB, sin canal alfa, sin perfil de color y sin metadatos |
| Subidas contadas por cuenta y hora | 30 |

Los fija el plan: los códigos y estados de los errores, la forma de la respuesta, el formato de los identificadores, la calidad de la compresión y el tiempo máximo de respuesta, tras medir.

## Requisitos funcionales

### Subida y permisos
- RF-1: CUANDO el propietario de un bien envía una imagen válida con un rectángulo de recorte válido, EL SISTEMA guarda una foto de ese bien con su versión grande y su miniatura, y responde solo cuando ambas están guardadas, con los datos de la foto.
  - Criterio: al subir un JPEG válido a un bien propio sin fotos, el bien pasa a tener una foto, las dos versiones se pueden leer del almacenamiento nada más recibir la respuesta (no hay estado «procesando») y la respuesta solo contiene los campos de una lista blanca.
  - Prueba: test automático de la subida correcta y de la lista blanca de la respuesta.
- RF-2: EL SISTEMA decide el permiso antes de leer el fichero, tanto al subir una foto como al borrarla:
  - una petición de escritura sin un token CSRF válido recibe el error de CSRF de la 009;
  - el anónimo recibe el error de falta de autenticación;
  - un usuario con sesión que puede ver el bien pero no es su propietario recibe 403;
  - un usuario con sesión sobre un bien que no puede ver (ajeno y `paused`, o inexistente) recibe el mismo 404, idéntico en cuerpo y cabeceras, en ambos casos;
  - el propietario puede subir y borrar fotos con el bien `active` o `paused`; el propietario sale de la sesión, nunca de la entrada.
  - Criterio: un test por cada caso y por cada operación, también con el bien `paused` (que es como nace, 005). En los casos de rechazo no se guarda ni se borra nada y el fichero no se lee.
  - Prueba: test automático por caso; de mecanismo: si se quita la comprobación del propietario o se mueve después de leer el fichero, falla algún test.

### Formatos y límites de entrada
- RF-3: EL SISTEMA solo procesa como foto un fichero cuyo contenido es, por su contenido y no por su extensión ni su tipo declarado, JPEG, PNG, WebP, GIF, HEIC, BMP o TIFF; de un fichero con varios fotogramas, páginas o imágenes toma solo el primer fotograma, la primera página o la imagen principal. SI el contenido es de otro formato (AVIF, SVG, PDF), no es una imagen, o está truncado o corrupto, ENTONCES lo rechaza con un error de entrada y no guarda nada.
  - Criterio: un fichero de cada formato admitido se acepta; un GIF animado de 3 fotogramas da una foto igual a su primer fotograma, y un TIFF de 2 páginas, la primera; se rechazan un AVIF, un SVG, un PDF, un texto renombrado a `.jpg`, un fichero vacío y un JPEG cortado a la mitad; un JPEG renombrado a `.png` se acepta, porque su contenido es válido.
  - Prueba: test automático por formato, con ficheros fabricados.
- RF-4: SI la petición lleva más de un fichero, o el fichero pesa más de 15 MiB, o la imagen declara más de 40 megapíxeles o un lado largo de más de 10 000 px, o al descodificarla resulta tener más de 40 megapíxeles o dimensiones distintas de las declaradas, ENTONCES EL SISTEMA la rechaza con un error de entrada, sin reservar memoria para los píxeles cuando el límite se conoce antes de descodificarlos y sin guardar nada. El tope del cuerpo se aplica antes que cualquier otra comprobación, también al anónimo.
  - Criterio: 15 728 640 bytes de fichero se aceptan y 15 728 641 se rechazan; un cuerpo mayor que el tope se rechaza sin leer el exceso; 40 000 000 píxeles se aceptan y 40 000 001 se rechazan; 10 000 px de lado largo se aceptan y 10 001 px se rechazan; un fichero pequeño que declara dimensiones gigantes se rechaza sin que la descodificación llegue a invocarse; un fichero cuya cabecera declara menos de lo que contiene se rechaza; dos ficheros en la misma petición se rechazan.
  - Prueba: test automático por límite; de mecanismo: si se quita la comprobación previa a la descodificación o el tope del cuerpo, falla algún test.
- RF-5: SI el bien ya tiene 10 fotos, ENTONCES EL SISTEMA rechaza la subida con un error de límite, antes de procesar el fichero, y no guarda nada. Con dos subidas simultáneas cuando el bien tiene 9, solo una se acepta.
  - Criterio: la foto 10 se acepta y la 11 se rechaza; tras la carrera de dos subidas, el bien tiene exactamente 10 fotos; tras borrar una, vuelve a aceptarse otra.
  - Prueba: test automático; la carrera se verifica con el orden del SQL, porque el aislamiento de red de los tests impide una segunda conexión.

### Recorte
- RF-6: CUANDO el fichero lleva una orientación, EL SISTEMA la aplica a los píxeles antes del recorte: en un HEIC, la transformación del contenedor; en el resto, la orientación EXIF.
  - Criterio: con una imagen de prueba con cada una de las ocho orientaciones EXIF en JPEG, la salida se ve derecha; un HEIC con rotación en el contenedor sale derecho; un HEIC con rotación en el contenedor y una orientación EXIF distinta sigue la del contenedor; con una orientación que cambia los ejes y un rectángulo en la esquina superior izquierda de la imagen orientada, se recorta esa esquina y no otra.
  - Prueba: test automático con imágenes de cuadrantes de colores.
- RF-7: CUANDO el rectángulo de recorte es válido, EL SISTEMA recorta la imagen orientada a esa zona antes de redimensionarla. Si es un recorte vertical, añade relleno neutro a ambos lados hasta la proporción 4:3, y el relleno es blanco; si es horizontal, no añade nada.
  - Criterio: con una imagen de 3200 × 2400 y un rectángulo horizontal de 1600 × 1200 en una esquina, la foto guardada contiene solo esa zona; con un recorte vertical de 900 × 1200, la foto guardada es 4:3, con la zona centrada y franjas del relleno neutro a ambos lados; en los dos casos, la salida es 4:3 salvo el redondeo.
  - Prueba: test automático con imágenes de cuadrantes de colores.
- RF-8: SI el rectángulo de recorte falta, no está formado por enteros, tiene un valor negativo, no cabe entero dentro de la imagen orientada, no es 4:3 ni 3:4 con una tolerancia de un píxel (Dudas abiertas, 2) o es menor que el tamaño mínimo, ENTONCES EL SISTEMA rechaza la subida con un error de entrada que indica el campo y no guarda nada. Lo comprueba con las dimensiones del fichero, antes de descodificar sus píxeles.
  - Criterio: se rechazan un rectángulo que se sale un píxel por la derecha, uno con anchura 0, uno con un decimal, uno ausente, uno de 399 × 299 y uno de 299 × 399; se aceptan uno de 400 × 300, uno de 300 × 400 y uno que ocupa toda una imagen 4:3; 1601 × 1200 se acepta, 1602 × 1200 se rechaza, 1200 × 1601 se acepta y 1200 × 1602 se rechaza; el rechazo no llega a descodificar la imagen.
  - Prueba: test automático por caso.

### Salida y privacidad
- RF-9: EL SISTEMA guarda siempre las dos versiones en WebP, en sRGB, sin canal alfa, sin perfil de color y sin ningún metadato del original, con proporción 4:3: la versión grande con el lado largo limitado a 1600 px y la miniatura con el lado largo de 400 px. SI el recorte, con su relleno, ya tiene un lado largo igual o menor que el de la versión, ENTONCES no se agranda.
  - Criterio: una foto con GPS, fabricante y modelo del dispositivo, fecha, comentario, miniatura incrustada y perfil de color de un espacio amplio da dos ficheros en los que ninguna lectura de metadatos encuentra nada, sin perfil y con los colores convertidos a sRGB; un PNG de 3200 × 2400 recortado entero sale de 1600 × 1200 y su miniatura de 400 × 300; un recorte de 800 × 600 sale de 800 × 600 y su miniatura de 400 × 300; un recorte de 400 × 300 da la versión grande de 400 × 300; un PNG con transparencia parcial da un WebP sin canal alfa, con las zonas transparentes aplanadas sobre blanco; los siete formatos de entrada dan WebP.
  - Prueba: test automático; de mecanismo: si se deja pasar un solo campo de metadatos o se conserva el perfil de color, falla algún test.
- RF-10: EL SISTEMA no deja el fichero original en disco: lo procesa en memoria o en un temporal que se borra al terminar, también cuando la subida se rechaza o falla.
  - Criterio: tras una subida correcta, una rechazada por formato, una rechazada por el rectángulo y una que falla a mitad, el directorio temporal queda sin ningún fichero con el contenido del original, y en el almacenamiento solo están las dos versiones de las fotos aceptadas.
  - Prueba: test automático que lista el directorio temporal; de mecanismo: si el temporal no se borra al terminar, el test falla.
- RF-11: CUANDO el propietario de un bien envía un fichero HEIC, BMP o TIFF para previsualizarlo, EL SISTEMA responde solo a él con una vista previa en JPEG de la imagen orientada, con el lado largo del tamaño pedido (sin agrandar), sin metadatos, sin guardar el fichero ni la vista previa y sin que la respuesta se pueda guardar en caché. Los permisos, el CSRF y los límites de RF-2, RF-3 y RF-4 valen también aquí, y cada vista previa cuenta para el límite de RF-12. El navegador envía un parámetro de tamaño con uno de dos valores, 1024 o 2048 px de lado largo; sin parámetro se usa 1024. SI el fichero es de otro formato, o el parámetro de tamaño tiene otro valor, ENTONCES lo rechaza con un error de entrada, antes de descodificar.
  - Criterio: con 2048 el lado largo es 2048; sin parámetro, 1024; con 1536, error de entrada; el anónimo recibe el error de falta de autenticación; un usuario que ve el bien sin ser su propietario recibe 403; uno que no lo ve, 404; el propietario recibe un JPEG derecho y sin ningún metadato (GPS incluido) para un HEIC, un BMP y un TIFF; un JPEG o un PNG se rechazan; tras la petición no queda ningún fichero nuevo en disco ni en el temporal.
  - Prueba: test automático de permisos y de formatos; de mecanismo: si se abre la vista previa a otro usuario, se guarda el fichero o se conservan los metadatos, falla algún test.

### Límite de subidas
- RF-12: SI una cuenta ya ha hecho 30 subidas contadas, vistas previas incluidas, en la ventana de una hora que empezó con su primera subida contada, ENTONCES EL SISTEMA rechaza la siguiente con un error de límite que indica cuánto falta para que termine la ventana, antes de leer el fichero. Cuando la ventana termina, la siguiente subida abre una ventana nueva. El límite es de la cuenta, no de la dirección de red, y la hora entra como parámetro.
  - Criterio: tras 30 subidas en la ventana, la 31 se rechaza con el tiempo que falta; pasada la hora, la siguiente subida se acepta y abre una ventana nueva; otra cuenta no queda afectada; el rechazo no descodifica la imagen; una subida que falla por un fichero corrupto cuenta; una rechazada por permisos y un borrado no cuentan.
  - Prueba: test automático con reloj inyectado; de mecanismo: si se cuenta el borrado o se comprueba el límite después de leer el fichero, falla algún test.

### Borrado
- RF-13: CUANDO el propietario borra una foto de uno de sus bienes, EL SISTEMA elimina la foto y sus dos versiones y libera su hueco en el límite de 10. SI la foto no existe o no pertenece al bien indicado, ENTONCES responde con el mismo 404 que ante un bien que no puede ver.
  - Criterio: tras borrar, el registro y los dos ficheros ya no existen y se puede subir otra foto con el bien en 10; borrar la misma foto dos veces da 404 la segunda; una foto de otro bien indicada con el identificador de este da 404 y no se borra.
  - Prueba: test automático.

### Fallos
- RF-14: SI el procesado o el guardado falla a mitad (por un error interno o por el almacenamiento), ENTONCES EL SISTEMA responde con un error genérico y no deja ninguna foto a medias; la subida que falla no cuenta como foto para el límite de 10. SI el borrado del registro ya está confirmado y falla el borrado de un fichero, ENTONCES la respuesta es la de un borrado correcto, se registra solo la clase de la excepción y el fichero queda huérfano. Un fichero huérfano es un riesgo aceptado. El error no incluye rutas, el nombre original ni datos del fichero.
  - Criterio: forzando un fallo al guardar la miniatura, el bien conserva las mismas fotos que antes y se puede reintentar la subida; forzando un fallo al borrar un fichero, la respuesta es la de un borrado correcto, la foto ya no existe, el hueco queda libre, el fichero que quede es huérfano y el registro solo contiene la clase de la excepción; ningún error contiene una ruta ni el nombre del fichero subido.
  - Prueba: test automático con fallos forzados; el borrado de huérfanos no se prueba aquí.

## Requisitos no funcionales
- **Orden de las comprobaciones** (se devuelve el primer error): tope del cuerpo, CSRF, autenticación, identificador del bien, permiso sobre el bien o la foto, límite horario (RF-12), límite de 10 fotos (RF-5), lectura del formulario (cuerpo ilegible; después, campo desconocido, campo repetido, más de un fichero, fichero de más de 15 MiB y fichero ausente), formato y dimensiones declaradas (RF-3, RF-4), campos y rectángulo de recorte (RF-8), servicio ocupado (dos descodificaciones en curso) y, por último, la descodificación. El peso y el número de ficheros se conocen al leer el cuerpo, antes de poder mirar el contenido: por eso un fichero de más de 15 MiB que no es una imagen recibe el error de peso y no el de formato. La vista previa (RF-11) sigue el mismo orden, sin el límite de 10 fotos y sin campos de recorte (cualquier campo de texto es un campo desconocido), y con el parámetro de tamaño después del formato y de las dimensiones declaradas y antes del servicio ocupado.
- **Seguridad**: el contenido decide el formato; el nombre original del fichero no se usa para nombrar lo guardado ni se conserva; los nombres guardados no se pueden adivinar ni enumerar; nada de SVG; los límites se comprueban antes de procesar.
- **Privacidad**: ni el nombre original ni los metadatos (en especial el GPS) aparecen en los registros, en los errores ni en la salida; los errores no repiten valores recibidos.
- **Permisos**: ver RF-2 y RF-11. Constitución, punto 5: 404 si no puede verlo, 403 si puede verlo y no modificarlo.
- **Validación de entrada**: el backend valida identificadores, formato, peso, dimensiones y rectángulo. La validación del navegador solo ayuda (constitución, punto 6).
- **Almacenamiento**: en la demo, disco local fuera del código. Las fotos nunca se guardan en la base de datos. El almacenamiento de producción queda fuera.
- **Procesado síncrono**: se hace dentro de la propia petición. El peor caso admitido (15 MiB y 40 megapíxeles) tiene un tiempo de respuesta máximo que fija el plan tras medir. Si ya hay 2 descodificaciones en curso en el proceso, la petición se rechaza con un error de servicio ocupado, antes de descodificar. No se guarda nada y cuenta como subida.
- **Pantalla**: esta spec no tiene pantalla; el editor que envía el rectángulo es de la 021. Por eso no hay requisitos de accesibilidad ni de móvil.

## Casos límite
- Foto exactamente en los límites: 15 MiB, 40 000 000 px, 1600 px de lado largo, décima foto, subida 30 de la hora, recorte de 400 × 300 (RF-3 a RF-5, RF-8, RF-9, RF-12).
- Imagen más pequeña que el tamaño mínimo de recorte: no admite ningún recorte válido y se rechaza (RF-8).
- Imagen con transparencia (PNG, WebP, GIF, TIFF): se aplana entera sobre blanco; la salida no tiene canal alfa.
- GIF o WebP animado, PNG animado y TIFF de varias páginas: solo el primer fotograma o la primera página (RF-3).
- HEIC con varias imágenes, con imágenes auxiliares o con miniatura incrustada: solo la principal.
- Orientación EXIF inválida o repetida: se trata como sin orientación (RF-6).
- Petición sin fichero o con un identificador mal formado: error de entrada. Con campos desconocidos o repetidos en el formulario: error de entrada.
- Subida de la misma imagen dos veces, o reintento tras un corte: dos fotos distintas; no se detectan duplicados.
- Dos subidas simultáneas al límite de 10 fotos (RF-5); un borrado y una subida simultáneos sobre un bien con 10 fotos: la subida se acepta solo si el borrado ya se ha confirmado.
- Dos borrados simultáneos de la misma foto: el primero la borra y el segundo recibe 404 (RF-13).
- Vista previa de una imagen de más de 2048 px de lado largo: se reduce al tamaño pedido y cuenta como una subida (RF-11, RF-12).
- Bien con 10 fotos y fichero corrupto: error de límite de fotos, sin leer el fichero (RF-5).
- Dos peticiones de la misma cuenta a la vez con 1 subida disponible: solo una se acepta, porque el contador está en la base de datos (RF-12).
- Tercera subida simultánea en un proceso con 2 descodificaciones en curso: error de servicio ocupado; sin descodificar, sin guardar, y cuenta como subida.
- El bien pasa a `paused` mientras se sube: la subida sigue siendo del propietario y se acepta.
- Sesión caducada a mitad de la subida: error de falta de autenticación y no se guarda nada.
- Borrar la única foto de un bien activo: se permite; lo que se muestra entonces lo decidirá la spec que muestre las fotos.

## Fuera de alcance
- Mostrar las fotos en tarjetas, detalle y mapa, y cómo se sirven al público.
- Reordenar las fotos, elegir una portada y el texto alternativo.
- El editor de recorte, la pantalla de subida y el flujo de publicar el bien (spec 021, que todavía no tiene carpeta).
- Almacenamiento de producción y servir las imágenes desde otro dominio (despliegue).
- Procesado asíncrono con cola de trabajos.
- Antispam más allá del límite por cuenta y hora (límite de bienes activos, detección de abuso y bloqueos).
- Moderación de contenido y canal de denuncias (DSA).
- Borrado de las fotos al borrar el bien o la cuenta (spec de cuenta y legal).
- Limpieza de ficheros huérfanos: el plan la define como un comando, y su aplicación es posterior.
- Detectar fotos duplicadas, filtros y edición más allá del recorte.
- AVIF y cualquier formato fuera de la lista.

## Riesgos aceptados para la demo (aprobados el 27-11)
El borrado de fotos al borrar bien o cuenta debe resolverse antes de abrir el registro; no se acepta para producción.

- Un fichero huérfano puede quedar en disco si un fallo ocurre entre guardar los ficheros y confirmar el registro, o al borrar. No hay foto a medias; la limpieza será un comando que define el plan.
- La carrera entre procesos en el límite horario (decisión 7).
- Varias cuentas multiplican el límite en la demo (decisión 9).
- Subir y borrar sin tope de almacenamiento (decisión 9).
- Caché de fotos de bienes pausados: la 023 fija Cache-Control (decisión 9).
- Cruzar el borde de una ventana permite hasta 60 subidas en pocos minutos (decisión 7).

## Restricciones de implementación pedidas por el usuario
- **Tope del cuerpo**: se fija en la configuración del servidor, con el valor de 15 MiB más una cabecera pequeña, y no solo en la lógica de la vista.
- **El original no queda en disco**: la configuración de la subida fuerza que todo el fichero se procese en memoria o en un temporal que se borra al terminar; el test de RF-10 lo comprueba leyendo el directorio temporal.
- **Una foto por petición**.

## Reglas para specs posteriores
- **Fotos de un bien `paused`**: solo las ve su propietario; para cualquier otro, 404, igual que el bien (005).
- **Fotos borradas**: dejan de ser accesibles al borrarse; la spec que las sirva debe decidir su caché.
- **Aviso al propietario (021)**: la interfaz avisa de que el contenido de la foto es público (fachadas, números de portal, rótulos) y puede revelar la dirección que la 005 protege.
- **Validación de la respuesta (frontend)**: el frontend valida la forma de la respuesta de la foto antes de usarla (constitución, punto 6).

## Criterios de finalización
- Cada RF tiene su test automático con ficheros fabricados. Los de mecanismo (RF-2, RF-4, RF-9, RF-10, RF-11 y RF-12) se comprueban rompiendo el código a propósito y restaurándolo.
- Comprobación de punta a punta, sin pantalla: una petición real, con sesión, que sube una foto con GPS desde un JPEG y un HEIC reales de móvil, con su rectángulo de recorte, tras pedir la vista previa del HEIC. La salida se descarga y se comprueba sin metadatos, en WebP, con la proporción y el tamaño esperados; después se borra y se comprueba que ya no existe. Los ficheros de prueba con GPS no se versionan.
- La spec 005 deja de tener «fotos sin metadatos» como regla pendiente.
- Los tests y las comprobaciones de calidad del backend, y la comprobación del contrato de la API, en verde.
- Servicio ocupado: test automático con dos descodificaciones simuladas en curso; la tercera petición recibe el error de servicio ocupado sin descodificar. De mecanismo: si se quita el límite, el test falla.

## Dudas abiertas
- [RESUELTA] 1. **Dependencias nuevas.** Convertir imágenes y admitir HEIC, BMP y TIFF exige librerías que hoy no están en el stack. La constitución (punto 1) pide aprobación explícita; el plan debe presentar opciones.
  - Resuelta: las dependencias de imagen y HEIC están aprobadas.
- [RESUELTA] 2. **Rectángulo que no es 4:3 ni 3:4 con una tolerancia de un píxel.** Se rechaza, con una tolerancia de un píxel (RF-8). Las coordenadas son siempre píxeles de la imagen orientada completa y el navegador convierte la escala de la vista previa antes de enviarlas.
  - Decisión (aprobada el 27-11): se rechaza un rectángulo que no sea 4:3 ni 3:4, con tolerancia de un píxel.
- [RESUELTA] 3. **Relleno neutro y transparencia.** Toda la imagen se aplana sobre blanco; la salida no tiene canal alfa.
  - Decisión (aprobada el 27-11): relleno blanco; toda la imagen se aplana sobre blanco (cambio aprobado el 27-11).
- [RESUELTA] 4. **Vista previa y límite horario.** La vista previa cuenta para las 30 subidas. Su lado largo era de 2048 px como máximo y pasa a ser de 1024 o 2048 px según un parámetro del navegador, con 1024 por defecto (RF-11).
  - Decisión (aprobada el 27-11): la vista previa cuenta para las 30 subidas por hora; vista previa de 1024 o 2048 px de lado largo, según el parámetro; por defecto 1024.
- [RESUELTA] 5. **Staff, superusuario y cuentas desactivadas.** El staff y el superusuario no tienen permisos especiales: se tratan como cualquier otro usuario.
  - Decisión (aprobada el 27-11): staff y superusuario sin permisos especiales.
- [RESUELTA] 6. **Orden de las comprobaciones y un solo error.** Se devuelve solo el primer error, en el orden de «Orden de las comprobaciones».
  - Decisión (aprobada el 27-11): se devuelve solo el primer error, en el orden de la spec.
- [RESUELTA] 7. **Ventana del límite horario.** La ventana es fija, de una hora, y empieza con la primera subida contada de la cuenta; el contador está en la base de datos (RF-12). La carrera entre procesos queda como riesgo aceptado para la demo.
  - Decisión (aprobada el 27-11): ventana horaria fija, contador en la base de datos; la carrera entre procesos queda como riesgo aceptado propuesto.
- [RESUELTA] 8. **Límites no fijados.** El lado largo máximo es de 10 000 px y se permiten dos descodificaciones simultáneas por proceso. El tiempo máximo de respuesta lo mide el plan.
  - Decisión (aprobada el 27-11): lado largo máximo de 10 000 px; dos descodificaciones simultáneas por proceso; el tiempo máximo lo mide el plan.
- [RESUELTA] 9. **Riesgos por aceptar o cerrar.** Se aceptan para la demo los riesgos de la sección «Riesgos aceptados para la demo». El borrado de fotos al borrar bien o cuenta se resuelve antes de abrir el registro.
  - Decisión (aprobada el 27-11): riesgos propuestos: varias cuentas en la demo, subir y borrar sin tope de almacenamiento, fotos que quedan al borrar bien o cuenta (spec de cuenta), y caché de fotos de bienes pausados (la 023 fija Cache-Control).
- [RESUELTA] 10. **Ficheros de prueba.** Los tests usan ficheros con GPS sintéticos. El HEIC real de la prueba manual queda fuera del repositorio.
  - Decisión (aprobada el 27-11): ficheros con GPS sintéticos en los tests; el HEIC real de la prueba manual queda fuera del repo.
