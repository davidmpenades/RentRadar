# Spec 031 — Alias visible en la mensajería
Estado: implementada
Depende de: spec 009 (sesión y salida), spec 015 (entrada y vuelta a la página de origen), spec 027 (cuentas aprobadas), spec 028 (perfil de usuario), spec 030 (mensajería).
Relacionada con: spec 014 (cuenta, moderación y borrado), spec 029 (rediseño del perfil, aún sin spec).
Cambia de otras specs: la 030 (la otra parte deja de verse solo por su papel y cambia una frase de `/privacy`), la 028 (el perfil deja de ser solo de lectura) y la 015 (tras la primera entrada sin alias se puede ir a `/profile`).

## Contexto y objetivo
La mensajería (030) muestra a la otra persona como «Propietario» o «Interesado» porque la cuenta solo tiene correo. Con varias conversaciones abiertas a la vez, la bandeja se lee como una lista de papeles repetidos y cuesta saber con quién se habla.

Esta spec añade un **alias** opcional a la cuenta: un nombre corto que la persona elige para que la otra parte la vea en los mensajes. Decisión del responsable: alias, no nombre real ni correo; opcional; con el papel como respaldo si está vacío.

**Privacidad:** el alias es un dato nuevo que una persona decide enseñar a otra. Solo lo ven los participantes de una conversación, nunca el público, y el correo sigue sin mostrarse a nadie. `/privacy` lo dice (RF-6).

### Hechos de partida (leídos del repositorio el 14-12-2026)
- **La cuenta solo tiene correo.** No existe perfil ni alias; el modelo de cuenta hereda dos campos de nombre que la aplicación no usa ni muestra. La cuenta guarda la fecha de su última entrada, vacía hasta la primera.
- **La sesión (al entrar y al consultarla) solo entrega el correo**, y el cliente valida esa respuesta con un esquema estricto: un campo nuevo rompe el cliente si no se actualiza a la vez.
- **`/profile` es de solo lectura** (028): correo y lista de bienes propios. No tiene ningún formulario.
- **La mensajería devuelve a la otra parte solo como papel.** La bandeja y la cabecera de la conversación lo pintan con dos textos fijos. Una conversación sin mensajes no aparece en la bandeja del propietario (030), así que él tampoco ve nada de quien la abrió.
- **El aviso de tiempo real lleva solo el identificador de la conversación y un contador** (030).
- **Entrar siempre acaba en un destino interno válido de la dirección de entrada o, si no hay, en el mapa** (015 y 030). El destino se lee al salir; no se guarda nada en el navegador.
- **El registro está cerrado al público**: las cuentas nacen pendientes de aprobación (027), así que la primera entrada ocurre tras aprobarlas. Hoy hay unas pocas cuentas de prueba y de demostración.
- **`/privacy` afirma** que cada persona ve a la otra «por su papel, sin correo ni otros datos» (030). Esta spec cambia esa frase.
- **No hay moderación** de contenido de usuarios ni herramienta para que el responsable lea aliases; el panel de administración no los mostraría.
- **La spec 029 (rediseño del perfil) no existe aún.**

## Usuarios
- **Visitante** (sin sesión): no tiene alias ni ve ninguno.
- **Usuario con sesión**: pone, cambia o quita su propio alias y ve el de la otra parte en sus conversaciones.
- **Otra parte** (el participante contrario de una conversación): ve el alias vigente de la persona; nunca su correo.
- **Responsable** (personal del sitio): en esta spec es un usuario más; no modera aliases.

## Historias de usuario
- HU-1. Como usuario, quiero elegir un alias para que la otra parte me reconozca en los mensajes sin conocer mi correo ni mi nombre real.
- HU-2. Como usuario, quiero cambiarlo o quitarlo cuando quiera, para controlar lo que enseño.
- HU-3. Como usuario nuevo, quiero que se me proponga ponerlo la primera vez que entro, sin que me estorbe ni se repita.
- HU-4. Como usuario, quiero ver a la otra parte por su alias en la bandeja y en la conversación, para distinguir mis conversaciones de un vistazo.
- HU-5. Como usuario, quiero saber quién verá mi alias antes de ponerlo.

