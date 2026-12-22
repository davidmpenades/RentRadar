# Spec 011 — Despliegue en producción
Estado: implementada (17-12-2026; aprobada el 16-12-2026 con las resoluciones de «Resolución de la aprobación»); cambios 1 y 2 el 17-12-2026 (RF-6, RF-8 y RF-11) y cambio 3 el 22-12-2026 (RF-6)
Depende de: spec 003 (comprobaciones de salud, aplazada: ver D-10), spec 010 (fotos), spec 019 (cadena de suministro), spec 023 (ficha y fotos), spec 027 (registro con aprobación y panel), spec 030 (mensajería y canal en tiempo real), spec 031 (alias), spec 032 (borrado de cuenta).
Relacionada con: spec 013 (correo de la plataforma), spec 014 (cuenta y legal).
Cambia de otras specs: la 010 (las fotos se quedan en un volumen del servidor, no en un almacén de objetos), la 003 (sus comprobaciones siguen aplazadas, D-10), la 030 y la 031 (los contadores y el canal pasan a Redis), la 032 (se programa la limpieza de ficheros que ella dejó para esta spec) y `/privacy`.

## Contexto y objetivo
RentRadar solo ha corrido en el equipo de desarrollo. Esta spec lo pone en un servidor propio, con dominio y HTTPS, para que cualquier persona pueda ver la demostración y registrarse (con aprobación manual del responsable). Es la primera vez que el sistema está expuesto a internet: lo que hasta ahora se aceptó «porque no se despliega» (límites por proceso, Redis sin contraseña, un proxy que no existe, el panel en el mismo origen, la consola como correo) deja de valer.

Alcance decidido por el responsable (16-12-2026): un único servidor, el panel de administración solo por túnel, correo con dominio verificado, catálogo de demostración de 30 anuncios en 10 ciudades y una política de privacidad que diga dónde están los datos. Quedan fuera la monitorización, el despliegue desde la CI y todo lo de la lista de «Fuera de alcance».

**Fase actual:** aprobada; plan y tareas en este directorio.

**Privacidad y seguridad:** la spec toca datos personales (qué guarda el proveedor y cuánto tiempo, qué registran el proxy y el servidor), secretos de producción, la exposición a internet y migraciones. Por eso las partes que son código (ajustes de producción, límites compartidos, dirección real del cliente, claves obligatorias) llevan test y mutación, y la ejecución en el servidor, verificación registrada.

**Interfaz:** casi ninguna. Lo único visible son textos: `/privacy` (RF-8), los créditos de las fotos nuevas de la demostración en `/legal` (RF-6), el texto de `/legal` sin secciones «Pendiente del responsable» (RF-11) y las fotos de la demostración y los textos de dos de sus anuncios (RF-6). El resto es infraestructura.

