# Spec 027 — Registro con aprobación, páginas legales y entrada con el aspecto de la página de inicio
Estado: implementada
Depende de: spec 009 (registro, sesión y salida: cambian RF-1, RF-4, RF-10 y RF-13), spec 015 (entrada), spec 024 (página de inicio, pie y D-23, que traslada aquí las páginas legales y los créditos de las fotos; esta spec modifica sus D-2, D-5 y D-9), spec 016 (sistema visual).
Relacionada con: spec 011 (despliegue: dominio, DNS, SPF, DKIM, exposición del panel de administración y prueba real del correo), spec 013 (correo y restablecer contraseña), spec 014 (cuenta, borrado y revisión legal).

## Contexto y objetivo
RentRadar se publica primero como demostración y hoy solo entra quien recibe una cuenta de ejemplo que se pide por LinkedIn. El responsable quiere abrir el registro a cualquiera sin perder el control de quién entra: quien se registra queda pendiente y solo entra cuando el responsable lo aprueba. Para que el responsable se entere, hace falta un aviso por correo. Y antes de abrir el registro tiene que existir lo que la 024 dejó fuera (D-23): aviso legal, privacidad y créditos de las fotos, con sus enlaces en el pie.

Esta spec cubre cuatro cosas, decididas por el responsable:
1. Registro abierto con aprobación manual en el panel de administración de Django.
2. Aviso por correo, preparado para Resend (en esta spec no se envía ningún correo real).
3. `/legal` y `/privacy`, la sección «Créditos de las fotos» generada de la anotación de las fotos (por cortesía) y los enlaces del pie.
4. La entrada y el registro con el aspecto de la página de inicio desde 900 px de ancho (la rejilla de 8 fotos detrás de la caja, D-1), una línea bajo el botón de crear cuenta que enlaza a la privacidad y la página de inicio que ofrece crear una cuenta en lugar de pedirla por LinkedIn.

**Privacidad:** el email de quien se registra sale de la API propia hacia un tercero (el servicio de correo) cuando el aviso lo incluye; la política de privacidad lo dice (RF-8). El texto legal y el de privacidad no los inventa esta spec: donde falta, queda «pendiente del responsable». **El registro no se abre al público hasta que el responsable rellene la identidad y el contacto del titular** (condición para la 011).

### Hechos de partida (leídos del repositorio el 09-12-2026; las medidas, tomadas en el navegador el mismo día sin sesión)
- **El panel de administración de Django no está activado.** La aplicación del administrador, la de mensajes y la de ficheros estáticos no están instaladas; no hay configuración de plantillas ni el middleware de mensajes, y no hay ninguna dirección del panel. Activarlo es parte de esta spec. El usuario no tiene nombre de usuario (se identifica por email), así que el administrador de usuarios por defecto no sirve tal cual. `docs/security.md` pide que el panel «no esté expuesto a internet» (decisión de despliegue de la 011).
- **Hoy el registro abre sesión** (009, RF-1, RF-4, RF-10 y RF-13): la respuesta es 201 con la sesión abierta y el cliente lleva al mapa con la barra en «Salir». Esta spec cambia ese contrato.
- **La entrada no distingue la causa del fallo.** Con email desconocido, contraseña errónea o cuenta desactivada, la respuesta es la misma y se calcula un solo hash (015; `docs/architecture.md`). Una sesión abierta de una cuenta que se desactiva deja de autenticar.
- **Alta de cuentas.** Todas las altas pasan por un servicio; la demostración y las cuentas de prueba se crean por otra vía que no es el registro y deben seguir entrando.
- **No hay configuración de correo.** Ni servidor, ni remitente, ni destinatario.
- **Resend.** Sin dominio verificado, solo entrega al correo de la cuenta de Resend. Para escribir a otras personas hace falta verificar el dominio (la 011 prevé SPF, DKIM y DMARC de `rentradar.es`). Se puede enviar por su servidor SMTP con el soporte de correo que Django ya trae, sin dependencias nuevas.
- **Pie.** Solo está en la página de inicio, con la línea «Obra derivada de NGMEP CC-BY 4.0 ign.es» y sin enlaces. `/legal` y `/privacy` dan hoy la página no encontrada.
- **Anotación de las fotos.** Ocho fotos del collage, con autor, página y licencia cada una: seis de Unsplash y dos de Pexels.
- **Navegación sin recarga.** La barra y la página de inicio tienen cada una su copia; los enlaces «¿No tienes cuenta? Regístrate» y «¿Ya tienes cuenta? Entra» de los formularios recargan la página (deuda de la 015). Los enlaces del pie serían el tercer uso (024, D-P14).
- **Página de inicio.** Su tercer párrafo pregunta «¿Quieres entrar con una cuenta de demostración?» y ofrece «Pídela por LinkedIn», con el destino en una constante del frontend que solo usa ese botón (024, D-2, D-5 y D-9).
- **Entrada y registro hoy.** Una caja blanca de 384 px de ancho como máximo (24 rem) centrada sobre fondo liso, sin collage ni explicación. Medidas sin sesión (rectángulo de la caja; el contenido de la zona no desborda salvo donde se indica):
  - 375 × 667: la caja de la entrada mide 343 × 438 en (16, 88) y la del registro 343 × 466 en (16, 88); la zona de contenido mide 375 × 611 desde y = 56 y no se desplaza.
  - 667 × 375: la caja de la entrada mide 384 × 438 y la del registro 384 × 466, ambas en (134, 120); la zona mide 667 × 319 y se desplaza (contenido de 566 y 594 px).
  - 1280 × 800: la caja de la entrada mide 384 × 438 y la del registro 384 × 466, ambas en (448, 120); la zona mide 1280 × 744 y no se desplaza.
