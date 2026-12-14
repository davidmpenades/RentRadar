# Spec 031 — Alias visible en la mensajería
Estado: borrador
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
- **Nombre mostrado de una persona**: su alias vigente; si está vacío, su papel en esa conversación («Propietario» o «Interesado»).
- **Carácter**: punto de código Unicode del texto ya normalizado.
- **Decidir sobre el alias**: guardar un alias, guardar el campo vacío o pulsar «Ahora no» tras la propuesta de la primera entrada.
- **Primera entrada**: la primera vez que una cuenta abre sesión con éxito en el formulario de entrada (D-3 fija cómo se reconoce).

## Requisitos funcionales

### Poner, validar y cambiar el alias
- RF-1: CUANDO una persona con sesión guarda su alias, EL SISTEMA lo guarda en su cuenta ya normalizado y le devuelve el valor tal como ha quedado; guardar el campo vacío quita el alias.
  - Solo se escribe el alias de la cuenta de la sesión: no existe ninguna forma de escribir el de otra persona.
  - Normalización: se recortan los espacios de los extremos antes de validar y se guarda el texto normalizado.
  - SI quien guarda no tiene sesión o la sesión caducó, ENTONCES EL SISTEMA lo rechaza sin leer el cuerpo ni guardar nada, y la interfaz lo dice y permite entrar de nuevo.
  - SI el cuerpo supera un tope fijo, no es del tipo esperado o trae campos que no son el alias, ENTONCES EL SISTEMA lo rechaza sin guardar nada.
  - SI la cuenta supera el límite de cambios (D-7), ENTONCES EL SISTEMA rechaza el cambio, dice cuándo puede reintentar y conserva el alias anterior.
  - SI el guardado falla (sin conexión, tiempo agotado o error del servidor), ENTONCES EL SISTEMA lo dice en castellano, conserva lo escrito, no deja un valor a medias y permite reintentar.
  - Dos guardados a la vez (dos pestañas) dejan el valor del último que llega, nunca una mezcla.
- RF-2: SI el alias, ya normalizado, no cumple las reglas, ENTONCES EL SISTEMA lo rechaza con el motivo en castellano y no cambia el alias guardado. [NECESITA ACLARACIÓN D-1]
  - Propuesta del asesor, pendiente de decidir: de 2 a 30 caracteres; solo letras con acentos, dígitos, espacio, guion, punto y guion bajo; sin «@»; sin espacios dobles; no puede ser «Propietario» ni «Interesado»; no puede contener «rentradar», «admin» ni «soporte»; sin distinguir mayúsculas. El alias no es único.
  - Se dice el motivo de la primera regla incumplida, en el orden de la lista; cada motivo tiene su texto propio y ninguno repite el texto recibido (tampoco los registros del servidor).
  - Caracteres de control, de formato, de dirección y de uso privado nunca valen, aunque el listado de arriba no los nombre.

### Interfaz del perfil
- RF-3: CUANDO una persona con sesión abre `/profile`, EL SISTEMA le muestra su alias actual (o el campo vacío) en la sección de la cuenta, con el texto «Así te verán otros usuarios en los mensajes», y le deja cambiarlo o quitarlo.
  - Sin rediseño: el campo se añade a la página de la 028, que sigue mostrando el correo y los bienes tal como están; el rediseño es de otra spec.
  - Estados anunciados a lectores de pantalla: guardando, «Alias guardado», «Alias quitado» (el papel pasa a ser su nombre mostrado) y cada error con el campo marcado como inválido y su motivo asociado.
  - SI el guardado o la carga del alias fallan, ENTONCES EL SISTEMA lo dice junto al campo, sin tapar el resto del perfil, y permite reintentar; la lista de bienes se carga y falla por separado, como hoy.
  - El campo tiene etiqueta visible, el texto de ayuda asociado al campo y controles de 44 px como mínimo. Cómo se ven a 375 × 667, 1280 × 800 y 667 × 375: D-5.

### Primera entrada
- RF-4: CUANDO una persona entra con éxito por primera vez, sin haber decidido sobre su alias y sin destino de vuelta válido, EL SISTEMA la lleva a `/profile` con el campo del alias a la vista y un botón «Ahora no», y no se lo vuelve a proponer. [NECESITA ACLARACIÓN D-3]
  - SI la dirección de entrada trae un destino interno válido (por ejemplo, la vuelta desde «Contactar»), ENTONCES EL SISTEMA va a ese destino y no la desvía. Si esa entrada gasta o aplaza la propuesta: D-3.
  - «Ahora no» y guardar (con texto o vacío) cuentan como decidir. A dónde lleva cada uno, dónde queda el foco y qué se anuncia: D-5.
  - SI no se puede registrar la decisión (sin conexión, tiempo agotado o error del servidor), ENTONCES EL SISTEMA no bloquea a la persona: sigue su camino y la propuesta puede repetirse en la siguiente entrada.
  - La propuesta solo ocurre en la acción de entrar: recargar una página con la sesión abierta o abrir otra pestaña no la dispara.
  - Una cuenta que ya decidió entra como hoy.

