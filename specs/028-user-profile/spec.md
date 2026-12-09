# Spec 028 — Perfil de usuario con sus bienes
Estado: borrador
Depende de: spec 009 (sesión y salida), spec 015 (entrada), spec 016 (sistema visual y barra superior), spec 005 (propietario, estado y privacidad de la ubicación), spec 027 (cuentas aprobadas).
Relacionada con: spec 010 (fotos de los bienes), spec 014 (cuenta, borrado y revisión legal; solo añadirá opciones al menú del avatar que esta spec adelanta), spec 021 (editor de recorte y subida de fotos), spec 023 (servir las fotos y ficha del bien), spec 011 (despliegue).

## Contexto y objetivo
Hoy una persona con sesión no tiene ningún sitio donde ver quién es para la aplicación ni qué bienes tiene: la barra solo ofrece «Salir» y los bienes solo se ven mezclados con los de todos en el mapa y en la lista pública. Esta spec entrega la primera página privada de la aplicación: un perfil al que se llega desde la barra y que muestra la cuenta y la lista de sus bienes.

Alcance decidido por el responsable: «perfil de usuario con sus bienes». Esta primera versión lo toma en su lectura más estrecha: el perfil es **privado** (solo lo ve su dueño) y **de lectura**. El acceso es un **botón de avatar en la barra con un menú** («Mi perfil» y «Salir»), decidido por el responsable: esta spec adelanta el avatar con menú que la hoja de ruta daba a la 014; la 014 solo añadirá opciones al menú. Todo lo que amplíe ese alcance (cambiar datos de la cuenta, borrar la cuenta, crear, editar, pausar o borrar bienes, fotos, perfil público) está en «Dudas abiertas» y no entra hasta que se decida.

**Privacidad:** la página enseña a la persona sus propios datos (email y bienes) y a nadie más; no añade ningún dato recogido ni ningún tercero. La lista no lleva la ubicación de los bienes, ni la exacta ni la pública.

### Hechos de partida (leídos del repositorio el 09-12-2026)
- **No existe ninguna página privada.** Las rutas son la página de inicio, `/map`, `/login`, `/register`, `/legal` y `/privacy`. Cualquier otra dirección da la página no encontrada.
- **La barra con sesión** tiene solo el logo y el botón «Salir». El cliente de sesión conserva únicamente «con sesión» o «sin sesión»: el email no se guarda en el estado. Medidas en el navegador el 09-12-2026, con sesión (sin desplazamiento horizontal en ninguna):
  - La barra mide 56 px de alto a los tres anchos; el logo, 44 × 44 en (16, 5,5) y «Salir», 88,88 × 44, con 16 px de margen derecho.
  - 375 × 667: «Salir» en x = 270,13 y 210,13 px libres entre el logo y «Salir».
  - 667 × 375: «Salir» en x = 562,13 y 502,13 px libres.
  - 1280 × 800: el logo muestra también el nombre (156,14 × 44), «Salir» en x = 1175,13 y 1002,99 px libres.
  - Un botón de avatar de 44 × 44 ocupa 44,88 px menos que «Salir»: cabe a todos los anchos.
  - Tras una salida fallida y al cerrar su aviso, el foco va hoy a «Salir»; con «Salir» dentro de un menú cerrado, ese destino cambia (casos límite).
