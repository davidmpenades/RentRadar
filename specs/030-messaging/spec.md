# Spec 030 — Mensajería entre interesado y propietario
Estado: implementada
Depende de: spec 005 (propietario, estado y visibilidad del bien), spec 009 (sesión y salida), spec 015 (entrada y vuelta a la página de origen), spec 016 (sistema visual y barra superior), spec 023 (ficha del bien), spec 027 (cuentas aprobadas), spec 028 (menú de la cuenta en la barra).
Relacionada con: spec 013 (correo de aviso), spec 014 (cuenta, borrado y revisión legal), spec 021 (adjuntos), spec 011 (despliegue).

## Contexto y objetivo
Hoy una persona que ve un bien en la ficha no tiene forma de ponerse en contacto con su propietario dentro de la aplicación: puede mirar, pero no preguntar. Esta spec entrega la primera comunicación entre personas: una conversación de texto entre quien está interesado en un bien y quien lo ofrece, con bandeja de entrada, avisos de mensajes sin leer y entrega en tiempo real.

Alcance decidido por el responsable: «mensajería». Es la primera funcionalidad con datos personales de terceros dentro de la aplicación (el texto que una persona escribe a otra), con un canal de tiempo real y con límites de uso por cuenta; por eso el reparto de lo que ve cada cual (RF-3) es lo que más importa de la spec.

**Privacidad:** los mensajes solo los leen sus dos participantes. La aplicación no enseña a una parte el correo ni ningún dato de la otra: se muestran por su papel («Propietario» o «Interesado»). `/privacy` explica qué se guarda, quién lo ve y cuánto tiempo (RF-14).

### Hechos de partida (leídos del repositorio el 11-12-2026)
- **No existe ninguna comunicación entre personas** ni ninguna tabla de mensajes. La ficha del bien (`/map/assets/<id>`) es pública y anónima.
- **La cuenta solo tiene correo** (la 004 dejó fuera nombre, teléfono y avatar). Una cuenta pendiente de aprobación (027) está inactiva, no tiene sesión y no puede autenticar; una cuenta desactivada con sesión abierta deja de autenticar.
- **El bien tiene dos estados** (activo y pausado) y la visibilidad pública exige además propietario activo. **El borrado de bienes no existe** (un bien con fotos tampoco se puede borrar): «eliminado» es un estado que hoy no se alcanza y que esta spec solo prevé.
- **Todo el servidor responde por HTTP síncrono**: no existe ningún canal de tiempo real ni ningún servicio de apoyo (caché compartida, cola) en el entorno de desarrollo.
- **La entrada (015) siempre lleva al mapa** y no admite destino de vuelta (lo excluyó a propósito para evitar redirecciones abiertas). RF-1 y RF-3 piden volver a la ficha o a la dirección de mensajería: esta spec cambia solo eso de la 015 (cambio aprobado por el responsable el 11-12-2026): tras iniciar sesión, si la dirección de entrada trae un destino interno válido, se vuelve a él; si no, al destino actual. Destino válido: ruta relativa que empieza por una sola barra, sin esquema, sin host, sin barra invertida y sin caracteres de control; cualquier otro valor se ignora.
- **La barra con sesión** tiene el logo y el botón de avatar con su menú (028). La campana de esta spec se añade a la barra.
- **La maqueta de la interfaz (D7) no está en el repositorio**: el responsable la dio por mensaje, y su descripción está en el plan («Maqueta aprobada»). Esta spec fija la estructura (RF-4, RF-5, RF-7, RF-13) y el aspecto sigue esa descripción con los estilos del repositorio.

## Usuarios
- **Visitante** (sin sesión): no tiene conversaciones; al pulsar «Contactar» se le lleva a entrar y se le devuelve a la ficha.
- **Interesado** (usuario con sesión que contacta por un bien ajeno): abre y escribe en su conversación con el propietario.
- **Propietario** (usuario con sesión dueño del bien): recibe las conversaciones de sus bienes y responde. Nunca abre la conversación: la abre el interesado.
- **Responsable** (personal del sitio): en esta spec es un usuario más; no lee conversaciones ajenas (no hay moderación en esta spec).