- **Página de inicio, collage.** A 375 × 667 el collage es una franja de 360 × 120 en (0, 56) (el ancho de 360 es el del contenido con la barra de desplazamiento de 15 px), seguida de la caja del formulario de 360 × 448; la página mide 1060 px de alto en una zona de 611. A 667 × 375 el collage mide 652 × 120 y la página 940 px de alto en una zona de 319. A 1280 × 800 el collage es la rejilla de 1265 × 570 en (0, 56), con la caja del formulario de 640 × 474 en (312,5, 104); la página mide 974 px de alto en una zona de 744.

## Usuarios
- **Visitante** (sin sesión): puede registrarse, intentar entrar y leer las páginas legales.
- **Persona pendiente**: tiene cuenta pero no puede entrar hasta que se apruebe.
- **Usuario aprobado**: entra como hoy.
- **Responsable** (personal del sitio con permiso): aprueba o retira la aprobación en el panel de administración y recibe el aviso por correo.

## Historias de usuario
- HU-1. Como visitante, quiero registrarme y saber que mi cuenta espera aprobación para no creer que he fallado.
- HU-2. Como persona pendiente, quiero que al intentar entrar me diga que mi cuenta espera aprobación para saber que no es un error de contraseña.
- HU-3. Como responsable, quiero aprobar cuentas desde el panel de administración para decidir quién entra.
- HU-4. Como responsable, quiero un correo cuando alguien se registra para enterarme sin mirar el panel.
- HU-5. Como visitante, quiero leer el aviso legal, la privacidad y los créditos de las fotos para saber quién está detrás y qué se hace con mis datos.
- HU-6. Como visitante, quiero que la entrada y el registro se vean como la página de inicio para sentir que es la misma aplicación.
- HU-7. Como visitante de la página de inicio, quiero poder crear una cuenta desde ella para no tener que pedirla por otro canal.

## Definiciones
- **Cuenta pendiente**: cuenta creada por el registro y aún no aprobada. No puede abrir sesión. Se representa como una cuenta inactiva (D-8): el sistema no distingue «pendiente» de «desactivada por el responsable».
- **Aprobar**: acción del responsable en el panel que permite entrar a una cuenta. Retirar la aprobación hace lo contrario.
- **Panel de administración**: el administrador de Django, solo para el personal con permiso.
- **Aviso**: el correo que el sistema prepara para el responsable al crearse una cuenta pendiente.

## Requisitos funcionales

