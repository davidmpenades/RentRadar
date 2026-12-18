# Spec 034 — Auditoría de seguridad de lo desplegado
Estado: implementada

## Contexto y objetivo
La 011 puso la aplicación en producción con el registro cerrado y midió 24 sondas baratas: inyección SQL en el acceso y en la búsqueda, acceso a conversaciones y fotos ajenas, y el canal de avisos. Dejó sin medir lo que esta spec mide contra lo desplegado: el control de acceso en todas las rutas, que los límites de abuso funcionan con varios procesos y almacén compartido, qué dirección de cliente ve la aplicación, qué se ve desde fuera del servidor y cómo reacciona ante entradas hostiles. Además cierra los límites heredados de la 011 cuyo arreglo es pequeño.

El trabajo va en dos etapas, porque el despliegue solo sale de `dev`: la **etapa 1** mide lo desplegado hoy y deja los arreglos listos en local; la **etapa 2**, tras la fusión, los despliega, mide RF-10 a RF-13, reinicia el servidor y cierra.

No hay pantalla ni funcionalidad nueva para las personas usuarias. El criterio de finalización es, por tanto, una petición real de punta a punta contra producción, registrada en `validation.md`. Cada RF dice cómo se mide y contra qué: **producción**, **local** o **límite conocido** cuando no se puede medir.

Línea base antes de empezar (17-12-2026): backend 6 171 pasadas y 59 omitidas; vitest 96 ficheros y 3 317 pruebas.

## Usuarios
- **Anónimo:** sin sesión, desde Internet.
- **Cuenta ordinaria:** con sesión; puede ser propietaria de bienes o interesada en ellos. Hoy el registro está cerrado, así que ninguna persona ajena tiene una; la auditoría la necesita para abrir el registro con garantías.
- **Responsable:** decide aperturas del registro, reinicios del servidor y qué hallazgos se arreglan.

## Historias de usuario
- HU-1. Como responsable, quiero saber si una cuenta puede leer o cambiar lo de otra, para abrir el registro sin exponer datos.
- HU-2. Como responsable, quiero comprobar que los límites de abuso funcionan en el despliegue real y no solo en los tests, para que un atacante no pueda forzar contraseñas ni saturar el servicio.
- HU-3. Como responsable, quiero que lo que la 011 dejó como límite barato de cerrar quede cerrado, para no arrastrar deuda de seguridad al abrir el registro.

## Definiciones
- **Cuenta de prueba:** cuenta ordinaria (ni personal ni superusuario) creada solo para esta spec, con contraseña aleatoria que solo vive fuera del repositorio. Se borra al cerrar la spec con sus bienes, fotos, mensajes y sesiones.
- **Bien de prueba:** bien creado por una cuenta de prueba para poder abrir conversaciones sin tocar la cuenta de demostración.
- **Dirección real del cliente:** la que ve el proxy en la conexión; nunca la que el cliente declare en una cabecera.
- **Entrada hostil:** valor fuera de tipo, rango o tamaño, con caracteres de control o de formato, carga de inyección o más parámetros de los admitidos.
- **Veredicto:** *cumple*, *con límite* (parte no medible, descrita) o *defecto* (la medida muestra un comportamiento que el RF no admite).

## Requisitos funcionales
Medición contra lo desplegado (RF-1 a RF-8). Cada medida anota la orden, el resultado esperado, el obtenido y la fecha.

- RF-1. CUANDO una cuenta pide, lee, modifica o borra un recurso que es de otra (conversación, mensajes, lectura, fotos de un bien, bienes propios, perfil), EL SISTEMA responde con el 404 uniforme si no puede verlo y con 403 si puede verlo pero no modificarlo, y no cambia nada.
  - *Medida:* producción, con tres cuentas de prueba. Tabla de cada ruta de la API con identificador o datos propios por método y por actor (propietario, otra cuenta, anónimo); se comparan códigos y cuerpos byte a byte con el de un identificador inexistente y, al final, que los datos no cambiaron. Amplía la 011, que solo cubrió conversaciones y fotos.
