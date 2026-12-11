# Spec 019 — Cadena de suministro
Estado: implementada
Depende de: spec 002 (integración continua mínima), cuyo flujo se amplía; spec 006, que añadió a esa integración continua las comprobaciones del frontend y la auditoría de npm; y el plan de seguridad del proyecto, cuya sección de cadena de suministro se actualiza.
Relacionada con: spec 011 (despliegue), que hereda las imágenes fijadas y los ajustes del repositorio remoto.

## Contexto y objetivo
La spec nació como borrador el 23-11-2026. Esta versión contrasta cada «ya existe» con el código del 11-12-2026 y cierra la clarificación con las decisiones del responsable (sección «Decisiones»).

Lo que ya está bien y esta spec solo vigila:
- Las dependencias de Python llevan hash y se instalan exigiéndolo: `backend/Dockerfile:25` usa `--require-hashes --only-binary=:all:`; `backend/requirements.txt` tiene 17 paquetes con 441 hashes y `backend/requirements-dev.txt`, 7 con 30; ninguno sin hash.
- El frontend se instala desde el lockfile sin ejecutar scripts: `.github/workflows/ci.yml:72` (`npm ci --ignore-scripts`) y `frontend/.npmrc:2` (`ignore-scripts=true`); los 282 `resolved` de `frontend/package-lock.json` apuntan al registro oficial de npm.
- La integración continua tiene permisos de solo lectura (`ci.yml:10-11`), no usa secretos, sus checkouts no guardan credenciales (`ci.yml:26` y `ci.yml:62`) y solo reacciona a `push` y `pull_request` (`ci.yml:3-8`; `pull_request_target` y `workflow_run` están prohibidos por `specs/002-quality-gates/spec.md:38`).
- La rama por defecto del repositorio es `dev` según la referencia remota local (`refs/remotes/origin/HEAD`).

Lo que falta, y es lo que permite que algo ajeno entre sin que nadie lo vea:
- Las imágenes externas se identifican por una etiqueta que su autor puede mover: `backend/Dockerfile:1` (`python:3.13-slim-trixie`), `docker-compose.yml:3` (`postgis/postgis:18-3.6`) y la imagen con la que se regeneran los locks (`backend/requirements.in:1` y `backend/requirements-dev.in:1`, que además instalan la herramienta de bloqueo sin hashes).
- Las acciones de la integración continua usan etiquetas móviles: `ci.yml:24` y `ci.yml:60` (`actions/checkout@v7`) y `ci.yml:65` (`actions/setup-node@v7`). Los permisos se declaran solo a nivel de flujo, no por trabajo.
- Las dependencias de Python no se auditan. La auditoría de npm existe desde el commit `94d098e` (`ci.yml:86-87`, `npm audit --omit=dev`), pero es el último paso de `frontend-quality`: un test roto la deja sin ejecutar.
- `backend/Dockerfile:40` instala las dependencias de desarrollo con hashes pero sin `--only-binary=:all:`, a diferencia de la línea 25.
- Nada propone actualizaciones (el directorio de configuración de GitHub solo contiene `ci.yml`).
- No hay ninguna comprobación de secretos, ni al hacer un commit ni en la integración continua, y el historial no se ha analizado nunca (`git ls-files` no muestra ni ganchos ni configuración de analizador).
- `docs/security.md:11-17` lista estas tareas como pendientes; `docs/security.md:9` promete una revisión de seguridad «de todo el módulo» que la revisión automática no hace.

El objetivo es que cada pieza externa que entra en el proyecto (imagen, paquete, acción, herramienta) esté identificada de forma inmutable, vigilada y revisada por una persona antes de integrarse, y que ningún secreto llegue ni haya llegado al repositorio sin que se sepa. Quedan fuera las bibliotecas de sistema que `apt-get` instala en la imagen del backend (`backend/Dockerfile:9-10`): dos construcciones con el mismo digest pueden dar imágenes distintas (riesgo residual).