### Registro con aprobación
- RF-1: CUANDO un visitante envía un registro válido, EL SISTEMA crea la cuenta como pendiente, no abre sesión ni cambia la que hubiera y responde que la cuenta espera aprobación.
  - Las reglas de email y contraseña de la 004 y la 009 (RF-2, RF-3, RF-7 y RF-8) no cambian: los registros inválidos se rechazan como hoy.
  - Las cuentas creadas por otras vías (demostración, cuentas de prueba, superusuario) siguen entrando.
  - Una persona que se registra no puede darse permisos ni aprobarse enviando campos extra.
  - Cambia el contrato publicado de la API: se hace con aprobación del responsable y se regenera el contrato y los tipos del cliente.
- RF-2: CUANDO el registro devuelve que la cuenta espera aprobación, EL SISTEMA lo dice en la pantalla de registro, en castellano y anunciado, sin llevar al mapa, con la barra en «Entrar» y «Registrarse», y sin dejar el formulario listo para reenviar.
  - Borrador del texto, a aprobar con la maqueta: «Cuenta creada. Está pendiente de aprobación: cuando se apruebe podrás entrar.»
  - Bajo el botón «Crear cuenta», el formulario lleva una línea con un enlace a `/privacy`, sin casilla de aceptación: crear la cuenta no exige marcar nada ni el enlace bloquea el envío. Borrador del texto: «Consulta cómo tratamos tus datos en la política de privacidad.»
  - La línea se alcanza con teclado, el enlace mide al menos 44 px de alto y tiene foco visible; navega sin recarga (RF-12).
- RF-3: SI alguien intenta entrar con una cuenta inactiva y su contraseña correcta, ENTONCES EL SISTEMA no abre sesión y le dice que su cuenta espera aprobación; con una contraseña incorrecta o un email desconocido, la respuesta es idéntica a la de hoy.
  - La respuesta a una contraseña incorrecta de una cuenta inactiva es indistinguible de la de un email que no existe: mismo código, mismo cuerpo, mismo tiempo de espera y un solo cálculo de hash.
  - El aviso de espera no cuenta como fallo para el límite de intentos, pero la comprobación de la contraseña sí respeta el límite existente (009 y 015).
  - Con el par de IP y email bloqueado, se rechaza sin comprobar la contraseña, como hoy.
  - El texto vale para una cuenta pendiente y para una desactivada por el responsable (D-8). Borrador: «Tu cuenta aún no está activada. Cuando se apruebe, podrás entrar.»
- RF-4: CUANDO el responsable aprueba una cuenta pendiente en el panel de administración, EL SISTEMA permite entrar a esa cuenta desde ese momento. SI el responsable retira la aprobación, ENTONCES EL SISTEMA impide entrar a esa cuenta y su sesión abierta deja de valer.
  - Solo el personal con permiso abre el panel: un visitante o una cuenta que no es personal es enviado a la entrada del panel y no ve nada de él, el personal sin ningún permiso sobre usuarios recibe el acceso denegado (403) en la lista, y el personal con solo permiso de ver ve la lista sin la acción «Aprobar».
  - El panel se sirve desde una dirección que no es la de por defecto, activado en los tres entornos y sin exigir variables nuevas en el entorno actual del stack.
  - El administrador de usuarios identifica por email, muestra qué cuentas están pendientes y ofrece la acción «Aprobar», que se puede aplicar a varias cuentas a la vez.

### Aviso por correo
- RF-5: CUANDO se crea una cuenta pendiente, EL SISTEMA prepara un aviso por correo solo para el responsable, con el email de la cuenta nueva y sin la contraseña.
  - Por defecto el correo sale por el backend de consola de Django. Solo si están definidas las variables de entorno del servidor SMTP de Resend, sale por él. Sin dependencias nuevas.
  - En esta spec no se envía ningún correo real ni se añaden variables al entorno del stack; la prueba real con Resend pasa a la 011 y queda como límite. La clave de Resend nunca está en el repositorio.
  - El envío tiene un tiempo máximo y no retrasa la respuesta del registro más de ese tiempo.
  - Al responsable es al único que se avisa, y solo al crearse la cuenta; no se avisa a la persona ni al aprobarla.
- RF-6: SI el aviso no se puede enviar (servidor SMTP caído, clave inválida, tiempo agotado, dominio sin verificar), ENTONCES EL SISTEMA crea igualmente la cuenta pendiente, responde al registro como si el aviso hubiera salido y deja constancia del fallo sin el email ni la contraseña.

