# Spec 027 — Registro con aprobación, páginas legales y entrada con el aspecto de la página de inicio
Estado: borrador
Depende de: spec 009 (registro, sesión y salida: cambian RF-1, RF-4, RF-10 y RF-13), spec 015 (entrada), spec 024 (página de inicio, pie y D-23, que traslada aquí las páginas legales y los créditos de las fotos), spec 016 (sistema visual).
Relacionada con: spec 011 (despliegue: dominio, DNS, SPF, DKIM y exposición del panel de administración), spec 013 (correo y restablecer contraseña), spec 014 (cuenta, borrado y revisión legal).

## Contexto y objetivo
RentRadar se publica primero como demostración y hoy solo entra quien recibe una cuenta de ejemplo que se pide por LinkedIn. El responsable quiere abrir el registro a cualquiera sin perder el control de quién entra: quien se registra queda pendiente y solo entra cuando el responsable lo aprueba. Para que el responsable se entere, hace falta un aviso por correo. Y antes de abrir el registro tiene que existir lo que la 024 dejó fuera (D-23): aviso legal, privacidad y créditos de las fotos, con sus enlaces en el pie.

Esta spec cubre cuatro cosas, decididas por el responsable:
1. Registro abierto con aprobación manual en el panel de administración de Django.
2. Aviso por correo con Resend.
3. `/legal` y `/privacy`, la sección «Créditos de las fotos» generada de la anotación de las fotos (por cortesía) y los enlaces del pie.
4. La entrada y el registro con el mismo aspecto que la página de inicio (alcance exacto por decidir).

**Privacidad:** el email de quien se registra pasa a ser un dato que sale de la API propia hacia un tercero (el servicio de correo) cuando el aviso lo incluye; la política de privacidad tiene que decirlo (RF-9). El texto legal y el de privacidad no los inventa esta spec: donde falta, queda «pendiente del responsable».

### Hechos de partida (leídos del repositorio el 09-12-2026)
- **El panel de administración de Django no está activado.** La aplicación del administrador, la de mensajes y la de ficheros estáticos no están instaladas; no hay configuración de plantillas ni el middleware de mensajes, y no hay ninguna dirección del panel. Activarlo es parte de esta spec. El usuario no tiene nombre de usuario (se identifica por email), así que la configuración por defecto del administrador de usuarios no sirve tal cual. `docs/security.md` pide que el panel «no esté expuesto a internet» (decisión de despliegue en la 011).
- **Hoy el registro abre sesión** (009, RF-1, RF-4, RF-10 y RF-13): la respuesta es 201 con la sesión abierta y el cliente lleva al mapa con la barra en «Salir». Esta spec cambia ese contrato.
- **La entrada no distingue la causa del fallo.** Con email desconocido, contraseña errónea o cuenta desactivada, la respuesta es la misma y se calcula un solo hash (015; `docs/architecture.md`). Una sesión ya abierta de una cuenta que se desactiva deja de autenticar.
- **Alta de cuentas.** Todas las altas pasan por un servicio; la demostración y las cuentas de prueba se crean por otra vía que no es el registro y deben seguir entrando.
- **No hay configuración de correo.** Ni servidor, ni remitente, ni destinatario, ni avisos de error al responsable.
- **Resend.** Sin dominio verificado, solo entrega al correo de la cuenta de Resend (remitente de pruebas). Para escribir a otras personas hace falta verificar el dominio (la 011 prevé SPF, DKIM y DMARC de `rentradar.es`). Se puede enviar con el servidor SMTP de Resend usando el soporte de correo que Django ya trae, o con su biblioteca de Python, que sería una dependencia nueva (constitución, principio 1).
- **Pie.** Solo está en la página de inicio, con la línea «Obra derivada de NGMEP CC-BY 4.0 ign.es» y sin enlaces. `/legal` y `/privacy` dan hoy la página no encontrada.
- **Anotación de las fotos.** Ocho fotos del collage, con autor, página y licencia cada una: seis de Unsplash y dos de Pexels.
- **Navegación sin recarga.** La barra y la página de inicio tienen cada una su copia; los enlaces «¿No tienes cuenta? Regístrate» y «¿Ya tienes cuenta? Entra» de los formularios recargan la página (deuda de la 015). Los enlaces del pie serían el tercer uso (024, D-P14).
- **Entrada y registro hoy.** Una caja blanca de ancho máximo 24 rem centrada sobre fondo liso, sin collage ni explicación. Las medidas en el navegador están en el informe de clarificación.
- **La página de inicio habla de cuentas de ejemplo** y ofrece «Pídela por LinkedIn» (024, D-2, D-5 y D-9); con el registro abierto, ese texto y esa decisión entran en conflicto.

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