## Usuarios
- **Desarrollador**: mantiene el repositorio, recibe las propuestas de actualización y los avisos, y rota lo que se filtre.
- **Revisor de cambios**: decide qué se integra en `dev` con el resultado de la integración continua delante.
- **Persona ajena al equipo**: puede proponer cambios desde una copia del repositorio; no debe poder ejecutar nada con permisos ni secretos del proyecto.

## Historias de usuario
- HU-1. Como desarrollador, quiero que las imágenes externas y las acciones de la integración continua estén identificadas de forma inmutable, para que su autor no pueda cambiar lo que ejecuto sin que me entere.
- HU-2. Como desarrollador, quiero que la integración continua me avise de vulnerabilidades conocidas en las dependencias de Python y de npm, y recibir propuestas de actualización, para no depender de acordarme de mirar.
- HU-3. Como desarrollador, quiero que un secreto se detenga antes de entrar en un commit y que se compruebe una vez todo el historial, para saber si algo ya se filtró y rotarlo.
- HU-4. Como revisor, quiero que `dev` solo reciba cambios con la integración continua en verde y que los flujos de personas ajenas requieran aprobación, para que nadie salte la puerta de calidad ni ejecute código propio con los permisos del proyecto.
- HU-5. Como desarrollador, quiero que el plan de seguridad diga qué está hecho y qué falta, para decidir el siguiente paso con datos correctos.

## Definiciones
- **Digest**: el identificador criptográfico de una imagen de contenedor. Dos imágenes con el mismo digest son idénticas; una etiqueta puede apuntar a otra imagen mañana. De una imagen de varias arquitecturas se fija el digest del índice, no el de una arquitectura.
- **SHA de commit**: el identificador completo (40 caracteres) de un commit de una acción de GitHub. Una etiqueta de versión puede reasignarse; el SHA no.
- **Huella de un hallazgo**: el identificador que da el analizador a un hallazgo concreto (commit, fichero, regla y línea). Es la única forma de excepción admitida.
- **Rotar**: invalidar la credencial filtrada y emitir otra nueva. Borrar el secreto del historial no lo invalida.
- **Control**: un fichero cuyo cambio puede desactivar una protección: el flujo de la integración continua, el gancho, los scripts de comprobación, la lista de huellas ignoradas, las excepciones de las auditorías y la configuración de npm del frontend. El flujo de una propuesta lo ejecuta su propia cabeza, así que un control puede viajar en el cambio que debía detener.

