# Spec 032 — Borrado de cuenta desde el panel de administración
Estado: implementada
Depende de: spec 004 (cuentas), spec 005 (bienes), spec 010 (fotos), spec 027 (panel de administración y cuentas aprobadas), spec 030 (mensajería), spec 031 (alias).
Relacionada con: spec 014 (cuenta y legal: el botón de borrado en el perfil), spec 011 (despliegue), spec 013 (correo).
Cambia de otras specs: la 027 (el panel ya no es «sin borrado»: gana una acción propia), la 030 (la conversación sobrevive a una de sus partes, el contrato de la conversación gana un campo y un valor nulo, y `/privacy` deja de decir «sin límite de tiempo»), la 031 (el alias se borra con la cuenta) y la 004, la 005 y la 010 (la cuenta, los bienes y las fotos solo se borran por el procedimiento de esta spec; sus claves protegidas se mantienen).

## Contexto y objetivo
Hoy una cuenta con bienes, fotos o mensajes no se puede borrar: todas las relaciones hacia ella protegen contra el borrado. Es un bloqueo legal (derecho de supresión, RGPD art. 17) y técnico a la vez, y debe resolverse antes de abrir el registro al público.

Alcance decidido por el responsable (15-12-2026): el borrado se hace **solo desde el panel de administración, a petición de la persona por correo**. No hay botón en el perfil (eso es la 014). El objetivo es quitar el bloqueo con el mínimo alcance posible. La cuenta se borra de verdad (no se anonimiza ni se desactiva).

**Privacidad:** esta spec toca datos personales de terceros en las dos direcciones: lo que se borra de quien se va (cuenta, alias, bienes, fotos, mensajes) y lo que sigue viendo la otra parte de cada conversación. Por eso lleva mutación obligatoria en sus tests de privacidad.

### Hechos de partida (leídos del repositorio y medidos el 15-12-2026)
Marcados [cierto] (comprobado en el código o medido), [probable] (deducido, sin comprobar) o [suposición].
- [cierto] **El panel de administración solo gestiona cuentas**: lista, ficha y la acción «Aprobar». Hoy **no permite borrar**: la 027 lo cerró y dos tests lo vigilan (no se ofrece «borrar seleccionados» y la página de borrado da 403).
- [cierto] **Las claves hacia la cuenta protegen contra el borrado** en el bien (propietario), la conversación (interesado y propietario) y el mensaje (autor); además la conversación protege al bien y la foto protege al bien. Solo el contador de subidas de fotos cae con la cuenta. La base de datos tampoco admite borrar una cuenta a la que aún apunta una conversación: las claves no llevan acción de borrado en la base, la cascada es de Django.
- [cierto] **No existe el estado «bien eliminado».** El bien solo es activo o pausado. La 030 lo menciona como «hoy inalcanzable» pero el código no lo trata: esta spec lo define. La única vía para que un bien desaparezca es el borrado de su propietario.
- [cierto] **El borrado en cascada no toca ficheros.** Cada foto es un registro más dos ficheros en un volumen. Existe una orden manual que busca y borra ficheros sin registro, con una edad mínima de 24 horas por defecto, sin programar (la programación es de la 011).
- [cierto] **La mensajería deriva «la otra parte» de las claves a cuentas de la conversación**, toma su alias en la misma consulta, y calcula «mío» comparando el autor con quien pregunta. Una conversación sin mensajes no sale en la bandeja del propietario. El contrato solo envía el papel de quien pregunta; el de la otra parte se deduce de él.
- [cierto] **Hoy, enviar a una conversación que ya no existe para esa persona** da el mismo 404 uniforme que lo ajeno o inexistente, y el cliente lo muestra como «Esta conversación ya no está disponible.».
- [cierto] **Las sesiones viven en la base de datos** y su fila no lleva ninguna columna de cuenta. Una sesión de una cuenta que ya no existe no autentica (solo se admiten cuentas activas). El canal de tiempo real revalida la sesión cada 30 s y se cierra con el código de sesión terminada.
- [cierto] **El aviso de tiempo real lleva solo el identificador de la conversación y un contador**; el reparto usa un grupo por cuenta y no guarda contenido.
- [cierto] **El texto de una cuenta en el historial del panel es «User N»** (sin correo ni alias) desde el primer commit del modelo: ninguna entrada anterior del historial puede haberlo guardado. La acción «Aprobar» no escribe en el historial. Las filas reales de la base de desarrollo no se han consultado (regla del proyecto).
- [cierto] **Los contadores de límites viven en memoria de cada proceso**; ninguna clave lleva el correo en claro (la de entrada usa un resumen con sal) y expiran solos. [probable] Los de cambios de alias y de lecturas usan el identificador numérico de la cuenta.
- [cierto] **El correo de aviso de cada registro lleva el correo de la cuenta nueva** y sale por la consola del servidor o por el servicio de correo; no se puede retirar desde la aplicación.
- [cierto] **`/privacy` dice hoy** que los mensajes se conservan «sin límite de tiempo» y que el borrado de cuenta «aún no existe»; un test vigila esa frase.
- [cierto] **El panel no limita los intentos de entrada ni tiene segundo factor** (docs de seguridad); su acceso por túnel y SPF/DKIM son de la 011.
- [cierto] **El registro está cerrado** (027): las cuentas nuevas nacen pendientes de aprobación.
- [cierto] **El cliente valida las respuestas con esquemas estrictos**: un campo nuevo o un valor nulo no previsto da «respuesta inválida» si el contrato y el cliente no cambian a la vez.
- [cierto] **Cachés públicas, medidas con peticiones reales**: la lista y la ficha de un bien salen con `public, max-age=60`; las fotos (miniatura y grande), con `public, max-age=300`.
- [cierto] **Línea base**: backend 5 717 pruebas pasadas y 58 omitidas; vitest 94 ficheros y 3 258 pruebas.