- **La sesión** devuelve solo el email de la cuenta (o nada). No hay nombre, teléfono, avatar ni tipo de cuenta (la 004 los dejó fuera).
- **El bien ya tiene todo lo que esta lista muestra**: título, categoría, precio con su unidad, estado (activo o pausado), fecha de creación y propietario. La descripción también está guardada.
- **La API no ofrece nada para el propietario.** Solo existe la lista pública por zona, anónima, que solo devuelve bienes activos y sin estado ni descripción. No hay listado de «mis bienes», ni detalle de un bien, ni escritura de bienes (los servicios de escritura existen pero ninguna ruta los usa). Esta spec necesita un contrato nuevo.
- **No hay selector de bienes por propietario.** Existe una consulta del nivel de acceso de una persona a un bien (propietario, visible o no visible), usada por las rutas de fotos.
- **Las fotos subidas no se sirven** (ninguna ruta las devuelve; lo harán la 021 y la 023). Cada bien se muestra con la imagen de su categoría.
- **El borrado de bienes no existe** y un bien con fotos no se puede borrar (la relación está protegida).
- **Otras specs ya reservan terreno cercano**: la 014 recibe el borrado de cuenta y la privacidad definitiva (el avatar con su menú pasa a esta spec; la 014 solo añadirá opciones); la 021, el editor de recorte y la subida de fotos; la 023, servir las fotos y la ficha del bien. La 009 mandó «menú y perfil» a la 008, que se cerró sin hacerlo. Una «022» solo se nombra una vez, en el plan de la 010, sin carpeta ni alcance definido.

## Usuarios
- **Visitante** (sin sesión): no tiene perfil; se le lleva a entrar.
- **Usuario con sesión** (propietario de sus bienes): ve su perfil y la lista de sus bienes.
- **Responsable** (personal del sitio): en esta spec es un usuario más; no ve el perfil de nadie.

## Historias de usuario
- HU-1. Como usuario con sesión, quiero abrir un menú de mi cuenta desde la barra para llegar a mi perfil o salir desde cualquier página.
- HU-2. Como usuario con sesión, quiero ver con qué email está mi cuenta para saber con cuál he entrado.
- HU-3. Como propietario, quiero ver la lista de mis bienes con su estado para saber cuáles están publicados y cuáles pausados.
- HU-4. Como visitante, quiero que el perfil no me enseñe nada ni lo pida sin sesión, y que me lleve a entrar.

## Requisitos funcionales

### Acceso y cuenta
- RF-1: MIENTRAS hay una sesión abierta, EL SISTEMA muestra en la barra superior, en lugar de «Salir», un botón de avatar que despliega un menú con «Mi perfil» y «Salir», igual a todos los anchos desde 375 px.
  - «Salir» deja de estar suelto en la barra. Sin sesión, la barra no cambia («Entrar» y «Registrarse»).
  - El botón mide al menos 44 × 44 px, tiene nombre accesible, anuncia si el menú está desplegado o plegado, se alcanza con teclado y tiene foco visible; no mueve ni tapa el logo a 375, 667 y 1280 px de ancho.
  - «Mi perfil» lleva al perfil sin recargar la página; «Salir» cierra la sesión como hasta ahora, con su aviso de fallo y su «Reintentar». Cada opción mide al menos 44 px de alto y, al activarla, el menú se cierra.
  - El menú se cierra con Escape (el foco vuelve al botón) y con un clic fuera; abierto, no desborda la pantalla a 375 × 667, 667 × 375 y 1280 × 800 ni queda tapado por el mapa, sus paneles o los avisos.
  - El menú no tiene más opciones en esta spec. El contenido del avatar, el patrón de teclado y los textos están en D-10, D-11 y D-12.
- RF-2: CUANDO una persona con sesión abre el perfil (desde la barra o escribiendo la dirección `/profile`), EL SISTEMA muestra la página con un título de nivel 1 y el email de su cuenta.
  - La dirección con barra final (`/profile/`) redirige a la de sin barra, como las demás.
- RF-3: SI una persona sin sesión abre el perfil, ENTONCES EL SISTEMA no pide ni muestra ningún dato de cuenta ni de bienes y la lleva a la entrada.
  - Sustituye la entrada en el historial: Atrás no vuelve a una página vacía.

### Mis bienes
- RF-4: CUANDO se abre el perfil con sesión, EL SISTEMA muestra los bienes de esa cuenta, activos y pausados, del más reciente al más antiguo, cada uno con título, categoría, precio con su unidad y estado.
  - El estado se dice con texto («Activo» o «Pausado»), nunca solo con color; la categoría se muestra con su imagen, como en la lista pública.
  - Mientras la lista carga, lo indica y lo anuncia; la barra y el título ya se ven.
  - El precio se formatea igual que en la lista pública.