## Requisitos funcionales
- RF-1: EL SISTEMA referencia por digest del índice, con la etiqueta legible delante, todas las imágenes externas del proyecto: la base del backend, la base de datos de la orquestación de contenedores, la imagen con la que se regeneran los locks (en los dos ficheros de dependencias) y la del analizador de secretos.
- RF-2: EL SISTEMA exige en el repositorio remoto, para integrar en `dev`, que el cambio llegue por una propuesta, sin empujes forzados ni borrado de la rama, también para los administradores, y con las comprobaciones `backend-quality`, `frontend-quality`, `python-audit`, `npm-audit`, `pin-check` y `secret-scan` obligatorias por nombre; que las propuestas de copias ajenas esperen la aprobación de una persona con permiso de escritura antes de ejecutar sus flujos; y que rechace los envíos con secretos de formatos conocidos. Son ajustes manuales del propietario, registrados con la consulta de solo lectura que los comprueba.
- RF-3: EL SISTEMA referencia cada acción de la integración continua por el SHA completo de un commit, con la versión legible en un comentario de la misma línea, y declara los permisos en cada trabajo (`contents: read`), con ninguno a nivel de flujo.
- RF-4: SI una acción, una imagen de Dockerfile o de la orquestación, o la imagen de regeneración de los locks no está fijada por SHA o digest, o el repositorio lleva una configuración propia del analizador de secretos, ENTONCES EL SISTEMA falla el trabajo `pin-check`, que se ejecuta aunque fallen otros.
- RF-5: CUANDO se ejecuta la integración continua, EL SISTEMA audita en un trabajo propio (`python-audit`) los locks de Python contra una base de vulnerabilidades conocidas y falla ante cualquier aviso de las dependencias de producción; los avisos de las de desarrollo se muestran sin fallar. La herramienta de auditoría se instala con hashes, de un lock propio.
- RF-6: CUANDO se ejecuta la integración continua, EL SISTEMA audita en un trabajo propio (`npm-audit`), nunca detrás de los tests, el lockfile del frontend y falla ante cualquier aviso de las dependencias de producción; los de desarrollo se muestran sin fallar.
- RF-7: SI una auditoría de producción no puede completarse (servicio de avisos inaccesible, error de la herramienta o lock que no se puede leer), ENTONCES EL SISTEMA no da el paso por superado.
- RF-8: SI un aviso de Python no tiene versión corregida o no puede resolverse de inmediato, ENTONCES EL SISTEMA admite una excepción registrada con el identificador del aviso, su motivo y una fecha de revisión; pasada esa fecha, o si el registro está mal formado, falla el trabajo. Las auditorías de npm no admiten excepciones.
- RF-9: EL SISTEMA propone cada semana actualizaciones de los cinco ecosistemas (pip, npm, docker, docker-compose y github-actions) como propuestas hacia `dev`, en un solo grupo por ecosistema y esperando 7 días desde la publicación de cada versión.
- RF-10: CUANDO se ejecuta la integración continua, EL SISTEMA analiza en un trabajo propio (`secret-scan`) todos los commits que el cambio añade respecto a la rama de destino, con el analizador fijado por digest y sin red, y falla ante cualquier salida distinta de 0 del analizador. SI el rango no se puede resolver o está vacío, ENTONCES falla. El paso muestra cuántos commits analizó.
- RF-11: CUANDO el desarrollador crea un commit, EL SISTEMA analiza en busca de secretos el contenido preparado en el índice, no el árbol de trabajo, con la misma imagen del analizador, sin red y con el repositorio montado de solo lectura, y rechaza el commit si encuentra alguno. SI Docker no está arrancado o falta la imagen, ENTONCES rechaza el commit con un mensaje de una línea que dice qué hacer.
- RF-12: EL SISTEMA admite excepciones del análisis de secretos solo por huella de un hallazgo concreto, cada una con su motivo registrado; ninguna por ruta ni por regla, ninguna configuración propia del analizador y ninguna marca en línea del código.
- RF-13: EL SISTEMA hace una pasada única por todo el historial local (todas las ramas y etiquetas) y registra en la validación cuántos hallazgos hubo y cómo se resolvió cada uno, sin ningún valor. SI un hallazgo es un secreto real, ENTONCES se rota la credencial y se registra qué se rotó y cuándo, sin valor.
- RF-14: EL SISTEMA instala siempre desde dependencias fijadas: SI una dependencia de Python no lleva hash, o un lock de Python o npm no coincide con lo declarado, ENTONCES la instalación falla. Las dependencias de desarrollo de Python se instalan, como las de producción, solo desde ruedas.
- RF-15: EL SISTEMA documenta en el plan de seguridad y en la guía del repositorio: cómo actualizar un digest y un SHA a mano y desde una propuesta (con la comprobación de que la imagen nueva se construye y la lectura de sus notas); cómo activar el gancho en un clon nuevo y cuándo no saltarlo; cómo registrar una excepción; qué ajustes del repositorio remoto hay y cómo se comprueban; qué está hecho y qué falta en la cadena de suministro; que el alcance de una revisión de seguridad se declara y la revisión automática solo ve el diff; y el riesgo de los complementos del arnés sin fijar ni auditar, que se lleva a la spec del arnés.