## Historias de usuario
- HU-1. Como interesado, quiero pulsar «Contactar» en la ficha de un bien para escribir al propietario sin salir de la aplicación.
- HU-2. Como usuario, quiero que lo que escribo solo lo lean la otra persona y yo.
- HU-3. Como usuario, quiero una bandeja con mis conversaciones ordenadas por la última actividad, para encontrar enseguida la que importa.
- HU-4. Como usuario, quiero ver el historial de una conversación con los días y las horas, para situar cada mensaje.
- HU-5. Como usuario, quiero que se me avise de los mensajes sin leer desde cualquier página, para no tener que mirar la bandeja a ciegas.
- HU-6. Como usuario, quiero recibir los mensajes nuevos sin recargar, también si tengo varias pestañas abiertas.
- HU-7. Como propietario o interesado, quiero seguir hablando de un bien aunque lo hayan pausado, para cerrar lo que hubiera pendiente.
- HU-8. Como usuario, quiero saber qué se guarda de mis mensajes, quién lo ve y cuánto tiempo.

## Definiciones
- **Conversación**: el único hilo entre un interesado y el propietario de un bien. Es única por pareja (bien, interesado): pulsar «Contactar» otra vez la reabre, no crea otra. Un mismo bien tiene tantas conversaciones como interesados.
- **Participantes**: el interesado y el propietario del bien de esa conversación. Nadie más.
- **Mensaje sin leer** (para una persona): un mensaje recibido en una conversación suya que aún no ha abierto desde que llegó. Los mensajes que uno envía nunca cuentan como sin leer para él.
- **Conversación con no leídos**: la que tiene al menos un mensaje sin leer para esa persona. El número de la campana cuenta conversaciones, no mensajes.
- **Bien no disponible**: bien pausado, bien cuyo propietario está inactivo o bien eliminado (hoy inalcanzable). Es lo mismo que «no visible al público» en la 005.
- **Carácter**: punto de código Unicode del texto ya normalizado (RF-2).
- **Texto válido**: el que cumple RF-2 tras normalizarlo.
- **Rechazo del canal**: cierre del canal en tiempo real decidido por el servidor (sin sesión, origen no permitido, cuenta inactiva, sesión terminada o trama del cliente). No es una caída: el cliente no reintenta.

## Requisitos funcionales

### Abrir una conversación
- RF-1: CUANDO una persona con sesión pulsa «Contactar» en la ficha de un bien, EL SISTEMA abre su conversación con el propietario de ese bien, o la reabre si ya existía, y la muestra lista para escribir.
  - Solo el interesado abre: el propietario nunca crea conversaciones. Una conversación recién abierta y sin mensajes no aparece en ninguna bandeja; el propietario la ve desde el primer mensaje (así «Contactar» sin escribir no ensucia su bandeja).
  - SI el bien es del propio usuario, ENTONCES EL SISTEMA no abre nada y se lo dice en castellano; el propietario no puede escribirse a sí mismo.
  - SI quien pulsa no tiene sesión, ENTONCES EL SISTEMA lo lleva a entrar y, tras entrar, lo devuelve a la ficha de ese bien (no abre la conversación solo, hace falta pulsar de nuevo). El destino de vuelta viaja en la dirección de la entrada y solo se acepta si es interno y válido (hecho de la 015); cualquier otro valor se ignora y se va al mapa. Una cuenta recién registrada queda pendiente (027) y no vuelve a ningún sitio.
  - SI el bien no existe, no es visible para el usuario o no está disponible (RF-10) y no hay conversación previa, ENTONCES EL SISTEMA responde igual en los tres casos y no revela cuál es.
  - SI abrir falla (sin conexión, tiempo agotado, error del servidor, sesión caducada o límite de RF-11), ENTONCES EL SISTEMA lo dice en castellano, anunciado, y permite reintentar.
  - Dos pulsaciones a la vez o dos pestañas dan una sola conversación.

### Mensajes
- RF-2: CUANDO un participante envía un mensaje, EL SISTEMA lo guarda como texto plano de 1 a 2000 caracteres y lo muestra en la conversación; nunca se interpreta como HTML ni se enlaza o formatea.
  - Normalización: los finales de línea se unifican en salto de línea y se recortan los espacios y saltos de los extremos; el mensaje se guarda ya normalizado y los saltos del interior se muestran como saltos.
  - SI el mensaje está vacío tras normalizar, no tiene ningún carácter visible (por ejemplo solo U+200B, U+3164 o U+2800), supera los 2000 caracteres o su cuerpo bruto supera un tope fijo, o lleva caracteres prohibidos, ENTONCES EL SISTEMA lo rechaza con el motivo en castellano y no guarda nada. Prohibidos: controles C0 y C1 (salvo el salto de línea), el carácter nulo, sustitutos sueltos, y los de dirección U+061C, U+200E, U+200F, U+202A a U+202E y U+2066 a U+2069. U+200D (emojis compuestos) y las selecciones de variante están permitidos.
  - Cada intento de envío lleva un identificador propio: reintentar el mismo intento tras un fallo de red no crea un segundo mensaje.
  - SI el envío falla (sin conexión, tiempo agotado, error del servidor, sesión caducada o límite de RF-11), ENTONCES EL SISTEMA lo dice en castellano, conserva el texto escrito y permite reintentar; no queda un mensaje a medias.