### Hechos de partida (leídos del repositorio y comprobados el 16-12-2026)
Marcados [cierto] (comprobado en el código o medido), [probable] (deducido, sin comprobar) o [suposición].
- [cierto] **Línea base** en `dev`: backend 5 856 pruebas pasadas y 59 omitidas; vitest 94 ficheros y 3 278 pruebas; la CI de `dev` en verde con sus seis trabajos, `python-audit` incluido.
- [cierto] **Compose es solo de desarrollo**: un contenedor con el servidor de desarrollo y el canal con recarga, el código montado desde el equipo, la base publicada en el bucle local, Redis sin contraseña. No hay compose, imagen ni proxy de producción.
- [cierto] **El servidor HTTP de producción no existe**: gunicorn no está en los requisitos (sí uvicorn y websockets). Es una dependencia nueva y la constitución exige aprobarla (D-3).
- [cierto] **Los ajustes de producción** no declaran capa de canales ni Redis, no activan redirección a HTTPS, HSTS ni el reconocimiento del esquema tras un proxy, no fijan dónde se recogen los estáticos del panel, y mandan el correo por la consola si no hay clave. Los hosts permitidos salen de una variable y los orígenes del canal se derivan de ellos como `https://<host>`.
- [cierto] **Todos los límites usan memoria de cada proceso**: la entrada, el registro, la lista, la ficha, las fotos, los municipios, los cambios de alias y las lecturas de mensajes. Con varios procesos se multiplican. Los de la entrada tienen su propio almacén; el resto comparte el de por defecto.
- [cierto] **La dirección del cliente** es la de la conexión: sin proxy de confianza (`NUM_PROXIES = 0`). Detrás de un proxy todas las peticiones tendrían la misma dirección. El canal admite como mucho 20 conexiones por dirección y 5 por cuenta, contadas en la memoria de su proceso, y arranca sin leer cabeceras de proxy.
- [cierto] **Una conexión al canal con cookie de sesión cuesta una consulta a la base** antes de aceptarla o rechazarla; sin cookie se rechaza sin consultar.
- [cierto] **La guarda de descodificación de fotos** vale por proceso y solo bajo WSGI; el cuerpo troceado no se puede medir bajo WSGI y se rechaza. El tope de la aplicación (15 MiB más 16 KiB) solo actúa en las vistas de fotos.
- [cierto] **Memoria medida (010)**: pico de unos 700 MB por descodificación (PNG RGBA) y 1 355 MB con dos a la vez.
- [cierto] **Los comandos de demostración** (`create_demo_assets`, `add_demo_photos`) solo corren en `development` y `test`. Los 25 bienes de demostración están **todos alrededor de València**, a nombre de una cuenta de demostración de desarrollo.
- [cierto] **La limpieza de ficheros huérfanos** existe como orden manual, con 24 horas de edad mínima por defecto, sin programar.
- [cierto] **El frontend** no guarda nada en `localStorage` ni `sessionStorage`; solo lee la cookie CSRF. El mapa pide el estilo y las teselas (y, según el estilo, los tipos de letra y los iconos del mapa) a un servidor de terceros (OpenFreeMap). Los tipos de letra de la interfaz van empaquetados. `index.html` no trae `og:url`, `og:image`, `robots.txt` ni sitemap; `public/` solo tiene el icono.
- [cierto] **Rutas de la aplicación de una sola página**: `/`, `/map`, `/map/assets/<id>`, `/register`, `/login`, `/legal`, `/privacy`, `/profile`, `/messages` y `/messages/<id>`, cada una también con barra final (redirige a la que no la lleva).
- [cierto] **`/privacy` y `/legal` hoy**: «Quién trata tus datos», «Qué datos tratamos y para qué», «Titular» y «Condiciones de uso» dicen «Pendiente del responsable». La lista de terceros ya incluye el servidor de teselas, Unsplash y Pexels y el servicio de correo. El texto del borrado ya cita `admin@rentradar.es` como dirección de petición.
- [cierto] **El comando del catálogo no actualiza lo que ya existe** (comprobado el 17-12-2026): si la cuenta de demostración ya existe no crea ni cambia ningún anuncio, y solo añade fotos a un anuncio que tiene 0. Cambiar el catálogo en el repositorio no cambia, por tanto, lo que ya está en el servidor; no se añade ningún modo de ajuste (cambio 1).
- [cierto] **Fotos de la demostración en el servidor** (vistas el 17-12-2026): «Piscina con zona de césped» lleva cuatro fotos de cuatro piscinas distintas (una rectangular con césped y tarima, una en el jardín de una mansión, un primer plano de una piscina con escalera y una de forma irregular con jardín tropical); «Barbacoa de obra con mesa» lleva una barbacoa de carbón de bola con ruedas y una barbacoa portátil de caja con mazorcas, y ninguna es de obra ni lleva mesa.
- [cierto] **Quien aprueba cuentas recibe un aviso por correo** por cada registro; los destinatarios son los superusuarios activos. Sin clave del servicio de correo, el aviso sale por la consola del servidor con el correo de la cuenta nueva.
- [cierto] **Las sesiones viven en la base de datos**. Una nueva versión del código no las invalida; solo las invalidaría cambiar la clave secreta o vaciar la tabla.
- [cierto] **Copias del proveedor: sus dos páginas no coinciden.** La ficha de producto dice «copia automática estándar semanal, con una semana de retención incluida; la opción Premium guarda 7 días rodantes». La guía de uso dice «una copia diaria incluida, que se sustituye por la siguiente; Premium guarda las de los últimos 7 días». Hace falta ver en el panel del proveedor qué está contratado (pregunta Q-3).
- [cierto] **Decisión de adecuación del Reino Unido**: la Comisión Europea renovó el 19-12-2025 las decisiones de adecuación para el Reino Unido (RGPD y Directiva de aplicación de la ley) con la Decisión de Ejecución C(2025) 8771 final; rigen hasta el 27-12-2031, con revisión a los cuatro años. Fuentes: nota de prensa IP/25/3059 de la Comisión (19-12-2025) y su página de decisiones de adecuación.
- [cierto] **Las diez ciudades**: según las cifras oficiales de población a 1-1-2025 (Real Decreto 1117/2025, BOE de 11-12-2025) las diez mayores son Madrid (3 506 730), Barcelona (1 731 649), València (840 792), Zaragoza (693 091), Sevilla (689 423), Málaga (599 063), Murcia (479 405), Palma (434 786), Las Palmas de Gran Canaria (381 868) y **Alicante/Alacant (366 221)**. **Bilbao (351 124) es la undécima** entre las capitales ([probable] ningún municipio que no sea capital la supera): la lista del encargo no coincide con el INE (D-9).
- [cierto] **Licencia de Redis 8**: se elige una de tres, RSALv2, SSPLv1 o AGPLv3 (esta última aprobada por la OSI). El uso previsto (un componente interno, sin modificar y sin ofrecerlo como servicio a terceros) no activa las restricciones de las dos primeras ni la obligación de red de la tercera, que se refiere a versiones modificadas. Valkey queda fuera de alcance; si el uso cambiara, se revisa.
- [cierto] **Las comprobaciones de salud (003) no existen**: no hay ninguna ruta de vida ni de preparación.
- [probable] **Un despliegue corta los canales abiertos** (el proceso se reinicia) y una pestaña abierta con el frontend antiguo da «respuesta inválida» hasta recargar, porque los esquemas del cliente son estrictos.
- [probable] **Compilar el frontend en el propio servidor** (2 vCore, 4 GB) compite por memoria con la base y los procesos de la API.

## Usuarios
- **Visitante**: ve la web, el mapa, las fichas y las páginas legales por HTTPS.
- **Usuario con sesión**: como hasta ahora; sus sesiones y el canal funcionan igual en producción.
- **Responsable**: único con acceso al servidor (SSH con su clave), a los secretos y al panel (por túnel). Despliega, aprueba cuentas, atiende solicitudes de borrado.
- **Proveedor del servidor** (OVHcloud) y **servicio de correo** (Resend): terceros que reciben datos; constan en `/privacy`.

## Historias de usuario
- HU-1. Como visitante, quiero abrir `rentradar.es` (con o sin `www`, por `http` o `https`) y llegar a la misma web cifrada, para usar el mapa sin avisos del navegador.
- HU-2. Como persona que se registra, quiero que mi solicitud llegue a quien aprueba, para recibir acceso.
- HU-3. Como responsable, quiero desplegar una versión con una sola orden y saber al terminar si salió bien, para no dejar el sistema a medias.
- HU-4. Como responsable, quiero aprobar cuentas desde el panel sin que el panel esté en internet, para reducir la superficie de ataque.
- HU-5. Como responsable, quiero recuperar la base de datos tras un fallo grave y que el servidor vuelva solo tras un reinicio, para no perder cuentas ni mensajes.
- HU-6. Como persona usuaria, quiero saber quién trata mis datos, dónde están y cuánto pueden seguir en copias tras borrar mi cuenta, para ejercer mis derechos.