### Dónde se ve
- RF-5: CUANDO una persona con sesión mira la bandeja o la cabecera de una conversación, EL SISTEMA muestra a la otra parte por su alias vigente y, si no tiene, por su papel; nunca por su correo.
  - Un alias cambiado se ve también en las conversaciones antiguas. [NECESITA ACLARACIÓN D-4]
  - Solo los dos participantes ven el alias del otro, con las mismas reglas de acceso de la 030: lo ajeno, inexistente o mal formado responde igual que no existir. El propietario no ve el alias del interesado hasta que la conversación aparece en su bandeja (con el primer mensaje).
  - El alias se pinta siempre como texto plano, aislado del texto que lo rodea (no altera su dirección) y con ajuste de línea: a 375 px no desborda ni descuadra la fila de la bandeja.
  - Si el alias reemplaza al papel o lo acompaña: D-5.
  - Un cambio de alias no avisa a la otra parte: se ve al volver a leer la bandeja o la conversación, no en tiempo real.

### Privacidad
- RF-6: EL SISTEMA explica en `/privacy`, en «Mensajes entre usuarios», que la otra parte ve el alias de la persona si lo pone (y su papel si no), que no es el nombre real ni el correo, que puede quitarlo cuando quiera y cuánto tiempo se conserva; y deja de decir que la otra parte solo ve el papel.
  - El texto dice también quién lo ve antes del primer mensaje: D-8.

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
- El alias nunca es el único dato que distingue algo importante: ver D-5 sobre el papel.

## Casos límite
- Alias vacío, de solo espacios, con espacios dobles, con un solo carácter o con 31: cada uno con su motivo (o, si es vacío, quita el alias).
- Alias con caracteres de otras escrituras, con letras que se parecen a las latinas, con acentos descompuestos, con marcas de dirección o con rellenos invisibles: D-1.
- Alias de dos cuentas distintas iguales: permitido; la bandeja muestra además el bien, que ayuda a distinguirlas.
- Alias que parece un teléfono, un correo o una dirección web: D-1.
- Cuenta que quita su alias en mitad de una conversación: la otra parte la ve por su papel en la siguiente lectura.
- Cuenta de la otra parte desactivada: se sigue viendo su alias vigente o su papel, igual que hoy se ve el papel (el bien aparece como no disponible, 030).
- Entrada con un destino de vuelta válido y propuesta pendiente: D-3.
- Entrada de una cuenta que nunca entró y que cierra la pestaña sin pulsar nada en `/profile`: no ha decidido; D-3 dice si se repite.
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

## Dudas abiertas
- [NECESITA ACLARACIÓN] D-1. Reglas del alias (RF-2): la lista es la propuesta del asesor y no está decidida. Huecos que el responsable debe cerrar:
  - «letras con acentos»: ¿cualquier letra Unicode o solo latinas? Con cualquier letra, una «а» cirílica pasa por una «a» latina.
  - Cómo se normaliza y se cuenta: forma de composición canónica y puntos de código, o una forma más agresiva que también unifique variantes de compatibilidad.
  - Espacios dobles: ¿se rechazan o se colapsan en uno? ¿Y los espacios que no son el ordinario?
  - Palabras reservadas: «ser» frente a «contener», y si la comparación ignora también los acentos y los separadores (por ejemplo «A.d.m.i.n» o «Sóporte»). «Contener» bloquea palabras legítimas que incluyan «admin».
  - ¿Hace falta al menos una letra, para que «..» o «--» no valgan?
  - ¿Hay tope de dígitos para que un teléfono no entre como alias? Los puntos y las letras ya permiten algo parecido a una dirección web.
  - «Sin @» ya queda cubierto por la lista de caracteres permitidos: ¿se conserva como regla con motivo propio?
- [NECESITA ACLARACIÓN] D-2. Dónde vive el campo y qué migración exige. Opciones:
  - A. Columna nueva en la tabla de cuentas (texto de hasta 30 caracteres, vacío por defecto; con la opción 2 de D-3 se suma una segunda columna de fecha que admite nulo). Una sola migración que solo añade; vuelta atrás: quitar las columnas, que pierde los aliases guardados.
  - B. Tabla de perfil aparte, una fila por cuenta. Vuelta atrás: borrar la tabla. Cada lectura de la mensajería une una tabla más y hay que decidir cuándo se crea la fila.
  - C. Reutilizar un campo de nombre que la cuenta ya hereda y no usa: sin migración, pero arrastra el sentido de «nombre real» que esta spec excluye y su tamaño no es el de la regla.