- RF-3: EL SISTEMA permite leer y escribir una conversación solo a sus dos participantes.
  - SI otra persona con sesión pide una conversación o sus mensajes, ENTONCES EL SISTEMA responde igual que si no existiera (404): la respuesta, con el mismo cuerpo y cabeceras, no revela si la conversación existe. Un visitante recibe el rechazo de falta de sesión sin datos, antes de resolver ningún identificador.
  - Lo mismo vale para leer, marcar como leído y enviar; el identificador de una conversación es opaco y de una sola forma válida; uno mal formado recibe la misma respuesta. La comprobación de participante es previa al límite de RF-11 (un 404 nunca llega a 429).
  - En la interfaz, la dirección de una conversación ajena, inexistente o mal formada enseña lo mismo: «no encontrada». Un visitante que abre la bandeja o una conversación es llevado a entrar y devuelto a esa dirección (como en RF-1).
  - Ningún dato de una conversación sale en una respuesta, un aviso en tiempo real o un mensaje de error a quien no es participante.

### Bandeja y no leídos
- RF-4: CUANDO una persona con sesión abre la bandeja, EL SISTEMA lista sus conversaciones (como interesado y como propietario) ordenadas por el último mensaje, de más reciente a más antiguo, cada una con la miniatura y el título del bien, la otra parte, una vista previa del último mensaje, la hora y los mensajes sin leer.
  - La otra parte se muestra solo por su papel («Propietario» o «Interesado»), sin correo ni otro dato.
  - La vista previa es texto plano recortado a una línea. La hora es la del último mensaje: solo la hora si es de hoy, el día si es más antiguo, en la zona de Europe/Madrid (RF-5).
  - La bandeja solo lista conversaciones con al menos un mensaje. Una conversación sin mensajes solo se ve desde «Contactar» en la ficha. A igualdad de fecha, el orden lo desempata el identificador interno, de forma estable.
  - La bandeja se carga de 30 en 30; las siguientes, a petición hacia atrás, sin repetir ni saltar ninguna aunque lleguen mensajes nuevos. La bandeja sin conversaciones lo dice con un texto, sin tratarlo como un error.
  - La miniatura es la imagen de la categoría del bien si su foto no se puede servir (por ejemplo, un bien pausado).
  - Mientras carga, lo indica y lo anuncia; si falla (sin conexión, error del servidor, sesión caducada o respuesta con una forma inesperada), lo dice en castellano, anunciado, sin datos parciales y con «Reintentar».
- RF-5: CUANDO una persona abre una conversación, EL SISTEMA muestra el historial paginado hacia atrás (los mensajes más recientes a la vista y los anteriores a petición) con un separador por cada día y la hora de cada mensaje, ambos en la zona de Europe/Madrid, sea cual sea la zona del dispositivo.
  - Cada página trae 30 mensajes (máximo 50 si el cliente pide más; más de 50 se rechaza). El orden es el de creación, estable y monótono; ningún mensaje se repite ni se salta al paginar aunque lleguen otros. El cursor de paginación es opaco, vale solo para su conversación y se valida en tipo y tamaño.
  - Cada mensaje lleva un identificador opaco.
  - Al abrir, la vista queda en el último mensaje; cuando llega uno nuevo mientras se lee más arriba, no se tira de la vista hacia abajo y se ofrece volver al final.
  - Mientras carga o si falla, lo dice como en RF-4.
  - Cada conversación muestra el bien (miniatura, título) y su estado (RF-10).
- RF-6: CUANDO una persona abre una conversación y tiene a la vista el último mensaje con la pestaña visible, EL SISTEMA marca como leídos los mensajes que ha recibido hasta el último que se le ha mostrado y actualiza el contador.
  - La marca dice «leído hasta el mensaje X»: un mensaje que llega entre la carga y la marca no queda leído sin haberse visto. Es idempotente y solo cambia los mensajes recibidos por quien la envía; los del otro participante no cambian.
  - Una conversación abierta, visible y con el final a la vista marca también como leídos los mensajes que llegan mientras tanto; si la persona lee más arriba o la pestaña no está visible, no.
  - SI marcar como leído falla, ENTONCES EL SISTEMA no muestra un error al usuario y lo reintenta la siguiente vez que se abre o llega un mensaje.