### Comprobación de D-3 en el código
D-3 admite valores nulos en las tres claves de la conversación sin cambiar su acción de borrado. Comprobado:
- [cierto] **Unicidad (bien, interesado)**: en la base, los nulos son distintos entre sí; no bloquea ni protege a las filas con clave nula.
- [cierto] **«Interesado distinto de propietario»**: la restricción es `NOT (interesado = propietario)`; con un nulo da «desconocido» y la base la acepta.
- [cierto] **Predicados de participante y bandeja**: comparan con el identificador de quien pregunta; una clave nula no coincide con nadie, así que la conversación solo la ve la parte superviviente. El papel por omisión («propietario») sigue siendo correcto para quien queda.
- [probable] Las uniones por la clave del bien y de la otra cuenta pasan a ser opcionales y devuelven nulos.
- **No basta con la migración.** Para que lo anterior funcione hay que cubrir, y el plan lo detallará: (a) el contrato exige hoy un bien con identificador y título, y `availability` se calcula con el estado del bien; (b) el envío avisa a las dos claves de la conversación y con una nula intentaría avisar a «nadie»; (c) la actividad de la conversación y los no leídos se guardan o se calculan sobre mensajes que el borrado elimina; (d) el cliente rechaza un bien nulo.

### Migración (descrita, no ejecutada)
- Una migración nueva de la mensajería que cambia las tres claves de la conversación (bien, interesado, propietario) a «admite nulo», sin tocar su acción de borrado ni sus restricciones. [probable] En la base son tres `ALTER COLUMN … DROP NOT NULL`: solo metadatos, sin reescribir la tabla; se verificará con `sqlmigrate` sobre la base de test cuando exista.
- **Nombre previsto**: `messaging.0002_conversation_nullable_keys`.
- **Vuelta atrás**: devolver las columnas a «no nulo». La base solo lo admite si ninguna conversación tiene una clave nula, así que la vuelta atrás exige borrar antes las conversaciones con alguna clave nula (con sus mensajes, que son el historial de la parte superviviente). En desarrollo solo hay datos de prueba. El plan fija si ese borrado lo hace la propia migración inversa o un paso previo explícito.
- La migración se aplica con orden expreso del responsable; ninguna orden de esta fase la ejecuta.

## Usuarios
- **Visitante / usuario con sesión**: no puede borrar nada. Si su cuenta se borra, deja de tener sesión.
- **Parte superviviente**: la otra persona de cada conversación de la cuenta borrada; conserva la conversación y sus propios mensajes.
- **Superusuario**: único que borra cuentas, desde el panel, de una en una.
- **Personal sin ser superusuario**: ve el panel según sus permisos actuales; no ve el borrado.

