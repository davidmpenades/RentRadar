# Validación — 028-user-profile
Rama: `feature/028-user-profile` (último commit al empezar la validación, `9100dec`) · Entorno: backend y base de datos en Docker Compose (arriba, sin tocarlos), frontend en el host (Vite de desarrollo, puerto 5173) y Chrome DevTools MCP con `emulate` de viewport.

Fecha: 2026-12-10 · T1 a T9 hechas. Esta validación cierra la spec: cada RF contra su criterio y su «Prueba», a 375 × 667, 667 × 375 y 1280 × 800, con la consola abierta.

Veredictos: **cumple**, **con límite** (parte del criterio que no se pudo probar como dice el RF, descrita en «Límites registrados») y **sin probar**.

## Entorno
| Elemento | Estado |
|---|---|
| Vite de desarrollo | Puerto 5173, ya levantado. |
| Stack de Docker Compose | `backend` y `db` arriba. No se ejecutó `up`, `build` ni `restart`. `exec` solo para pytest y para regenerar el contrato; el resto con `run --rm --no-deps`. |
| Base de datos de desarrollo | Ninguna orden la consultó ni la escribió. No hay migración nueva. Los bienes y la cuenta que salen en las capturas ya existían. |
| Pruebas automáticas | Backend: `pytest` 4 655 pasadas y 58 omitidas (al cierre de la 027 eran 4 615 y 58); `ruff check` y `ruff format --check` limpios. Frontend: `vitest` 2 113 pruebas (al cierre de la 027, 2 005); `eslint .` limpio; `npm run build` y `npm run api:check` correctos. La descripción de la API regenerada no difiere de `backend/openapi.json`. |
| `git diff dev...HEAD` | Solo toca `backend/apps/assets`, `backend/openapi.json`, `frontend/src`, `docs/architecture.md` y `specs/028-user-profile/`. Ni `apps/users`, ni `apps/core`, ni `config`. |
| Dependencias y variables | Ninguna dependencia nueva ni variable de entorno nueva. |

## Cómo se midió
- **Teclado:** pulsaciones reales (`Tab`, `Shift+Tab`, Intro, espacio, Escape) sobre el botón del avatar y el menú.
- **Foco y contraste:** `getComputedStyle` del elemento enfocado con `Tab` (`:focus-visible`, contorno) y relación de luminancias WCAG entre el texto o el contorno y el fondo.
- **Capas:** `document.elementFromPoint` sobre el menú abierto, con el aviso de fallo y los paneles del mapa detrás.
- **Desbordamiento:** `scrollWidth > clientWidth` del documento a cada ancho.
- **Red:** `emulate` con red «Offline» para el error y «Reintentar»; segunda pestaña para la sesión caducada.
- **Títulos largos:** la respuesta de la lista se sustituyó en el cliente, como en el estado vacío, por tres bienes con título de 100 caracteres: 100 «W» sin espacios, 100 caracteres de emojis y un texto con espacios.
- **Estado vacío:** la cuenta de la sesión tiene bienes, así que la respuesta de la lista se sustituyó en el cliente, antes de cargar la página, por `{"results": [], "incomplete": false}`. Es una simulación de la respuesta, no una cuenta sin bienes (límite 1).
- **Capturas:** guardadas fuera del repositorio, en la carpeta de capturas de la 028 del responsable (16 imágenes, copiadas desde `frontend/dist`, ignorado por git): `t28-bar-session-`, `t28-menu-`, `t28-perfil-` y `t28-sin-sesion-` a los tres anchos que correspondía a cada una.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 avatar con menú | **con límite** | `accountMenu.test.ts`, `AccountDisclosure.test.ts`, `TopBar.test.ts` y navegador a los tres anchos (barra, menú cerrado y abierto, Intro y Espacio, Tab, Escape con el foco de vuelta al botón, clic fuera, Tab fuera, cambio de ancho, Atrás, foco visible y contraste, menú por encima del mapa, del aviso y de los paneles, «Salir» desde el menú y salida fallida con la red sin conexión). Mutaciones 13 a 17. Límites 3 y 4. |
| RF-2 perfil con título y email | cumple | `ProfileView.test.ts`, `profileState.test.ts`, `route.test.ts` y navegador (`/profile` desde la barra y escribiendo la dirección; `h1` «Mi perfil», email en «Cuenta»; el foco llega a la zona de contenido; `/profile/` redirige). Mutaciones 10 y 12. |
| RF-3 sin sesión, a la entrada | cumple | `sessionState.test.ts`, `profileState.test.ts` y navegador: sin sesión, `/profile` va a `/login` sin pedir `/me/assets` y sin añadir historial; Atrás tras salir no enseña el perfil. Mutaciones 10 y 11. |
| RF-4 lista de los bienes | cumple | `test_own_assets_*`, `ownAssets.test.ts`, `ProfileView.test.ts` y navegador (25 bienes, 24 activos y 1 pausado, del más reciente al más antiguo, con título, categoría, precio con unidad y estado; títulos de 100 caracteres sin desbordar). Mutaciones 18 y 21. |
| RF-5 cuenta sin bienes | **con límite** | `ProfileView.test.ts`, `test_own_assets_api.py` y navegador con la respuesta vacía simulada (límite 1). Mutación 18. |
| RF-6 solo los bienes de la cuenta | cumple | `test_own_assets_selector.py` y `test_own_assets_api.py` (bienes de otra cuenta, activos y pausados; propietario ajeno en la consulta; personal y superusuario). Mutaciones 1, 1api y 6. |
| RF-7 sin ubicación ni identificadores internos | cumple | Lista blanca `OWN_FIELDS` con `.values()`; tests de claves exactas y de contrato; el cliente rechaza un campo de más. Mutaciones 2, 3 y 8. |
| RF-8 fallo de la lista | cumple | `ownAssets.test.ts`, `profileState.test.ts` y navegador: sin conexión, el error anunciado con «Reintentar», que recarga y deja el foco en la región de estado; sesión caducada desde una segunda pestaña, con el aviso y la salida a `/login`. Mutaciones 9 y 20. |
| RF-9 más de 200 bienes | **con límite** | `test_own_assets_selector.py`, `test_own_assets_api.py`, `ownAssets.test.ts` y `ProfileView.test.ts`. No se reprodujo en el navegador (límite 2). Mutaciones 5, 5api y 19. |