- RF-7: MIENTRAS hay una sesión abierta, EL SISTEMA muestra en la barra superior una campana con el número de todas sus conversaciones con mensajes sin leer, sin número si no hay ninguna y con «9+» a partir de 10; al pulsarla lleva a la bandeja.
  - La campana mide al menos 44 × 44 px, tiene nombre accesible que dice cuántas conversaciones tienen mensajes sin leer, se maneja con teclado y no tapa el logo ni el menú de la cuenta a ningún ancho desde 375 px.
  - Un cambio del número se anuncia a los lectores de pantalla sin interrumpir lo que se está leyendo.
  - Sin sesión, la barra no cambia. Si el contador no se puede obtener, la campana se muestra sin número y no es un error visible.

### Tiempo real
- RF-8: CUANDO se guarda un mensaje nuevo para una persona o cambia su número de conversaciones sin leer, EL SISTEMA se lo avisa por el canal en tiempo real, solo después de que el cambio esté guardado, y se actualizan sin recargar la conversación abierta, la bandeja y la campana, en todas las pestañas con sesión que esa persona tenga abiertas.
  - El aviso no lleva el contenido del mensaje: solo identifica la conversación y trae el contador; el cliente lo trata como una pista, vuelve a pedir el estado por la vía normal (donde se aplican los permisos de RF-3) y tolera avisos desordenados o repetidos.
  - Los refrescos de lectura que provoca el canal se agrupan (como máximo uno por conversación cada 3 s).
  - El envío de un mensaje no depende del canal: si el canal o su servicio de apoyo están caídos, el mensaje se envía y se guarda igualmente, sin error para quien envía; el destinatario lo verá al abrir o al reconectar (RF-9).
  - El canal solo envía avisos del servidor al cliente.
- RF-9: SI el canal en tiempo real se cae sin que el servidor lo haya rechazado, ENTONCES EL SISTEMA lo indica con un aviso discreto y reintenta conectar con una espera creciente, acotada y con variación aleatoria, sin saturar al servidor; al reconectar, vuelve a pedir por la vía normal la bandeja, el contador y la conversación abierta, y retira el aviso.
  - El aviso no es un error: no tapa la conversación ni el cuadro de escribir y se anuncia sin interrumpir.
  - Mientras el canal está caído, todo lo demás sigue funcionando (leer, escribir, abrir).
  - Pestaña oculta: no reintenta con más frecuencia que visible.
  - SI el servidor rechaza el canal (ver «Rechazo del canal» en las definiciones), ENTONCES EL SISTEMA no reintenta: comprueba la sesión por la vía normal y, si ha caducado, la trata como sesión caducada.

### Estado del bien
- RF-10: SI el bien de una conversación no está disponible (pausado, propietario inactivo o eliminado), ENTONCES EL SISTEMA no permite abrir conversaciones nuevas sobre él, y las existentes siguen funcionando para sus dos participantes mostrando el estado del bien.
  - «Contactar» sobre un bien no disponible reabre la conversación si la persona ya tenía una; si no, responde como un bien inexistente (RF-1). El mensaje «no disponible» no se usa para abrir.
  - El estado se dice con texto, nunca solo con color; un bien activo no lleva etiqueta. El propietario ve «Pausado» si lo pausó él; el interesado ve «No disponible» en cualquiera de los casos, sin saber cuál es (no se revela que el propietario esté inactivo).
  - En una conversación existente el título y la miniatura se siguen mostrando a sus dos participantes, que ya los conocían; no se añade ningún dato del bien que no fuera público.
  - Una conversación de un bien que pasa a pausado después de abrirse se actualiza al volver a pedirla; no se exige tiempo real para esto.