## Requisitos no funcionales
- **Seguridad**:
  - Ninguna propuesta automática se integra sin revisión humana ni sin pasar la integración continua.
  - Ningún análisis de secretos imprime ni guarda el valor: se ejecuta con redacción, sin informe y sin que la salida lo lleve, ni en pantalla ni en los logs de la integración continua.
  - El analizador y el auditor se fijan por versión exacta y referencia inmutable (RF-1, RF-3, RF-5). Su incorporación consta en «Decisiones» (constitución, punto 1).
  - La integración continua no gana permisos ni secretos: `contents: read` por trabajo, sin secretos y sin eventos privilegiados.
  - El analizador corre en el equipo sin red, con el repositorio de solo lectura, sin capacidades, sin nuevos privilegios, con el usuario del propietario del repositorio y con el sistema de ficheros de solo lectura. No forma parte de la orquestación de contenedores del desarrollo, así que `docker compose up` no lo arranca ni exige `.env`.
  - El gancho es mínimo: lanza una orden fija y no tiene lógica propia. Un control se revisa como tal antes de integrarlo y antes de cambiar a una rama no propia.
  - Los trabajos de la integración continua que comprueban algo son independientes entre sí: ninguno espera a otro, así que un test roto no oculta una auditoría ni el análisis de secretos. Las comprobaciones obligatorias por nombre (RF-2) son la defensa frente a un cambio que borre un trabajo.
- **Privacidad**: ningún fichero versionado de esta spec lleva rutas personales ni el nombre del usuario del sistema, ni patrones para buscarlos. Los informes de las pasadas se guardan fuera del repositorio o se descartan.
- **Reproducibilidad**: las comprobaciones se ejecutan con los mismos comandos y las mismas imágenes en local y en la integración continua (constitución, punto 3).
- **Permisos de la API**: la spec no toca endpoints; no hay accesos de anónimo, usuario ni propietario que declarar.
- **Idioma**: nombres de pasos, trabajos y configuración en inglés; documentación y comentarios en castellano (constitución, punto 8).
- **Accesibilidad y móvil**: no aplican; la spec no cambia la interfaz.

