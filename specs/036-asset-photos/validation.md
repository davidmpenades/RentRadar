# Validación de la 036

## Suites

| Suite | Línea base | Resultado |
|---|---|---|
| Backend (`pytest`) | 6180 pasadas, 59 omitidas | 6487 pasadas, 61 omitidas |
| Frontend (`vitest`) | 101 ficheros, 3213 pruebas | 120 ficheros, 3801 pruebas |

`ruff check`, `ruff format --check`, migraciones pendientes, contrato OpenAPI sin diferencias, `npm run api:check`, `eslint` y `npm run build` desde cero (sin `dist` ni `*.tsbuildinfo`): sin errores.

## Mutaciones de propietario

- Sin la comprobación al añadir una foto: 22 tests fallan, entre ellos los de una cuenta ajena.
- Sin la comprobación en la lectura privada de imagen: fallan los 3 tests de la cuenta ajena.

En las dos, el fichero se restauró con el mismo sha256. Las demás mutaciones (M1 a M28) están anotadas tarea por tarea en `tasks.md`.

## Memoria

Pico propio del proceso al subir por la API en los tests: 43 MB con un JPEG de 1600 × 1200 y 251 MB con uno de 5152 × 7728 (39,8 MP).

## Prueba de punta a punta

Contra el backend de desarrollo, con dos cuentas de prueba en contextos aislados del navegador.

| Comprobación | Resultado |
|---|---|
| Alta vacía | Se ven a la vez los errores de categoría, título, descripción, precio y ubicación (RF-2) |
| Alta con municipio y punto fijado en el mapa | 201, página del bien con «Bien creado. Añade sus fotos.» (RF-1, RF-3) |
| Editor: teclado, arrastre, giro; a 667 × 375 sin desplazar la página | Correcto (RF-4) |
| Un `cancel` del selector de ficheros dentro del editor | El editor sigue abierto |
| Subida de una foto de 39,8 MP y de otra de 1600 × 1200 | Correctas; miniaturas servidas (RF-5, RF-7) |
| Fichero HEIC en el navegador y fichero que no es imagen en el servidor | Mensaje de formato; 400 `file_format_unsupported` (RF-8) |
| Almacén de desarrollo | Dos `.webp` por foto (1600 × 1200 y 400 × 300), sin EXIF ni perfil (RF-6) |
| Borrar una foto | Con confirmación; desaparecen sus dos ficheros (RF-10) |
| Publicar | La confirmación dice que el punto se afinó; bien activo (RF-11) |
| Ficha pública sin sesión | Sirve los dos tamaños en WebP y no lleva coordenadas exactas |
| Cuenta ajena sobre el bien publicado | 403 al subir, leer en privado, borrar y publicar |
| Cuenta ajena sobre un bien en pausa | 404 en las cuatro; su página propia no lo encuentra |
| Sesión caducada al subir | La página sigue abierta, con la foto en cola, «Entrar en otra pestaña» y «Reintentar» (RF-9) |
| «Salir» en la página de un bien | Lleva a la entrada |

| Punto fijado solo con teclado (flechas, tabulador y Enter) | «Punto fijado.» |
| Foto vertical con orientación EXIF 6 | Derecha en el editor y en la tarjeta; el fichero enviado no lleva EXIF (RF-4, RF-5) |
| Tarjeta en «Mis bienes», lista del mapa y ficha, con esa foto y otra de 39,8 MP | WebP sin metadatos |
| Bien publicado, buscado en su municipio | Sale en el mapa como zona de 1 km (RF-11) |
| «Salir» en el alta con texto escrito | Lleva a la entrada |

Consola: solo las respuestas 400, 401, 403 y 404 provocadas y tres avisos del estilo de mapa de un tercero.

Contraste (calculado con los colores del código y del mapa base): punto y borde de la zona, 5,84 sobre el suelo, 6,51 sobre calle blanca y 3,84 sobre agua; cruz del alta, 17 sobre el suelo.

### Criterios que solo se ven en pantalla

| Criterio | Dónde se comprobó |
|---|---|
| RF-4: «Usar esta foto» sin desplazar a 1280 × 800 y 667 × 375; vista previa de tarjeta y ficha | Backend real |
| RF-4: controles de 44 px | API simulada |
| RF-10: llegar desde «Mis bienes» | Backend real |
| RF-10: al borrar la portada se avisa de que la siguiente lo será | API simulada; el orden lo cubren los tests |
| RF-11: sin foto, «Publicar» deshabilitado y explicado | Backend real |