### Límites
- RF-11: SI una persona supera 20 mensajes en un minuto o 10 conversaciones nuevas en un día, ENTONCES EL SISTEMA rechaza lo siguiente con un 429 que dice cuánto esperar, sin guardar nada, y la interfaz lo muestra con un mensaje claro en castellano que conserva el texto escrito.
  - Los límites son por cuenta, no por dirección: dos cuentas desde la misma red no se afectan.
  - El día es una ventana de 24 horas, no el día natural; el minuto, una ventana de 60 segundos.
  - Contar y guardar son una sola operación indivisible: con envíos simultáneos nunca se guardan más del límite.
  - Reabrir una conversación existente no cuenta como conversación nueva ni gasta límite. Un intento rechazado (texto no válido o 429) no gasta límite.
  - Las lecturas y marcar como leído tienen un límite alto por cuenta (120 por minuto), para que no sirvan de martillo; su 429 se trata como un fallo transitorio. El límite de lecturas se comprueba antes de consultar, y un 404 o un 400 no lo consumen.

### Acceso y cuentas sin acceso
- RF-12: SI quien escribe, abre una conversación o conecta al canal no tiene sesión válida, tiene la cuenta pendiente de aprobación o inactiva, o su origen no es uno permitido, ENTONCES EL SISTEMA lo rechaza sin guardar ni crear nada y sin enviar nada por el canal.
  - Una cuenta pendiente no tiene sesión y una desactivada con sesión abierta deja de autenticar (027): ambas reciben el mismo rechazo que quien no tiene sesión. No se revela a una parte si la otra está inactiva.
  - El origen del canal se comprueba contra los hosts permitidos de la aplicación, sin comodines: sin origen, con origen nulo o ajeno, se cierra sin enviar nada.
  - Si el cliente envía cualquier cosa por el canal, el servidor lo cierra.
  - Al terminar una sesión (salida, caducidad o cuenta desactivada), el canal de esa sesión se cierra y no recibe más avisos en un máximo de 60 segundos; la salida en una pestaña cierra solo los canales de esa sesión.
  - Cada cuenta tiene un máximo de conexiones simultáneas (la más antigua cede ante la nueva) y cada dirección, otro; el canal se cierra por inactividad.

### Interfaz
- RF-13: EL SISTEMA muestra la mensajería con diseño desde 375 px de ancho: una sola pantalla a la vez (bandeja o conversación) por debajo de 900 px, y a partir de 900 px dos columnas, con la bandeja de 340 px a la izquierda y la conversación a la derecha; válida también a 667 × 375.
  - Controles de 44 px como mínimo, uso completo con teclado, foco visible y etiquetas accesibles; el cuadro de escribir y el botón de enviar siempre a la vista (a 667 × 375 se comprueba con el área visible reducida, de forma aproximada).
  - En una pantalla, abrir una conversación sustituye la bandeja y «Volver» la recupera; Atrás del navegador hace lo mismo.
  - Sin desplazamiento horizontal a 375 × 667, 667 × 375 y 1280 × 800; un mensaje de 2000 caracteres sin espacios o una palabra muy larga no desborda la burbuja.
  - Intro envía y Mayús+Intro inserta un salto de línea; el botón enviar se desactiva mientras no hay texto válido o se está enviando.
  - El foco al abrir la bandeja o una conversación va a una zona anunciada; al enviar, el foco no se pierde.

### Privacidad
- RF-14: CUANDO una persona abre `/privacy`, EL SISTEMA le explica qué se guarda de los mensajes (el texto, quién lo escribió, a qué conversación y cuándo, y cuándo lo leyó el destinatario), quién lo ve (solo los dos participantes; el personal técnico del sitio podría acceder a la base de datos para mantenerla, sin que haya herramienta de lectura de conversaciones) y cuánto tiempo se conserva: indefinidamente hasta que la 014 habilite el borrado de cuenta, cuyas reglas definirá esa spec.
  - El texto sigue marcado «pendiente de revisión legal del responsable» como el resto de `/privacy`.
  - Los mensajes no se usan para nada más: ni publicidad, ni estadísticas, ni terceros.

## Requisitos no funcionales

### Seguridad y permisos
| Recurso | Visitante | Interesado (con sesión) | Propietario del bien | Otra persona con sesión |
|---|---|---|---|---|
| Abrir conversación | rechazo sin datos (lleva a entrar) | sí, en bienes ajenos y disponibles | no (no puede escribirse a sí mismo) | — |
| Leer y escribir en una conversación | rechazo sin datos | sí, solo en las suyas | sí, solo en las de sus bienes | 404 uniforme |
| Marcar como leído | rechazo sin datos | solo en las suyas | solo en las de sus bienes | 404 uniforme |
| Bandeja y contador | rechazo sin datos | solo los suyos | solo los suyos | — |
| Canal de tiempo real | cierre | solo sus avisos | solo sus avisos | — |

El orden de las comprobaciones es: sesión válida, participante (404), validez de la entrada y, por último, límites (429).