## Definiciones
- **Alias**: texto corto que una cuenta elige para que otros participantes la vean en la mensajería. Opcional, vacío por defecto, no único.
- **Alias vigente**: el que la cuenta tiene guardado en el momento de la lectura.
- **Alias visible de una parte**: su alias vigente, solo si tiene alias y ya ha enviado al menos un mensaje en esa conversación. Antes de su primer mensaje no es visible para la otra parte.
- **Presentación de la otra parte**: «Alias · Papel» si su alias es visible (el alias como texto principal y el papel, «Propietario» o «Interesado», como texto secundario); si no, solo el papel, como hoy.
- **Carácter**: punto de código Unicode del texto ya normalizado.
- **Decidir sobre el alias**: guardar un alias, guardar el campo vacío o pulsar «Ahora no» tras la propuesta de la primera entrada.
- **Primera entrada**: la primera entrada con éxito, en el formulario de entrada, de una cuenta que aún no ha decidido sobre su alias.

## Requisitos funcionales

### Poner, validar y cambiar el alias
- RF-1: CUANDO una persona con sesión guarda su alias, EL SISTEMA lo guarda en su cuenta ya normalizado y le devuelve el valor tal como ha quedado; guardar el campo vacío quita el alias.
  - Solo se escribe el alias de la cuenta de la sesión: no existe ninguna forma de escribir el de otra persona.
  - Normalización: se recortan los espacios de los extremos antes de validar y se guarda el texto normalizado.
  - SI quien guarda no tiene sesión o la sesión caducó, ENTONCES EL SISTEMA lo rechaza sin leer el cuerpo ni guardar nada, y la interfaz lo dice y permite entrar de nuevo.
  - SI el cuerpo supera un tope fijo, no es del tipo esperado o trae campos que no son el alias, ENTONCES EL SISTEMA lo rechaza sin guardar nada.
  - SI la cuenta supera 10 guardados en una hora, ENTONCES EL SISTEMA rechaza el cambio, dice cuándo puede reintentar y conserva el alias anterior. Un guardado que no cambia el valor no cuenta.
  - SI el guardado falla (sin conexión, tiempo agotado o error del servidor), ENTONCES EL SISTEMA lo dice en castellano, conserva lo escrito, no deja un valor a medias y permite reintentar.
  - Dos guardados a la vez (dos pestañas) dejan el valor del último que llega, nunca una mezcla.
- RF-2: SI el alias, ya normalizado, no cumple las reglas, ENTONCES EL SISTEMA lo rechaza con el motivo en castellano y no cambia el alias guardado.
  - Normalización: forma de composición canónica de Unicode, recorte de los espacios de los extremos y colapso de los espacios dobles en uno; solo vale el espacio ordinario como espacio.
  - Reglas: de 2 a 30 caracteres; solo letras latinas (con acentos, «ñ» y «ç»), dígitos, espacio, guion, punto y guion bajo; al menos una letra; sin «@» (con un motivo propio que dice que no se ponga el correo); sin tope de dígitos; no puede ser «Propietario» ni «Interesado»; no puede contener «rentradar», «admin» ni «soporte». Las palabras reservadas se comparan sin mayúsculas, sin acentos y sin espacios, puntos, guiones ni guiones bajos. El alias no es único.
  - Se dice el motivo de la primera regla incumplida, en el orden de la lista, salvo el «@», que se comprueba antes que la longitud y los caracteres para que su motivo propio se alcance; cada motivo tiene su texto propio y ninguno repite el texto recibido (tampoco los registros del servidor).
  - Caracteres de control, de formato, de dirección y de uso privado nunca valen, aunque el listado de arriba no los nombre.

### Interfaz del perfil
- RF-3: CUANDO una persona con sesión abre `/profile`, EL SISTEMA le muestra su alias actual (o el campo vacío) en la sección de la cuenta, con el texto «Así te verán otros usuarios en los mensajes», y le deja cambiarlo o quitarlo.
  - Sin rediseño: el campo se añade a la página de la 028, que sigue mostrando el correo y los bienes tal como están; el rediseño es de otra spec.
  - Estados anunciados a lectores de pantalla: guardando, «Alias guardado», «Alias quitado» (el papel pasa a ser su nombre mostrado) y cada error con el campo marcado como inválido y su motivo asociado.
  - SI el guardado o la carga del alias fallan, ENTONCES EL SISTEMA lo dice junto al campo, sin tapar el resto del perfil, y permite reintentar; la lista de bienes se carga y falla por separado, como hoy.
  - El campo tiene etiqueta visible «Alias», el texto de ayuda y el hueco del error asociados al campo, y botones de 44 px de alto como mínimo; el campo ocupa el ancho de la sección, con un máximo de 400 px en pantallas anchas. Los botones van en una fila que pasa a dos si no caben. El correo se muestra como texto de solo lectura.
  - Al guardar, el valor se queda normalizado en el campo y se anuncia «Alias guardado».
  - El foco, al llegar a `/profile`, va a la zona de la página, no al campo.