## Historias de usuario
- HU-1. Como persona con cuenta, quiero pedir por correo que se borre mi cuenta y que desaparezcan mis datos, para ejercer mi derecho de supresión.
- HU-2. Como responsable, quiero borrar una cuenta desde el panel con una confirmación clara, para atender las solicitudes sin tocar la base de datos.
- HU-3. Como persona que hablaba con una cuenta que se ha borrado, quiero conservar mi conversación y mis mensajes y saber que la otra cuenta ya no existe.
- HU-4. Como visitante de `/privacy`, quiero saber cómo pedir el borrado y qué ocurre con mis datos.

## Definiciones
- **Cuenta borrada**: cuenta que ha dejado de existir. No se recupera ni se reutiliza su identificador.
- **Parte superviviente**: la otra persona de una conversación en la que una de las partes se ha borrado.
- **Personal**: cuenta con la marca de personal o de superusuario.
- **Conversación sin mensajes tras el borrado**: la que, una vez borrados los mensajes de la cuenta, no tiene ningún mensaje.
- **Cifras del momento**: los recuentos que la confirmación calcula al mostrarse; no se reservan hasta confirmar.

## Requisitos funcionales
Nueve RF (tope 15, objetivo ~8).

### Confirmar
- RF-1: CUANDO un superusuario elige «Eliminar la cuenta seleccionada» sobre una sola cuenta que no es de personal (desde la ficha o desde la lista), EL SISTEMA muestra una confirmación con las cifras del momento y el recordatorio de verificación, y no borra nada hasta que se confirma.
  - La cuenta puede estar activa o pendiente de aprobación.
  - La confirmación enseña el correo de la cuenta (el panel ya lo muestra al responsable) y las cifras: bienes, fotos, mensajes escritos por la cuenta, conversaciones que se borrarán por quedarse sin mensajes y conversaciones que se conservarán para la otra parte.
  - Las cifras pueden cambiar entre mostrar y confirmar: el borrado actúa sobre lo que haya al confirmar, y la confirmación lo avisa (límite registrado).
- RF-2: SI la selección está vacía, tiene más de una cuenta, la cuenta es de personal o ya no existe al confirmar, ENTONCES EL SISTEMA no borra nada y lo dice con un mensaje del panel, sin detalles internos.
  - Una confirmación repetida (doble clic, dos superusuarios a la vez) borra una sola vez y la segunda recibe «La cuenta ya no existe.».

### Borrar
- RF-3: CUANDO se confirma el borrado, EL SISTEMA borra, en una sola operación indivisible, la cuenta, su alias, todos sus bienes, los registros de todas sus fotos, todos los mensajes que escribió, su contador de subidas y las conversaciones que se quedan sin mensajes; si algo falla, no se borra nada.
  - Las conversaciones que se conservan dejan de apuntar a la cuenta borrada antes de borrarla.
  - Los bienes con conversaciones conservadas dejan esas conversaciones sin bien.
  - Si la operación falla, el panel lo dice («No se ha podido eliminar la cuenta. No se ha borrado nada.») y la cuenta queda como estaba.
- RF-4: CUANDO la base de datos ha confirmado el borrado, EL SISTEMA borra los ficheros de las fotos de la cuenta.
  - SI alguno no se puede borrar, ENTONCES EL SISTEMA no deshace el borrado, avisa en el panel de cuántos ficheros han quedado y lo registra sin rutas, claves ni datos personales; los ficheros que queden son huérfanos para la limpieza existente.
  - No se guarda ninguna lista de ficheros pendientes: si el proceso se interrumpe tras confirmar, los ficheros quedan huérfanos igual.
  - Nunca queda un registro de foto sin sus ficheros.

### Lo que ve la otra parte
- RF-5: CUANDO se borra una cuenta con conversaciones, EL SISTEMA conserva cada una que aún tiene mensajes para la parte superviviente, con los mensajes que ella escribió, y la deja de mostrar a quien no sea participante como siempre.
  - La última actividad y los mensajes sin leer de la parte superviviente se calculan sobre lo que queda: los mensajes borrados no cuentan ni como último mensaje ni como sin leer.
  - Una conversación que se queda sin mensajes se borra entera y la otra parte deja de verla, sin aviso.
  - No se avisa en tiempo real a la otra parte: lo ve al volver a leer la bandeja o la conversación.