## Amenazas
| Amenaza | Cómo se materializa | Qué la acota | RF |
|---|---|---|---|
| Etiqueta de imagen reasignada | El autor de una imagen, o quien le robe la cuenta, publica otra bajo la misma etiqueta y la siguiente construcción la usa | Digest del índice en todas las imágenes, comprobado en cada ejecución | RF-1, RF-4 |
| Acción comprometida | Se mueve la etiqueta de una acción y el flujo ejecuta código ajeno con acceso al repositorio | SHA de commit comprobado en cada ejecución; permisos de solo lectura por trabajo; sin secretos | RF-3, RF-4 |
| Paquete malicioso o vulnerable | Una versión nueva, o una transitiva con aviso publicado, entra en el lock | Hashes y lockfile; auditoría con criterio de fallo; propuestas revisadas | RF-5, RF-6, RF-9, RF-14 |
| Versión maliciosa recién publicada | Una propuesta automática trae una versión comprometida antes de que se detecte, y su integración continua la ejecuta antes de cualquier revisión | Espera de 7 días antes de proponerla; integración continua sin secretos y de solo lectura | RF-9 |
| Lock manipulado en una propuesta | Una propuesta cambia a la vez un paquete y su hash, o apunta un `resolved` a otro origen: el lock sigue siendo consistente | Solo la revisión humana del diff y la auditoría (no ve lo que aún no tiene aviso); la instalación que falla únicamente detecta un lock inconsistente | RF-2, RF-14 |
| Secreto en un commit | Una clave entra en el repositorio público y alguien la copia; el análisis de la integración continua detecta después del envío | El análisis al commitear y el bloqueo del servidor lo previenen; el de la integración continua lo detecta tarde y obliga a rotar | RF-2, RF-10, RF-11, RF-13 |
| Secreto ya presente en el historial | Algo se filtró en un commit antiguo y sigue ahí | Pasada única; rotación obligatoria | RF-13 |
| Flujo de una copia ajena | Una propuesta externa modifica un flujo para extraer permisos o ejecutar código | Aprobación previa; sin secretos ni escritura; sin eventos privilegiados | RF-2, RF-3 |
| Salto de la puerta de calidad | Un empuje directo o forzado a `dev` evita la integración continua | Protección de la rama, también para administradores | RF-2 |
| El control viaja en el cambio | Una propuesta modifica a la vez el código y el control que debía detenerlo (flujo, gancho, excepciones, configuración del analizador) | Comprobaciones obligatorias por nombre (un trabajo borrado deja la comprobación pendiente y bloquea la integración); sin configuración propia del analizador ni marcas en línea; excepciones solo por huella; revisión explícita de los controles | RF-2, RF-4, RF-12 |
| Herramienta de seguridad comprometida o actualizada | El analizador o el auditor trae código malicioso, o una propuesta automática lo sustituye y el nuevo se juzga a sí mismo | Versión exacta y referencia inmutable; espera de 7 días; propuestas revisadas antes de integrar; sin secretos; aislamiento del analizador | RF-1, RF-5, RF-9, RF-11 |
| El gancho como vía de ejecución | Tras cambiar a una rama ajena para revisarla, el siguiente commit ejecuta el gancho y el script que esa rama traiga, con los permisos del desarrollador | Revisar el diff de los controles antes de cambiar de rama; gancho mínimo; analizador sin red y de solo lectura | RF-11, RF-15 |
| Hook saltado | El análisis al commitear se omite (`--no-verify`) o no está instalado en un clon nuevo | La integración continua repite el análisis y obliga a rotar; el bloqueo del servidor cubre solo formatos conocidos | RF-2, RF-10, RF-15 |
| Fuga de valores | El analizador imprime el secreto en un log público o escribe un informe dentro del repositorio | Redacción activada, sin informe, comprobada con un secreto sintético | RF-10, RF-11 |
| Rango vacío | El análisis de la integración continua mira cero commits y sale en verde | Contar los commits y fallar si son 0 o el rango no se resuelve | RF-10 |
| Aviso mudo | La auditoría no llega al servicio de avisos y todo parece verde | Una auditoría de producción incompleta no cuenta como superada | RF-7 |
| Fatiga o falsa seguridad | Un criterio demasiado laxo deja pasar lo importante, o una excepción se queda para siempre | Criterio registrado; excepciones con fecha de revisión que fallan al vencer; propuestas semanales | RF-5, RF-8, RF-9 |
| Complementos del arnés | MCP y complementos del asistente de código, sin fijar ni auditar, ejecutan código con los permisos del desarrollador | Fuera de alcance: se anota en el plan de seguridad y se lleva a la spec del arnés | RF-15 |

Riesgos residuales aceptados:
- Las bibliotecas de sistema de las imágenes (instaladas con el gestor de paquetes del sistema operativo), la imagen del ejecutor de GitHub y la versión de Node o de Python que resuelven las acciones de preparación no se fijan: dos construcciones con el mismo digest pueden dar imágenes distintas.
- La herramienta de bloqueo de los locks se instala sin hashes al regenerarlos.
- Un SHA de acción no se comprueba contra la etiqueta del repositorio oficial: un SHA sustituido por el de una bifurcación con el comentario de versión intacto solo lo detecta la revisión.
- El bloqueo de secretos del servidor solo cubre formatos conocidos y lo puede saltar quien hace el envío. El mensaje de un commit no se analiza.
- Las propuestas automáticas por un aviso de seguridad no respetan la espera de 7 días.
- Una vulnerabilidad sin aviso publicado no se detecta. Las dependencias de desarrollo (vite, eslint, vitest, ruff, pytest) generan el bundle y corren en el equipo y en la integración continua: un aviso en ellas informa pero no falla; es una decisión registrada, no un detalle.
- La pasada del historial solo ve las referencias del clon local: no ve propuestas cerradas, ramas borradas ni commits huérfanos publicados. Se repite cada trimestre.
- Las reglas por defecto del analizador excluyen rutas y extensiones conocidas (carpetas de dependencias, algunos formatos de imagen): un secreto ahí no se ve.
- Un trabajo vaciado conservando su nombre cumple la comprobación obligatoria por nombre: solo lo detiene la revisión humana de los controles.
- GitHub, los registros de imágenes y el actualizador son terceros de confianza.