- RF-5: SI la cuenta no tiene ningún bien, ENTONCES EL SISTEMA lo dice con un texto, sin lista vacía y sin tratarlo como un error.
- RF-6: EL SISTEMA devuelve y muestra solo los bienes cuyo propietario es la cuenta de la sesión.
  - El propietario sale de la sesión, nunca de un dato de la petición: no hay forma de pedir los bienes de otra cuenta.
  - Los bienes pausados de otra cuenta, y los activos, no aparecen.
- RF-7: EL SISTEMA no incluye en la lista de bienes del perfil coordenadas (ni la exacta ni la pública), ni el radio de privacidad, ni identificadores internos; solo el identificador opaco del bien y los campos de RF-4.
- RF-8: SI la lista no se puede obtener (sin conexión, tiempo agotado, error del servidor, sesión caducada o respuesta que no tiene la forma esperada), ENTONCES EL SISTEMA lo dice en castellano, anunciado, sin enseñar datos parciales y con una acción «Reintentar».
  - Una sesión caducada se trata como RF-3.
  - La forma de la respuesta se valida antes de usarla; una respuesta inválida se trata como error inesperado.
- RF-9: SI la cuenta tiene más bienes que el tope de la lista, ENTONCES EL SISTEMA muestra los 200 más recientes y avisa de que hay más.
  - El tope es el mismo que el de la lista pública.

## Requisitos no funcionales

### Seguridad y permisos
| Recurso | Visitante | Usuario con sesión | Responsable |
|---|---|---|---|
| Perfil (`/profile`) | lleva a entrar, sin datos | su propio perfil | su propio perfil, como cualquier usuario |
| Lista de bienes del perfil | rechazada sin datos | solo los suyos | solo los suyos |

- La lista no recibe ningún identificador de cuenta: no hay recurso ajeno que direccionar. Un test crea bienes de otra cuenta (activos y pausados) y comprueba que no aparecen (RF-6).
- Una petición sin sesión se rechaza sin datos y sin cambiar la sesión. Una cuenta desactivada con sesión abierta deja de autenticar (027) y recibe el mismo rechazo.
- El backend valida toda entrada como hoy (constitución, principio 6); el frontend valida la forma de toda respuesta antes de usarla (RF-8).
- La respuesta de la lista no se guarda en cachés compartidas ni en el navegador tras salir.

### Privacidad
- Se muestran solo el email de la cuenta y los datos de RF-4, y solo a su dueño.
- Ninguna página nueva guarda nada en el navegador ni abre conexiones con terceros al cargarse.
- `/privacy` no cambia en esta spec salvo lo que se decida en las dudas abiertas (D-5).

### Accesibilidad y móvil
- Diseño desde 375 px; controles de 44 px; todo con teclado; foco visible; sin desplazamiento horizontal a 375 × 667, 667 × 375 y 1280 × 800.
- El menú se maneja entero con teclado (abrir, recorrer, activar y cerrar) y su estado se anuncia (RF-1).
- Un título de nivel 1, una región principal, la lista como lista, y la carga y los errores anunciados (RF-4, RF-8).
- Al llegar al perfil el foco va a la zona de contenido, como en las demás páginas.

### Rendimiento
- Una sola petición de lista al abrir el perfil; no se repite al volver a la misma página sin recargar salvo con «Reintentar».

