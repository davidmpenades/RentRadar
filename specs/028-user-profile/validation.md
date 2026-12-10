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
| `git diff dev...HEAD` | 39 ficheros, 3 139 inserciones y 144 borrados: `backend/apps/assets`, `backend/openapi.json`, `frontend/src`, `docs/architecture.md` y `specs/028-user-profile/`. |
| Dependencias y variables | Ninguna dependencia nueva ni variable de entorno nueva. |

## Cómo se midió
- **Teclado:** pulsaciones reales (`Tab`, `Shift+Tab`, Intro, espacio, Escape) sobre el botón del avatar y el menú.
- **Capas:** `document.elementFromPoint` sobre el menú abierto, con el aviso de fallo y los paneles del mapa detrás.
- **Desbordamiento:** `scrollWidth > clientWidth` del documento a cada ancho.
- **Red:** `emulate` con red «Offline» para el error y «Reintentar»; segunda pestaña para la sesión caducada.
- **Estado vacío:** la cuenta de la sesión tiene bienes, así que la respuesta de la lista se sustituyó en el cliente, antes de cargar la página, por `{"results": [], "incomplete": false}`. Es una simulación de la respuesta, no una cuenta sin bienes (límite 1).
- **Capturas:** guardadas fuera del repositorio, en la carpeta de capturas de la 028 del responsable (15 imágenes, copiadas desde `frontend/dist`, ignorado por git): `t28-bar-session-`, `t28-menu-`, `t28-perfil-` y `t28-sin-sesion-` a los tres anchos que correspondía a cada una.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 avatar con menú | **con límite** | `accountMenu.test.ts`, `AccountDisclosure.test.ts`, `TopBar.test.ts` y navegador a los tres anchos (barra, menú cerrado y abierto, Intro y Espacio, Tab, Escape con el foco de vuelta al botón, clic fuera, Tab fuera, cambio de ancho, menú por encima del mapa, del aviso y de los paneles, «Salir» desde el menú). Mutaciones 13 a 17. La salida que falla se probó en el navegador solo por la ruta de sesión caducada, no con un fallo real de `/logout` (límite 4). |
| RF-2 perfil con título y email | cumple | `ProfileView.test.ts`, `profileState.test.ts`, `route.test.ts` y navegador (`/profile` desde la barra y escribiendo la dirección; `h1` «Mi perfil», email en «Cuenta»; `/profile/` redirige). Mutaciones 11 y 12. |
| RF-3 sin sesión, a la entrada | cumple | `sessionState.test.ts`, `profileState.test.ts` y navegador: sin sesión, `/profile` va a `/login` sin pedir `/me/assets` y sin añadir historial. Mutación 11. |
| RF-4 lista de los bienes | cumple | `test_own_assets_*`, `ownAssets.test.ts`, `ProfileView.test.ts` y navegador (25 bienes, 24 activos y 1 pausado, del más reciente al más antiguo, con título, categoría, precio con unidad y estado). |
| RF-5 cuenta sin bienes | **con límite** | `ProfileView.test.ts`, `test_own_assets_api.py` y navegador con la respuesta vacía simulada (límite 1). Mutación 18. |
| RF-6 solo los bienes de la cuenta | cumple | `test_own_assets_selector.py` y `test_own_assets_api.py` (bienes de otra cuenta, activos y pausados; propietario ajeno en la consulta; personal y superusuario). Mutaciones 1, 1api y 6. |
| RF-7 sin ubicación ni identificadores internos | cumple | Lista blanca `OWN_FIELDS` con `.values()`; tests de claves exactas y de contrato; el cliente rechaza un campo de más. Mutaciones 2, 3a, 3b, 8 y 9. |
| RF-8 fallo de la lista | cumple | `ownAssets.test.ts`, `profileState.test.ts` y navegador: sin conexión, el error anunciado con «Reintentar», que recarga y deja el foco en la región de estado; sesión caducada desde una segunda pestaña, con el aviso y la salida a `/login`. Mutaciones 10 y 20. |
| RF-9 más de 200 bienes | **con límite** | `test_own_assets_selector.py`, `test_own_assets_api.py`, `ownAssets.test.ts` y `ProfileView.test.ts`. No se reprodujo en el navegador (límite 2). Mutaciones 5, 5api y 19. |

## Menú de la cuenta (RF-1)
Con la sesión de la cuenta de demostración, a 375 × 667, 667 × 375 y 1280 × 800:
- Barra con sesión: el botón del avatar ocupa el lugar de «Salir», no tapa el logo y se llama «Menú de la cuenta»; el árbol de accesibilidad lo da como desplegable. Capturas `t28-bar-session-*`.
- Cerrado, el menú está oculto (`hidden`) y no entra en el orden de Tab. Intro y Espacio lo abren sin mover el foco; `aria-expanded` pasa a verdadero.
- Abierto, `Tab` recorre «Mi perfil» y «Salir»; un `Tab` más allá de la última opción lo cierra. Escape lo cierra y el foco vuelve al botón. Un clic fuera lo cierra. Un cambio de ancho lo cierra.
- Con el aviso de fallo y los paneles del mapa detrás, `elementFromPoint` sobre las opciones da el menú (z-30 frente a 20 del aviso, 15 de la lista de municipios y 10 de los paneles). Capturas `t28-menu-abierto-375x667`, `t28-menu-abierto-1280x800` y `t28-menu-aviso-667x375`.
- Ninguno de los tres anchos tiene desbordamiento horizontal con el menú abierto.
- «Mi perfil» navega sin recargar y cierra el menú (la barra se vuelve a pintar con `key={path}`). «Salir» cierra la sesión, lleva a `/login` y no añade historial.
- Los 44 px del botón y de las opciones salen de las clases (`size-11` y `min-h-11`).