### Primera entrada
- RF-4: CUANDO una persona entra con éxito por primera vez, sin haber decidido sobre su alias y sin destino de vuelta válido, EL SISTEMA la lleva a `/profile` con el campo del alias a la vista y un botón «Ahora no», y no se lo vuelve a proponer.
  - En esa visita la sección del alias va la primera de la página y «Ahora no» solo aparece ahí; en una visita normal la sección sigue en su sitio y solo hay «Guardar».
  - SI la dirección de entrada trae un destino interno válido (por ejemplo, la vuelta desde «Contactar»), ENTONCES EL SISTEMA va a ese destino y no la desvía; la propuesta no se gasta y se hace en la siguiente entrada sin destino.
  - «Ahora no» registra la decisión y lleva al mapa sin dejar la página en el historial. Guardar (con texto o vacío) también cuenta como decidir y deja a la persona en `/profile` con «Alias guardado» anunciado.
  - SI no se puede registrar la decisión (sin conexión, tiempo agotado o error del servidor), ENTONCES EL SISTEMA no bloquea a la persona: sigue su camino y la propuesta puede repetirse en la siguiente entrada.
  - La propuesta solo ocurre en la acción de entrar: recargar una página con la sesión abierta o abrir otra pestaña no la dispara.
  - Una cuenta que ya decidió entra como hoy.

### Dónde se ve
- RF-5: CUANDO una persona con sesión mira la bandeja o la cabecera de una conversación, EL SISTEMA muestra a la otra parte con su presentación («Alias · Papel» si su alias es visible; si no, solo el papel); nunca por su correo.
  - Un alias cambiado se ve también en las conversaciones antiguas, porque se lee el alias vigente.
  - Solo los dos participantes ven el alias del otro, con las mismas reglas de acceso de la 030: lo ajeno, inexistente o mal formado responde igual que no existir.
  - El alias se pinta siempre como texto plano, aislado del texto que lo rodea (no altera su dirección); un alias largo se corta con puntos suspensivos en una sola línea y a 375 px no desborda ni descuadra la fila de la bandeja.
  - Un cambio de alias no avisa a la otra parte: se ve al volver a leer la bandeja o la conversación, no en tiempo real.

### Cuándo se ve
- RF-6: MIENTRAS una parte no haya enviado ningún mensaje en una conversación, EL SISTEMA no entrega su alias a la otra parte en ninguna respuesta de esa conversación y la presenta solo por su papel.
  - Es lo que evita que quien pulsa «Contactar» lea el alias del propietario sin que este haya escrito, y que cualquier cuenta enlace los bienes de un mismo propietario.
  - Desde el primer mensaje de esa parte, su alias vigente pasa a ser visible (RF-5), también si lo puso después de escribir.
  - La condición se aplica en el servidor: ocultarlo solo en el cliente no la cumple.

### Privacidad
- RF-7: EL SISTEMA explica en `/privacy`, en «Mensajes entre usuarios», que la otra parte ve el alias de la persona si lo pone, solo desde el primer mensaje que esa persona escribe en la conversación (antes, su papel), que el alias no es el nombre real ni el correo, que puede quitarlo cuando quiera y cuánto tiempo se conserva; y deja de decir que la otra parte solo ve el papel.

## Requisitos no funcionales

### Seguridad y permisos
| Quién | Puede |
|---|---|
| Visitante | Nada: ni leer ni escribir ningún alias; el rechazo no lleva datos. |
| Usuario con sesión | Leer y escribir **solo el suyo**; ver el de otra cuenta solo como participante de una conversación suya (RF-5). |
| Otra parte | Ver el alias vigente de la persona dentro de la conversación común; nunca el correo. |
| Cuenta ajena | No existe ningún recurso con identificador de cuenta: no hay nada que pedir en nombre de otra persona. Lo ajeno de la mensajería sigue respondiendo 404 uniforme (030). |
| Responsable | Sin herramienta de moderación en esta spec. |