## Casos límite
- Una salida que falla: el menú ya se ha cerrado al activar «Salir», así que el foco vuelve al botón del avatar (y no a «Salir», que no está visible); lo mismo al cerrar el aviso de fallo (RF-1).
- Menú abierto y cambio de ancho, de página o de sesión (por ejemplo, una salida hecha en otra pestaña): el menú se cierra y no queda abierto sobre otra página.
- Menú abierto sobre el mapa, con el panel de resultados o el aviso de salida delante: el menú queda por encima y no deja pasar el clic a lo que tiene debajo.
- Pulsar «Salir» estando en el perfil: la persona queda sin sesión en una dirección privada (RF-3); no se muestra la lista anterior.
- Atrás tras salir no enseña el perfil anterior (RF-3, RF-8).
- Cuenta con sesión abierta que se desactiva (027): la lista falla como sesión caducada (RF-8).
- Dos pestañas: salir en una y reintentar en la otra da sesión caducada (RF-8).
- Un título de 100 caracteres, con emojis o sin espacios, no desborda la tarjeta a 375 px.
- Cuenta con solo bienes pausados, con solo activos o con ambos: la lista los muestra todos con su estado.
- Cuenta con más de 200 bienes (RF-9).
- Respuesta con un campo de más, de menos o de otro tipo: se trata como inválida (RF-8).
- Respuesta con un precio o una unidad desconocidos: se trata como inválida, no se muestra «NaN» ni un texto vacío (RF-8).
- Sesión aún por comprobar al abrir el perfil (carga directa de la dirección): no se aplica el rechazo de RF-3 ni se muestran datos hasta saber si hay sesión.

## Fuera de alcance
Mientras no se decida otra cosa en «Dudas abiertas»:
- Crear, editar, pausar, activar o borrar bienes.
- Fotos de los bienes: subir, recortar, borrar o mostrar (021, 023).
- Cambiar el email o la contraseña, borrar la cuenta o descargar los datos (013, 014).
- Perfil público de un anunciante o enlace a él desde los bienes.
- Más opciones en el menú del avatar (014 y siguientes), foto de avatar (021), nombre, teléfono y datos de contacto (014).
- Ficha o detalle de un bien, descripción y ubicación en la lista (023).
- Solicitudes, reservas, mensajes y valoraciones.
- Textos legales definitivos y revisión legal (014).

## Criterios de finalización
- Los tests de pytest, vitest, `npm run build` y `npx eslint` de los ficheros tocados, en verde; `ruff` del backend en verde.
- Cada RF con su test automático o, si es de interfaz, su verificación en navegador registrada en `validation.md`.
- Verificación con Chrome DevTools a 375 × 667, 667 × 375 y 1280 × 800, con capturas, un recorrido solo con teclado y la consola sin errores: barra con sesión, menú cerrado y abierto, salida desde el menú, perfil con bienes, perfil sin bienes, error con «Reintentar», rechazo sin sesión y salida desde el perfil. El contraste solo se mide si la spec trae colores nuevos.
- Una petición real de punta a punta desde el navegador con una cuenta aprobada que tenga bienes activos y pausados, y otra sin bienes.
- El contrato nuevo de la API se aprueba con el responsable antes de tocarlo; se regenera el contrato publicado y los tipos del cliente.
- Pruebas de mecanismo en los RF de permisos y privacidad (RF-6, RF-7): quitar el filtro por propietario, o añadir un campo de ubicación a la lista, hace fallar algún test.