## Casos límite
- Las propuestas automáticas llegan varias a la vez: un grupo por ecosistema limita su número; la integración continua las ejecuta una por una.
- El analizador de secretos no puede quedarse en una versión congelada: sus reglas envejecen. Se actualiza por las propuestas automáticas del ecosistema docker.
- Un digest fijado apunta a la imagen anterior a un parche: sin la propuesta automática el parche no llega (RF-9).
- La auditoría encuentra un aviso de producción sin versión corregida: falla; solo una excepción registrada con fecha lo deja pasar (RF-8). En npm no hay excepciones: se corrige o se sustituye la dependencia.
- La auditoría encuentra un aviso en una dependencia de desarrollo: se muestra y no falla (RF-5, RF-6).
- Un análisis de secretos marca datos de ejemplo o cuentas de prueba: se registra como falso positivo con su motivo y, si hay que silenciarlo, por huella (RF-12). Si el hallazgo es una clave de prueba sintética, no se silencia sin que el responsable la apruebe.
- Un secreto hallado en el historial ya está caducado o dado de baja: se registra igualmente, con la fecha de su invalidación (RF-13).
- Un clon nuevo no tiene activado el gancho: la integración continua lo detecta tarde (RF-10, RF-15).
- Docker parado o imagen del analizador sin descargar: el commit se rechaza con un mensaje de una línea; saltarlo con `--no-verify` es una decisión que la guía desaconseja (RF-11, RF-15).
- Push a una rama nueva: el evento trae un «antes» de ceros; el rango se toma contra `origin/dev`. Push forzado: el «antes» ya no existe en el clon; por eso en ramas de trabajo el rango es siempre contra `origin/dev` (RF-10).
- La versión legible junto a un SHA no coincide con el SHA: vale el SHA; la propuesta automática mantiene el comentario al día.
- La rama por defecto del repositorio remoto cambia: las propuestas automáticas siguen a la nueva rama por defecto salvo que se indique otra (RF-9).
- Una propuesta automática cambia un lock de Python con una versión de la herramienta de bloqueo distinta: se revisa a mano la cabecera del lock (RF-9).
- El servicio de avisos de Python o de npm cae durante una ejecución: el paso no pasa (RF-7).
- El digest de una imagen deja de estar disponible en el registro: la construcción y el análisis fallan cerrados (RF-1, RF-11).

## Fuera de alcance
- MCP y complementos del asistente de código sin fijar ni auditar: se anotan como riesgo (RF-15) y se resuelven en la spec del arnés.
- Firma de imágenes, SBOM, atestaciones y escaneo de vulnerabilidades de las imágenes construidas.
- Fijar o auditar las bibliotecas de sistema que instala la imagen del backend, y fijar con hashes la herramienta de bloqueo de los locks.
- Reescribir o purgar el historial para quitar un secreto: se rota, no se borra.
- Análisis de secretos en incidencias, propuestas, comentarios o logs de la integración continua, y de los mensajes de commit.
- Análisis estático del código (SAST), análisis de licencias y gestión de secretos de producción (spec de despliegue).
- Cambiar versiones de dependencias salvo lo que una auditoría de producción exija (RF-5, RF-6): las actualizaciones normales entran por las propuestas automáticas.
- Un fichero de propietarios de código (llevaría el usuario de GitHub del responsable al repositorio): lo sustituyen las comprobaciones obligatorias por nombre (RF-2).
- Protección de otras ramas distintas de `dev`.