- RF-2. SI un bien está pausado o es de una cuenta inactiva, ENTONCES EL SISTEMA responde a su ficha y a sus fotos públicas igual que a un identificador inexistente.
  - *Medida:* producción, con el bien de prueba pausado y después con su propietaria inactiva; comparación de códigos y cuerpos con los de un identificador inexistente.
- RF-3. SI una petición llega sin credenciales válidas, ENTONCES EL SISTEMA responde 401 en toda ruta que exige sesión (sin cookie, cookie inventada, sesión cerrada, sesión de una cuenta borrada) y 403 en toda escritura sin la cabecera de protección contra falsificación de petición igual a la cookie, y no ejecuta nada.
  - *Medida:* producción, ruta por ruta; la sesión cerrada y la de la cuenta borrada se comprueban con las cuentas de prueba. La de la cuenta borrada se mide en la etapa 1, antes del arreglo de RF-12, y se repite en la etapa 2.
- RF-4. MIENTRAS una dirección real supere el límite de intentos de acceso (por dirección y por pareja dirección y correo), EL SISTEMA responde 429 con el tiempo de espera, también cuando el cliente envía cabeceras de reenvío falsas y atiendan procesos distintos, y vuelve a aceptar al acabar la espera.
  - *Medida:* producción. Ráfagas con tope sobre la ruta de acceso con una cuenta de prueba y cabeceras de reenvío distintas en cada petición; se anota en qué petición llega el primer 429 y que lo da la aplicación y no el proxy. Cubre la dirección del cliente en la API (RF-3 de la 011). La dirección que ve el canal no se puede medir desde fuera: límite conocido.
- RF-5. MIENTRAS una cuenta supere el límite de lecturas, de envíos o de aperturas de conversaciones, EL SISTEMA responde 429 con el tiempo de espera y no ejecuta la operación.
  - *Medida:* producción, con las cuentas de prueba y el bien de prueba. Lecturas y envíos y aperturas viven en almacenes distintos (lecturas en Redis; envíos y aperturas en la base de datos): se mide cada uno con su umbral.
- RF-6. (Retirado.) El límite de registros por hora no se mide: el registro sigue cerrado en producción y no se abre. Queda como límite conocido, apoyado en la medida del acceso (RF-4), que ejerce el mismo mecanismo de contador compartido con otro almacén.
- RF-7. SI la entrada es hostil, ENTONCES EL SISTEMA responde con un error 4xx o con un resultado vacío válido, nunca con un 5xx, y no repite el valor ni en la respuesta de error ni en los registros.
  - *Medida:* producción. Parámetros de la búsqueda de bienes y de municipios (incluido `q`), identificadores de ruta, cuerpos JSON de las escrituras y número de parámetros por encima de 1000; los registros se leen en el servidor con un marcador, como en la 011.
- RF-8. SI una conexión al canal de avisos no cumple las condiciones (sin sesión, sesión de una cuenta borrada, origen falso o repetido, trama enviada por el cliente, más conexiones de las permitidas), ENTONCES EL SISTEMA la cierra con el código de rechazo y no entrega ningún aviso.
  - *Medida:* producción con `wss` y las cuentas de prueba. Amplía la 011 con la sesión borrada, la trama del cliente y el tope de conexiones.
- RF-9. EL SISTEMA no acepta conexiones desde fuera en ningún puerto TCP distinto de 22, 80 y 443.
  - *Medida:* producción, escaneo de conexión completa de los puertos TCP 1 a 65535 desde fuera, sin privilegios y a ritmo normal; se compara con las escuchas del servidor (`ss`, solo lectura). Amplía las cinco comprobaciones de `post-check.sh`. UDP no se escanea desde fuera: límite conocido, apoyado en las escuchas UDP del servidor y en las reglas del cortafuegos, ambas de solo lectura.

Arreglos de límites heredados de la 011 (RF-10 a RF-13). Cada uno lleva test automático y, por ser de seguridad, mutación.

- RF-10. MIENTRAS una dirección haga peticiones a la API por encima de un umbral, EL SISTEMA responde 429 desde el proxy, y aplica uno más estricto a la subida de fotos. El umbral general queda por encima de los de la aplicación (las lecturas de mensajería son 120 por minuto) para que estos sigan respondiendo primero; donde no sea posible, el plan documenta cuál responde antes.
  - *Medida:* local (test de configuración y mutación) y producción: un recorrido normal (mapa, ficha, fotos, mensajes) no recibe ningún 429 y una ráfaga con tope sí. Los umbrales se fijan en el plan.