- Cada recurso ajeno tiene un test que intenta acceder a él y espera 404; el 403 no aparece en esta spec (no existe el caso «lo ve pero no lo modifica»: o es participante o no existe).
- El backend valida tipo, rango y tamaño de todo lo que llega (identificadores, texto, cursor de paginación, límite de página); el frontend valida la forma de toda respuesta antes de usarla y trata una respuesta inválida como error inesperado.
- Las respuestas de la mensajería no se guardan en cachés compartidas ni en el navegador tras salir.
- Escrituras con protección CSRF como el resto de la API; el canal en tiempo real no acepta escrituras.
- Los mensajes y las conversaciones no se pueden leer ni editar desde el panel de administración: no se registran en él.
- El cuerpo de las peticiones de mensajería tiene un tope de tamaño propio y pequeño, comprobado antes de leerlo.
- Las claves de conversaciones y mensajes hacia cuentas y bienes protegen contra el borrado en cascada (como el propietario del bien) hasta que la 014 defina el borrado de cuenta.
- El texto de un mensaje no se registra en logs, ni en errores, ni en el contenido de un aviso en tiempo real, ni en una URL.
- Una conversación nunca expone el correo, el identificador interno ni la ubicación exacta; del bien, solo lo que ya es público.

### Privacidad
- Se guardan los mensajes y su estado de lectura, y nada más de ellos; ningún tercero los recibe ni se abren conexiones con terceros para mostrarlos.
- El aviso en tiempo real no es un registro: no se guarda más allá de su entrega.
- La mensajería no cambia ninguna respuesta pública existente.

### Accesibilidad y móvil
- Diseño desde 375 px; controles de 44 px; todo con teclado; foco visible; etiquetas accesibles (constitución, principio 7).
- La bandeja y los mensajes son listas; el último mensaje recibido se anuncia sin robar el foco; la campana y el aviso del canal se anuncian con una región educada (`polite`).
- Contraste: se mide solo si la interfaz trae colores nuevos o pone algo sobre el mapa.

### Rendimiento
- La bandeja, el historial y el contador no hacen una consulta por conversación o por mensaje.
- Una conexión de tiempo real por pestaña; las pestañas ocultas no la mantienen más agresivamente que las visibles.
- Sin sondeo periódico cuando el canal está activo.

## Casos límite
- Dos pestañas del mismo usuario: un mensaje enviado en una aparece en la otra, y leer una conversación en una baja el contador en las dos.
- Dos pestañas pulsando «Contactar» a la vez: una sola conversación.
- Propietario con muchos interesados: una conversación por interesado; se distinguen por la vista previa y la hora, no por un nombre (límite aceptado).
- Un interesado abre una conversación y no escribe nada: el propietario no la ve; ninguna cuenta de mensajes sin leer cambia.
- Un interesado que a la vez es propietario de otros bienes: ve todas sus conversaciones en una sola bandeja.
- La cuenta del propietario se desactiva con una conversación abierta: el interesado puede seguir viendo el historial y escribir; ve «No disponible» y sus mensajes quedan guardados sin revelar el estado del otro (RF-10, RF-12).
- Texto sin ningún carácter visible (solo espacios, U+200B, U+3164 o U+2800), con un sustituto suelto o con el carácter nulo: rechazado (RF-2).
- Un reintento de red tras un tiempo agotado cuyo primer intento sí se guardó: un solo mensaje (RF-2).
- Un mensaje llega entre cargar el historial y marcarlo como leído: queda sin leer (RF-6).
- Cierre del canal por el servidor (sin sesión, origen no permitido): el cliente no entra en bucle de reintentos (RF-9).
- Un cursor de paginación de otra conversación, manipulado o demasiado largo: se rechaza sin datos.
- Mensaje de 2000 caracteres exactos, de 2001, de espacios, solo emojis (cuentan por puntos de código), con el carácter de control de dirección U+202E, con un salto de línea en medio y con etiquetas HTML escritas: se guardan o se rechazan según RF-2 y las etiquetas se ven como texto.
- Doble clic en «Enviar»: se guarda un solo mensaje por pulsación (el botón se desactiva mientras se envía).
- Ráfaga de 21 mensajes en un minuto: el vigésimo primero recibe el 429; pasado el tiempo indicado vuelve a funcionar.
- Un identificador de conversación inexistente, mal formado o de otra persona: misma respuesta (RF-3).
- La sesión caduca con la conversación abierta: el siguiente envío o lectura lo dice como sesión caducada y lleva a entrar; el canal se cierra.
- Origen del canal ajeno (otra web que intenta conectar con las cookies de la persona): se cierra sin enviar nada (RF-8).
- El cliente envía un mensaje por el canal: se cierra la conexión (RF-8).
- Reconexión tras estar caído mucho rato con mensajes llegados mientras tanto: la recarga por la vía normal los trae (RF-9).
- Servidor de avisos no disponible al enviar un mensaje: el mensaje se guarda y el envío no falla (RF-8); el destinatario lo verá al abrir o al reconectar.
- Bien pausado con conversación: sigue; el estado se ve (RF-10).
- Conversación abierta sin mensajes y sin enviar nada: no cuenta como mensaje ni genera no leídos, y no sale en la bandeja de nadie.
- Ráfaga de mensajes de otra persona (hasta el límite de RF-11): los avisos se agrupan y, con una pestaña abierta, la bandeja y la conversación del receptor no reciben 429 de lectura por ello (RF-8, RF-11).
- Lista de 100 conversaciones o más (RF-4), historial de más de una página (RF-5).
- Respuesta con un campo de más, de menos o de otro tipo: se trata como inválida.
- Sesión aún por comprobar al abrir una dirección de mensajería: no se aplica el rechazo ni se muestran datos hasta saber si hay sesión.