- [NECESITA ACLARACIÓN] D-3. Cómo se reconoce la primera entrada (sin escribir nada extra en la sesión), qué pasa con las cuentas que ya entraron y si una entrada con destino de vuelta válido gasta o aplaza la propuesta. Opciones:
  - 1. La fecha de última entrada que la cuenta ya guarda (vacía hasta la primera): se lee antes de abrir sesión. Sin migración; las cuentas que ya entraron no verán nunca la propuesta; una primera entrada con destino de vuelta la gasta.
  - 2. Un indicador propio de «ya decidió» (fecha que admite nulo), que escribe guardar o «Ahora no». Exige migración (D-2); las cuentas actuales recibirían la propuesta en su próxima entrada; una entrada con destino de vuelta la aplaza. Variante 2b: una sola columna donde nulo significa «no decidió» y vacío «decidió no poner»; menos columnas, pero dos «vacíos» distintos.
  - 3. Almacenamiento del navegador: choca con la línea seguida hasta ahora de no guardar nada en él y no vale entre dispositivos.
  - 4. Proponer mientras el alias esté vacío: rompe «solo una vez».
- [NECESITA ACLARACIÓN] D-4. Un alias cambiado: ¿se ve en las conversaciones antiguas (se lee el alias vigente) o cada mensaje conserva el alias de cuando se envió (hay que guardarlo en cada mensaje)? Con la segunda, quitar el alias no lo retira de lo ya enviado.
- [NECESITA ACLARACIÓN] D-5. Interfaz:
  - Cómo se ven el campo, el texto de ayuda y «Ahora no» a 375 × 667, 1280 × 800 y 667 × 375, y si en la propuesta de la primera entrada la sección va la primera de la página.
  - Dónde queda el foco al llegar a `/profile` tras entrar: en la zona de la página, como hoy, o en el campo (en un móvil, enfocar el campo abre el teclado y puede tapar los botones a 667 × 375).
  - A dónde lleva «Ahora no» y a dónde guardar (quedarse en `/profile` con la confirmación anunciada, o seguir al destino habitual).
  - Si el alias sustituye al papel («Ana») o lo acompaña como texto secundario («Ana · Propietario»), en la bandeja y en la cabecera.
- [NECESITA ACLARACIÓN] D-6. Dónde viaja el alias propio hacia el cliente y cómo sabe el cliente al entrar si debe proponerlo. Opciones:
  - a. Con los datos de la sesión (al entrar y al consultarla): una sola petición, pero crece el esquema estricto de la sesión y todo lo que lo usa.
  - b. En un recurso propio del perfil (leer y cambiar), siguiendo el patrón de los bienes propios; la respuesta de entrar añade solo un indicador de «proponer» (sin alias).
  - c. En un recurso propio, y tras entrar el cliente lo pide para decidir; no cambia ninguna respuesta existente, pero añade una petición en el camino de entrada y, si falla, no se propone.
- [NECESITA ACLARACIÓN] D-7. Límite de cambios de alias por cuenta: cuántos por hora o por día (por ejemplo 5 o 10 por hora, o 20 por día) y si un guardado sin cambio de valor cuenta.
- [NECESITA ACLARACIÓN] D-8. Quien abre una conversación («Contactar») vería el alias del propietario aunque este no haya respondido ni sepa que existe la conversación. Opciones: a. se acepta y `/privacy` lo dice; b. el alias de cada parte se enseña a la otra solo desde su primer mensaje (antes, el papel). Con a, cualquier cuenta con sesión puede leer el alias del propietario de cada bien visible (hasta el límite de conversaciones nuevas al día de la 030) y enlazar bienes del mismo propietario.

## Riesgos aceptados (propuestos)
- R-1. Dos cuentas pueden tener el mismo alias y alguien puede escoger uno que engañe sin estar en la lista reservada; solo lo ve la otra parte y la moderación es de la 014.
- R-2. Un alias cambiado en mitad de una conversación no avisa ni deja historial.
- R-3. El responsable no puede ver ni bloquear aliases (el panel de administración no los muestra).
- R-4. Un alias puede insinuar un nombre real, un teléfono o una dirección web: no se impide, porque el texto de los mensajes ya lo permite.
- R-5. Las variantes de una palabra reservada que las reglas elegidas en D-1 no cubren (por ejemplo cifras por letras) no se detectan.
- R-6. Si la decisión de la primera entrada no se puede registrar, la propuesta se repite una vez más.
- R-7. Una conversación abierta no recibe el cambio de alias por tiempo real, solo al volver a leer.