- RF-11. CADA día EL SISTEMA borra las sesiones caducadas.
  - *Medida:* local (test de la orden programada) y producción: recuento de sesiones caducadas antes y después de la primera ejecución y estado `ok` de la tarea.
- RF-12. CUANDO se borra una cuenta, EL SISTEMA borra también sus sesiones en la misma operación.
  - *Medida:* local (test; la sesión de una cuenta ajena sigue) y producción con una cuenta de prueba.
- RF-13. EL SISTEMA añade a toda respuesta del proxy (páginas, ficheros, 404, 429, 503 y redirecciones) las cabeceras que impiden adivinar el tipo del contenido (`nosniff`), incrustarlo en otra página (marco denegado) y filtrar la dirección de origen (`same-origin`), una sola vez cada una.
  - *Medida:* local (test de configuración y mutación) y producción con `curl` sobre una ruta de cada tipo, y en navegador que el mapa, las teselas y las fotos siguen cargando; si con `same-origin` fallasen las teselas o las fotos, se usa `strict-origin-when-cross-origin` y se anota. Hoy las páginas salen sin ellas (se mide en la etapa 1).

## Requisitos no funcionales
- RNF-1 Procedimiento de las cuentas de prueba. Con orden expresa del responsable: (1) tres cuentas con el shell de Django en producción (`create_user`), con contraseñas aleatorias guardadas fuera del repositorio y nunca impresas; (2) un bien de prueba con `create_asset` y una foto generada, sin metadatos EXIF ni de posición; (3) recuentos de cuentas, bienes, fotos, conversaciones, mensajes y sesiones antes y después; (4) borrado con `delete_account` (actor: el superusuario) y borrado de sus sesiones; (5) solo se crean si quedan al menos tres horas hasta las 03:00 UTC y ninguna está viva entre las 03:00 y las 03:30 UTC (la copia diaria es a las 03:17); (6) al terminar la etapa, recuentos de 2 cuentas, 30 bienes y 2 fotos; (7) `restore-check.sh` sobre la copia siguiente, sin tocarlo, con 2 cuentas. El registro no se abre.
- RNF-2 No dañar producción. Ninguna prueba deja datos que no sean de las cuentas de prueba; la cuenta de demostración y su bandeja no se tocan; cada ráfaga tiene tope y se lanza una a una con esperas que dejan vaciar los contadores. Sin pruebas de carga ni de denegación de servicio.
- RNF-3 Confidencialidad. Ninguna cookie, contraseña, clave ni salida de entorno entra en el repositorio ni en los informes; en el repositorio, ni rutas del equipo, ni direcciones, ni el nombre del servidor.
- RNF-4 Reproducibilidad. Cada medida deja la orden, el resultado esperado y el obtenido; las sondas son una orden de shell con el dominio y las credenciales por parámetro (D-5).
- RNF-5 Los arreglos no cambian el contrato de la API ni la interfaz.

## Casos límite
- Las ráfagas salen de la dirección del responsable: durante un minuto no podrá entrar con su cuenta; se avisa antes y no se mezcla con `post-check.sh`.
- El acceso tiene dos límites: el de la aplicación (20 por minuto) salta antes que el del proxy (60 por minuto con una ráfaga de 30); hay que distinguir quién da cada 429 por el cuerpo.
- La cuenta interesada gasta su cupo diario de 10 aperturas: la prueba no se repite hasta pasadas 24 horas o con otra cuenta.
- Redis reiniciado vacía los contadores; no se provoca.
- Más de 1000 parámetros en la consulta de la lista pública: la 006 ya lo tiene anotado como no capturado; la medida lo confirma o lo descarta.
- Una cabecera repetida entre el proxy y la aplicación (por ejemplo, dos de marco) invalida su efecto: se comprueba que sale una sola.
- Una sesión sin cuenta (cuenta borrada, sesión viva) no debe dar acceso ni al canal ni a la API.
- Las 11 aperturas de RF-5 necesitan 11 bienes contactables y la cuenta B solo tiene uno: las demás se abren sobre bienes de demostración, sin mensajes, de modo que no aparecen en la bandeja del propietario y se borran con la cuenta interesada.
- Cuentas vivas a las 03:17 UTC: entrarían en la copia con sus sesiones hasta 28 días y harían fallar `restore-check.sh` (máximo 2 cuentas) hasta la copia siguiente al borrado.