## Menú de la cuenta (RF-1)
Con la sesión de la cuenta de demostración, a 375 × 667, 667 × 375 y 1280 × 800:
- Barra con sesión: el botón del avatar ocupa el lugar de «Salir», no tapa el logo y se llama «Menú de la cuenta»; el árbol de accesibilidad lo da como desplegable. Capturas `t28-bar-session-*`.
- Cerrado, el menú está oculto (`hidden`) y no entra en el orden de Tab. Intro y Espacio lo abren sin mover el foco; `aria-expanded` pasa a verdadero.
- Abierto, `Tab` recorre «Mi perfil» y «Salir»; un `Tab` más allá de la última opción lo cierra. Escape lo cierra y el foco vuelve al botón. Un clic fuera lo cierra. Un cambio de ancho lo cierra.
- Con el aviso de fallo y los paneles del mapa detrás, `elementFromPoint` sobre las opciones da el menú (z-30 frente a 20 del aviso, 15 de la lista de municipios y 10 de los paneles). Capturas `t28-menu-abierto-375x667`, `t28-menu-abierto-1280x800` y `t28-menu-aviso-667x375`.
- Ninguno de los tres anchos tiene desbordamiento horizontal con el menú abierto.
- «Mi perfil» navega sin recargar y cierra el menú (la barra se vuelve a pintar con `key={path}`). «Salir» cierra la sesión, lleva a `/login` y no añade historial.
- Botón y opciones miden 44 × 44 y 44 px de alto (`getBoundingClientRect`, 375 × 667).
- Foco visible: el botón y las opciones, al llegar con `Tab`, cumplen `:focus-visible` con un contorno sólido de 2 px (`rgb(22, 71, 184)`) y 2 px de separación.
- Contraste, porque el menú va sobre el mapa: texto de las opciones `rgb(20, 24, 31)` sobre `rgb(255, 255, 255)`, 17,79:1; texto del botón sobre `rgb(223, 232, 255)`, 14,51:1; contorno del foco sobre el fondo blanco del menú y de la barra, 7,99:1. Todos por encima de 4,5:1 y de 3:1.
- Salida fallida (375 × 667, red «Offline», «Salir» con teclado): el menú se cierra, sale «No se ha podido salir. Inténtalo de nuevo.» con «Reintentar» y «Cerrar aviso», la sesión sigue y el foco está en el botón del avatar. Con «Cerrar aviso» activado con Intro, el aviso se retira y el foco sigue en el avatar.
- Atrás con el menú abierto en `/profile` lleva a `/map` con el menú cerrado.