## Definiciones
- **Servidor**: el único servidor virtual de producción (2 vCore, 4 GB, 40 GB, Ubuntu 24.04 LTS).
- **Proxy**: el único componente que escucha en internet; sirve la compilación del frontend y reenvía la API y el canal.
- **Despliegue**: dejar en el servidor una versión del backend y del frontend construidos del mismo commit, con migraciones aplicadas y comprobada.
- **Copia del proveedor**: la copia automática de todo el servidor que hace el proveedor. **Copia propia**: el volcado de la base que hace el sistema (D-4).
- **Comprobación posterior**: las peticiones que el despliegue hace a la web ya publicada para confirmar que responde como debe.
- **Túnel**: una redirección de puerto sobre SSH desde el equipo del responsable a un puerto solo local del servidor.

## Requisitos funcionales
Once RF (tope 15, objetivo ~8). Los RF-1 a RF-10 son los de la propuesta del responsable, sin recortar: no hay solape real; D-4 decide si la copia propia entra en el RF-10 en lugar de añadir uno. El RF-11 viene del cambio 1.

### Servidor
- RF-1: EL SISTEMA corre en un servidor endurecido: cortafuegos con entrada denegada por defecto en IPv4 e IPv6 y abiertos solo el acceso SSH, HTTP y HTTPS; actualizaciones de seguridad automáticas; protección contra fuerza bruta solo para SSH.
  - La base de datos y Redis no publican ningún puerto en el servidor (Docker publica por debajo del cortafuegos): se comprueba en la configuración de Compose y con un sondeo real desde fuera de cada puerto.
  - SI algún puerto distinto de los tres abiertos responde desde fuera, ENTONCES la comprobación posterior (RF-9) falla.
  - El SSH ya está cerrado por el responsable (solo clave, sin contraseña ni root) y esta spec no lo cambia.

- RF-2: EL SISTEMA se ejecuta con una configuración de Compose de producción, sin código montado ni recarga, con estos servicios y límites:
  - API con servidor HTTP síncrono (gunicorn), solo WSGI y un hilo por proceso; `config/asgi.py` se retira porque ninguna entrada HTTP ASGI debe existir.
  - Canal en tiempo real en un proceso Uvicorn aparte (`realtime_asgi`, que no se borra), **un solo proceso** (sus topes viven en su memoria), con `--ws-max-size 1024` y los mismos latidos y tiempos que desarrollo.
  - Base PostGIS y Redis con contraseña, en una red interna sin salida a internet; imágenes por digest y dentro de `pin-check`.
  - Reinicio automático y comprobación de salud (sin la 003, D-10) en todos los servicios; registros `json-file` de 10 MB y 3 ficheros.
  - Volumen de fotos con permisos 0700 en el directorio y 0600 en los ficheros, y usuario 10001.
  - Límite de memoria por contenedor fijado con la medición de RNF-1; `PYTHONFAULTHANDLER` activo.
  - SI falta una variable obligatoria o es inválida (incluida la contraseña de Redis), ENTONCES el servicio no arranca y el mensaje no incluye ningún valor.

### Proxy y HTTPS
- RF-3: EL SISTEMA sirve toda la web por HTTPS con un certificado emitido y renovado automáticamente, con un proxy que sirve la compilación del frontend y reenvía `/api/` y `/ws/`.
  - `http://` redirige a `https://` y `www.rentradar.es` redirige al dominio sin `www`; la renovación del certificado no corta el servicio.
  - `/ws/` con cambio de protocolo (upgrade). Las rutas que sirven la aplicación se listan una a una, sin comodín: `/`, `/map`, `/map/assets/<id>`, `/register`, `/login`, `/legal`, `/privacy`, `/profile`, `/messages` y `/messages/<id>`, con y sin barra final [mío: `/messages/<id>` y la barra final no estaban en la lista]. Cualquier otra ruta que no sea `/api/`, `/ws/` o un fichero de la compilación da 404 del proxy, no la página de la aplicación.
  - `/backoffice/` y los estáticos del panel no se sirven por el dominio público (D-8).
  - Tope del cuerpo en todas las rutas (15 MiB más 16 KiB solo donde se suben fotos, mucho menor en el resto), tiempos máximos de lectura de cabeceras y cuerpo, y cuerpos enviados a la aplicación con longitud conocida, nunca troceados.
  - Límite de conexiones y de peticiones por dirección en `/ws/` y en las rutas de entrada y registro antes de llegar a la aplicación.
  - La dirección real del cliente llega a la API y al canal: el proxy la fija y ellos solo la aceptan de él. SI un cliente envía su propia cabecera de reenvío, ENTONCES se ignora.
  - Sin política de contenido (CSP): solo las cabeceras que exija `manage.py check --deploy` (D-7). Compresión de la compilación y caché larga solo para ficheros con huella en el nombre.
  - Mientras no se abra el registro, el proxy responde 503 a la ruta de registro (cerrado por defecto).

### Ajustes de producción
- RF-4: EL SISTEMA arranca en producción con la depuración apagada, `manage.py check --deploy` sin más avisos que los dos que D-7 provoca a propósito (HSTS sin subdominios ni precarga), silenciados con su motivo y fijados por un test, y estos ajustes:
  - redirección a HTTPS, cookies seguras, HSTS, reconocimiento del esquema detrás del proxy y comprobación de origen de CSRF para el dominio real;
  - hosts permitidos y origen del canal con el dominio real; el túnel al panel añade su host local sin que ese host pase a ser un origen válido del canal (D-8);
  - dónde se recogen los estáticos del panel;
  - capa de canales con Redis y contraseña;
  - **todos** los límites (entrada, registro, lista, ficha, fotos, municipios, bienes propios del perfil, cambios de alias y lecturas de mensajes) y sus contadores en la caché de Redis, compartida entre procesos, y no en la memoria; los de lecturas y alias, con almacén propio para que el resto del tráfico no los expulse.
  - SI falta la contraseña de Redis, ENTONCES el servicio no arranca (RF-2).
  - La depuración apagada es la única forma de que el informe de error oculte el alias y el texto de los mensajes; un test la fija.