- RF-6: CUANDO la parte superviviente abre su bandeja o la conversación, EL SISTEMA marca que la otra parte está eliminada, no entrega su alias y la muestra como «Cuenta eliminada», sin papel y sin ningún otro dato suyo; si el bien ya no existe, lo muestra como «Bien eliminado».
  - Un bien que sigue existiendo se muestra como hoy.
  - El bien eliminado no tiene título, foto ni enlace a la ficha; su miniatura es la imagen de la categoría «Otros», que ya existe en el proyecto y que el cliente ya usa como respaldo de cualquier categoría desconocida (no se crea ningún fichero de imagen).
  - La conversación sigue pudiendo leerse y marcarse como leída.
  - «Contactar» sobre un bien borrado responde como sobre un bien inexistente (030).
- RF-7: SI la parte superviviente envía un mensaje a una conversación cuya otra parte ya no existe, ENTONCES EL SISTEMA no guarda nada y responde con el mismo 404 uniforme que ya existe; la interfaz sustituye el cuadro de escribir por un texto.
  - Si la pantalla estaba abierta antes del borrado, el envío da «Esta conversación ya no está disponible.» (texto existente).
  - Un envío que pierde una carrera con el borrado recibe esa misma respuesta, nunca un error del servidor.
  - Con la otra parte eliminada no se muestra la franja «podéis seguir escribiéndoos» de los bienes pausados: el texto que sustituye al cuadro de escribir ya dice que no se puede escribir.

### Registro
- RF-8: CUANDO se borra una cuenta, EL SISTEMA deja en el historial del panel una entrada con la cuenta como «User N», la hora y quién la borró, y nada más.
  - Ni el correo ni el alias entran en la entrada.
  - Las entradas anteriores de esa cuenta en el historial (si las hay) solo llevan «User N» y no se tocan.

### Privacidad
- RF-9: CUANDO una persona abre `/privacy`, EL SISTEMA le explica cómo pedir el borrado, qué se borra, qué conserva y ve la otra parte, qué queda tras el borrado y en qué plazo se atiende, y deja de decir que los mensajes se conservan «sin límite de tiempo» y que el borrado «aún no existe».
  - Dice que la petición se atiende cuando llega desde el correo de la cuenta y se confirma respondiendo al correo del responsable.
  - El texto sigue marcado «pendiente de revisión legal». El texto, palabra por palabra, está en «Textos nuevos».

## Requisitos no funcionales
Ocho RNF.

### Seguridad y permisos
| Recurso | Visitante | Usuario con sesión | Personal sin ser superusuario | Superusuario |
|---|---|---|---|---|
| Acción «Eliminar la cuenta seleccionada» | entrada del panel | entrada del panel | no se ofrece | sí, sobre una cuenta que no es de personal |
| Acción y página estándar de borrado de Django sobre cuentas | entrada del panel | entrada del panel | 403 | 403 |
| Conversación con una cuenta eliminada | rechazo sin datos | solo la parte superviviente; un tercero, 404 uniforme | — | sin herramienta de lectura |

- RNF-1 (permisos): solo un superusuario ve y ejecuta la acción; la acción estándar «borrar seleccionados» y la página estándar de borrado de Django no están disponibles para ninguna cuenta. Cada fila de la tabla tiene su test; la protección CSRF del panel la garantiza Django y no se prueba aquí.
- RNF-2 (privacidad, con mutación): tras el borrado no queda ningún mensaje escrito por la cuenta en la base de datos y el alias de la cuenta borrada no sale en ninguna respuesta de la parte superviviente (bandeja, cabecera, historial, avisos en tiempo real).
- RNF-3 (guarda): una orden de borrado directa sobre una cuenta con bienes, mensajes o conversaciones sigue fallando por la protección de las claves; el borrado solo ocurre por el procedimiento de esta spec, que vive en un servicio y que el panel solo invoca.
- RNF-4 (sesiones): tras el borrado, la cookie de sesión antigua no está autenticada en la API y el canal de tiempo real abierto con ella se cierra en la siguiente revalidación (30 s) y, como máximo, en 60 s. La fila de sesión no se borra: caduca sola (14 días) o con la limpieza de sesiones de Django.
- RNF-5 (recurso ajeno): un tercero que pide, lee, marca como leído o escribe en una conversación con una cuenta eliminada recibe el mismo 404, con el mismo cuerpo y cabeceras, que ante una conversación inexistente; un visitante recibe el rechazo de falta de sesión sin datos.
- RNF-6 (contrato): el contrato publicado (`openapi.json`), los tipos generados y el esquema del cliente cambian en el mismo commit; el cliente trata como respuesta inválida la forma anterior, y un test del desfase lo vigila. Contrato nuevo: en la conversación y en la bandeja, un booleano «la otra parte está eliminada», el alias nulo y, cuando el bien ya no existe, el bien nulo.
- RNF-7 (datos que no se borran, declarados): ver «Datos que quedan».
- RNF-8 (rendimiento): la bandeja sigue sin hacer una consulta por conversación; la confirmación calcula sus cifras con un número constante de consultas.