## Definiciones
- **Cuenta pendiente**: cuenta creada por el registro y aún no aprobada. No puede abrir sesión.
- **Aprobar**: acción del responsable en el panel que permite entrar a una cuenta. Retirar la aprobación hace lo contrario.
- **Panel de administración**: el administrador de Django, solo para el personal con permiso.
- **Aviso**: el correo que el sistema envía por Resend.

## Requisitos funcionales

### Registro con aprobación
- RF-1: CUANDO un visitante envía un registro válido, EL SISTEMA crea la cuenta como pendiente, no abre sesión ni cambia la que hubiera y responde que la cuenta espera aprobación.
  - Las reglas de email y contraseña de la 004 y la 009 (RF-2, RF-3, RF-7 y RF-8) no cambian: los registros inválidos se rechazan como hoy.
  - Las cuentas creadas por otras vías (demostración, cuentas de prueba, superusuario) siguen entrando.
  - Una persona que se registra no puede darse permisos ni aprobarse enviando campos extra.
  - Cambia el contrato publicado de la API: se hace con aprobación del responsable y se regenera el contrato y los tipos del cliente.
- RF-2: CUANDO el registro devuelve que la cuenta espera aprobación, EL SISTEMA lo dice en la pantalla de registro, en castellano y anunciado, sin llevar al mapa, con la barra en «Entrar» y «Registrarse», y sin dejar el formulario listo para reenviar.
  - Borrador del texto, a aprobar con la maqueta: «Cuenta creada. Está pendiente de aprobación: cuando se apruebe podrás entrar.»
- RF-3: SI alguien intenta entrar con una cuenta pendiente y su contraseña correcta, ENTONCES EL SISTEMA no abre sesión y le dice que su cuenta espera aprobación; con una contraseña incorrecta o un email desconocido, la respuesta es idéntica a la de hoy.
  - La respuesta de la contraseña incorrecta de una cuenta pendiente es indistinguible de la de un email que no existe: mismo código, mismo cuerpo, mismo tiempo de espera y un solo cálculo de hash.
  - El aviso de espera no cuenta como fallo para el límite de intentos, pero la comprobación de la contraseña sí respeta el límite existente (009 y 015).
  - Con el par de IP y email bloqueado, se rechaza sin comprobar la contraseña, como hoy.
- RF-4: CUANDO el responsable aprueba una cuenta pendiente en el panel de administración, EL SISTEMA permite entrar a esa cuenta desde ese momento. SI el responsable retira la aprobación, ENTONCES EL SISTEMA impide entrar a esa cuenta y su sesión abierta deja de valer.
  - Solo el personal con permiso abre el panel: un visitante o un usuario sin ese permiso no ve ni siquiera su existencia como página de datos (se le niega el acceso).
  - El panel muestra qué cuentas están pendientes y permite aprobarlas de una en una y en lote.

### Aviso por correo
- RF-5: CUANDO se crea una cuenta pendiente, EL SISTEMA envía un aviso por correo con Resend al responsable.
  - A quién avisa, en qué momentos más y qué datos lleva el aviso se deciden en la clarificación; mientras tanto, el borrador solo contempla el aviso al responsable cuando alguien se registra, con el email de la cuenta nueva y sin la contraseña.
  - El envío tiene un tiempo máximo y no retrasa la respuesta del registro más de ese tiempo.
  - Los datos de acceso a Resend y la dirección de destino viajan solo en variables de entorno.