- RNF-1: EL SISTEMA no entrega el alias de una cuenta en ninguna respuesta que no sea la de su dueña o la de una conversación donde quien pregunta es la otra parte. En concreto, no aparece en la lista pública del mapa, en la ficha del bien, en las fotos, en los avisos de tiempo real ni en los registros del servidor. Un test por cada familia de respuesta lo vigila.
- RNF-2: EL SISTEMA mantiene los avisos de tiempo real solo con el identificador de la conversación y el contador; el cliente obtiene el alias en la lectura normal, nunca por el canal.
- RNF-3: EL SISTEMA publica el contrato y el esquema que el cliente usa para validar respuestas con la misma versión del cambio: ninguna versión del repositorio deja un campo nuevo sin esquema, ni un esquema sin contrato. El cliente trata como error una respuesta con un alias fuera de forma (tipo o longitud) y no la pinta.
- RNF-4: EL SISTEMA valida en el servidor tipo, tamaño y reglas del alias, venga de donde venga; la validación del cliente solo ayuda y nunca sustituye a la del servidor.
- RNF-5: EL SISTEMA obtiene el alias de la otra parte en la misma lectura que ya hace la bandeja y la conversación: el número de consultas de la bandeja no crece con el número de conversaciones.
- RNF-6 (privacidad): el alias es un dato personal. Se conserva mientras exista la cuenta, no se usa para nada más (ni publicidad, ni estadísticas, ni terceros) y la spec 014 lo incluirá en el borrado de cuenta.

### Accesibilidad y móvil
- Se diseña a 375 px y se amplía; controles de 44 px; uso completo con teclado; foco visible; etiquetas accesibles; errores y confirmaciones anunciados sin mover el foco sin motivo.
- El alias nunca es el único dato que distingue algo importante: el papel acompaña siempre al alias, como texto secundario.

## Casos límite
- Alias vacío, de solo espacios, con espacios dobles, con un solo carácter o con 31: cada uno con su motivo (o, si es vacío, quita el alias).
- Alias con letras de otras escrituras (por ejemplo cirílicas), con acentos descompuestos, con marcas de dirección o con rellenos invisibles: los primeros se rechazan por no ser latinas, los segundos se componen antes de validar y los demás se rechazan.
- Alias de dos cuentas distintas iguales: permitido; la bandeja muestra además el bien, que ayuda a distinguirlas.
- Alias que parece un teléfono o una dirección web: se admite, porque el texto de los mensajes ya lo permite; uno con «@» se rechaza.
- Cuenta que quita su alias en mitad de una conversación: la otra parte la ve por su papel en la siguiente lectura.
- Cuenta de la otra parte desactivada: se sigue viendo su alias vigente o su papel, igual que hoy se ve el papel (el bien aparece como no disponible, 030).
- Entrada con un destino de vuelta válido y propuesta pendiente: se va al destino y la propuesta queda para la siguiente entrada sin destino.
- Entrada de una cuenta que cierra la pestaña sin pulsar nada en `/profile`: no ha decidido y se le propone en la siguiente entrada.
- Cuenta con alias que aún no ha escrito en una conversación: la otra parte la ve solo por su papel hasta su primer mensaje (RF-6).
- Cuentas que ya existen: no han decidido y reciben la propuesta en su próxima entrada.
- Dos pestañas abiertas: guardar en una no cambia la otra hasta que vuelve a leer.
- Sesión caducada con el formulario abierto: RF-1.
- Texto al 200 % y teclado móvil abierto: el campo y los botones siguen alcanzables con desplazamiento.

## Fuera de alcance
- Nombre real, foto de avatar, teléfono o cualquier otro dato de perfil.
- Alias en la ficha del bien, en el mapa, en la lista pública o en cualquier lugar fuera de la mensajería.
- Moderación de aliases y herramienta del responsable para verlos o bloquearlos (014).
- Rediseño del perfil (029) y cualquier cambio de la lista de bienes.
- Historial de aliases, aviso a la otra parte de un cambio y bloqueo o denuncia de una persona.
- Alias único, reservar un alias o buscar personas por alias.
- Mostrar el alias en el correo de aviso (013) o en las notificaciones del navegador.
- Borrado de cuenta (014).