### Datos que quedan (límites declarados)
- **Historial del panel**: «User N», la hora y quién borró. No lleva correo ni alias, pero el número, la hora y el buzón de la petición permiten relacionarlos: es un dato seudónimo, no anónimo. [cierto]
- **Caché pública de la ficha, la lista y las fotos**: tras el borrado, el bien puede seguir viéndose hasta 60 s y sus fotos hasta 300 s en cachés del navegador o intermedias; no hay forma de retirarlas antes. [cierto, medido]
- **Filas de sesión**: quedan hasta caducar (14 días), con el identificador numérico y un resumen de la contraseña; no autentican. [cierto]
- **Contadores de límites y reparto en Redis**: identificadores numéricos o resúmenes con sal, sin contenido; expiran solos. [cierto la memoria de los límites; probable el reparto]
- **Registro de la consola del servidor y correo de aviso del registro** (también de cuentas pendientes) con el correo de la cuenta: fuera del control de la aplicación (011). [cierto]
- **Correo de la petición y de su confirmación** en el buzón del responsable: fuera de la aplicación. [cierto]
- **Mensajes de la parte superviviente** que citen o mencionen a la persona borrada: son de la superviviente y se conservan.
- **Copias de seguridad**: no existen todavía [suposición]; se decidirá en la 011.

### Accesibilidad y móvil
- Las pantallas de la mensajería que cambian («Cuenta eliminada», «Bien eliminado» y el texto que sustituye al cuadro de escribir) se verifican en navegador a 375 × 667, 1280 × 800 y 667 × 375: sin desbordes, el estado dicho con texto y no solo con color, el texto anunciado a lectores de pantalla.
- El panel no es un diseño propio del proyecto: su confirmación se verifica en el navegador a los mismos anchos, sin errores en consola.

## Casos límite
- Cuenta sin bienes, mensajes ni conversaciones, o pendiente de aprobación: se borra con la confirmación vacía.
- Cuenta con 200 bienes y 10 fotos por bien: una sola operación; no hay tope de tiempo y la petición del panel espera (límite; la medición es opcional y se hace en la base de test con 25 bienes de 10 fotos cada uno).
- Dos conversaciones del mismo interesado con el mismo propietario, en bienes distintos: ambas se conservan para la superviviente.
- Las dos partes de una conversación se borran una después de otra: al borrar la segunda, la conversación se borra entera.
- Conversación en la que solo escribió la cuenta borrada, o que el interesado abrió sin escribir y cuyo propietario se borra: sin mensajes tras el borrado, se borra entera.
- Conversación abierta en la pantalla de la superviviente durante el borrado: sigue viendo los mensajes de la cuenta borrada hasta que recarga (sin aviso); si escribe, recibe el 404 de RF-7.
- La campana de la superviviente puede seguir contando una conversación cuyos mensajes sin leer ya no existen, hasta que recarga.
- Un cursor de bandeja emitido antes del borrado y que apunta a una conversación borrada: se rechaza como cualquier cursor que ya no vale.
- Superusuario que selecciona su propia cuenta o la de otro miembro del personal: se rechaza (RF-2).
- Cuenta borrada con la sesión abierta en varias pestañas: todas pierden la sesión (RNF-4).
- El volumen de fotos no responde o el proceso muere tras confirmar: la cuenta ya está borrada y los ficheros quedan huérfanos (RF-4).
- Dos superusuarios borran la misma cuenta a la vez: se borra una vez; el segundo recibe «La cuenta ya no existe.» (RF-2).
- El mismo correo se registra de nuevo: es una cuenta nueva, pendiente de aprobación, sin ningún historial de la anterior.
- Una acción de la cuenta en curso durante el borrado: el envío que pierde la carrera recibe la respuesta existente de «no encontrado», nunca un error del servidor. Abrir una conversación o subir una foto de la propia cuenta en esa ventana de milisegundos puede dar un error del servidor, y su siguiente petición ya es 401 (límite, D-8); las ventanas exactas de carrera no se prueban.