## Criterios de finalización
La spec no tiene pantalla: cada RF se comprueba con una ejecución real y se registra en la validación. Lo que solo puede comprobarse en GitHub queda en la lista del responsable tras el envío, un paso por línea.
- RF-1, RF-3 y RF-4: el trabajo de comprobación de fijación pasa sobre el repositorio y falla, una mutación cada vez sobre una copia, con una acción sin SHA, una imagen sin digest, la imagen de regeneración sin digest y una configuración propia del analizador. `actionlint` sin hallazgos sobre el flujo. Que las imágenes nuevas se construyen: en GitHub.
- RF-5, RF-6, RF-7 y RF-8: las dos auditorías se ejecutan en local con los mismos comandos que la integración continua, en un entorno desechable fuera del repositorio; verde sobre el repositorio; fallo con una dependencia con aviso conocido (una copia del lock); fallo con un proxy inexistente (el aviso mudo); fallo con una excepción vencida y con un registro mal formado; los avisos de desarrollo no fallan. Que los trabajos corren aunque falle un test: en GitHub, con una rama desechable.
- RF-2 y RF-9: la configuración de Dependabot se valida contra su documentación y se comprueba en GitHub: activa, con la espera declarada en cada ecosistema, una propuesta de cada ecosistema y la rama por defecto consultada con la API en solo lectura. Los ajustes de RF-2 se consultan con la API en solo lectura y el envío directo a `dev` se rechaza.
- RF-10 y RF-12: en un repositorio de usar y tirar fuera de este (con un secreto sintético que no parece real, nunca en el historial del proyecto): el rango con secreto falla sin imprimir el valor; el rango limpio pasa y cuenta los commits; el rango vacío y el no resoluble fallan; una excepción por ruta, una marca en línea y una configuración propia no ocultan el secreto. La prueba con el flujo real, en un repositorio privado desechable de GitHub: en la lista del responsable.
- RF-11: en ese mismo repositorio de usar y tirar, un commit con el secreto sintético se rechaza; también el commit con el secreto preparado en el índice y el árbol de trabajo sin él; el mismo commit sin secreto se acepta; con Docker inaccesible el mensaje es de una línea. El valor del secreto sintético no aparece en la salida ni en ningún fichero del árbol. Una prueba de mecanismo muestra que el analizador no tiene red y no puede escribir en lo que monta.
- RF-13: la pasada se hace y se registra, con la huella, la regla, el fichero y la decisión de cada hallazgo, sin valores.
- RF-14: dos pruebas de mecanismo sobre copias (quitar un hash de un lock de Python, desincronizar el lockfile de npm) hacen fallar la instalación; la instalación de desarrollo solo con ruedas se comprueba con una resolución en seco.
- RF-15: `git grep` sobre lo versionado muestra que la guía y el plan de seguridad dicen lo pedido.
- Las suites de tests, la compilación y el análisis estático, del backend y del frontend, en verde al cerrar.