## Fuera de alcance
Cerrado por el responsable (11-12-2026):
- Correo de aviso de mensajes nuevos (013).
- Adjuntos de cualquier tipo (021).
- Bloquear a una persona, denunciar, moderación y herramienta de lectura de conversaciones por el personal.
- Borrado de cuenta y de mensajes (014).
- «Visto» (recibos de lectura mostrados al otro), «escribiendo…» y presencia.
- Editar o borrar mensajes.
- Archivar conversaciones.
- Búsqueda dentro de las conversaciones.
- Notificaciones push.
- Detección de teléfonos, direcciones o enlaces en los mensajes.
- Reservas, solicitudes o pagos.
- Nombres, fotos o datos de la otra parte (014).
- Mensajería entre dos personas sin un bien por medio.

## Criterios de finalización
- Los tests de pytest, vitest, `npm run build` y `npx eslint` de los ficheros tocados, en verde; `ruff` del backend en verde; `pip-audit`, `npm audit` y la comprobación de fijado de versiones en verde.
- Cada RF con su test automático o, si es de interfaz, su verificación en navegador registrada en `validation.md`. Los tests se limitan a donde un fallo no se ve en el navegador: permisos (otra persona → 404, con respuesta igual byte a byte), autenticación, origen y expiración del canal, mensajes entrantes por el canal rechazados, límites (también con envíos simultáneos), cuentas no aprobadas, validación del texto, que el aviso no lleve contenido, que ninguna respuesta lleve correo ni identificadores internos, que marcar como leído solo toque lo del destinatario, unicidad de la conversación, estabilidad de la paginación, cabeceras de no caché, número de consultas constante y que el texto no llegue a los registros. Lo que solo es interfaz se verifica en el navegador.
- Verificación en navegador con dos cuentas de prueba en contextos aislados, a 375 × 667, 1280 × 800 y 667 × 375, con capturas, un recorrido solo con teclado y la consola sin errores: «Contactar» desde la ficha, primera conversación y reapertura, envío y recepción en tiempo real entre las dos cuentas, bandeja y no leídos, campana con «9+», historial paginado con separadores por día, canal caído y reconectado, límites (429), bien pausado, `/privacy`, acceso de un tercero a una conversación ajena (404) y salida con el canal abierto.
- Pruebas de mecanismo en los dos RF de seguridad más delicados (RF-3 y RF-8): quitar la comprobación de participante, o quitar la validación del origen del canal, hace fallar algún test.
- Los dos contratos nuevos (la API de mensajería y el canal en tiempo real) se publican: el primero en el contrato de la API y los tipos del cliente; el segundo, en la documentación del plan.