## Fuera de alcance
- Botón de borrado en el perfil, confirmación por contraseña o por correo desde la aplicación, plazos de gracia y recuperación (014).
- Borrar cuentas de personal o de superusuario (queda fuera de alcance por D-1).
- Borrar varias cuentas a la vez.
- Descarga de datos (portabilidad), borrado selectivo (solo los mensajes, solo un bien) y borrado de bienes por su dueño.
- Correo de confirmación al borrar (013): el responsable responde a mano.
- Moderación, bloqueo y denuncia; anonimizar en lugar de borrar.
- Borrado de sesiones, de memoria de límites, de Redis, de registros o de copias más allá de lo que expiran solos (011).
- Programar la limpieza de ficheros huérfanos (011).
- Aviso en tiempo real a la otra parte.
- Segundo factor, límite de intentos y acceso por túnel al panel, y SPF/DKIM (011).

## Criterios de finalización
- Cada RF y RNF con su test automático o, si es de interfaz, su verificación en navegador registrada.
- **Mutación obligatoria (privacidad y seguridad)**, cada una hace fallar algún test: quitar el borrado de los mensajes de la cuenta; quitar la anulación del alias en la respuesta de la parte superviviente (en el servidor y en el cliente, cada una por separado); quitar el recálculo de la actividad y los no leídos; quitar el borrado de los ficheros; quitar la comprobación de «cuenta de personal»; quitar el 404 uniforme del tercero.
- Tests de recurso ajeno (constitución, principio 5): tercero que lee una conversación con cuenta eliminada (404 uniforme), tercero que intenta escribir y superviviente que escribe (RF-7).
- Petición real de punta a punta con dos cuentas de prueba: borrar una y comprobar con la API que la otra sigue viendo la conversación como «Cuenta eliminada» y que no sale ningún dato de la borrada; con fotos reales en el volumen, borradas.
- Navegador: `/privacy`, la confirmación y el resultado del panel, y la bandeja, la cabecera y el sustituto del cuadro de escribir de la superviviente, a 375 × 667, 1280 × 800 y 667 × 375, sin errores en consola.
- El contrato, los tipos generados y el esquema del cliente cambian en el mismo commit, con el control de desfase en verde.
- Los documentos de seguridad y de arquitectura dejan de listar el borrado de cuenta, el alias y los mensajes como pendientes de la 014 para lo que esta spec resuelve, y anotan lo que queda.
- Suites del backend y del cliente, compilación y análisis estático en verde; migraciones sin pendientes.

## Textos nuevos (palabra por palabra, para la maqueta)

### Mensajería
| Dónde | Texto |
|---|---|
| Nombre de la otra parte, en la bandeja y en la cabecera | `Cuenta eliminada` (sin papel y sin alias) |
| Título del bien cuando ya no existe | `Bien eliminado` |
| Miniatura del bien cuando ya no existe | imagen de la categoría «Otros» (la que ya existe como respaldo), decorativa y sin texto alternativo |
| Sustituto del cuadro de escribir | `Esta cuenta ya no existe, así que no puedes enviar más mensajes en esta conversación.` |
| Error al enviar con la pantalla ya abierta (texto existente) | `Esta conversación ya no está disponible.` |