## Criterios de finalización
- Cada RF y RNF tiene un test automático o, si es de interfaz, una verificación en navegador registrada en la validación.
- Verificación en navegador a 375 × 667, 1280 × 800 y 667 × 375, con la consola sin errores y un recorrido solo con teclado: poner, cambiar y quitar el alias, ver el alias en la bandeja y en la conversación de las dos partes, y la primera entrada (con y sin destino de vuelta).
- Una petición real de punta a punta confirma que el correo no sale en ninguna respuesta de mensajería y que el alias de una cuenta no sale en ninguna lectura de otra que no sea su otra parte.
- El contrato publicado, el esquema del cliente y los tipos generados cambian en el mismo commit.
- `/privacy` dice lo que hace la aplicación.
- Suites del backend y del cliente, compilación y análisis estático en verde; el trabajo `python-audit` del CI en verde.

## Decisiones
Tomadas por el responsable (14-12-2026), con la opción elegida y lo que evita.
| Decisión | Elegida | Qué evita |
|---|---|---|
| D-1 reglas | Letras latinas; forma de composición canónica y cuenta en puntos de código; espacios dobles colapsados y solo el espacio ordinario; reservadas «Propietario» e «Interesado» por igualdad y «rentradar», «admin» y «soporte» por contener, sin mayúsculas, acentos ni separadores; al menos una letra; sin tope de dígitos; «@» con motivo propio | Letras de otras escrituras que se hacen pasar por latinas, aliases que imitan al personal, y reglas que no protegen nada (el texto de los mensajes ya admite un teléfono) |
| D-2 dónde vive | Columna nueva en la tabla de cuentas, en una migración que solo añade | Un join más en cada lectura de la mensajería y reutilizar un campo con el sentido de «nombre real» |
| D-3 primera entrada | Indicador propio de «ya decidió» (fecha que admite nulo) que el servidor lee de la cuenta al entrar; un destino de vuelta válido aplaza la propuesta; las cuentas actuales la reciben en su próxima entrada | Perder la propuesta en silencio al entrar con destino, escribir en la sesión y guardar nada en el navegador |
| D-4 alias cambiado | Se lee el alias vigente en las conversaciones antiguas | Que quitar el alias no lo retire de lo ya enviado |
| D-5 interfaz | La maqueta aprobada, descrita en el plan: sección en «Cuenta», primera en la primera entrada, «Ahora no» solo ahí, foco en la zona de la página, «Alias · Papel» | Un teclado móvil que tape los botones y perder el papel como dato |
| D-6 contrato | Recurso propio del perfil (leer y cambiar) y, en la respuesta de entrar, solo un indicador de «proponer», sin alias; la sesión y su consulta no cambian | Crecer el esquema estricto de la sesión y todo lo que lo usa |
| D-7 límite | 10 guardados por hora y cuenta; uno sin cambio de valor no cuenta | Alternar aliases sin freno para confundir a la otra parte |
| D-8 cuándo se ve | El alias de una parte se enseña a la otra solo desde su primer mensaje; antes, el papel | Que cualquier cuenta lea el alias de cada propietario y enlace sus bienes |

## Riesgos aceptados
- R-1. Dos cuentas pueden tener el mismo alias y alguien puede escoger uno que engañe sin estar en la lista reservada; solo lo ve la otra parte y la moderación es de la 014.
- R-2. Un alias cambiado en mitad de una conversación no avisa ni deja historial.
- R-3. El responsable no puede ver ni bloquear aliases (el panel de administración no los muestra).
- R-4. Un alias puede insinuar un nombre real, un teléfono o una dirección web: no se impide, porque el texto de los mensajes ya lo permite.
- R-5. Las variantes de una palabra reservada que las reglas de D-1 no cubren (por ejemplo cifras por letras) no se detectan.
- R-6. Si la decisión de la primera entrada no se puede registrar, la propuesta se repite una vez más.
- R-7. Una conversación abierta no recibe el cambio de alias por tiempo real, solo al volver a leer.

## Dudas abiertas
Ninguna.