### Frontend
- RF-5: EL SISTEMA sirve la compilación de producción con los metadatos del dominio real y sin cookies ni almacenamiento propios que no sean técnicos.
  - `og:url`, `og:image` e icono con el dominio real; `robots.txt` (P-5 fija su política por defecto); sin sitemap.
  - Lista, comprobada en el navegador con la compilación, de las cookies, el almacenamiento local, la caché del navegador y los servidores de terceros que se contactan. Las cookies técnicas (sesión y CSRF) están exentas de aviso. SI aparece algo de terceros que no esté en `/privacy`, ENTONCES se avisa en `/privacy` o se quita; hoy solo el servidor de teselas.
  - SI la compilación de producción repite las dos tandas de peticiones de imágenes que se vieron al abrir `/map` en desarrollo (probable efecto de StrictMode, que solo actúa en desarrollo), ENTONCES se anota en la validación; no se corrige en esta spec.

### Datos
- RF-6: CUANDO se despliega por primera vez, EL SISTEMA queda con la base migrada, los 8 132 municipios cargados una sola vez y el catálogo de demostración, sin ningún dato de desarrollo.
  - Las migraciones se aplican sin tráfico y antes del código nuevo (la 0005 de bienes bloquea su tabla; `messaging.0002` solo cambia nulabilidad; `users.0002` solo añade columnas); la base se crea con codificación UTF-8.
  - Catálogo: 30 anuncios, tres por ciudad en las diez ciudades de D-9, todos a nombre de una cuenta normal `demo@rentradar.es` (la contraseña la pone el responsable). Se conservan los 25 actuales (hoy todos en València: se reubican, con ubicación ficticia a menos de 2 km del centro) y se añaden 5. Ningún título ni descripción nombra otra ciudad. Un comando propio y repetible los crea en el servidor. Como mucho una foto por anuncio, de Pexels, Unsplash, Pixabay, Wikimedia Commons o StockSnap, con la licencia de Pexels, de Unsplash o de Pixabay, CC0, dominio público o CC BY 2.0, revisada antes de entrar (sin contradecir el anuncio, sin matrículas ni personas que se puedan reconocer, y con las marcas como mucho como detalle del propio bien). Las fotos no van al repositorio; sí sus créditos en `/legal`. SI no hay una foto válida para un anuncio, o el anuncio ya tiene fotos propias subidas por la web, ENTONCES el catálogo no le pone ninguna.
  - El comando solo crea la cuenta de demostración y sus anuncios y fotos: ni cuentas de prueba, ni conversaciones, ni superusuario, ni sesiones, ni contraseñas de desarrollo.
  - Cada foto del catálogo está en un solo anuncio y solo en uno cuyo título y descripción la describen; las demás no están en el catálogo. «Piscina con zona de césped» lleva una sola foto (la de la piscina rectangular con césped y tarima) y su descripción dice solo lo que se ve: sin sombra, sin duchas y sin medidas que la foto no respalde. «Barbacoa de obra con mesa» pasa a llamarse «Barbacoa de bola con ruedas», lleva solo la foto de la barbacoa de carbón de bola con ruedas y su descripción dice lo que se ve (barbacoa de carbón de bola, con tapa y ruedas, para un patio o jardín), sin «obra», «mesa», «fregadero», «terraza» ni aforo. Ningún otro anuncio, precio, categoría ni ubicación cambia.
  - Los créditos de `/legal` listan solo las fotos del catálogo: los de las cuatro fotos que salen se quitan.
  - CUANDO un visitante abre `/legal`, EL SISTEMA muestra un crédito por cada foto del catálogo, con el autor como enlace a la página de la foto y la licencia. Las CC BY llevan además el título de la obra y el enlace a la licencia, visibles en la página. La presentación del grupo dice: «Las fotos de los bienes de demostración son de estos autores, salvo las propias. Están recortadas y reducidas.»
  - En la instalación ya hecha, los dos anuncios se corrigen una sola vez a mano, con los servicios del proyecto y no con el comando: copia propia antes; las cuatro fotos que salen se borran con el servicio de borrado de fotos (registro y fichero); se cambian el título y la descripción; después, la limpieza de fotos en seco da 0 huérfanos y 0 registros sin fichero y las conversaciones siguen intactas. SI hiciera falta borrar algo más, ENTONCES se para. Queda anotado en la validación como operación única.
  - El superusuario (`admin@rentradar.es`) se crea en el servidor y solo sirve para aprobar cuentas.
  - Se hace copia de la base antes de cualquier recreación de su contenedor (subir el digest de PostGIS la recrea).
  - `create_demo_assets` y `add_demo_photos` siguen sin correr en producción.

### Correo
- RF-7: EL SISTEMA envía el correo del servicio por Resend desde un dominio verificado (SPF y DKIM, de los que depende el procedimiento de identidad de la 032), y en producción no arranca sin la clave.
  - SI la clave falta o está vacía, ENTONCES el servicio no arranca: sin ella el aviso de cada registro saldría por la consola del servidor con el correo de la persona.
  - Sin dominio verificado, el servicio de correo solo entrega al correo de su propia cuenta: la verificación es previa a abrir el registro (RF-9, orden de la primera puesta).
  - El aviso de cuenta pendiente llega a una bandeja real del responsable (Q-1).

### Aviso legal
- RF-11: CUANDO una persona abre `/legal`, EL SISTEMA no muestra ninguna sección «Pendiente del responsable»: «Titular» es una línea que remite a «Quién trata tus datos» de `/privacy`, con un enlace a esa sección, y «Condiciones de uso» no aparece hasta la spec 014.
  - `/legal` no repite el nombre ni el correo del titular: esa identidad vive solo en `/privacy` (RF-8).
  - El enlace se alcanza con teclado, mide al menos 44 px y lleva a la sección «Quién trata tus datos»; se comprueba en el navegador.
  - Los créditos de las fotos siguen al final de `/legal`, con su presentación y sus enlaces.