### Panel de administración
| Dónde | Texto |
|---|---|
| Acción, en la lista y en la ficha | `Eliminar la cuenta seleccionada` |
| Título de la confirmación | `¿Eliminar esta cuenta?` |
| Línea de la cuenta | `Cuenta: {correo}` |
| Qué se borra | `Se borrarán:` y una lista con `{bienes}`, `{fotos}`, `{mensajes} de la cuenta` y `{conversaciones_borradas} que se quedan sin mensajes`, donde cada cifra lleva su sustantivo en singular o plural según el número |
| Qué se conserva | `Se conservará {conversaciones_conservadas} para la otra parte, con sus propios mensajes. La otra parte verá «Cuenta eliminada».` y, en plural, `Se conservarán {conversaciones_conservadas} para la otra parte, con sus propios mensajes. La otra parte verá «Cuenta eliminada».` |
| Singular y plural | `1 bien` y `N bienes`; `1 foto` y `N fotos`; `1 mensaje` y `N mensajes`; `1 conversación` y `N conversaciones`; `1 fichero` y `N ficheros`. El cero va en plural (`0 bienes`). El verbo de «quedan sin mensajes» y «quedan para la limpieza» concuerda: `1 conversación que se queda sin mensajes`, `N conversaciones que se quedan sin mensajes` |
| Aviso de cifras | `Las cifras son las de este momento y pueden cambiar si la cuenta envía o recibe mensajes antes de que confirmes.` |
| Recordatorio de verificación | `Comprueba que la petición llegó desde el correo de esta cuenta y que la persona la ha confirmado respondiendo a tu correo. Esta acción no se puede deshacer.` |
| Botones | `Sí, eliminar la cuenta` y `No, volver` |
| Éxito | `Cuenta eliminada.` |
| Éxito con ficheros pendientes | `Cuenta eliminada. No se ha podido borrar 1 fichero de fotos: queda para la limpieza de ficheros huérfanos.` y, en plural, `Cuenta eliminada. No se han podido borrar {n} ficheros de fotos: quedan para la limpieza de ficheros huérfanos.` |
| Fallo | `No se ha podido eliminar la cuenta. No se ha borrado nada.` |
| Selección vacía | `Selecciona una cuenta para eliminarla.` |
| Más de una cuenta | `Selecciona una sola cuenta para eliminarla.` |
| Cuenta de personal | `Las cuentas del personal no se pueden eliminar desde el panel.` |
| Cuenta que ya no existe | `La cuenta ya no existe.` |

### Política de privacidad (sección «Mensajes entre usuarios» y «Cómo ejercer tus derechos»)
Sustituye el párrafo de conservación y añade el del borrado. Los plazos son los de D-11:
- Conservación (sustituye a «Se conservan sin límite de tiempo…»): `Los mensajes se conservan mientras exista la cuenta de la persona que los escribió; no hay borrado automático. En esta versión nadie puede editar ni borrar un mensaje suelto.`
- Borrado de la cuenta: `Puedes pedir que se elimine tu cuenta escribiendo a admin@rentradar.es desde el correo de la cuenta. Te responderemos a ese correo para confirmar que la petición es tuya y, una vez confirmada, la eliminaremos en el plazo de un mes. Se borran tu cuenta, tu alias, tus bienes con sus fotos y los mensajes que has escrito. La otra persona de cada conversación conserva la conversación y sus propios mensajes y verá «Cuenta eliminada» en lugar de tu alias; una conversación que se queda sin mensajes se borra entera. Si más adelante quieres volver, tendrás que registrarte de nuevo como cuenta nueva, sin tu historial.`
- Qué queda: `Tras eliminarla se conserva el registro interno de que se eliminó (la fecha y un número interno, sin tu correo ni tu alias) y el correo de tu petición y de su confirmación durante 12 meses. Las fotos y la ficha de tus bienes pueden seguir viéndose en la memoria del navegador hasta 5 minutos.`