## Dudas abiertas
- [NECESITA ACLARACIÓN] D-1. Cuenta: qué muestra el perfil y qué deja hacer. Hoy solo el email, de lectura. ¿Cambiar la contraseña? ¿Borrar la cuenta? ¿Descargar los datos? (RF-2; 013 y 014.)
- [NECESITA ACLARACIÓN] D-2. Bienes: de las operaciones listar, crear, editar, pausar o activar y borrar, ¿cuáles entran? Hoy solo listar (RF-4). Crear y editar arrastran las reglas de la 005 (aviso de que título y descripción son públicos, explicación del radio, ubicación bloqueada con el bien activo) y superarían el tope de 15 RF.
- [NECESITA ACLARACIÓN] D-3. Fotos: ¿entran en esta spec, o se quedan en la 021 y la 023? Hoy no hay nada en el frontend para subirlas ni ninguna ruta que las sirva.
- [NECESITA ACLARACIÓN] D-4. Ficha de la 023: el modelo ya guarda precio y descripción; lo que falta es que la API los exponga al público y al propietario. ¿La lista del perfil incluye la descripción o algún enlace al bien?
- [NECESITA ACLARACIÓN] D-5. `/privacy`: ¿cambia algo con esta spec? Hoy sus secciones de datos y derechos dicen «Pendiente del responsable.», un texto visible que nombra al responsable y no cumple la regla de textos impersonales de la interfaz (arreglarlo toca ficheros fuera de esta spec).
- [NECESITA ACLARACIÓN] D-6. Perfil privado o público: ¿hay un perfil que otras personas vean (anunciante, sus bienes activos)? Esta spec lo da por privado.
- D-7 (decidida por el responsable). Barra: con sesión, un botón de avatar que despliega un menú con «Mi perfil» y «Salir»; «Salir» deja de estar suelto; igual a todos los anchos; sin sesión, la barra no cambia; más opciones del menú, fuera de esta spec (RF-1). Adelanta el avatar con menú que la hoja de ruta daba a la 014, que solo añadirá opciones. Hecho que lo permite: el botón de 44 × 44 ocupa 44,88 px menos que «Salir» y a 375 px sobran más de 210 px entre el logo y el borde derecho.
- [NECESITA ACLARACIÓN] D-8. Sin sesión, ¿se lleva a `/login` (RF-3) o se muestra un aviso con enlace a entrar?
- [NECESITA ACLARACIÓN] D-9. Ubicación en la lista del propietario: la 005 le permite ver su ubicación exacta; ¿se muestra algo de ella en la lista (RF-7 dice que no)?
- [NECESITA ACLARACIÓN] D-10. Contenido del avatar (sin fotos: la subida es de la 021). A) Icono genérico de persona.  B) Inicial del email en mayúscula, dentro de un círculo.  C) Inicial sobre un color distinto por cuenta.
  - A no depende de ningún dato, no tiene casos límite y no añade colores. B dice de un vistazo con qué cuenta se ha entrado, pero el cliente no guarda el email (hoy solo «con sesión» o «sin sesión»): habría que conservarlo en el estado de sesión de toda la aplicación, ampliar lo que valida el cliente de la sesión y resolver los casos de la inicial (emails que empiezan por un dígito o un símbolo, letras fuera del alfabeto latino, caracteres de varios puntos de código). C suma además colores nuevos que medir (contraste).
  - Recomiendo A. La inicial puede llegar después sin cambiar el menú.
- [NECESITA ACLARACIÓN] D-11. Patrón del menú. A) Disclosure: un botón con `aria-expanded` que muestra una lista de enlaces y botones; Tab recorre las opciones, Escape cierra y devuelve el foco al botón, el clic fuera cierra.  B) `role="menu"` con `menuitem` y flechas.
  - A usa los controles nativos y el teclado habitual, y es el patrón que la guía de prácticas de WAI-ARIA recomienda para un menú de navegación; «Mi perfil» es un enlace y «Salir» un botón, y ambos conservan su significado. B pide gestionar el foco a mano (una sola parada de Tab, flechas, Inicio y Fin, búsqueda por letra), no admite bien un enlace como opción y es un patrón pensado para menús de aplicación, no de navegación.
  - Recomiendo A, con estos comportamientos a fijar: se abre con Intro o Espacio sin mover el foco; Tab recorre «Mi perfil» y «Salir»; Escape cierra y devuelve el foco al botón; un clic fuera cierra; sacar el foco del menú con Tab también cierra; activar una opción cierra. Sin `aria-haspopup`, que prometería un `role="menu"`.
- [NECESITA ACLARACIÓN] D-12. Nombre accesible del botón y textos del menú. A) Botón «Menú de la cuenta»; opciones «Mi perfil» y «Salir».  B) Botón «Cuenta»; opciones «Perfil» y «Cerrar sesión».  C) Botón con el email, «Cuenta de {email}».
  - A dice qué abre y qué es, y conserva «Salir», que es la palabra que la aplicación ya usa en el aviso y en los textos de la sesión («Has salido»). B cambia ese texto y obligaría a revisar los avisos. C necesita el email en el estado (D-10, opción B), es largo y se leería entero cada vez.
  - Recomiendo A. El nombre accesible va en el propio botón (el icono no lleva texto visible) y el icono se oculta a los lectores de pantalla.