## Perfil con bienes (RF-2, RF-4)
- 375 × 667, 667 × 375 y 1280 × 800: `h1` «Mi perfil», «Cuenta» con el email, «Mis bienes» con el recuento anunciado («25 bienes») y la lista como lista. Sin desbordamiento horizontal. Capturas `t28-perfil-lista-*`.
- Un título largo se recorta a dos líneas sin romper la tarjeta (`t28-perfil-titulo-largo-375x667`).
- Con la respuesta sustituida en el cliente (límite 1), tres títulos de 100 caracteres (100 «W» sin espacios, emojis y texto con espacios) a 375 × 667: las tres tarjetas miden 328 px de ancho sin desbordar (`scrollWidth` igual a `clientWidth`) y el documento no tiene desbordamiento horizontal. Captura `t28-perfil-titulos-100-375x667`.
- El único bien pausado sale con «Pausado»; los demás, con «Activo».
- Una sola petición a `/api/v1/me/assets/` al abrir la página (con `StrictMode` en desarrollo la primera se cancela y solo una termina).

## Perfil sin bienes (RF-5)
Respuesta vacía simulada en el cliente (límite 1), a los tres anchos: el texto «Esta cuenta aún no tiene bienes.» dentro de «Mis bienes», sin lista vacía, sin botón «Reintentar» y sin tratarlo como error; consola sin errores ni avisos de la aplicación y sin desbordamiento horizontal. Capturas `t28-perfil-vacio-simulado-*`.

## Error y «Reintentar» (RF-8)
- Red en «Offline»: el perfil enseña el error en castellano, anunciado, sin datos parciales y con «Reintentar» (`t28-perfil-error-375x667`). Al volver la red, «Reintentar» recarga la lista y deja el foco en la región de estado.
- Sesión caducada: con la sesión cerrada desde una segunda pestaña, «Reintentar» recibe 401, se anuncia que la sesión ha caducado y la persona queda en `/login`; la lista anterior no se muestra.

## Sin sesión (RF-3)
`/profile` sin sesión va a `/login` sin pedir `/me/assets/` y sin dejar la ruta privada en el historial (`t28-sin-sesion-login-375x667`). Tras salir desde `/profile`, Atrás lleva a la página anterior (`/map`, sin sesión) y no enseña el perfil ni el email.

## Consola
- Las únicas líneas de error son las que provoca la prueba: `ERR_INTERNET_DISCONNECTED` con la red simulada sin conexión y el 401 real de la sesión caducada.
- Avisos del estilo del mapa de MapLibre (de un tercero), igual que en especificaciones anteriores.

## Límites registrados
1. **Cuenta sin bienes no probada con una cuenta real (RF-5).** La cuenta con la que entró el responsable para esta prueba tiene bienes, y no se crean cuentas ni se escribe en la base de datos de desarrollo. El estado vacío y los títulos de 100 caracteres se vieron con la respuesta de la lista sustituida en el navegador; lo que no se comprobó es la petición real de una cuenta sin bienes. Lo cubren `test_own_assets_api.py` (lista vacía y completa) y `ProfileView.test.ts`.
2. **Más de 200 bienes no reproducido en el navegador (RF-9).** Haría falta crear más de 200 bienes en la base de datos de desarrollo. Lo cubren los tests del selector, de la API, del cliente y de la vista, y la mutación 19.
3. **Posición del logo y margen del botón sin medir al píxel (RF-1).** Del botón se midió su tamaño de 44 × 44. Las capturas de la barra a los tres anchos muestran el logo y el botón sin solaparse, pero no se midieron sus coordenadas ni su separación del borde.
4. **Dos casos del menú sin probar o aceptados (RF-1).** Un clic con Ctrl en «Mi perfil» abre otra pestaña y no cierra el menú de la actual, porque `AppLink` no llama a `onNavigate` en ese caso; no se probó con un evento real. Si el foco sale del documento con Tab (`relatedTarget` nulo), el menú no se cierra: es una decisión consciente por el comportamiento de Safari y Firefox en Mac.
5. **Navegadores no probados.** Solo Chrome, con DevTools. Safari y Firefox no se probaron.
6. **Guarda de la petición cancelada sin test (RF-8).** `ProfilePage` ignora el resultado de la lista si su señal ya está abortada, para que un 401 obsoleto no cierre una sesión nueva. vitest corre sin DOM y la página no se puede montar ahí, así que no hay test ni mutación de esa línea; se comprobó con la suite, `eslint` y el build, y no se reprodujo en el navegador.