### Política de privacidad
- RF-8: CUANDO una persona abre `/privacy`, EL SISTEMA le dice quién es el titular y su correo de contacto, que el servidor es de OVHcloud y está en el Reino Unido (país con decisión de adecuación de la Unión Europea vigente hasta el 27-12-2031, con la fuente citada) y cuánto pueden seguir sus datos en las copias tras borrar su cuenta (D-5), qué pasa con sus mensajes al borrar la cuenta, cómo ejercer sus derechos (correo de contacto, plazo de un mes y reclamación ante la autoridad de control) y que el servicio de correo envía desde su región de Irlanda (cambio 2).
  - El texto exacto del titular y del correo lo autoriza el responsable en la aprobación; en el repositorio se refiere a él como «el titular».
  - El proveedor se añade a la lista de terceros que reciben datos.
  - Los textos de mensajes y derechos se redactan desde el código real y no dejan ninguna frase «Pendiente del responsable» en la aplicación.
  - SI el plazo de las copias cambia (otra opción contratada o otra política del proveedor), ENTONCES el texto se corrige en el mismo cambio.

### Despliegue
- RF-9: CUANDO el responsable lanza el despliegue, EL SISTEMA actualiza el backend y el frontend a la vez, del mismo commit, y ejecuta la comprobación posterior, y le dice si salió bien.
  - Un solo script, repetible, que aplica migraciones antes que el código y conserva las imágenes anteriores para volver atrás; la vuelta atrás de las migraciones no es automática y el script lo avisa.
  - Comprobación posterior (`curl -sI` desde fuera): `/`, `/map`, `/privacy`, `/legal`, la lista pública de bienes y una foto responden 200; `/backoffice/` no responde 200; `http://` redirige a `https://`; `www` redirige; ningún puerto extra responde; el certificado tiene más de 14 días.
  - SI alguna comprobación falla, ENTONCES el script sale con error, dice cuál y no da el despliegue por bueno.
  - Documentado: tras desplegar, los canales abiertos se cortan (el cliente reconecta) y una pestaña con el frontend antiguo da «respuesta inválida» hasta recargar; las sesiones **no** se invalidan salvo que cambie la clave secreta.
  - Nunca `--volumes`, `prune` ni recrear la base sin copia.
  - Orden de la primera puesta: verificar el dominio de correo → el responsable genera los secretos en el servidor → arrancar → DNS A/AAAA → certificado → comprobación posterior → abrir el registro.

### Tareas programadas
- RF-10: EL SISTEMA ejecuta de forma periódica la limpieza de ficheros de fotos huérfanos (incluidos los que falle el borrado de la 032) y la copia propia de la base de datos.
  - La primera pasada con el volumen real se hace sin borrar y se revisa.
  - SI una ejecución falla, ENTONCES queda registrada y la comprobación posterior del siguiente despliegue la muestra.
  - La copia propia: diaria, con 7 diarias y 3 semanales, permisos 0600, en el servidor (sin copia tirada desde el equipo); una restauración de prueba a una base temporal antes de abrir el registro.

## Requisitos no funcionales
Cuatro RNF.

- RNF-1 (memoria): se mide la memoria de cada proceso de la API con la compilación real, datos reales y fotos reales (se leen enteras), y se fija el número de procesos y el límite de cada contenedor con el dato. El total (API, canal, PostGIS, Redis, proxy) cabe en 4 GB con margen, sin que el sistema operativo mate un proceso en una subida de fotos simultánea.
- RNF-2 (arranque): tras reiniciar el servidor, todos los servicios vuelven solos y la comprobación posterior pasa, sin pasos manuales ni reemisión del certificado. Redis arranca vacío (sin persistencia): se pierden contadores de límites y avisos pendientes, y se acepta.
- RNF-3 (secretos): los secretos de producción los genera o los pone el responsable en el servidor, fuera de cualquier repositorio o directorio de despliegue y con permisos de solo el propietario; nunca pasan por el repositorio, el equipo de desarrollo ni los registros (la contraseña de Redis entra en la lista de valores que el formateador de registros oculta).
- RNF-4 (privacidad de los registros): el texto buscado (`q`) de municipios y bienes no aparece en ningún registro del proxy, del servidor HTTP ni de la aplicación, tampoco en las redirecciones de barra final (301). Los registros rotan por tamaño y duran días, no meses.

### Seguridad y permisos
| Recurso | Visitante | Usuario con sesión | Responsable (SSH) |
|---|---|---|---|
| Web, API pública y fichas | sí | sí | sí |
| API privada y canal | 401 | sí, la propia | sí, la propia |
| `/backoffice/` y estáticos del panel | no se sirven | no se sirven | solo por túnel, con su cuenta de superusuario |
| Puertos de base de datos y Redis | cerrados | cerrados | solo desde dentro del servidor |
| Secretos de producción | no | no | sí, solo en el servidor |

## Casos límite
- Primera visita por `http://`: va en claro hasta la redirección; HSTS la evita en las siguientes (D-7 fija su duración).
- Dirección IPv6: el límite agrupa por prefijo /64; el cortafuegos y el DNS la cubren (RF-1).
- Disco lleno (40 GB): registros rotados, copias con retención y fotos acotadas por los límites de subida; no se prueba el llenado real.
- Reinicio del servidor durante una subida de foto: la subida falla y el cliente reintenta; los ficheros a medio escribir los recoge la limpieza.
- Despliegue con el canal abierto: se corta y reconecta (RF-9).
- Base recreada por subir el digest: copia antes, siempre (RF-6).
- Restaurar una copia devuelve cuentas ya borradas: tras restaurar se repiten los borrados posteriores a la copia, con una lista que lleva el responsable (riesgo aceptado).
- `Host` no permitido: 400 de Django, sin detalles.
- Servicio de correo caído: la cuenta se crea igual y el aviso falla con su tiempo máximo existente; no se reintenta (013).
- DNS cambiado antes de tener secretos: el certificado se emite pero la aplicación no arranca sin ellos (RF-2); la web da error 502 del proxy, sin datos.