### Páginas legales
- RF-7: CUANDO un visitante abre `/legal`, EL SISTEMA muestra el aviso legal, la sección «Fuentes de datos» y, al final, la sección «Créditos de las fotos», generada de las anotaciones de las fotos del collage y de las de demostración (011, RF-6).
  - «Fuentes de datos» dice: «Los municipios proceden del Nomenclátor Geográfico de Municipios y Entidades de Población (NGMEP) del Instituto Geográfico Nacional. Obra derivada de NGMEP CC-BY 4.0 ign.es.»
  - La identidad y el contacto del titular y el texto del aviso legal están «pendiente del responsable»: ningún texto inventado.
  - Cada entrada de la anotación aparece una vez, con el autor como enlace a la página de la foto y la licencia entre paréntesis. El texto de presentación, por cortesía y sin decir que sea obligatorio (024, D-22): «Las fotos del fondo de la página de inicio son de estas personas. Se citan por cortesía.»
  - Lo que viene de la anotación y del texto se pinta como texto, nunca como marcado.
  - Una foto nueva solo exige añadir su entrada a la anotación: la sección no se edita a mano.
- RF-8: CUANDO un visitante abre `/privacy`, EL SISTEMA muestra la política de privacidad, sin la sección de créditos de las fotos.
  - La identidad y el contacto del titular, el canal para ejercer derechos y el resto del texto están «pendiente del responsable». Esta spec no cita artículos de ninguna norma.
  - Nombra los terceros que reciben algún dato, cada uno con su momento: el servidor de teselas del mapa, al abrir el mapa; Unsplash, Pexels, Pixabay, Wikimedia Commons, StockSnap y Creative Commons, al pulsar el crédito de una foto o el enlace de su licencia; y el servicio de correo (Resend), por el aviso que lleva el email de quien se registra. LinkedIn no figura: la página de inicio deja de enlazarlo (RF-10).
- RF-9: EL SISTEMA muestra en el pie de la página de inicio los enlaces «Aviso legal» y «Privacidad», que llevan a `/legal` y `/privacy` sin recargar la página.
  - Los enlaces se alcanzan con teclado, miden al menos 44 px de alto y tienen foco visible.
  - El pie sigue fuera de la región principal y es la región de información de la página.
  - El pie sale solo en la página de inicio: no aparece en `/legal`, `/privacy`, la entrada, el registro, el mapa ni la página no encontrada.

### Página de inicio, entrada y registro
- RF-10: EL SISTEMA ofrece en la página de inicio, en el lugar del botón «Pídela por LinkedIn», un botón «Crea una cuenta» que lleva a `/register` sin recargar la página.
  - Desaparecen el enlace a LinkedIn y la constante del destino de contacto, que queda sin uso.
  - Se reescribe el texto de «cuentas de ejemplo» de la explicación: los bienes siguen siendo de ejemplo, pero las cuentas ya no se piden por otro canal. La 024 cambia en sus D-2, D-5 y D-9.
  - Texto nuevo (borrador del asistente, que el responsable revisa al cerrar la spec):
    - primer párrafo: «RentRadar es una demostración de una plataforma de alquiler de bienes entre particulares y profesionales. Los bienes son de ejemplo: aquí no se alquila, no se paga ni se contacta con nadie.»;
    - el segundo párrafo no cambia;
    - tercer párrafo: «¿Quieres entrar con una cuenta? Crea la tuya: podrás entrar cuando se apruebe.»;
    - botón: «Crea una cuenta».
  - La página sigue sin colores nuevos y sin conexiones con terceros.