## Fuera de alcance
- Interfaz, correos del registro y las PR de Dependabot (#40, #41 y #42).
- Abrir el registro, política de contenido (CSP), DMARC, alta disponibilidad y rotación de claves.
- Pruebas de carga, de denegación de servicio y análisis de la infraestructura del proveedor.
- Reinicio del servidor por parches del kernel: decisión operativa del responsable (D-9), no un RF.
- Cambios de contrato de la API; arreglos de hallazgos nuevos que no sean los cuatro heredados (RF-10 a RF-13): se anotan y van a `/sdd-change` o a una spec nueva.

## Criterios de finalización
- `validation.md` con cada RF y su veredicto, la orden usada y el resultado; los límites conocidos descritos y ninguno supuesto.
- Pytest, vitest, compilación y `eslint` en verde sin pérdida respecto de la línea base; mutaciones de RF-10 a RF-13 muertas.
- Desplegado y verificado en producción: `post-check.sh` en verde y las cabeceras presentes.
- Cuentas de prueba, bien de prueba y sesiones borrados; recuentos finales iguales a los de antes (2 cuentas, 30 bienes, 2 fotos); `restore-check.sh` correcto sobre la copia siguiente (la del 19-12-2026 a las 03:17 UTC; se hace al arrancar la siguiente spec y no bloquea el cierre).
- `MEMORY.md` actualizado.

## Decisiones
Tomadas por el responsable al aprobar la spec.
- D-1. **Bien de prueba:** uno de la cuenta B, con título que lo identifique y ubicación lejos de las diez ciudades; activo solo el tiempo de las pruebas de mensajería y borrado con B. Aparece en el mapa público esos minutos.
- D-2. **Registro:** su límite no se mide; límite conocido y RF-6 retirado.
- D-3. **Alcance:** los cuatro arreglos heredados (RF-10 a RF-13) entran en esta spec; los hallazgos nuevos graves no la amplían.
- D-4. **Tres cuentas de prueba:** A (interesada), B (propietaria del bien de prueba) y C (ajena a la conversación).
- D-5. **Sondas:** una orden de shell versionada, sin tests propios ni dependencias nuevas; dominio y credenciales por parámetro y salidas fuera del repositorio.
- D-6. **Puertos:** TCP 1 a 65535 con conexión completa y sin privilegios; UDP, límite conocido.
- D-7. **Topes de ráfaga:** como máximo 200 peticiones por prueba, una a la vez, con 60 segundos de espera entre pruebas del mismo contador.
- D-8. **Dirección del cliente en el canal:** límite conocido; desde fuera no se distingue qué dirección ve la aplicación, porque el tope del proxy y el de la aplicación valen 20 y el primero responde antes. Se apoya en los tests de configuración de la 011.
- D-9. **Registro de acceso sin tope de tamaño:** se miden los bytes por petición y el espacio libre, y se acepta el riesgo si hay margen de semanas; si no, queda como tarea. **Parches del kernel:** el reinicio va en la etapa 2, con `post-check.sh`, fuera de los RF.
- D-10. **Cabeceras:** `nosniff`, marco denegado y `same-origin`, con la salvedad de RF-13.

## Límites conocidos
- La dirección que ve el canal de avisos (D-8).
- El límite de registros por hora (D-2).
- Los puertos UDP desde fuera (RF-9).

## Aceptado como riesgo
- Las ráfagas limitan unos minutos la dirección del responsable.
- Verificar que ningún valor hostil llega a los registros exige leerlos en el servidor.
- Un hallazgo de RF-7 sobre más de 1000 parámetros puede resultar un defecto de la 006: se anota y se arregla por `/sdd-change`.
- No se mide qué ocurre con Redis caído ni con un reinicio de Redis en producción.
- El cupo diario de aperturas impide repetir RF-5 con la misma cuenta antes de 24 horas.