## Fuera de alcance
- Sentry y monitorización, alertas, métricas.
- Despliegue desde la CI, entorno de pruebas (staging) y varios servidores.
- Valkey (la licencia de Redis 8 consta en los hechos de partida).
- Ubuntu 26.04.
- Accesibilidad y mapa (007), 029, 033, 013 (correo de plataforma) y 014 (cuenta y legal), y el inglés del panel de administración.
- Límite de intentos y segundo factor del panel (C-5).
- TLS entre contenedores del mismo servidor.
- Moderación de anuncios, descarga de datos, canal de denuncias y el resto de lo legal pendiente de la auditoría.
- Cambiar la política del proveedor de copias o contratar la opción Premium (salvo lo que decida D-5).
- Cambios de título, descripción, precio, categoría o ubicación en otros anuncios del catálogo que no sean los dos de RF-6, más de una foto por anuncio, un modo de ajuste del comando para instalaciones ya hechas y los comandos de demostración de desarrollo (`create_demo_assets`, `add_demo_photos`).
- Condiciones de uso y el resto del aviso legal (014).

## Decisiones cerradas por el responsable
Del encargo; no se reabren. Numeradas C-n para no confundirlas con las decisiones de la aclaración (D-n).
| Decisión | Contenido |
|---|---|
| C-1 servidor | Servidor virtual de OVHcloud en el Reino Unido: 2 vCore, 4 GB, 40 GB NVMe, Ubuntu 24.04 LTS (no 26.04), con copia automática del proveedor incluida; si 4 GB no bastan, se sube de plan sin migrar |
| C-2 acceso | SSH cerrado por el responsable; la implementación entra con su clave, autorizada en la aprobación; prohibido tocar la configuración de SSH, las claves autorizadas y las cuentas del sistema |
| C-3 dominio | `rentradar.es`; `www` redirige a él. El DNS lo hace el responsable: solo A y AAAA de `@` y `www`; nadie toca MX, TXT de correo, DKIM ni servidores de nombres, y el servicio de correo añade los suyos |
| C-4 registro | Abierto con aprobación manual (ya existe); servicio de correo configurado y su clave exigida antes de abrirlo; borrado de cuenta hecho (032) |
| C-5 panel | Solo por túnel SSH; `/backoffice/` no se expone; sin límite de intentos ni segundo factor; el superusuario se crea en el servidor y solo sirve para aprobar |
| C-6 `/privacy` | Titular y correo de contacto; servidor en el Reino Unido con decisión de adecuación (fuente citada); plazo real de las copias del proveedor, o se dice que no se encontró |
| C-7 demostración | Volcado sin cuentas de prueba, conversaciones, superusuario ni contraseñas de desarrollo; anuncios a una cuenta normal; 10 ciudades × 3 anuncios; se conservan los 25 y se completa; hasta 30 fotos nuevas, fuera del repositorio |
| C-8 terceros | Sin analítica ni terceros nuevos; los mensajes a anuncios llegan solo dentro de la aplicación (el correo es la 013) |

## Criterios de finalización
- Cada RF y RNF con su test automático (ajustes de producción, límites compartidos, dirección del cliente, claves obligatorias, configuración de Compose, textos de `/privacy`) o, si es de infraestructura, su verificación real registrada en `validation.md`, con el comando y el resultado.
- **Mutación obligatoria (seguridad y privacidad)**, cada una hace fallar algún test: volver un límite a la memoria del proceso; aceptar la cabecera de reenvío de cualquier cliente; quitar la exigencia de la clave del correo o de la contraseña de Redis; quitar la redirección a HTTPS o HSTS; dejar la depuración encendida; derivar el origen del canal del host del túnel.
- Petición real desde fuera, con el servidor en producción: puertos cerrados, `http` y `www` redirigen, `/backoffice/` no responde 200, certificado válido, `q` ausente de los registros (RNF-4).
- Navegador, en producción por HTTPS: `/`, `/map`, una ficha y `/privacy` a 375 × 667, 1280 × 800 y 667 × 375 (esta última solo donde la barra cambia), sin errores en consola ni contenido mixto; mapa con teselas, entrada, mensajería con dos cuentas y el canal conectado.
- Restauración de prueba de la copia propia y primera pasada de la limpieza sin borrar (RF-10).
- Los dos anuncios corregidos en producción tras copia propia, con la limpieza en seco en 0 y las conversaciones intactas; la ficha y la tarjeta de los dos anuncios y `/legal`, a 375 × 667 y 1280 × 800, sin errores en consola (RF-6, RF-11).
- Memoria medida en el servidor con la compilación real (RNF-1) y arranque tras reiniciar (RNF-2).
- Los documentos de seguridad y de arquitectura dejan de listar el despliegue como pendiente y anotan lo que queda.
- Suites del backend y del frontend, compilación, análisis estático, `pin-check` y `python-audit` en verde.

## Propuestas mías (no vienen del encargo; el responsable las acepta o las quita)
- **P-1 `/messages/<id>` y barra final** en la lista de rutas del proxy (RF-3): sin ellas, esas páginas darían 404 al recargar.
- **P-2 (descartada) CSP y cabeceras de seguridad** (D-7).
- **P-3 (descartada) DMARC** en observación, para que los receptores sepan qué hacer con el correo que falle SPF y DKIM (RF-7).
- **P-4 (descartada; resuelta de otro modo en el cambio 1) Sección «Titular» de `/legal`**: hoy dice «Pendiente del responsable» y registrar personas sin identificar al titular del servicio es un incumplimiento previsible. En lugar de repetir el texto de RF-8, la sección remite a `/privacy` (RF-11).
- **P-5 `robots.txt`** (resuelta con Q-5): `Disallow: /` total; la demostración no se indexa.
- **P-6 Sin `preconnect` al servidor de teselas**, aunque la memoria del proyecto lo apuntaba: anticiparía una petición a un tercero a quien nunca abre el mapa.