## Decisiones
Una sola serie D-n, todas decididas por el responsable (15-12-2026). Ninguna queda abierta.
| Decisión | Estado | Elegida | Qué evita |
|---|---|---|---|
| D-1 quién y cómo | tomada | Solo un superusuario, con una acción propia del panel, y solo sobre cuentas sin marca de personal ni de superusuario; la acción y la página estándar de borrado de Django para cuentas se desactivan | Borrar personal (último superusuario, historial de acciones que cae con la cuenta) y la página estándar, bloqueada por las claves protegidas |
| D-2 una por vez | tomada | Una cuenta por acción; más de una se rechaza sin borrar nada; las cifras de la confirmación son las del momento y su desfase es un límite registrado | Selecciones masivas por error y cifras que prometen lo que no ocurre |
| D-3 modelo de «Cuenta eliminada» | tomada | Se mantienen las claves protegidas en bienes, fotos y mensajes; borra un servicio, en orden explícito y en una transacción; solo las tres claves de la conversación admiten nulo (sin cambiar su acción de borrado) y el servicio las deja nulas antes de borrar la cuenta | Perder la conversación de la otra parte, y que un borrado directo pase sin pasar por el servicio |
| D-4 ficheros | tomada | Tras confirmar la transacción; si falla alguno o el proceso muere, quedan huérfanos para la limpieza existente (programarla es de la 011); sin lista de pendientes; la caché pública queda como límite con las cifras medidas (60 s y 300 s) | Registros de foto sin fichero y una tabla nueva de pendientes |
| D-5 sesiones | tomada | Sin requisito funcional: un requisito no funcional con test (la cookie antigua no autentica y el canal se cierra en la siguiente revalidación); la fila no se borra | Localizar filas de sesión sin columna de cuenta |
| D-6 conversaciones | tomada | Se borra entera toda conversación que se quede sin mensajes; la otra parte deja de verla, sin aviso; el mismo correo puede registrarse de nuevo como cuenta nueva sin historial | Conversaciones vacías y huérfanas, y una «reapertura» que recupera datos |
| D-7 contrato | tomada | Un booleano «la otra parte está eliminada» y el alias nulo; la interfaz muestra «Cuenta eliminada» sin papel y sin cuadro de escribir; revelar que se eliminó es decisión del responsable; el contrato y el cliente cambian en el mismo commit | Un estado por cada causa y un cliente que rechaza la forma nueva |
| D-8 carreras | tomada | Lo que pierde una carrera con el borrado recibe la respuesta existente de «no disponible» (el 404 uniforme), nunca un error del servidor; solo se prueba el caso determinista (escribir en una conversación cuya otra parte ya no existe); las ventanas de carrera, límite | Tests no deterministas |
| D-9 identidad | tomada | Procedimiento y no código: solo se atiende la petición enviada desde el correo de la cuenta y confirmada respondiendo a un correo del responsable (una frase en `/privacy`); se pueden borrar cuentas pendientes; SPF, DKIM y el acceso al panel por túnel son de la 011 y el riesgo del panel se declara como límite | Código de verificación que no sustituye al procedimiento |
| D-10 registro | tomada | La entrada del historial lleva solo «User N», la hora y quién borró; se comprobó que las entradas anteriores de la cuenta no guardan correo (el texto del modelo es «User N» desde su primer commit), así que el servicio no las borra; «sin datos personales» pasa a «seudónimo» | Prometer un anonimato que el número y la hora no dan |
| D-11 plazos de `/privacy` | tomada | Atender la petición en el plazo de un mes desde la confirmación (RGPD, art. 12.3); conservar el correo de la petición y de su confirmación 12 meses como prueba de haberla atendido; los mensajes, mientras exista la cuenta, sin borrado automático; revisión legal pendiente | Dejar «sin límite de tiempo» o prometer un plazo que no se cumple |
| D-12 bien nulo en el contrato | tomada | Cuando el bien ya no existe, el bien de la conversación llega nulo y la interfaz muestra «Bien eliminado» con la imagen de la categoría «Otros», que ya existe (el bien solo desaparece con el borrado de su propietario, así que es siempre a la vez que «Cuenta eliminada»); no se guarda una copia del título ni de la foto | Conservar datos del propietario borrado, un título «fantasma» y un fichero de imagen nuevo |
| D-13 respuesta de D-8 | tomada | «La respuesta que ya existe» es el 404 uniforme de la mensajería con el texto existente «Esta conversación ya no está disponible.»; hoy no hay otra respuesta específica de «no disponible» al enviar | Inventar un código nuevo |

## Riesgos aceptados
- El panel no limita intentos de entrada ni tiene segundo factor hasta la 011: una sesión de superusuario comprometida puede borrar cuentas (una a una, D-2) de forma irreversible. Lo mitigan el historial y la confirmación.
- La petición por correo se confirma por procedimiento, no por código; un error humano borra una cuenta ajena sin vuelta atrás.
- Las cifras de la confirmación pueden quedar desfasadas (D-2); la caché pública conserva bienes y fotos hasta 5 minutos (D-4); la campana y la conversación abierta de la superviviente se actualizan al recargar (sin tiempo real).
- Los ficheros que fallen o queden por una interrupción siguen en el volumen hasta que alguien ejecute la limpieza (hoy manual y con 24 horas de edad mínima).
- El correo de la cuenta sigue en la consola del servidor, en el servicio de correo del aviso del registro y en el buzón de la petición.
- Los mensajes de la parte superviviente que mencionen a la persona borrada se conservan.
- Una cuenta con muchos bienes tarda más en borrarse y no hay tope de tiempo.
- Nada en la base impide una conversación con las dos partes nulas; la evita el servicio.

## Dudas abiertas
Ninguna.