- RF-6: SI el aviso no se puede enviar (Resend caído, claves inválidas, tiempo agotado, dominio sin verificar), ENTONCES EL SISTEMA crea igualmente la cuenta pendiente, responde al registro como si el aviso hubiera salido y deja constancia del fallo sin el email ni la contraseña.

### Páginas legales
- RF-7: CUANDO un visitante abre `/legal`, EL SISTEMA muestra el aviso legal y, debajo, la sección «Créditos de las fotos», generada de la anotación de las fotos del collage.
  - El texto del aviso legal lo aporta el responsable: hasta entonces, un marcador «pendiente del responsable» y ningún texto inventado.
  - Cada entrada de la anotación aparece una vez, con el autor como enlace a la página de la foto y la licencia entre paréntesis. El texto de presentación, por cortesía y sin decir que sea obligatorio (024, D-22): «Las fotos del fondo de la página de inicio son de estas personas. Se citan por cortesía.»
  - Lo que viene de la anotación y del texto se pinta como texto, nunca como marcado.
  - Una foto nueva solo exige añadir su entrada a la anotación: la sección no se edita a mano.
- RF-8: CUANDO un visitante abre `/privacy`, EL SISTEMA muestra la política de privacidad, sin la sección de créditos de las fotos.
  - El texto lo aporta el responsable: hasta entonces, «pendiente del responsable». Lo que esta spec fija es qué terceros nombra (decisión de la clarificación): el servicio de teselas al abrir el mapa, LinkedIn al pulsar el enlace de contacto, los sitios de las fotos al pulsar un crédito y, si el aviso lleva el email, Resend.
  - Quién figura como titular y cómo se contacta para ejercer derechos (RGPD, art. 17 incluido) lo aporta el responsable; la presentación de esos datos se decide en la clarificación.
- RF-9: EL SISTEMA muestra en el pie de la página de inicio, además de la línea de créditos de los municipios, los enlaces «Aviso legal» y «Privacidad», que llevan a `/legal` y `/privacy` sin recargar la página.
  - Los enlaces se alcanzan con teclado, miden al menos 44 px de alto y tienen foco visible.
  - El pie sigue fuera de la región principal y es la región de información de la página.
  - Dónde más aparece el pie (las páginas legales, la entrada y el registro) se decide en la clarificación.

### Entrada y registro
- RF-10: EL SISTEMA muestra la entrada y el registro con el mismo aspecto que la página de inicio.
  - El alcance exacto (solo el collage tras la caja del formulario, o también la explicación de la demostración) se decide en la clarificación.
  - Los colores, tipografías y botones son los ya existentes; no hay colores nuevos salvo que la clarificación lo cambie.
  - A 375 × 667 y 1280 × 800 la caja del formulario se ve entera, sin desplazamiento horizontal, y el formulario conserva sus controles de 44 px, su foco y sus etiquetas.
  - Las fotos siguen sin abrir conexiones con terceros y, si una no carga, queda el fondo sólido sin icono roto.
- RF-11: EL SISTEMA enlaza entre la entrada, el registro y la página de inicio sin recargar la página y con una sola pieza de navegación compartida.
  - Alcance dudoso: depende de la decisión sobre la navegación compartida (024, D-P14) y sobre el «Registrarse» de la barra frente al «Pídela por LinkedIn» de la página de inicio.

## Requisitos no funcionales

### Seguridad y permisos
| Recurso | Visitante | Usuario aprobado | Persona pendiente | Responsable |
|---|---|---|---|---|
| Registrarse | puede | puede (sustituye su sesión, como hoy) | no tiene sesión | puede |
| Entrar | puede (cuenta aprobada) | puede | rechazado con aviso de espera solo con la contraseña correcta | puede |
| Aprobar o retirar | no | no | no | sí, en el panel |
| Panel de administración | acceso denegado | acceso denegado | acceso denegado | sí |
| `/legal` y `/privacy` | puede | puede | puede | puede |