- RF-11: MIENTRAS el ancho de la ventana es de 900 px o más, EL SISTEMA muestra la rejilla de 8 fotos de la página de inicio detrás de la caja del formulario de la entrada y del registro, y la caja conserva su posición y su tamaño; por debajo de 900 px no muestra fotos, como hoy.
  - Sin explicación de la demostración ni otros textos nuevos en la entrada y el registro: solo las fotos.
  - La caja sigue blanca y opaca, y ningún texto va directamente sobre una foto.
  - A 1280 × 800 la caja de la entrada mide 384 × 438 en (448, 120), como antes de las fotos; la del registro empieza en (448, 120), mide 384 de ancho y su alto es el de antes (466) más el de la línea de privacidad de RF-2 (medidas de «Hechos de partida»).
  - Por debajo de 900 px el navegador no pide ninguna de las fotos (024, RF-12).
  - Los colores, tipografías y botones son los ya existentes.
  - A 375 × 667 y 1280 × 800 la caja del formulario se ve entera sin desplazar; a 667 × 375 se ve entera desplazando solo en vertical (no cabe, medida del informe de maqueta); sin desplazamiento horizontal en ninguno. El formulario conserva sus controles de 44 px, su foco y sus etiquetas.
  - Las fotos siguen sin abrir conexiones con terceros y, si una no carga, queda el fondo sólido sin icono roto.
- RF-12: EL SISTEMA enlaza entre la entrada, el registro, la página de inicio y las páginas legales sin recargar la página y con una sola pieza de navegación compartida, usada por la barra, la página de inicio, el pie, los enlaces entre los dos formularios y el enlace a la privacidad del registro.
  - Saldan la deuda de la 015: «¿No tienes cuenta? Regístrate» y «¿Ya tienes cuenta? Entra» dejan de recargar.
  - Un clic con modificador (otra pestaña) o un botón que no sea el principal sigue el comportamiento normal del navegador.

## Requisitos no funcionales

### Seguridad y permisos
| Recurso | Visitante | Usuario aprobado | Persona pendiente | Responsable |
|---|---|---|---|---|
| Registrarse | puede | puede (su sesión no cambia) | no tiene sesión | puede |
| Entrar | puede (cuenta aprobada) | puede | rechazado con aviso de espera solo con la contraseña correcta | puede |
| Aprobar o retirar | no | no | no | sí, en el panel |
| Panel de administración | sin acceso (a la entrada del panel) | sin acceso (a la entrada del panel) | sin acceso (a la entrada del panel) | sí |
| `/legal` y `/privacy` | puede | puede | puede | puede |

- La respuesta a una contraseña incorrecta no revela si el email existe ni si está inactivo (RF-3), con una prueba de mecanismo.
- El panel exige una cuenta con permiso y pasa por CSRF y sesión como el resto. Una dirección distinta de la de por defecto no es una protección, solo reduce el ruido; cómo se expone y se protege en producción lo decide la 011.
- El backend valida toda entrada como hoy (constitución, principio 6); el frontend valida la forma de toda respuesta antes de usarla, incluida la nueva respuesta del registro y de la entrada.
- Los secretos del servicio de correo van solo en variables de entorno; ninguna clave en el repositorio.

### Privacidad
- El aviso lleva el mínimo de datos (RF-5) y ningún dato se envía al servicio de correo salvo lo que el aviso dice.
- El registro del fallo del aviso no incluye email ni contraseña (RF-6).
- `/privacy` nombra todos los terceros que reciben datos (RF-8).
- Ninguna página nueva guarda nada en el navegador ni abre conexiones con terceros al cargarse.

### Accesibilidad y móvil
- Diseño desde 375 px; controles de 44 px; todo con teclado; foco visible; el aviso de cuenta pendiente se anuncia (RF-2, RF-3).
- Las páginas legales tienen un título de nivel 1, secciones con títulos y una región principal.

### Rendimiento
- El envío del aviso no bloquea el registro más allá del tiempo máximo (RF-5). Una cola de trabajos queda fuera de alcance.