## Decisiones (aclaración)
Todas con recomendación por defecto: aprobar es decir «sí a todas». Máximo diez (reglas locales).
| Decisión | Opciones | Recomendada | Qué evita | Coste |
|---|---|---|---|---|
| D-1 (a) dónde se compila el frontend y cómo llega | A) imágenes construidas en el equipo del responsable con un Dockerfile de varias etapas (Node solo en la etapa de compilación) y enviadas por SSH, sin registro; B) compilar en el servidor; C) compilar fuera y subir solo `dist` | **A** | Node, compiladores y código fuente en el servidor; competir por 4 GB con la base; versiones distintas de las probadas | Cada despliegue sube la imagen entera (cientos de MB, minutos); la plataforma del equipo y la del servidor deben coincidir (los digest son multiplataforma); sin registro no hay caché de capas |
| D-2 (b) qué proxy | A) nginx oficial por digest con el certificado de certbot (o del módulo ACME oficial de nginx si la imagen oficial lo trae); B) Caddy con certificado automático | **A** | Un componente que no sabe limitar conexiones y peticiones por dirección sin un módulo externo y una imagen propia (Caddy), lo que rompe «solo imágenes oficiales por digest» | Más piezas (certbot, tarea de renovación y recarga) y configuración más larga; el límite de conexiones y el tope del cuerpo sí son nativos |
| D-3 servidor HTTP de la API | A) gunicorn síncrono, dependencia nueva fijada con hashes y solo ruedas; B) Uvicorn también para HTTP; C) otro servidor WSGI | **A**, **requiere aprobación expresa** (constitución, principio 1) | B rompe la guarda de descodificación de fotos, que solo vale bajo WSGI | Una dependencia más que auditar (entra en `python-audit` y `pin-check`); dos procesos de API, número fijado por RNF-1 |
| D-4 (c) copia propia de la base | A) sí: volcado nocturno con 7 diarias y 3 semanales, 0600, y copia semanal fuera del servidor tirada desde el equipo del responsable; B) no, solo la del proveedor | **A** | La copia del proveedor es de todo el disco, de hace hasta una semana (o un día) y no se prueba; B arriesga una semana de cuentas y mensajes | Unos cientos de MB de disco y un hueco de tiempo cada noche; la copia fuera depende de una persona; los volcados guardan datos de cuentas borradas hasta 28 días (D-5); sin terceros nuevos |
| D-5 (d) plazo de las copias en `/privacy` | A) «hasta 7 días» para las del proveedor y «hasta 28 días» para las propias; B) solo el proveedor (si D-4 es no) | **A** (7 días es la cota de las dos páginas del proveedor) | Prometer que un borrado es inmediato en todas partes | Un párrafo más; hay que corregirlo si cambia la opción contratada o la retención (Q-3) |
| D-6 Redis y su protección | A) contraseña obligatoria y red interna, sin TLS ni persistencia; B) además TLS | **A** | Redis abierto dentro de la red de Compose a cualquier contenedor comprometido; B añade certificados internos para tráfico que no sale del servidor | Una variable secreta nueva en producción (la pone el responsable); Redis vacío en cada reinicio (RNF-2) |
| D-7 [mío] CSP y cabeceras de seguridad | A) sí, política estricta verificada en el navegador (`default-src 'self'`, imágenes con `data:`/`blob:` y teselas del tercero, `frame-ancestors 'none'`) más HSTS escalonado (1 día y, tras una semana sin incidencias, 1 año), sin subdominios ni precarga; B) no | **A** | XSS con impacto alto y clickjacking; HSTS escalonado evita bloquear el dominio por error | Puede romper el mapa si la lista de orígenes está mal (se verifica en navegador); HSTS no se deshace durante su duración |
| D-8 panel por túnel y sus estáticos | A) segundo puerto del proxy solo en el bucle local que sirve los estáticos y reenvía a la API, con el host local permitido solo para él; B) servir estáticos desde la API con una dependencia nueva; C) `runserver` | **A** | Servir el panel a internet; una dependencia nueva | El host local en los hosts permitidos obliga a que los orígenes del canal no se deriven de ellos (cambio de código con test); las cookies seguras sobre `http` local funcionan en Chrome y Firefox, no en Safari |
| D-9 las diez ciudades (INE) | A) cambiar Bilbao por **Alicante** (la décima, 366 221); B) mantener Bilbao y no decir «las diez mayores» | **A** | Dar por cierta una lista que el INE desmiente | Reubicar 22 de los 25 anuncios (hoy todos en València) y que la categoría case con la ciudad |
| D-10 [mío] salud y la 003 | A) comprobaciones de Compose sin ruta nueva (puerto TCP de la API, `pg_isready`, `redis-cli ping`) y la 003 sigue aplazada; B) implementar la 003 dentro de esta spec | **A** | Ampliar el alcance con un contrato nuevo (dos rutas, límites y su spec propia) y pasar de 15 RF | No hay vida/preparación por HTTP; un servicio colgado con el puerto abierto no se reinicia solo |

### Choques con el código o con lo ya decidido
1. **Copia «semanal»**: el encargo la da por semanal; la guía del proveedor dice diaria única y la ficha de producto, semanal con una semana. El texto de `/privacy` usa la cota de 7 días hasta que se mire el panel (Q-3).
2. **Las sesiones no se invalidan al desplegar** (viven en la base): se documenta lo que sí pasa (canal cortado, pestaña antigua).
3. **El volcado de la base de desarrollo** choca con la regla de no acceder a ella: se resuelve con un comando propio que crea los 30 anuncios en producción, sin tocar desarrollo.
4. **«Sin terceros»** (C-8) y el servidor de teselas: el mapa depende de OpenFreeMap (recibe la dirección IP y la zona vista). Se mantiene con el aviso que ya existe en `/privacy`; alojarlas aparte queda fuera de alcance.
5. **Fotos en almacén de objetos** (010, documentos): se sustituye por el volumen del servidor, que es lo que pide el RF-2.
6. **Hosts permitidos y origen del canal** (RF-4, D-8): hoy el segundo se deriva del primero; hay que desacoplarlos.
7. **Las 25 demos** están todas en València: para 3 por ciudad hay que reubicar 22.
8. **Bandeja de entrada**: C-3 prohíbe tocar el MX; si `admin@rentradar.es` no recibe correo, los avisos de registro y las solicitudes de borrado no llegan a nadie (Q-1).