- La respuesta a una contraseña incorrecta no revela si el email existe ni si está pendiente (RF-3), con una prueba de mecanismo.
- El panel exige una cuenta con permiso y pasa por CSRF y sesión como el resto. No se expone a internet en producción (011); esta spec no lo despliega.
- El backend valida toda entrada como hoy (constitución, principio 6); el frontend valida la forma de toda respuesta antes de usarla, incluida la nueva respuesta del registro y de la entrada.
- Los secretos de Resend van solo en variables de entorno; nada de claves en el repositorio.

### Privacidad
- El aviso lleva el mínimo de datos (RF-5) y ningún dato se envía al servicio de correo salvo lo que el aviso dice.
- El registro del fallo del aviso no incluye email ni contraseña (RF-6).
- `/privacy` nombra todos los terceros que reciben datos del visitante (RF-8).
- Ninguna página nueva guarda nada en el navegador ni abre conexiones con terceros al cargarse.

### Accesibilidad y móvil
- Diseño desde 375 px; controles de 44 px; todo con teclado; foco visible; el aviso de cuenta pendiente se anuncia (RF-2, RF-3).
- Las páginas legales tienen un título de nivel 1, secciones con títulos y una región principal.

### Rendimiento
- El envío del aviso no bloquea el registro más allá del tiempo máximo (RF-5). Una cola de trabajos queda fuera de alcance (MEMORY.md: 010, 013).

## Casos límite
- Registro con el email de una cuenta pendiente: `email_taken`, como hoy (no distingue pendiente de aprobada; la enumeración por el registro ya existe y la acepta la 009).
- Registro con una sesión de otra cuenta abierta: la sesión no cambia (RF-1), a diferencia de hoy.
- Dos registros simultáneos con el mismo email: uno crea la cuenta pendiente y el otro recibe `email_taken`; el aviso sale una sola vez.
- Entrada de una cuenta pendiente con el par bloqueado por intentos: se rechaza sin comprobar la contraseña (RF-3).
- Aprobar una cuenta que ya tiene sesión abierta: no ocurre, porque no se abre; si se retira la aprobación a una cuenta con sesión, esa sesión deja de valer en la siguiente petición (RF-4).
- Responsable que aprueba y retira a la vez desde dos pestañas: gana la última escritura.
- Resend responde con un error del servicio o tarda más del tiempo máximo: RF-6.
- Remitente sin dominio verificado: Resend solo entrega a la cuenta de Resend; el fallo con otros destinatarios entra en RF-6.
- Una foto con autor que contiene marcado (`<b>`): se pinta como texto (RF-7).
- `/legal/`, `/privacy/` y `/LEGAL`: siguen el comportamiento de rutas de la 024 (la forma con barra final se normaliza; las variantes en mayúsculas dan la página no encontrada).
- Abrir la entrada o el registro con la sesión ya iniciada: lleva al mapa como hoy.
- Una persona pendiente que recarga la pantalla de registro tras verlo: vuelve el formulario vacío; no se recuerda nada.

## Fuera de alcance
- Verificación del email, restablecer contraseña y el aviso de nuevo inicio de sesión (013).
- Aviso a la persona aprobada y avisos transaccionales a terceros, salvo que la clarificación los meta.
- Borrado de cuenta, descarga de datos y revisión legal (014); el texto legal y el de privacidad definitivos.
- Dominio, DNS, SPF, DKIM, DMARC y la exposición del panel de administración en producción (011).
- Cola de trabajos o reintentos de correo.
- Doble factor del personal.
- Cuentas de profesionales, planes de pago y cualquier publicación de bienes por parte de una persona pendiente.
- Cambios en `credits.json` y en las fotos del collage.
- Cambios de colores o de tipografía; el mapa y la barra de filtros no cambian.