## Decisiones
Tomadas por el responsable (11-12-2026), con la opción elegida y lo que evita.
| Decisión | Elegida | Qué evita |
|---|---|---|
| D1 canal | Solo avisos, de servidor a cliente; el consumidor cierra la conexión si el cliente envía algo; envío y lectura por la API normal | Un segundo camino de escritura sin los permisos, los límites y los tests de la API |
| D2 contenido del aviso | Sin contenido: id de la conversación y contador; el cliente pide lo demás | Duplicar los permisos y filtrar texto por un canal difícil de revisar |
| D3 autenticación del canal | Cookie de sesión y validación del origen contra los hosts permitidos; anónimo, cierre; al salir, se cierran los canales de esa sesión | Secuestro de un canal desde otra web y sesiones cerradas con canales vivos |
| D4 reparto | Un grupo por usuario en Redis, fijado por digest y comprobado por el control de versiones fijadas | Un reparto en memoria que no cruza procesos y una imagen flotante |
| D5 arquitectura | HTTP sigue en WSGI; el canal, en un proceso ASGI aparte; Vite hace proxy de `/ws` | Pasar toda la API a ASGI para una sola función |
| D6 dependencias | Nuevas en los `.in` con lock y hashes; `pip-audit` y `npm audit` en verde | Dependencias sin fijar ni auditar |
| D7 interfaz | La maqueta aprobada por el responsable, con los estilos del repositorio | Un diseño nuevo sin aprobar |
| D8 otra parte | Solo el papel («Propietario» o «Interesado») | Enseñar el correo de una persona a otra |
| D9 mensajes por la API | Marcar como leído es una acción propia, no un efecto de una lectura | Una lectura que cambia datos y se repite por cachés o precargas |
| D10 límites | Contados por cuenta sobre los propios datos de mensajes, en ventanas móviles de 60 s y 24 h, con contar y guardar indivisibles | Contadores en la memoria de un proceso que se reinician y no se reparten, y carreras que los superan |
| D11 origen del canal | Host exacto de los permitidos, sin comodines; sin origen u origen nulo, cierre | Admitir cualquier subdominio con la cookie de sesión |
| D12 sesión y canal | Se revalida al conectar y periódicamente; al salir se cierra el canal de esa sesión | Canales vivos de sesiones caducadas, cerradas o de cuentas desactivadas |
| D13 conversación vacía | No sale en ninguna bandeja hasta el primer mensaje; el interesado la ve desde «Contactar» | Que un clic sin texto ensucie la bandeja del propietario |
| D14 estado del bien | El propietario ve «Pausado»; el interesado, «No disponible»; abrir sobre un bien no disponible sin conversación previa da la respuesta de un bien inexistente | Revelar que un bien existe o que su propietario está inactivo |
| D15 texto | Se guarda recortado, normalizado y con lista cerrada de caracteres prohibidos; cada intento de envío lleva su identificador | Texto invisible, duplicados por reintento y mensajes que rompen la base de datos |
| D16 leído | «Leído hasta el mensaje X», con la pestaña visible y el final a la vista | Marcar como leído un mensaje que no se ha visto |
| D18 vuelta tras entrar | Destino en la dirección de la entrada, validado: ruta relativa de una sola barra, sin esquema, host ni barra invertida; si no vale, se ignora | Una redirección abierta y perder la ficha al entrar |
| D17 tamaño | Se mantiene en 14 RF y una sola spec; el reparto en 030 y 031 se descarta | Dos specs con un canal que no se puede probar sin la mensajería |

## Riesgos aceptados
- Sin nombres, una persona con varios interesados los distingue por el contenido y la hora, no por quién es (014).
- Sin moderación, bloqueo ni denuncia, un mensaje abusivo solo se puede ignorar (spec posterior; imprescindible antes de abrir el registro).
- Sin correo de aviso, una persona que no entra no sabe que tiene mensajes (013).
- «Eliminado» no se alcanza hasta que exista el borrado de bienes; cuando exista, esa spec decidirá qué pasa con las conversaciones (hoy la relación protege el bien).
- Un mensaje enviado a una cuenta que luego se desactiva queda guardado sin entregarse.
- El texto de `/privacy` queda pendiente de revisión legal.
- Las dependencias nuevas (servidor ASGI, canales, cliente de Redis) y el servicio Redis los nombra el plan; D6 los aprueba como grupo y el responsable los revisa en el plan.

- Un interesado puede seguir escribiendo a un propietario inactivo hasta el límite por minuto; los mensajes se acumulan sin entregarse.
- Diez conversaciones al día permiten contactar con diez propietarios distintos al día; sin moderación, hasta que haya bloqueo y denuncia.
- La hora exacta de cada mensaje es un metadato visible para los dos participantes.
- Diferencias residuales de tiempo entre un 404 y otro.
- Los valores de espera de la reconexión, el máximo de conexiones y el tamaño del cuerpo los fija el plan.

## Dudas abiertas
Ninguna.