## Casos límite
- Registro con el email de una cuenta pendiente: `email_taken`, como hoy (no distingue pendiente de aprobada; la enumeración por el registro ya existe y la acepta la 009).
- Registro con una sesión de otra cuenta abierta: la sesión no cambia (RF-1), a diferencia de hoy.
- Dos registros simultáneos con el mismo email: uno crea la cuenta pendiente y el otro recibe `email_taken`; el aviso se prepara una sola vez.
- Entrada de una cuenta inactiva con el par bloqueado por intentos: se rechaza sin comprobar la contraseña (RF-3).
- Retirar la aprobación a una cuenta con sesión abierta: la sesión deja de valer en la siguiente petición (RF-4).
- Personal con solo permiso de ver que fuerza un POST de la acción «Aprobar»: la lista se pinta sin ejecutar nada (200), sin ofrecer la acción, y ninguna cuenta cambia; el 403 queda para el personal sin ningún permiso sobre usuarios (RF-4).
- Un anónimo o una cuenta que no es personal pide el panel: es enviado a su entrada, sin ver nada de él (RF-4).
- La dirección por defecto del panel no existe: da la página no encontrada (RF-4).
- Responsable que aprueba y retira a la vez desde dos pestañas: gana la última escritura.
- Servidor SMTP caído o con tiempo agotado: RF-6.
- Remitente sin dominio verificado: el servidor de Resend solo entrega a la cuenta de Resend; el fallo con otros destinatarios entra en RF-6.
- Una foto con autor que contiene marcado (`<b>`): se pinta como texto (RF-7).
- `/legal/` y `/privacy/`: siguen el comportamiento de rutas de la 024 (la forma con barra final se normaliza); `/LEGAL`, `/Privacy` y similares dan la página no encontrada.
- Abrir la entrada o el registro con la sesión ya iniciada: lleva al mapa como hoy.
- Recargar la pantalla de registro tras ver «pendiente de aprobación»: vuelve el formulario vacío; no se recuerda nada.
- Seguir el enlace de privacidad del registro: con un clic normal se navega sin recargar y el formulario vuelve vacío con Atrás (no se recuerda lo escrito); con un modificador se abre en otra pestaña y el formulario conserva lo escrito (RF-2, RF-12).
- Anchos de 899 y 900 px en la entrada y el registro: a 899 no hay fotos y a 900 está la rejilla, con la caja del mismo tamaño y centrada en los dos (RF-11).
- Una cuenta desactivada por el responsable que intenta entrar con su contraseña: recibe el mismo aviso de espera (D-8).

## Fuera de alcance
- Verificación del email, restablecer contraseña y el aviso de nuevo inicio de sesión (013).
- Aviso a la persona al aprobarse o al registrarse (D-5), y cualquier correo a terceros.
- Envío real de correos y la prueba con Resend: pasan a la 011 (D-4).
- Borrado de cuenta, descarga de datos y revisión legal (014); el texto legal y el de privacidad definitivos.
- Dominio, DNS, SPF, DKIM, DMARC, la exposición y protección del panel de administración en producción y quién sirve sus ficheros estáticos (011).
- Cola de trabajos o reintentos de correo.
- Doble factor del personal.
- Cuentas de profesionales, planes de pago y cualquier publicación de bienes por parte de una persona pendiente.
- Cambios en `credits.json` y en las fotos del collage.
- Cambios de colores o de tipografía; el mapa y la barra de filtros no cambian.

## Límites conocidos
- **Exposición del panel (D-10):** activado en los tres entornos en una dirección no habitual; cómo se expone y se protege en producción lo decide la 011. Hasta entonces, el panel de un despliegue sin proxy restringido sería alcanzable.
- **Correo real (D-4):** en esta spec solo hay backend de consola; el envío por Resend, con el dominio verificado, se prueba en la 011. Hasta entonces la ruta SMTP está cubierta solo por tests con un servidor simulado y no se ha ejercido con el servicio real.
- **Texto legal y titular (D-3):** pendiente del responsable. El registro no se abre al público sin ellos.
- **Pendiente y desactivada (D-8):** la entrada no distingue las dos.
- **Cuentas sin verificar:** sin verificación del email (013), cualquiera puede registrar un email ajeno; cada registro genera un aviso al responsable. El límite de registros por hora y dirección de la 009 es la única barrera.
- **Sin cola:** el aviso sale dentro de la petición, con un tiempo máximo.
- **Última escritura (panel):** si se aprueba y retira a la vez, gana la última.
- **Panel en el navegador:** su paso (aprobar, retirar) no se recorre en el navegador en esta spec; lo cubren los tests de RF-4.
- **Implementación (D-10):** necesitará que el responsable autorice órdenes en el contenedor: la migración del panel (la aplicación del administrador trae la suya) y los tests.

## Decisiones
Respuestas del responsable a la clarificación, con la numeración del informe de clarificación.