## Observaciones para revisar
- **Foco tras salir desde el perfil.** Al activar «Salir» estando en `/profile`, el foco acaba en la zona de contenido de `/login` y no en «Entrar»: el efecto de cambio de página gana al de la petición de foco. Cumple RF-3 y no pierde el foco, pero el plan decía que tras una salida correcta el foco iría a «Entrar» como hasta ahora; es una decisión del responsable: aceptado tal como está.
- **El menú se abre sin mover el foco.** Es un menú de disclosure, como pide RF-1; con teclado hay que pulsar `Tab` para entrar en las opciones.
- **Error de implementación hallado en el navegador.** Tras Escape el menú se reabría porque `onBlur` leía el estado `open` del render anterior; se corrigió con una referencia (`openRef`) en `useAccountMenu`. No hay test porque vitest corre sin DOM; lo cubre esta verificación.

## Opcionales aceptados
Señalados por los revisores y no aplicados por decisión del responsable:
- `useId` para `aria-controls` del menú (solo hay una instancia).
- Los mensajes de error de `profile.errors` repetidos de la lista pública (vocabulario de cada pantalla).
- Los tests que comprueban clases CSS (`size-11`, `min-h-11`, `z-30`, `line-clamp-2`), que pedía el plan.
- Un máximo de longitud para el email en `sessionUserSchema` (el CSS lo contiene).
- El contador de la tasa por proceso (`LocMemCache`), igual que los demás límites.
- Un test que compare el `enum` de `status` del cliente con `AssetStatus` (si el backend añade un estado, la lista se rechaza como inválida).

## Desvíos del plan
- El componente del menú se llama `AccountDisclosure` y no `AccountMenu`: `AccountMenu.tsx` y `accountMenu.ts` solo se distinguen por mayúsculas y TypeScript lo rechaza (TS1149).
- `useAccountMenu` guarda el estado en una referencia además del estado de React, por el fallo anterior.

## Pruebas de mecanismo
Hechas sobre una copia del repositorio, con las huellas del fichero antes, mutado y restaurado, y con las del contenedor comprobadas. Cada mutación hace fallar algún test. Las 1 a 11 son las del plan; las 12 a 21 se añadieron en las tareas T5 a T8.

| # | Mutación | RF |
|---|---|---|
| 1 | Selector sin filtro por propietario (también sobre la API, «1api») | RF-6 |
| 2 | Campo de más en `OWN_FIELDS` (`privacy_radius`) | RF-7 |
| 3 | Campo de ubicación en el selector y en el serializador («3a» radio, «3b» ubicación pública) | RF-7 |
| 4 | Permiso abierto a cualquiera («4a»); autenticación de sesión estándar de DRF, que daría 403 en lugar de 401 («4b») | RF-3, RF-6 |
| 5 | Sin la fila de más para el tope (también sobre la API, «5api») | RF-9 |
| 6 | Propietario tomado de la consulta | RF-6 |
| 7 | Sin la cabecera de no guardar | privacidad |
| 8 | Esquema del cliente que admite campos de más | RF-7 |
| 9 | Un 401 tratado como error del servidor en lugar de sesión caducada | RF-8 |
| 10 | Una respuesta tardía de «quién soy» pisa un estado ya resuelto | RF-2, RF-3 |
| 11 | Con la sesión por comprobar se sale del perfil | RF-3 |
| 12 | El email se pinta como marcado | RF-2 |
| 13 | Un foco sin destino cierra el menú | RF-1 |
| 14 | Escape no devuelve el foco al botón | RF-1 |
| 15 | El botón anuncia `aria-haspopup` | RF-1 |
| 16 | La lista nunca está oculta | RF-1 |
| 17 | La lista pierde su `z-index` | RF-1 |
| 18 | Una lista de un bien se toma por vacía | RF-4, RF-5 |
| 19 | El aviso de más de 200 nunca sale | RF-9 |
| 20 | «Reintentar» aparece sin error | RF-8 |
| 21 | El título se pinta como marcado | RF-4 |