## Criterios de finalización
- Los tests de pytest, vitest, `npm run build` y `npx eslint` de los ficheros tocados, en verde; `ruff` del backend en verde.
- Cada RF con su test automático o, si es de interfaz, su verificación en navegador registrada en `validation.md`.
- Verificación con Chrome DevTools a 375 × 667, 667 × 375 y 1280 × 800, con capturas, un recorrido solo con teclado y la consola sin errores: registro con cuenta pendiente, entrada de una pendiente, entrada de una aprobada, `/legal`, `/privacy` y el pie. El contraste solo se mide si la spec trae colores nuevos o algo sobre el mapa.
- Una petición real de punta a punta: registrarse, comprobar que no entra, aprobar en el panel con la cuenta del responsable, entrar, retirar la aprobación y comprobar que no entra. El aviso se comprueba con el backend de correo que decida la clarificación; el envío por Resend, con el correo de la cuenta de Resend, antes de dar la spec por cerrada.
- Cambios de contrato y de configuración, aprobados por el responsable antes de tocarlos: la respuesta del registro y de la entrada (contrato y tipos generados), la activación del panel, las variables de entorno nuevas en la plantilla de variables y, si procede, una migración. La BD de desarrollo solo se toca con orden expresa.
- El pie, las páginas legales y la entrada y el registro verificados a los anchos de «Verificación», con el texto de las páginas legales marcado como «pendiente del responsable» donde falte.

### Pruebas de mecanismo
Cada una se hace sobre una copia fuera del repositorio, con la huella del test igual en el repositorio y en la copia, la del fichero mutado restaurada y la suite completa después. Las cinco primeras vienen de la 024 (D-23) y conservan su número:
- 11: el texto de las páginas legales se pinta como texto y no se interpreta como marcado; mutación: interpretarlo como marcado.
- 12: el pie va fuera de la región principal de la página; mutación: meterlo dentro.
- 14: cada entrada de la anotación de las fotos aparece en la sección de créditos; mutación: omitir la primera.
- 15: `/privacy` no lleva la sección de créditos; mutación: pintarla en las dos páginas.
- 16: el autor de una foto con marcado se escapa; mutación: interpretarlo como marcado.
- Nuevas (numeración definitiva en el plan): el registro no abre sesión; una contraseña incorrecta de una cuenta pendiente da la misma respuesta que un email desconocido; el aviso de espera solo sale con la contraseña correcta; un registro con campos extra no da permisos ni aprueba; solo el personal abre el panel; la cuenta se crea aunque el aviso falle.

## Dudas abiertas
- [NECESITA ACLARACIÓN] Qué es «el mismo aspecto» en la entrada y el registro: solo el collage tras el formulario o también la explicación de la demostración (RF-10).
- [NECESITA ACLARACIÓN] «Registrarse» de la barra frente a «Pídela por LinkedIn» de la página de inicio, y el texto de la explicación de la demostración con el registro abierto (RF-11; contradice 024, D-5 y D-9).
- [NECESITA ACLARACIÓN] Cómo figura el titular en `/privacy` (nombre, empresa o autónomo, dirección de contacto) (RF-8).
- [NECESITA ACLARACIÓN] Correo en desarrollo: backend de consola o Resend real (RF-5, RF-6).
- [NECESITA ACLARACIÓN] A quién avisa el correo y en qué momentos: al responsable al registrarse, a la persona al aprobarse, a las dos cosas (RF-5).
- [NECESITA ACLARACIÓN] Qué terceros nombra `/privacy` (RF-8).
- [NECESITA ACLARACIÓN] Una sola copia de la navegación sin recarga: extraerla ahora (tercer uso) o no, y si los enlaces «Regístrate» y «Entra» pasan a usarla (RF-9, RF-11).
- [NECESITA ACLARACIÓN] Cómo se representa «pendiente»: el estado de activa de Django o un estado propio; y qué ve el responsable en el panel (RF-4).
- [NECESITA ACLARACIÓN] Qué dice la entrada de una cuenta pendiente con la contraseña correcta y si eso se acepta como fuga controlada (RF-3).
- [NECESITA ACLARACIÓN] Cómo se envía por Resend: soporte SMTP de Django (sin dependencia nueva) o biblioteca de Python (dependencia nueva, requiere aprobación) (RF-5).
- [NECESITA ACLARACIÓN] Dónde se sirve el panel y quién llega a él en la demostración desplegada (011) y qué cuenta de personal se crea en desarrollo (RF-4).
- [NECESITA ACLARACIÓN] Texto del aviso legal y de `/privacy`, titular y canal para ejercer derechos: pendiente del responsable (RF-7, RF-8).