| Id | Duda | Decisión | Dónde queda |
|---|---|---|---|
| D-1 | Qué es «el mismo aspecto» en entrada y registro | Opción B del responsable: desde 900 px, la rejilla de 8 fotos de la página de inicio detrás de la caja, que conserva posición y tamaño; por debajo de 900 px, sin fotos, como hoy. Además, una línea bajo «Crear cuenta» que enlaza a `/privacy`, sin casilla de aceptación | RF-2, RF-11 |
| D-2 | «Registrarse» de la barra frente a «Pídela por LinkedIn» | El botón del tercer párrafo de la página de inicio lleva a `/register` («Crea una cuenta»); desaparecen LinkedIn y la constante de contacto; se reescribe el texto de «cuentas de ejemplo» | RF-10 |
| D-3 | Titular en `/privacy` | Identidad y contacto del titular: «pendiente del responsable». El registro no se abre al público hasta rellenarlos (condición para la 011). Sin citar artículos | RF-7, RF-8 |
| D-4 | Correo en desarrollo y cómo se envía | Backend de consola por defecto; SMTP de Django hacia Resend solo si están las variables. Sin dependencias nuevas. En la 027 no se envía ningún correo real ni se añaden variables al entorno del stack; la prueba real pasa a la 011 y queda como límite. Clave nunca en el repositorio | RF-5, RF-6 |
| D-5 | A quién avisa y cuándo | Solo al responsable, al crearse una cuenta pendiente | RF-5 |
| D-6 | Terceros en `/privacy` | Teselas al abrir el mapa; los sitios que enlazan los créditos (Unsplash, Pexels, Pixabay, Wikimedia Commons, StockSnap y Creative Commons) al pulsar uno; Resend por el aviso. LinkedIn no (D-2) | RF-8 |
| D-7 | Una sola copia de la navegación sin recarga | Extraerla ahora (el pie es el tercer uso) y usarla en la barra, la página de inicio, el pie y los enlaces entre formularios | RF-12 |
| D-8 | Qué es «pendiente» | Una cuenta inactiva de Django, sin migración propia; no se distingue de una desactivada por el responsable | RF-3, RF-4 |
| D-9 | Aviso de cuenta pendiente al entrar | Solo con la contraseña correcta; con otra, respuesta idéntica a la de hoy | RF-3 |
| D-10 | Cómo y dónde se activa el panel | Activado en los tres entornos, en una dirección que no es la de por defecto, sin exigir variables nuevas en el entorno actual del stack. Administrador de usuarios por email con la acción «Aprobar». Exposición y protección en producción: 011 (límite). La implementación necesitará órdenes en el contenedor autorizadas por el responsable | RF-4 |
| D-11 | Dónde sale el pie | Solo en la página de inicio | RF-9 |
| D-12 | Texto nuevo de la página de inicio | Borrador del asistente en RF-10; el responsable lo revisa al cerrar la spec | RF-10 |

## Criterios de finalización
- Los tests de pytest, vitest, `npm run build` y `npx eslint` de los ficheros tocados, en verde; `ruff` del backend en verde.
- Cada RF con su test automático o, si es de interfaz, su verificación en navegador registrada en `validation.md`.
- Verificación con Chrome DevTools a 375 × 667, 667 × 375 y 1280 × 800 (y a 899 y 900 px en la entrada y el registro), con capturas, un recorrido solo con teclado y la consola sin errores: registro con cuenta pendiente, entrada de una pendiente, entrada de una aprobada, la página de inicio con «Crea una cuenta», `/legal`, `/privacy` y el pie. El contraste solo se mide si la spec trae colores nuevos o algo sobre el mapa.
- Una petición real de punta a punta desde el navegador, con cuentas de prueba creadas solo desde el formulario de registro: registrarse, comprobar que no entra y que la entrada con su contraseña correcta dice que espera aprobación y con una incorrecta da la respuesta de siempre. El aviso se comprueba en la salida del backend (consola); no se envía ningún correo real.
- Aprobar, entrar y retirar la aprobación se comprueban con tests del panel y de la entrada (cliente de pruebas), no en el navegador: abrir el panel en el navegador queda como límite.
- Cambios que se aprueban con el responsable antes de tocarlos: la respuesta del registro y de la entrada (contrato y tipos generados), la activación del panel (aplicaciones, plantillas, middleware y ficheros estáticos), la migración de la aplicación del administrador, las órdenes en el contenedor y los usos de la base de datos de desarrollo, que solo se tocan con orden expresa.
- La entrada, el registro, el pie y las páginas legales verificados a los anchos de «Verificación», con el texto de las páginas legales marcado como «pendiente del responsable» donde falte.
- Un test que lea la anotación de las fotos y compruebe que la sección de créditos las incluye todas.