## Decisiones
Aclaración cerrada sin preguntas, con la preaprobación del responsable. Las numeradas D-1 a D-7 las fijó el responsable; el resto, la opción más segura que no añade servicios ni cuentas.
- D-1. Auditoría de Python: falla con cualquier aviso en las dependencias de producción, salvo excepción registrada con motivo y fecha de revisión; las de desarrollo solo informan (RF-5, RF-8).
- D-2. Auditoría de npm: en un trabajo propio, nunca detrás de los tests (RF-6).
- D-3. Dependabot: semanal, cinco ecosistemas, un grupo por ecosistema y espera de 7 días (RF-9).
- D-4. Analizador de secretos en la integración continua sobre el rango del cambio, con la imagen fijada por digest (v8.30.1, verificada contra el registro) y una lista de ignoradas por huella; falla ante cualquier salida distinta de 0 (RF-10, RF-12). Cambio aprobado en la segunda vuelta de validación: «`.gitleaksignore` tiene cinco huellas completas: las tres de la 009 y dos claves de almacén sintéticas de los tests de photos.» La pasada del historial sale sin hallazgos pendientes (RF-13).
- D-5. Gancho local: la misma imagen por digest, sin red y con el repositorio de solo lectura, con la carpeta de ganchos versionada y activada con `core.hooksPath`; aplica los hallazgos altos de la revisión de amenazas (control que viaja en el cambio, gancho como vía de ejecución, aislamiento del analizador) (RF-11).
- D-6. Acciones fijadas por SHA completo con la versión en un comentario, y permisos mínimos por trabajo (RF-3).
- D-7. Cualquier otra duda: la opción más segura que no añada servicios ni cuentas.
- D-8. Herramientas nuevas aprobadas por esa preaprobación (constitución, punto 1): `pip-audit` (con su propio lock con hashes), el analizador de secretos por su imagen y la acción `actions/setup-python` (para fijar la versión de Python del trabajo de auditoría). `actionlint` y `zizmor` se usan fuera del repositorio y no son dependencia del proyecto.
- D-9. Se fija siempre el digest del índice multiarquitectura, no el de una arquitectura.
- D-10. Las comprobaciones se hacen obligatorias por nombre, no por un fichero de propietarios: un trabajo borrado de un cambio deja la comprobación pendiente y bloquea la integración. Con un solo desarrollador no se exigen aprobaciones; sí la propuesta y las comprobaciones, también a administradores (RF-2).
- D-11. Las comprobaciones de fijación se hacen en la integración continua (trabajo `pin-check`), no solo con las propuestas automáticas (RF-4).
- D-12. Las imágenes de la orquestación entran en las propuestas automáticas con el ecosistema `docker-compose`; la del analizador de secretos entra por el ecosistema `docker` con un Dockerfile de una línea que es su única fuente (RF-9).
- D-13. Las dependencias de desarrollo informan y no fallan (riesgo residual registrado): lo decidió el responsable (D-1); aquí se deja constancia de que generan el bundle y corren en el equipo.
- D-14. El rango del análisis de la integración continua es la base de la propuesta hasta su cabeza, con el historial completo descargado; en ramas de trabajo, contra `origin/dev`; en `dev`, desde el «antes» del evento (RF-10).
- D-15. `actions/setup-node` no se necesita para la auditoría de npm: el trabajo solo lee el lockfile y usa el `npm` del ejecutor (RF-6).
- D-16. Segunda vuelta de validación. El nivel y el registro de la auditoría de npm van en la orden (`--audit-level=low` y `--registry=https://registry.npmjs.org/`), que prevalece sobre `frontend/.npmrc`; ese fichero es un control (se revisa como tal, lo dice la guía) y no tiene comprobación automática propia: el resto de sus claves lo cubre la revisión humana (RF-6).
- D-17. El análisis de la integración continua cancela una ejecución anterior solo en las propuestas: un empuje cancelado dejaría su rango sin analizar (RF-10).
- D-18. El gancho analiza el índice temporal que git anuncia en `GIT_INDEX_FILE` (commits con rutas o con `-a`) y rechaza el commit con un mensaje de una línea si no puede leerlo (RF-11).
- D-19. En el rango, cada huella de `.gitleaksignore` debe apuntar a un commit anterior a la base: una huella del propio cambio no puede tapar un secreto del mismo cambio (RF-12).
- D-20. La auditoría de Python usa una caché HTTP vacía en cada ejecución (RF-7).

## Dudas abiertas
- Ninguna. Cada duda del borrador está resuelta en «Decisiones».