### Aceptado como riesgo
- Un único servidor: sin alta disponibilidad; cada despliegue y reinicio tiene un corte breve.
- La aplicación usa el usuario propietario de la base para todo (migraciones y ejecución).
- Redis sin persistencia: tras un reinicio, los límites se reinician y los avisos pendientes se pierden.
- Registros del proxy con la dirección IP, rotados en días, sin documentarlos aún en `/privacy` (la sección «Qué datos tratamos» sigue pendiente de texto del responsable; Q-4).
- Sin monitorización: una caída se nota cuando alguien lo avisa.
- Restaurar una copia devuelve cuentas ya borradas; se repiten los borrados a mano.
- El panel sin límite de intentos ni segundo factor (C-5), protegido por el túnel.
- El rendimiento en un móvil Android real de la 016 y el trozo grande del mapa (1,35 MB) no se miden aquí.

### Datos que necesito del responsable
- **Q-1**: ¿en qué buzón se recibe lo que llega a `admin@rentradar.es` (avisos de registro y solicitudes de borrado) y el correo de contacto de `/privacy`, si el MX no se toca?
- **Q-2**: la imagen para `og:image` (propongo una foto propia de la página de inicio, recortada a 1200 × 630).
- **Q-3**: qué opción de copia está contratada y qué plazo muestra el panel del proveedor.
- **Q-4**: el texto de «Quién trata tus datos» y «Qué datos tratamos y para qué» (en RF-8 solo entran titular, contacto, lugar y copias) y si se abre el registro sin él.
- **Q-5**: si `robots.txt` debe permitir indexar la demostración (P-5).

## Resolución de la aprobación
- D-1 a D-3, D-6, D-8, D-10: aprobadas como se recomendaban (D-3: gunicorn aprobado expresamente). D-1 se midió: la imagen de la API pesa 457 MB (161 MB comprimida) y la subida por SSH tarda unos 11 s.
- D-4: volcado nocturno en el servidor, con 7 diarias y 3 semanales; sin copia tirada desde el equipo (la del proveedor ya es externa al disco). D-5: «hasta 7 días» (proveedor) y «hasta 28 días» (propias); como la copia del proveedor puede contener a su vez una copia propia, `/privacy` añade que el máximo conjunto es de unos 35 días.
- D-7: solo lo que exija `check --deploy`, con HSTS escalonado; sin CSP. D-9: Alicante en lugar de Bilbao; se reubican 22 de los 25 anuncios y el bien pausado se activa para que cada ciudad muestre tres.
- P-1 y P-6 se quedan; P-2, P-3 y P-4 quedan fuera; P-5, con `Disallow: /` total.
- Q-1: `admin@rentradar.es` es un buzón del responsable en su proveedor de correo (el MX no se toca) y es el contacto de `/privacy`. Q-2: foto de portada con el original de mayor resolución que exista fuera del repositorio, sin ampliar. Q-3: copia automática estándar del proveedor, sin opciones de pago; se dice «hasta 7 días». Q-4: textos redactados desde el código real; el registro no se abre sin ellos. Q-5: no indexar.
- El titular y el contacto de `/privacy` se añaden en un commit propio, con el texto exacto que autoriza el responsable.
- El catálogo se carga con un comando propio (no con un volcado de la base de desarrollo).

## Cambio 1 (17-12-2026, respuesta del responsable a la parada 3)
- Catálogo (los datos de una instalación nueva): una foto por anuncio y solo donde encaja; «Barbacoa de obra con mesa» pasa a «Barbacoa de bola con ruedas»; «Piscina con zona de césped» lleva solo la foto rectangular y una descripción que dice lo que se ve; las otras cuatro fotos salen del catálogo y de `/legal`; ningún otro cambio (RF-6).
- Sin código nuevo para ajustar lo que ya existe: el comando queda como estaba. La instalación ya hecha se corrige una sola vez a mano, con copia antes y con los servicios del proyecto (RF-6).
- `/legal`: se quitan los dos «Pendiente del responsable»; «Titular» remite a `/privacy`; «Condiciones de uso» desaparece hasta la 014 (RF-11). Sin el nombre del titular en el cambio.
- Sin tareas nuevas: todo entra en T10 como criterios.

## Cambio 2 (17-12-2026, respuestas del responsable a las paradas 4 y 5)
- `/privacy` (RF-8): se añaden las secciones «Mensajes entre usuarios» y «Cómo ejercer tus derechos». Dicen qué se guarda de un mensaje, quién lo ve y qué pasa con él al borrar la cuenta; los derechos del RGPD, el correo de contacto, el plazo de un mes y la reclamación ante la autoridad de control; y que el servicio de correo envía desde su región de Irlanda. Se redactan desde el código real.
- Se quita el aviso que llevaban las páginas legales debajo de cada sección: en la aplicación no queda ninguna frase «Pendiente del responsable» (RF-8, RF-11).
- API (RF-2): gunicorn arranca sin socket de control, porque el usuario de la aplicación no tiene dónde crearlo y el arranque registraba un error. Sin cambio de comportamiento.
- Sin tareas nuevas ni RF nuevos (siguen 11 RF y 10 tareas): todo entra en T10 como criterios.

## Cambio 3 (22-12-2026, cierre de la spec 036)
- Catálogo: los anuncios con una foto válida la llevan, también de Pixabay, Wikimedia Commons y StockSnap, con CC0, dominio público o CC BY 2.0 además de las licencias anteriores. Sin cambios de texto en los anuncios (RF-6).
- `/legal`: un crédito por foto; las CC BY con título de la obra y enlace a la licencia; la presentación del grupo deja de decir que se citan por cortesía, porque con CC BY citar es obligatorio, y añade que las fotos están recortadas y reducidas (RF-6).
- La revisión de cada foto deja de exigir que no se vea ninguna marca: se admite como detalle del propio bien (RF-6).
- El comando no cambia: solo añade fotos a un anuncio que tiene 0.