### Pruebas de mecanismo
Cada una se hace sobre una copia fuera del repositorio, con la huella del test igual en el repositorio y en la copia, la del fichero mutado restaurada y la suite completa después. Las cinco primeras vienen de la 024 (D-23) y conservan su número:
- 11: el texto de las páginas legales se pinta como texto y no se interpreta como marcado; mutación: interpretarlo como marcado.
- 12: el pie de la página de inicio va fuera de la región principal; mutación: meterlo dentro.
- 14: cada entrada de la anotación de las fotos aparece en la sección de créditos; mutación: omitir la primera.
- 15: `/privacy` no lleva la sección de créditos; mutación: pintarla en las dos páginas.
- 16: el autor de una foto con marcado se escapa; mutación: interpretarlo como marcado.
- Nuevas (numeración definitiva en el plan): el registro no abre sesión; una contraseña incorrecta de una cuenta inactiva da la misma respuesta que un email desconocido; el aviso de espera solo sale con la contraseña correcta; un registro con campos extra no da permisos ni aprueba; solo el personal abre el panel; la cuenta se crea aunque el aviso falle; el aviso no lleva la contraseña.

## Cambios posteriores a la aprobación
Corrigen incoherencias halladas al redactar el plan; no añaden funcionalidad.
- Tabla de permisos: quien ya tiene sesión y se registra no cambia su sesión (RF-1); decía que la sustituía.
- RF-11: el alto de la caja del registro es el de antes más el de la línea de privacidad de RF-2; la posición y el ancho no cambian.
- RF-4: precisa qué es «acceso denegado» en el panel (entrada del panel para el anónimo y quien no es personal; 403 para el personal sin permiso) y añade tres casos límite.
- RF-11: a 375 × 667 y 1280 × 800 la caja se ve entera sin desplazar y a 667 × 375 se ve entera desplazando solo en vertical (no cabe); sin desplazamiento horizontal en ninguno.
- RF-3 y RF-10: redacción de los textos visibles, sin el término «responsable», que es del repositorio y no de la interfaz: el aviso de cuenta inactiva pasa a «Tu cuenta aún no está activada. Cuando se apruebe, podrás entrar.» y la pregunta de la página de inicio, a «¿Quieres entrar con una cuenta? Crea la tuya: podrás entrar cuando se apruebe.», y el tercero del correo en `/privacy`, a «El servicio de correo (Resend), por el aviso de cada registro nuevo: lleva el email de la cuenta nueva.».
- Criterios de finalización: aprobar y retirar se comprueban con tests, no en el navegador (límite registrado).
- RF-4: el personal sin ningún permiso sobre usuarios recibe 403 en la lista; el personal con solo permiso de ver ve la lista sin la acción «Aprobar» y un POST forzado de la acción pinta la lista sin ejecutar nada (200), sin ofrecer la acción, y no cambia ninguna cuenta. Sustituye al «acceso denegado» genérico del personal sin permiso de cambio y corrige el cambio de `90464b1`, que decía 302 con mensaje y se basaba en una suposición no medida.
- 22-12-2026 (cierre de la spec 036): RF-7 gana «Fuentes de datos», con la cita de los municipios que sale del pie (024, RF-10; RF-9), y los créditos de las fotos de demostración (011, RF-6); RF-8 y D-6 nombran los sitios nuevos que enlazan los créditos.

## Dudas abiertas
- [NECESITA ACLARACIÓN] Identidad y contacto del titular, canal para ejercer derechos y texto del aviso legal y de `/privacy`: pendiente del responsable (RF-7, RF-8).
- Cerradas: el pie sale solo en la página de inicio (RF-9) y el texto nuevo de la página de inicio (RF-10) es un borrador del asistente que revisa el responsable al cerrar la spec.
