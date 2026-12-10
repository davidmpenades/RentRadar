# Spec 028 — Perfil de usuario con sus bienes
Estado: implementada
Depende de: spec 009 (sesión y salida), spec 015 (entrada), spec 016 (sistema visual y barra superior), spec 005 (propietario, estado y privacidad de la ubicación), spec 027 (cuentas aprobadas).
Relacionada con: spec 010 (fotos de los bienes), spec 014 (cuenta, borrado y revisión legal; solo añadirá opciones al menú del avatar que esta spec adelanta), spec 021 (editor de recorte y subida de fotos), spec 023 (servir las fotos y ficha del bien), spec 011 (despliegue).

## Contexto y objetivo
Hoy una persona con sesión no tiene ningún sitio donde ver quién es para la aplicación ni qué bienes tiene: la barra solo ofrece «Salir» y los bienes solo se ven mezclados con los de todos en el mapa y en la lista pública. Esta spec entrega la primera página privada de la aplicación: un perfil al que se llega desde la barra y que muestra la cuenta y la lista de sus bienes.

Alcance decidido por el responsable: «perfil de usuario con sus bienes». Esta primera versión lo toma en su lectura más estrecha: el perfil es **privado** (solo lo ve su dueño) y **de lectura**. El acceso es un **botón de avatar en la barra con un menú** («Mi perfil» y «Salir»), decidido por el responsable: esta spec adelanta el avatar con menú que la hoja de ruta daba a la 014; la 014 solo añadirá opciones al menú. Todo lo que amplíe ese alcance (cambiar datos de la cuenta, borrar la cuenta, crear, editar, pausar o borrar bienes, fotos, perfil público) está en «Fuera de alcance»: el responsable lo dejó fuera en la clarificación (ver «Decisiones»).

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
  - El avatar es un icono genérico de persona, sin texto visible, oculto a los lectores de pantalla; el botón se llama «Menú de la cuenta».
  - El menú se abre con Intro o Espacio sin mover el foco; Tab recorre «Mi perfil» y «Salir»; sacar el foco del menú con Tab también lo cierra.
  - El menú no tiene más opciones en esta spec.
- RF-2: CUANDO una persona con sesión abre el perfil (desde la barra o escribiendo la dirección `/profile`), EL SISTEMA muestra la página con un título de nivel 1 y el email de su cuenta.
  - El email sale de la respuesta de sesión que ya existe, sin cambiar su forma.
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
- `/privacy` no cambia en esta spec (D-5).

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
Cerrado por el responsable en la clarificación (ver «Decisiones»):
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
- La única API nueva es una lectura sin efectos, con sesión, que devuelve solo los bienes de la cuenta; ninguna respuesta existente cambia de forma. Se regenera el contrato publicado y los tipos del cliente.
- Pruebas de mecanismo en los RF de permisos y privacidad (RF-6, RF-7): quitar el filtro por propietario, o añadir un campo de ubicación a la lista, hace fallar algún test.

## Decisiones
Tomadas por el responsable en la clarificación (09-12-2026), con la opción elegida y lo que evita.
| Decisión | Elegida | Qué evita |
|---|---|---|
| D-1 cuenta | Solo ver el email, de lectura | Cambio de contraseña y borrado de cuenta antes de la 013 y la 014 |
| D-2 bienes | Solo listar | Escritura de bienes con las reglas de la 005 y el borrado, que no existe |
| D-3 fotos | Fuera: siguen en la 021 y la 023 | Un editor de recorte y una subida sin ruta que sirva las fotos |
| D-4 ficha de la 023 | La lista no lleva descripción ni enlace | Fijar un contrato que la 023 rehará |
| D-5 `/privacy` | No cambia | Escribir texto legal antes de la 014 |
| D-6 perfil | Privado | Definir qué datos del propietario salen en lo público |
| D-7 barra | Botón de avatar con menú «Mi perfil» y «Salir»; adelanta el avatar con menú de la 014, que solo añadirá opciones | Un enlace suelto que la 014 tendría que rehacer |
| D-8 sin sesión | Se lleva a la entrada | Una pantalla intermedia |
| D-9 ubicación | Ninguna en la lista | Coordenadas en una respuesta privada |
| D-10 avatar | Icono genérico de persona | Guardar el email en el estado de toda la aplicación para sacar una inicial |
| D-11 patrón | Disclosure: botón con `aria-expanded` y lista de opciones; sin `aria-haspopup` | Gestionar el foco a mano con `role="menu"` |
| D-12 textos | Botón «Menú de la cuenta»; opciones «Mi perfil» y «Salir» | Cambiar «Salir», que la aplicación ya usa en sus avisos |

Hecho que sostiene D-7: el botón de 44 × 44 ocupa 44,88 px menos que «Salir» y a 375 px sobran más de 210 px entre el logo y el borde derecho.

## Riesgos aceptados
- El límite de peticiones de la ruta nueva lo fija el plan.
- El personal del sitio ve su perfil como cualquier usuario, sin vista de las cuentas ajenas.
- Tope de 200 bienes sin paginación, el mismo que el de la lista pública.
- Hasta que se sirvan las fotos (023), cada bien se muestra con la imagen de su categoría.
- Los textos de estado y de error se fijan en el plan y se comprueban con capturas.

## Dudas abiertas
Ninguna.