Las capturas están fuera del repositorio, con sus sha256; ninguna repetida. No todas las comprobaciones se hicieron a los tres tamaños: cada captura lleva el suyo en el nombre.

### Comprobación previa con API simulada

Antes de la prueba de punta a punta se recorrieron con respuestas simuladas los casos difíciles de provocar: errores de campo del servidor, sesión caducada en el alta, mapa no disponible, sin conexión, servicio ocupado, límite de tasa, punto en el centro del municipio al publicar y recorrido con teclado de la página del bien. No cuenta como prueba de los requisitos. De ahí salieron cuatro correcciones: páginas que se desplazaban enteras, editor cortado a 667 × 375, etiqueta del mapa del alta y aviso de cierre de sesión fuera de la pantalla.

## Pendiente de probar con ratón y dispositivo

Nada: la prueba a mano está en «Etapa 2». Safari y Firefox siguen sin probar.

## Etapa 2

- Desplegada la versión `9be41ba63910` el 22-12-2026; `post-check.sh` en verde antes y después; recuentos iguales; límite de 2 subidas simultáneas comprobado (dos 403 con 2 a la vez; dos 403 y un 429 con 3).
- Prueba a mano del responsable, en ordenador y en un Pixel 10 con Brave: superada, con 3 fotos subidas a un anuncio de la demostración (RF-10).
- Carga del catálogo en producción: pendiente del despliegue del PR de las fotos del catálogo.

### Fotos del catálogo y textos legales

Cambios en las specs 011, 024 y 027.

| Comprobación | Resultado |
|---|---|
| Suites | Backend: 6487 pasadas y 61 omitidas; `vitest`: 120 ficheros, 3856 pruebas; compilación desde cero, `eslint` y `ruff` sin errores |
| Las 27 fotos con la conversión del comando del catálogo, sin escribir en la base | Todas se convierten, sin EXIF |
| Las 27 fotos, a la vista, contra su anuncio | Ninguna lo contradice ni lleva matrículas; marcas como detalle del bien (parrilla, caravana, autocaravana, lancha, kayak); las personas salen lejos, de espaldas o de perfil; la de la piscina infantil es un primer plano vertical, sin toldo ni vallado a la vista |
| `/legal` a 375 × 667, 1280 × 800 y 667 × 375 | «Titular», «Fuentes de datos» y créditos; las dos CC BY con título y enlace a la licencia; sin desplazamiento horizontal ni errores en consola |
| Portada a los tres anchos | El pie lleva solo «Aviso legal» y «Privacidad»; sin desplazamiento horizontal de la página ni errores en consola |
| Lista de municipios de la portada, a 375 × 667 | La cita del IGN sigue debajo |

## Cambio de requisitos aprobado

RF-9: la espera se muestra en segundos hasta 90 y, desde ahí, en minutos redondeados hacia arriba. Antes decía solo en segundos; una espera de una hora en segundos no se entiende.

## Known limits

| Límite | Motivo |
|---|---|
| Sin municipio elegido, junto al de ubicación solo salen los campos vacíos; las reglas de contenido (longitudes, formato del precio) las da el servidor al elegirlo | Repetirlas en el cliente duplica las reglas del servidor |
| Tras caducar la sesión, o al salir desde otra pestaña, la página del alta o del bien sigue a la vista hasta volver a entrar, salir o cerrarla | Es lo que conserva lo escrito y la selección |
| En ese estado, si en otra pestaña entra otra cuenta y se envía el alta, el bien se crea a nombre de la segunda con lo que escribió la primera | Exige compartir navegador; la sesión es la del navegador, como en cualquier formulario abierto |
| Borrar una cuenta justo mientras su dueño borra una foto puede abortar una de las dos operaciones | Exige coincidencia con la administración y no deja datos a medias |
| «Comprobar» con otra subida en curso puede ocultar esa foto hasta recargar | Coincidencia rara; la foto está guardada |
| Borrar una foto ya borrada en otra pestaña avisa, pero la deja en la lista hasta recargar | Solo afecta a la vista |
| `GET /me/assets/` no usa el índice espacial para saber si el punto es el centro del municipio | Acotado por el tope de 50 bienes y el límite de tasa |
| El patrón de UUID está en dos sitios | No llega a la tercera repetición |

## Datos creados en desarrollo

Con la primera cuenta de prueba: tres bienes y sus fotos, uno de ellos en pausa. Todo borrado al terminar; el almacén de fotos quedó con los mismos ficheros que antes. A las dos cuentas de prueba se les fijó una contraseña aleatoria, que no se conserva.