## Perfil con bienes (RF-2, RF-4)
- 375 × 667, 667 × 375 y 1280 × 800: `h1` «Mi perfil», «Cuenta» con el email, «Mis bienes» con el recuento anunciado («25 bienes») y la lista como lista. Sin desbordamiento horizontal. Capturas `t28-perfil-lista-*`.
- Un título largo se recorta a dos líneas sin romper la tarjeta (`t28-perfil-titulo-largo-375x667`).
- El único bien pausado sale con «Pausado»; los demás, con «Activo».
- Una sola petición a `/api/v1/me/assets/` al abrir la página (con `StrictMode` en desarrollo la primera se cancela y solo una termina).

## Perfil sin bienes (RF-5)
Respuesta vacía simulada en el cliente (límite 1), a los tres anchos: el texto «Esta cuenta aún no tiene bienes.» dentro de «Mis bienes», sin lista vacía, sin botón «Reintentar» y sin tratarlo como error; consola sin errores ni avisos de la aplicación y sin desbordamiento horizontal. Capturas `t28-perfil-vacio-simulado-*`.

## Error y «Reintentar» (RF-8)
- Red en «Offline»: el perfil enseña el error en castellano, anunciado, sin datos parciales y con «Reintentar» (`t28-perfil-error-375x667`). Al volver la red, «Reintentar» recarga la lista y deja el foco en la región de estado.
- Sesión caducada: con la sesión cerrada desde una segunda pestaña, «Reintentar» recibe 401, se anuncia que la sesión ha caducado y la persona queda en `/login`; la lista anterior no se muestra.

## Sin sesión (RF-3)
`/profile` sin sesión va a `/login` sin pedir `/me/assets/` y sin dejar la ruta privada en el historial (`t28-sin-sesion-login-375x667`).

## Consola
- Las únicas líneas de error son las que provoca la prueba: `ERR_INTERNET_DISCONNECTED` con la red simulada sin conexión y el 401 real de la sesión caducada.
- Avisos del estilo del mapa de MapLibre (de un tercero), igual que en especificaciones anteriores.

## Límites registrados
1. **Cuenta sin bienes no probada con una cuenta real (RF-5).** La cuenta con la que entró el responsable para esta prueba tiene bienes, y el asistente no crea cuentas ni escribe en la base de datos de desarrollo. El estado vacío se vio con la respuesta de la lista sustituida en el navegador; lo que no se comprobó es la petición real de una cuenta sin bienes. Lo cubren `test_own_assets_api.py` (lista vacía y completa) y `ProfileView.test.ts`.
2. **Más de 200 bienes no reproducido en el navegador (RF-9).** Haría falta crear más de 200 bienes en la base de datos de desarrollo. Lo cubren los tests del selector, de la API, del cliente y de la vista, y la mutación 19.
3. **Navegadores no probados.** Solo Chrome, con DevTools. Safari y Firefox no se probaron.
4. **Salida que falla (RF-1).** No se forzó un fallo real de `/logout` en el navegador; la lógica del aviso y de «Reintentar» está cubierta por los tests de la 009 y de `sessionState.test.ts`.

## Observaciones para revisar
- **Foco tras salir desde el perfil.** Al activar «Salir» estando en `/profile`, el foco acaba en la zona de contenido de `/login` y no en «Entrar»: el efecto de cambio de página gana al de la petición de foco. Cumple RF-3 y no pierde el foco, aun así, el foco no llega a «Entrar»; es una decisión a revisar.
- **El menú se abre sin mover el foco.** Es un menú de disclosure, como pide RF-1; con teclado hay que pulsar `Tab` para entrar en las opciones.
- **Error de implementación hallado en el navegador.** Tras Escape el menú se reabría porque `onBlur` leía el estado `open` del render anterior; se corrigió con una referencia (`openRef`) en `useAccountMenu`. No hay test porque vitest corre sin DOM; lo cubre esta verificación.

## Desvíos del plan
- El componente del menú se llama `AccountDisclosure` y no `AccountMenu`: `AccountMenu.tsx` y `accountMenu.ts` solo se distinguen por mayúsculas y TypeScript lo rechaza (TS1149).
- `useAccountMenu` guarda el estado en una referencia además del estado de React, por el fallo anterior.

## Pruebas de mecanismo
Hechas sobre una copia del repositorio, con las huellas del fichero antes, mutado y restaurado, y con las del contenedor comprobadas. Cada mutación hace fallar algún test:
- Backend (selector y vistas): sin filtro por propietario (1, 1api), campo de más en la lista blanca, con el radio de privacidad o con la ubicación (2, 3a, 3b), sin la fila de más para el tope (5, 5api), permiso abierto a cualquiera (4a), autenticación de sesión sin la comprobación de CSRF propia (4b), propietario tomado de la consulta (6) y sin la cabecera de no guardar (7).
- Cliente (`ownAssets.ts`, 8 y 9): esquema que admite campos de más (8) y un 401 tratado como error del servidor en lugar de sesión caducada (9).
- Sesión (10): una respuesta tardía de «quién soy» pisa un estado ya resuelto.
- Perfil y menú (11 a 21): con la sesión por comprobar se sale del perfil; el email o el título se pintan como marcado; un foco sin destino cierra el menú; Escape no devuelve el foco; el botón anuncia `aria-haspopup`; la lista nunca está oculta o pierde su `z-index`; una lista de un bien se toma por vacía; el aviso de más de 200 nunca sale; «Reintentar» aparece sin error.
