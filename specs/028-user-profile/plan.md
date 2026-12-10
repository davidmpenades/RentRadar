# Plan 028 — Perfil de usuario con sus bienes
Spec: specs/028-user-profile/spec.md (aprobada)

## Resumen
Spec vertical, con backend y frontend, en nueve tareas:
- sin migraciones;
- sin dependencias nuevas;
- sin cambios en `docker-compose.yml`, `.env.example`, `package.json`, los ajustes de Django ni la CI;
- ninguna respuesta existente cambia de forma. La de sesión, `{"user": {"email"} | null}`, sigue igual.

El plan se apoya en ocho ideas:
- **Una sola API nueva, de solo lectura.** `GET|HEAD /api/v1/me/assets/` (`OwnAssetListView`, en `apps/assets`):
  - autenticación por sesión con 401, como las fotos;
  - el propietario sale siempre de `request.user`;
  - la consulta la hace un selector nuevo con lista blanca;
  - el serializer es una lista blanca explícita de ocho campos;
  - tope de 200, el mismo que la lista pública, con «hay más»;
  - `no-store` y `Vary: Cookie`;
  - límite de 60 peticiones por minuto y cuenta.
- **Contrato publicado.** `backend/openapi.json` y `frontend/src/api/schema.gen.ts` se regeneran en el mismo commit que la vista. Su diff solo añade la ruta y dos componentes (`OwnAsset` y `OwnAssetList`).
- **El email en el estado de sesión.** El cliente de sesión deja de reducir «quién soy» a «con sesión» o «sin sesión»: lo trae con el email, y la entrada también. El proveedor guarda `{status, email}` en un solo valor y añade una acción de sesión caducada. La barra sigue sin pintar ningún email (D-10).
- **Ruta privada `/profile`.** `/profile/` redirige con `replaceState`. Mientras la sesión está por comprobar no pinta nada ni pide nada. Sin sesión, lleva a `/login` con `replace`. Con sesión, pinta el título, el email y la lista.
- **Cliente de la lista con Zod estricto.** Usa `same-origin`. Cualquier campo de más o de menos, o un estado, precio, unidad o moneda desconocidos, hacen la respuesta inválida. Un 401 es «sesión caducada».
- **Lógica pura aparte.** Viven en `.ts` y se prueban con vitest en `node`:
  - el estado del menú;
  - el acceso al perfil;
  - el estado de la lista y sus textos;
  - la resolución de ruta;
  - el mapa de la respuesta.
- **Menú del avatar como disclosure.**
  - `aria-expanded` y `aria-controls`, sin `aria-haspopup`;
  - lista siempre montada y oculta con `hidden`;
  - cierre con Escape, clic fuera, foco que sale, opción activada, cambio de ancho, de página o de sesión;
  - capa `z-30`, por encima del aviso de salida (`z-index: 20`).
- **El foco tras una salida fallida y al cerrar el aviso va al botón del avatar.** El destino `"logout"` pasa a ser `"account"`.

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| `backend/apps/assets/selectors.py` | Modifica (T1) | `OWN_FIELDS` (lista blanca de 8 valores) y `assets_owned_by(*, owner_id, limit) -> tuple[list[dict], bool]` | RF-4, RF-6, RF-7, RF-9 |
| `backend/apps/assets/tests/test_own_assets_selector.py` | Crea (T1) | Propietario, estados, orden, tope, claves exactas, una consulta y SQL sin columnas de ubicación ni del propietario | RF-4, RF-6, RF-7, RF-9 |
| `backend/apps/assets/serializers.py` | Modifica (T2) | `OwnAssetSerializer` (8 campos `read_only`) y `OwnAssetListSerializer` (solo documenta) | RF-7 |
| `backend/apps/assets/views.py` | Modifica (T2) | `OWN_LIST_LIMIT = PUBLIC_LIST_LIMIT`, `OwnAssetListThrottle(UserRateThrottle)` y `OwnAssetListView` | RF-6 a RF-9 |
| `backend/apps/assets/urls.py` | Modifica (T2) | `path("me/assets/", OwnAssetListView.as_view(), name="own-asset-list")` | RF-6 |
| `backend/apps/assets/tests/test_own_assets_api.py` | Crea (T2) | Permisos (anónimo, cuenta desactivada, otra cuenta, personal), privacidad, caché, métodos, límite, tope y contrato | RF-4 a RF-9 |
| `backend/openapi.json` | Modifica (T2) | Regenerado: ruta y componentes nuevos | RF-7 |
| `frontend/src/api/schema.gen.ts` | Modifica (T2) | Regenerado con `npm run api:gen` | RF-7 |
| `frontend/src/api/session.ts` | Modifica (T3) | `WhoAmIResult` con el email; `loggedIn` con el email por los dos caminos (200 de la entrada y recuperación por «quién soy») | RF-2 |
| `frontend/src/api/session.test.ts` | Modifica (T3) | Forma nueva de «quién soy» y de `loggedIn` | RF-2 |
| `frontend/src/session/sessionState.ts` | Modifica (T3, T7) | `SessionSnapshot` (unión de estado y email), `sessionAfterWhoAmI`, `logoutResult(current, outcome)`, `authenticatedResult(how, email)`, `expiredResult()` (T3); `TopBarAction` `"account"` y destino de foco `"account"` (T7) | RF-1, RF-2, RF-3, RF-8 |
| `frontend/src/session/sessionState.test.ts` | Modifica (T3, T7) | Igual | RF-1, RF-2, RF-3 |
| `frontend/src/session/SessionProvider.tsx` | Modifica (T3) | Guarda la instantánea; expone `status`, `email`, `expire()` y `markAuthenticated(how, email)` | RF-2, RF-3, RF-8 |
| `frontend/src/pages/LoginPage.tsx` | Modifica (T3) | Pasa el email de `loggedIn` a `markAuthenticated` | RF-2 |
| `frontend/src/api/validate.ts` | Modifica (T4) | `export const MAX_ASSETS` (sin cambiar su valor) | RF-9 |
| `frontend/src/api/ownAssets.ts` | Crea (T4) | Esquema Zod estricto, `createOwnAssetsFetcher` y `fetchOwnAssets`, que devuelve un resultado `loaded`, `expired` o `failed` | RF-6 a RF-9 |
| `frontend/src/api/ownAssets.test.ts` | Crea (T4) | Petición frente a `openapi.json`, validación estricta, clasificación de fallos y claves del esquema frente a los componentes | RF-3, RF-7, RF-8, RF-9 |
| `frontend/src/app/route.ts` y `route.test.ts` | Modifica (T5) | `profile` y `redirectToProfile` | RF-2 |
| `frontend/src/main.tsx` | Modifica (T5) | `redirectToProfile: "/profile"` en `REDIRECTS` | RF-2 |
| `frontend/src/profile/profileState.ts` | Crea (T5, T8) | `profileAccess(status)` (T5); `ownAssetsView(outcome)` y `ownAssetsStatusText(view)` (T8) | RF-3 a RF-5, RF-8, RF-9 |
| `frontend/src/profile/profileState.test.ts` | Crea (T5, T8) | Igual | RF-3 a RF-5, RF-8, RF-9 |
| `frontend/src/profile/ProfileView.tsx` | Crea (T5, T8) | Solo marcado: h1, cuenta con el email (T5) y sección «Mis bienes» con sus estados (T8) | RF-2, RF-4, RF-5, RF-8, RF-9 |
| `frontend/src/profile/ProfileView.test.ts` | Crea (T5, T8) | Marcado con `react-dom/server` | RF-2, RF-4, RF-5, RF-8 |
| `frontend/src/profile/OwnAssetCard.tsx` | Crea (T8) | Tarjeta: imagen de categoría, título, categoría, precio con `formatPrice` y estado en texto | RF-4 |
| `frontend/src/pages/ProfilePage.tsx` | Crea (T5, T8) | Acceso (esperar, salir con `replace` o mostrar) (T5); petición única, «Reintentar» y caducidad (T8) | RF-2, RF-3, RF-4, RF-8 |
| `frontend/src/app/AppShell.tsx` | Modifica (T5, T7) | Ruta `profile` con `onLeaveToLogin` (T5); `accountButtonRef` en lugar de `logoutRef`, y `path` a la barra (T7) | RF-1, RF-2, RF-3 |
| `frontend/src/app/accountMenu.ts` y `accountMenu.test.ts` | Crea (T6) | `nextMenuStep(open, event)`: función pura del menú | RF-1 |
| `frontend/src/app/useAccountMenu.ts` | Crea (T7) | Conecta el reductor con los eventos del documento y de la ventana mientras está abierto | RF-1 |
| `frontend/src/app/AccountDisclosure.tsx` y `AccountDisclosure.test.ts` | Crea (T7) | Marcado del botón del avatar y de la lista, abierta y cerrada. Se llama así y no `AccountMenu` porque ese nombre solo se distingue por mayúsculas de `accountMenu.ts` y TypeScript lo rechaza | RF-1 |
| `frontend/src/app/TopBar.tsx` y `TopBar.test.ts` | Modifica (T7) | Con sesión, el menú en lugar de «Salir» | RF-1 |
| `frontend/src/i18n/es.ts` | Modifica (T3, T5, T7, T8) | `session.expired` (T3); `profile.title`, `profile.account` y `profile.email` (T5); `topBar.accountMenu` y `topBar.profile` (T7); el resto de `profile` (T8) | RF-1 a RF-9 |
| `docs/architecture.md` | Modifica (T9) | Árbol de `assets` y del frontend, sección «Lista del propietario» y cliente de sesión con email | Todos |

Fuera de la tabla y quizá necesarios (si una tarea necesita otro fichero, se para y se avisa):
- `frontend/src/login/loginFormState.ts` y su test (?): `Exclude<SettledLogin, { kind: "loggedIn" }>` sigue excluyendo `loggedIn` con email. Solo cambian si un test construye `{ kind: "loggedIn" }` tipado.
- `frontend/src/pages/RegisterPage.tsx` (?): usa `session.status`, que se conserva.

No se tocan:
- `LogoutNotice.tsx`, `notice.css`, `AssetCard.tsx`, `ResultsPanel.tsx`, `MapView.tsx`, `apps/users/*` ni `apps/core/*`;
- `config/settings/*`, `.github/workflows/ci.yml` y `es.legal.pending`.

## Modelo de datos y migraciones
- Sin cambios. El bien ya tiene título, categoría, precio, moneda, unidad, estado, fecha de creación y propietario (`apps/assets/models.py`).
- La FK `owner` tiene índice por defecto.
- No hay `makemigrations` ni `migrate`. `config/tests/test_migrations.py` debe seguir sin cambios pendientes.
- No se crean módulos nuevos de Python fuera de los tests, así que no hace falta reiniciar el backend: `runserver` recarga al editar `selectors.py`, `serializers.py`, `views.py` y `urls.py`.

## Contrato de API
**`GET|HEAD /api/v1/me/assets/`** (nueva; `operationId` `listOwnAssets`, etiqueta `assets`, `security` `[{"cookieAuth": []}]`).

- Permisos:

  | Quién | Respuesta |
  |---|---|
  | Anónimo | 401, sin datos |
  | Usuario con sesión | Sus bienes |
  | Personal y superusuario | Sus bienes, como cualquiera |
  | Cuenta desactivada con sesión abierta | 401, igual que el anónimo |

  No recibe ningún identificador de cuenta. Los parámetros de la consulta se ignoran, también `owner` o `user`.
- Cuerpo de la petición: ninguno.
- Orden de las comprobaciones: autenticación → permiso (401) → límite (429) → método (405) → selector.
  - El anónimo con cualquier método recibe 401 y no cuenta en el límite.
  - Con sesión, un método no admitido recibe 405 con `Allow: GET, HEAD`.
  - No hay comprobación CSRF: la vista solo atiende métodos seguros, y los demás terminan en 405 sin efectos.
- **200**: `{"results": [OwnAsset…], "incomplete": bool}`.
  - Como mucho 200 elementos, del más reciente al más antiguo (`-created_at`, `-id`), activos y pausados.
  - `incomplete` es `true` si hay al menos uno más.
  - Cabeceras: `Cache-Control: no-store` y `Vary: Cookie`. Ninguna `Set-Cookie`.
  - `OwnAsset`: `public_id` (uuid), `title`, `category_slug`, `category_name`, `price` (texto con dos decimales), `currency`, `price_unit` y `status` (texto: `active` o `paused`, sin enum; ver D-P5). Los ocho campos son obligatorios en el contrato.
  - No lleva coordenadas, radio, `id`, `owner`, fechas ni descripción.
- **401** `{"code": "not_authenticated"}`, con `WWW-Authenticate: Session` y `Cache-Control: no-store`. No toca la sesión: no hay `Set-Cookie` ni cambia la fila.
- **405** `{"code": "method_not_allowed"}`, con `no-store`.
- **429** `{"code": "throttled", "retry_after": n}`, con `Retry-After` y `no-store`. Son 60 por minuto y por cuenta.
- 400, 403 y 404: no los produce la vista.
- Ninguna otra ruta ni componente cambia. El diff de `openapi.json` solo añade la ruta, `OwnAsset` y `OwnAssetList`.

Regeneración del contrato (sin tocar la BD de desarrollo):
```
docker compose run --rm -T --no-deps -e DB_HOST=db-inexistente.invalid --entrypoint "" -u "$(id -u)" backend python manage.py spectacular --format openapi-json --file openapi.json --validate --fail-on-warn --lang en
```

Comprobación del desfase, como la CI:
```
docker compose run --rm -T --no-deps -e DB_HOST=db-inexistente.invalid --entrypoint "" backend sh -c "python manage.py spectacular --format openapi-json --file /tmp/openapi.json --validate --fail-on-warn --lang en && diff /tmp/openapi.json openapi.json"
```

Después, en `frontend/`: `npm run api:gen` y `npm run api:check`.

## Lógica
**Backend.**
- `assets_owned_by(*, owner_id, limit)`:
  - `Asset.objects.filter(owner_id=owner_id).order_by("-created_at", "-id").values(*OWN_FIELDS)`;
  - `rows = list(queryset[: limit + 1])` y devuelve `rows[:limit], len(rows) > limit`;
  - una sola consulta, sin `COUNT`;
  - sin filtro de `status` ni de `owner__is_active`: la cuenta ya está activa para autenticarse.
- `OWN_FIELDS = ("public_id", "title", "category__slug", "category__name", "price", "currency", "price_unit", "status")`.
- `OwnAssetSerializer`:
  - `public_id = UUIDField`;
  - `category_slug` y `category_name` con `source="category__…"`;
  - `price = DecimalField(max_digits=8, decimal_places=2)`;
  - `currency`, `price_unit` y `status` como `CharField`;
  - todos `read_only`.
- `OwnAssetListSerializer`: `results` y `incomplete`; solo documenta, como `PublicAssetListSerializer`.
- `OwnAssetListThrottle(UserRateThrottle)`: `rate = "60/min"` y `scope = "own_assets"` en la clase, como `PublicListThrottle`. Cuenta por `request.user.pk`.
- `OwnAssetListView(CsrfEnforcedMixin, APIView)`:
  - atributos: `csrf_before_authentication = True`, `authentication_classes = [SessionAfterCsrfAuthentication]`, `permission_classes = [IsAuthenticated]`, `throttle_classes = [OwnAssetListThrottle]` y `http_method_names = ["get", "head"]`;
  - `get` llama a `assets_owned_by(owner_id=request.user.pk, limit=OWN_LIST_LIMIT)` y responde con `{"results": OwnAssetSerializer(rows, many=True).data, "incomplete": …}`;
  - `patch_cache_control(no_store=True)` y `patch_vary_headers(("Cookie",))`;
  - sin `mark_response_cookieless`, que quitaría `Cookie` de `Vary`.

  Comentario de una línea: el mixin no exige token porque solo hay métodos seguros, pero la guarda lo pide con esta autenticación.

**Frontend.**
- `session.ts`:
  - `WhoAmIResult = { status: "anonymous" } | { status: "authenticated"; email: string }`, que sale del `user` del esquema estricto. Cualquier fallo, `{ status: "anonymous" }`, como hoy.
  - `LoginOutcome` `{ kind: "loggedIn"; email: string }`. Con el 200, el email sale de `loggedInSchema`; con la recuperación, del resultado de «quién soy».
- `sessionState.ts`:
  - `SessionSnapshot = { status: "unknown" } | { status: "anonymous" } | { status: "authenticated"; email: string }`;
  - `sessionAfterWhoAmI(current, result)` aplica `result` solo si `current.status === "unknown"`;
  - `logoutResult(current, outcome)` devuelve `{ session, announcement, focus, notice }`: con éxito queda sin sesión (sin email); con fallo, `current` sin cambios;
  - `authenticatedResult("loggedIn", email)`;
  - `expiredResult()` devuelve `{ session: { status: "anonymous" }, announcement: es.session.expired }`;
  - `topBarAction(status)` cambia `"logout"` por `"account"` (T7). `dismissResult()` y el fallo de salida dan `focus: "account"` (T7).
  - El comentario «Sin email…» pasa a «El email solo lo pinta el perfil».
- `ownAssets.ts`:
  - `ownAssetSchema = z.strictObject({...})`. Reutiliza `publicAssetSchema.shape.<campo>` para los siete campos comunes y añade `status: z.enum(["active", "paused"])`;
  - `ownAssetListSchema = z.strictObject({ results: z.array(ownAssetSchema).max(MAX_ASSETS).refine(ids únicos), incomplete: z.boolean() })`;
  - `parseOwnAssetList(json): OwnAssetList | null`, con comprobación en compilación frente al tipo generado;
  - `fetchOwnAssets(signal)`: `GET /api/v1/me/assets/`, `credentials: "same-origin"`, sin cabeceras ni cuerpo, plazo de 10 s con `runWithTimeout`. Resultado según la respuesta:

    | Respuesta | Resultado |
    |---|---|
    | 200 válido | `loaded` |
    | 401 | `expired`, sin leer el cuerpo |
    | 429 | `failed throttled` |
    | Cualquier otro estado | `failed server` |
    | JSON inválido, otro `Content-Type` o forma distinta | `failed invalid` |
    | `TypeError` de `fetch` o del cuerpo | `failed network` |
    | Plazo vencido | `failed timeout` |

    El `AbortError` de quien llama sale tal cual, y cualquier otro error se propaga.
- `profileState.ts`:
  - `profileAccess(status)`: `unknown` → `"wait"`, `anonymous` → `"leave"`, `authenticated` → `"show"`;
  - `ownAssetsView(outcome)`: `loaded` con lista vacía → `empty`; con elementos → `results` (y `incomplete`); `failed` → `error` con su motivo; `expired` → `"expired"`;
  - `ownAssetsStatusText(view)`: el texto de la región de estado.
- `accountMenu.ts`: `nextMenuStep(open, event): { open, focusButton }`.

  | Evento | Resultado |
  |---|---|
  | `toggle` | `{ !open, false }` |
  | `escape` | Abierto: `{ false, true }`; cerrado: `{ false, false }`, sin robar el foco |
  | `pointerDown` dentro | Sin cambios |
  | `pointerDown` fuera | `{ false, false }` |
  | `focusOut` hacia fuera (`relatedTarget` no nulo y fuera del contenedor) | `{ false, false }` |
  | `focusOut` hacia dentro o hacia ninguna parte | Sin cambios (en Safari y Firefox de Mac un clic no enfoca y `relatedTarget` llega nulo) |
  | `optionActivated` | `{ false, true }` |
  | `resize` | `{ false, open && focusInside }` |

- `useAccountMenu`:
  - guarda además el estado abierto en una referencia (`openRef`), porque el `onBlur` anidado leía el estado del render anterior y reabría el menú tras Escape;
  - mientras está abierto, escucha `pointerdown` en `document` en fase de captura, `keydown` de Escape en `document` y `resize` en `window`, y los retira al cerrarse o desmontarse;
  - `onBlur` del contenedor traduce el `relatedTarget`.
- Cambio de página: `TopBar` pinta `<AccountDisclosure key={path} …>`, y al cambiar `path` el menú se monta de nuevo, cerrado.
- Cambio de sesión: el menú solo existe con `"account"` y se desmonta.

## Interfaz
**Barra con sesión (RF-1).**
- `<div className="relative">` con el botón y la lista, en lugar de «Salir». Sin z-index en el envoltorio: no crea contexto de apilamiento.
- Botón:
  - `<button type="button" aria-label="Menú de la cuenta" aria-expanded aria-controls="account-menu" className="btn btn-secondary size-11 px-0">`, sin `aria-haspopup`;
  - icono SVG genérico de persona (cabeza y hombros, `size-6`, `stroke="currentColor"`) con `aria-hidden="true"`.
- Lista:
  - `<ul id="account-menu" hidden={!open} className="absolute top-full right-0 z-30 mt-2 w-48 rounded-2xl border border-ink/10 bg-white py-1 shadow-lg">`;
  - sin clase de `display`, para que `hidden` la oculte, y sin `overflow-hidden`, que recortaría el anillo de foco.
- Opciones:
  - `<li><AppLink to="/profile" …>Mi perfil</AppLink></li>`;
  - `<li><button type="button" aria-disabled={logoutPending || undefined}>Salir</button></li>`;
  - las dos con `flex min-h-11 w-full items-center px-4 text-left font-semibold hover:bg-ink/6`.
- Orden del DOM: botón y después la lista, así que Tab recorre botón → «Mi perfil» → «Salir».
- Sin colores nuevos: `btn-secondary`, `ink` y `white` ya existen.
- Apilamiento medido en el código: aviso `z-index: 20` (`notice.css`), lista de municipios fija `z-[15]` (`PlaceField.tsx`), panel `z-10` y círculo `11` (`fold.css`). El menú, `z-30`.
- Geometría:
  - a 375 px la lista va de x = 167 a 359, lejos del logo (16 a 60);
  - alto de unos 100 px desde y = 60;
  - cabe en 667 × 375.
- Comportamiento:
  - Intro o Espacio abren sin mover el foco (botón nativo);
  - Escape cierra y lleva el foco al botón;
  - activar «Mi perfil» o «Salir» cierra y lleva el foco al botón; después, si cambia la página, el foco va a la zona como hoy;
  - un clic fuera o sacar el foco con Tab cierran sin mover el foco.
- Destino del foco tras salir:
  - salida fallida o aviso cerrado → `accountButtonRef`, el botón del avatar;
  - salida correcta → «Entrar», como hoy.

**Perfil (`/profile`).**
- Estructura: `div.h-full.overflow-y-auto` > `main.mx-auto.flex.max-w-[40rem].flex-col.gap-6.p-4`:
  - `h1` «Mi perfil»;
  - `section` «Cuenta» (h2) con `<dl><dt>Email</dt><dd className="wrap-anywhere"><bdi>{email}</bdi></dd></dl>`;
  - `section` «Mis bienes» (h2, `id="profile-assets-title"`).
- Sesión por comprobar: la página no pinta nada y no hace peticiones.
- Sin sesión: `navigator.replace("/login")` en un efecto.
- Región de estado: `div tabIndex={-1}` (destino del foco al pulsar «Reintentar», como la cabecera de `ResultsPanel`) que contiene el h2 y un `div role="status" aria-live="polite"`, siempre montado, con el texto:

  | Estado | Texto |
  |---|---|
  | Cargando | «Cargando los bienes…» |
  | Vacío | «Esta cuenta aún no tiene bienes.» (sin `ul`) |
  | Con bienes | «1 bien» o «{count} bienes» |
  | Con más de 200 | «Se muestran los {count} bienes más recientes. La cuenta tiene más.» |
  | Error | El mensaje del motivo, y debajo `<button className="btn btn-primary">Reintentar</button>`, sin `ul` ni datos parciales |

- Mensajes de error (`es.profile.errors`):
  - `network`: «No hay conexión. Comprueba tu red y vuelve a intentarlo.»;
  - `timeout`: «El servidor tarda demasiado en responder.»;
  - `server`: «Ha habido un problema en el servidor.»;
  - `throttled`: «Demasiadas peticiones seguidas. Espera un momento y vuelve a intentarlo.»;
  - `invalid`: «No se han podido leer los bienes.»;
  - `unexpected`: «Ha ocurrido un error inesperado. Vuelve a intentarlo.».
- Lista: `<ul aria-labelledby="profile-assets-title">` con una `OwnAssetCard` por bien.
- Tarjeta: `li` como `AssetCard`:
  - imagen de `categoryImage(slug)`, `alt=""`, 72 × 72, con el mismo `onError` y `onLoad`;
  - título en `<bdi>` con `line-clamp-2 wrap-anywhere`;
  - nombre de la categoría;
  - precio `formatPrice(price, price_unit)`;
  - estado en texto, «Activo» o «Pausado», en una pastilla `rounded-full border border-ink/20 px-2 text-sm font-semibold`, sin color de estado.
- Sesión caducada (401): `session.expire()`:
  - el estado queda sin sesión;
  - la región global anuncia «La sesión ha caducado. Vuelve a entrar.»;
  - la barra pasa a «Entrar» y «Registrarse»;
  - el perfil va a `/login` con `replace`.
- Salir estando en el perfil: el estado queda sin sesión, la página deja de pintar la lista en ese render y va a `/login` con `replace`.
- Foco al llegar desde la barra: a la zona de contenido (efecto de `AppShell`). En la carga directa no se mueve, como en las demás páginas.
- Textos en `es.ts`:
  - `topBar.accountMenu` «Menú de la cuenta» y `topBar.profile` «Mi perfil»;
  - `session.expired`;
  - `profile`: `title`, `account`, `email`, `assets` «Mis bienes», `loading`, `empty`, `countOne`, `countMany`, `incomplete`, `status.active`, `status.paused`, `retry` y `errors`.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| D-P1 Ruta y nombre de la API | a) `GET /api/v1/me/assets/` (`listOwnAssets`, `OwnAsset`, `OwnAssetList`); b) `/api/v1/assets/mine/`; c) `/api/v1/auth/session/assets/` | a | b: la ficha de la 023 irá en `assets/<str:asset_id>/` y el conversor `str` aceptaría «mine», que daría el 400 de identificador mal formado o chocaría. c: mezcla los bienes con la autenticación | Un prefijo nuevo, `me/`, que la 014 podrá reutilizar |
| D-P2 Autenticación y código del rechazo al anónimo | a) `SessionAfterCsrfAuthentication` con `CsrfEnforcedMixin` (`csrf_before_authentication = True`) e `IsAuthenticated`: 401 `not_authenticated` con `WWW-Authenticate: Session`; b) `SessionAuthentication`: 403 `forbidden`, y con sesión un POST daría 403 de CSRF antes del 405; c) una clase nueva solo con `authenticate_header` | a | b: el cliente no distinguiría «sesión caducada» de `forbidden` y de `csrf_failed`, que reintenta, y habría que copiar el `initial` de `CurrentSessionView`. c: una clase más para lo mismo. La guarda `test_every_project_view_with_the_csrf_first_authentication_declares_it` exige el mixin con esa clase, aunque solo haya métodos seguros (`test_the_authentication_guard_flags_even_a_view_with_only_safe_methods`) | El mixin no comprueba nada aquí. El nombre de la clase habla de CSRF; lo explica un comentario |
| D-P3 Límite de peticiones | a) `UserRateThrottle` de 60/min por cuenta (`own_assets`); b) sin límite; c) `PublicListThrottle` | a | b: una cuenta podría repetir sin freno una consulta con join. c: es un `AnonRateThrottle` y no cuenta a quien tiene sesión, así que no limitaría nada | Contadores en `LocMemCache` por proceso (skill django-drf); se cambia en la 011 |
| D-P4 Caché de la respuesta | a) `no-store` y `Vary: Cookie`; b) `private, max-age=0`; c) `private, no-cache` | a | b y c dejan la respuesta en la caché del navegador tras salir, y la spec lo prohíbe | Cada visita al perfil pide la lista |
| D-P5 Estado en el contrato | a) `CharField` sin enum (como `price_unit`) y el cliente valida `active` y `paused`; b) `ChoiceField`; c) `ENUM_NAME_OVERRIDES` | a | b: un `status` con enum choca con `StatusEnum` (`pending_approval`, de `RegistrationPending`). Con `--fail-on-warn` rompe la generación o renombra el enum existente, y eso cambia una respuesta publicada. c: toca `SPECTACULAR_SETTINGS` y los ajustes | El contrato no enumera los estados: los dice la descripción del campo y los fija el esquema Zod |
| D-P6 Tope | a) `OWN_LIST_LIMIT = PUBLIC_LIST_LIMIT` y `MAX_ASSETS` exportado de `validate.ts`; b) copiar 200 | a | b: dos números que pueden divergir | `validate.ts` cambia una palabra |
| D-P7 De dónde sale el email en el cliente | a) Estado de sesión global como unión `{status, email}`, con el email de «quién soy» y de la entrada; b) el perfil pregunta «quién soy» al montarse; c) la entrada sin email y el proveedor vuelve a preguntar tras entrar | a (lo pide el alcance) | b: dos fuentes de verdad que pueden discrepar, una petición más y un estado de carga para el email. c: una petición extra tras cada entrada | Cambia el tipo de «quién soy» y de la entrada: reescritura mecánica de `session.test.ts` (unas 54 apariciones) y `sessionState.test.ts`. El email vive en memoria en toda la app; D-10 se mantiene porque la barra no lo pinta, y lo vigila «nunca hay un email en la barra» |
| D-P8 Sesión caducada al pedir la lista | a) `expire()` en el proveedor (sin sesión y anuncio) y después `replace("/login")`; b) solo navegar a `/login`; c) error con «Reintentar» | a | b: `LoginPage` vería aún `authenticated` y, por `shouldLeaveAuthForm`, rebotaría a `/map`. c: contradice que una sesión caducada se trata como RF-3 | Un texto y una acción nuevos en el proveedor. La salida en otra pestaña solo se detecta así: no hay sondeo |
| D-P9 Cierre por clic fuera | a) `pointerdown` en `document` en captura mientras está abierto; b) capa transparente a pantalla completa bajo el menú; c) solo `focusout` | a | b: otro elemento sobre el mapa, que se come el primer toque y hay que apilar entre el menú y el aviso. c: en Safari y Firefox de Mac un clic no enfoca el botón, así que el foco no sale y el menú no se cerraría | Un escuchador global mientras está abierto. El clic de fuera, además de cerrar, llega a su destino |
| D-P10 Cierre al sacar el foco con Tab | a) `focusout` cierra solo si `relatedTarget` es distinto de `null` y está fuera; b) cerrar con cualquier `focusout` | a | b: en Safari y Firefox de Mac, pulsar «Mi perfil» quita el foco al botón con `relatedTarget` nulo, el menú se cerraría antes del clic y la opción nunca se activaría | Lo prueba el reductor; el navegador de la validación es Chrome |
| D-P11 Destino del foco tras la salida | a) Renombrar `"logout"` a `"account"` y `logoutRef` a `accountButtonRef`, en el botón del avatar; b) conservar `"logout"` apuntando al avatar; c) que el menú gestione el foco tras la salida | a | b: un nombre que miente. c: duplica la lógica del aviso | Cambian `sessionState.test.ts:178` y `:202` y `TopBar.test.ts` |
| D-P12 Lista oculta | a) Siempre montada con `hidden` y `aria-controls`; b) montada solo abierta | a | b: `aria-controls` apuntaría a un id inexistente con el menú cerrado | Sin clase de `display` en el `ul` |
| D-P13 Cierre al cambiar de página | a) `key={path}` en el menú; b) un evento `routeChanged` en un efecto | a | b: un efecto y un evento más para lo que hace el montaje | El menú se monta de nuevo en cada cambio de página |
| D-P14 Tarjeta | a) `OwnAssetCard` propia con `formatPrice` y `categoryImage`; b) generalizar `AssetCard` | a | b: `AssetCard` pinta el radio, exige `PublicAsset` y cambiaría su test (y la lista pública) | La imagen con `onError` se repite (segundo uso; se extrae en el tercero) |
| D-P15 «Una sola petición de lista» | a) Una por apertura del perfil; «Mi perfil» estando en `/profile` no pide nada (`navigate` ignora la misma dirección); salir y volver pide otra vez; b) caché en memoria entre visitas | a | b: datos viejos y una caché que habría que vaciar al salir o caducar | En desarrollo, StrictMode muestra dos peticiones, la primera cancelada por la limpieza del efecto. Se anota en la validación |

## Blast radius
**Backend.** El código existente no cambia de comportamiento:
- se añaden funciones, clases y una ruta en `apps/assets`;
- deben seguir verdes `test_selectors.py`, `test_public_list_api.py`, `test_architecture.py` (`selectors.py` y `views.py` no escriben; el modelo solo lo obtienen los módulos de bienes), `test_csrf_guard.py` (la vista nueva lleva el mixin y el atributo), `test_api_settings.py`, `test_migrations.py`, `photos/tests/test_contract.py` y `places/tests/test_contract.py`.

**Frontend, tests que cambian de significado.**
- `session.test.ts`: «quién soy» devuelve objetos y no textos; `loggedIn` lleva el email, también en la recuperación por «quién soy».
- `sessionState.test.ts`:
  - `statusAfterWhoAmI` pasa a `sessionAfterWhoAmI`;
  - `loadSessionStatus` devuelve la unión;
  - `logoutResult` recibe la sesión actual y conserva el email con un fallo;
  - `topBarAction` da `"account"`;
  - el foco va a `"account"`.
- `TopBar.test.ts`: «con sesión muestra solo el botón Salir» pasa a «con sesión muestra el botón del avatar y una lista oculta con Mi perfil y Salir»; el resto se queda.
- `route.test.ts`: `/profile` y `/profile/` resuelven (hoy no están en la lista de 404).

**Frontend, se tocan y deben quedar iguales en lo que prueban.**
- `LoginPage.tsx`, `RegisterPage.tsx` (usa `session.status`), `loginFormState.ts`, `LogoutNotice.test.ts`, `validate.test.ts` (`MAX_ASSETS` sigue en 200) y `publicAssets.test.ts`.

**Comportamiento global.**
- Con sesión, «Salir» deja de estar en la barra.
- El destino del foco tras una salida fallida cambia.

## Riesgos
| Riesgo | Mitigación |
|---|---|
| La BD de desarrollo no tiene una cuenta aprobada con contraseña conocida y con bienes activos y pausados (solo el propietario de la demostración los tiene, con contraseña aleatoria) | No se toca la BD. La validación usa la sesión que el responsable tiene abierta y, en una parada prevista, una cuenta sin bienes que abre él; si la cuenta tiene bienes pausados y activos se comprueba, y si no, queda como límite de la validación |
| No se puede reproducir en el navegador una cuenta con más de 200 bienes sin escribir en la BD | RF-9 se cubre con pytest y vitest; queda como límite de la validación |
| Mutar `status` en el contrato con un enum renombraría `StatusEnum` | D-P5; «Hecho cuando» de T2 exige que el diff de `openapi.json` solo añada |
| El menú tapado por algo que suba de `z-index: 20` en el futuro | Medida en el navegador con `elementFromPoint`, con el aviso abierto, el panel desplegado y la lista de municipios abierta |
| `resize` también salta en móvil al girar o con la barra del navegador | La página no desplaza el documento (`h-dvh`); cerrar al girar es lo que pide la spec |
| Salida en otra pestaña: la barra sigue con el avatar hasta la siguiente petición | Aceptado por la spec (se detecta al reintentar: 401 → caducada) |
| Las copias de mutación con `docker compose run -v` | Procedimiento de MEMORY.md, sección «Pruebas de mecanismo», y del plan 027 (prueba de humo de la huella, autorización para `run`), en una carpeta fuera del repositorio fijada por el responsable |

## Estrategia de tests
| RF | Cómo se verifica |
|---|---|
| RF-1 | **vitest**:<br>- `accountMenu.test.ts`: cada evento de la tabla de «Lógica», incluidos Escape con el menú cerrado (no roba el foco), `focusOut` sin destino (no cierra) y `resize` con y sin foco dentro;<br>- `AccountDisclosure.test.ts` y `TopBar.test.ts` (`react-dom/server`):<br>  - el botón con `aria-label="Menú de la cuenta"`, `aria-expanded` falso (el verdadero depende del estado interno del hook y se comprueba en el navegador), sin `aria-haspopup`, `aria-controls` igual al `id` de la lista, `type="button"`, `size-11` y el SVG con `aria-hidden`;<br>  - la lista con `hidden` cerrada y sin él abierta;<br>  - «Mi perfil» con `href="/profile"` y «Salir» `type="button"`, ambos con `min-h-11` y en ese orden tras el botón;<br>  - «Salir» en curso con `aria-disabled` y nunca `disabled`;<br>  - sin sesión, «Entrar» y «Registrarse» como hoy;<br>  - nunca un `@` en la barra;<br>- `sessionState.test.ts`: el fallo de salida y el cierre del aviso dan `focus: "account"`.<br>**Navegador** (375 × 667, 667 × 375 y 1280 × 800):<br>- logo en (16, 5,5) de 44 × 44 y botón de 44 × 44 a 16 px del borde;<br>- abrir con Intro y con Espacio sin mover el foco; Tab → «Mi perfil» → «Salir»; Tab fuera cierra; Escape cierra y devuelve el foco; clic fuera cierra;<br>- «Mi perfil» navega sin petición de documento y cierra;<br>- lista sin desbordar (`getBoundingClientRect`) y opciones de 44 px;<br>- `elementFromPoint` sobre la lista con el mapa, el panel desplegado y el aviso abierto: gana el menú;<br>- salida fallida (red sin conexión emulada) → foco en el avatar, y también al cerrar el aviso;<br>- cambio de ancho, de página (Atrás) y de sesión con el menú abierto → cerrado;<br>- foco visible;<br>- contraste del texto y del anillo de las opciones, porque el menú va sobre el mapa |
| RF-2 | **vitest**:<br>- `session.test.ts`: «quién soy» con `user` → `{status: "authenticated", email}`; la entrada 200 → `loggedIn` con el email; la recuperación por «quién soy» → `loggedIn` con su email; los esquemas siguen estrictos;<br>- `sessionState.test.ts`: `sessionAfterWhoAmI` y `authenticatedResult` con el email;<br>- `route.test.ts`: `/profile` → `profile`, `/profile/` → `redirectToProfile`, `/PROFILE` y `/profile/x` → `notFound`;<br>- `ProfileView.test.ts`: un solo `h1` «Mi perfil», `main` y el email dentro de `bdi`; un email con `<b>` sale escapado.<br>**pytest**: ninguno nuevo; la sesión no cambia (`test_session_api.py` y `test_auth_contract.py` siguen verdes).<br>**Navegador**: desde el menú y escribiendo `/profile`; `/profile/` normalizada sin entrada nueva en el historial; el email es el de la cuenta |
| RF-3 | **pytest** (`test_own_assets_api.py`):<br>- el anónimo recibe 401 `{"code": "not_authenticated"}` con `WWW-Authenticate: Session` y `no-store`, sin `Set-Cookie`, sin cambiar las filas de `django_session` y sin consultar `assets_asset` (`CaptureQueriesContext`);<br>- lo mismo con una sesión anónima con datos, cuya fila queda intacta;<br>- con cualquier método, el anónimo recibe 401 antes del 405;<br>- cuenta desactivada con sesión abierta → el mismo estado y cuerpo que el anónimo, y la fila de sesión sigue.<br>**vitest**:<br>- `profileState.test.ts`: `unknown` → `wait` (ni se sale ni se pide), `anonymous` → `leave`, `authenticated` → `show`;<br>- `ownAssets.test.ts`: 401 → `expired` sin leer el cuerpo;<br>- `sessionState.test.ts`: `expiredResult` deja sin sesión, sin email y con el anuncio; tras salir, una respuesta tardía de «quién soy» no devuelve el email.<br>**Navegador**:<br>- sin sesión, `/profile` → `/login` con `history.length` sin cambiar y sin ninguna petición a `/api/v1/me/assets/`; Atrás no vuelve al perfil;<br>- carga directa con la sesión por comprobar: no se ve nada hasta saber;<br>- «Salir» en el perfil → `/login` sin la lista |
| RF-4 | **pytest**:<br>- selector: activos y pausados de la cuenta, orden por fecha y, a igual fecha, por `id`, valores y tipos;<br>- API: los valores de cada campo y `price` como texto con dos decimales;<br>- una consulta en el selector y `django_assert_max_num_queries(3)` en la API con cinco bienes de dos categorías.<br>**vitest**:<br>- `ProfileView.test.ts` con una lista: un `ul` con un `li` por bien, título en `bdi`, nombre de la categoría, `src` igual a `categoryImage(slug)`, precio igual a `formatPrice` y «Activo» o «Pausado» en texto;<br>- el estado de carga: el texto «Cargando los bienes…» en `role="status"`, sin `ul`, con el `h1` y el email ya presentes.<br>**Navegador**:<br>- tarjetas a tres anchos;<br>- títulos de 100 caracteres, con emojis o sin espacios, a 375 px (en la pantalla, editando el texto con DevTools, sin tocar la BD);<br>- el anuncio de la carga en el árbol de accesibilidad |
| RF-5 | **pytest**: una cuenta sin bienes → 200 `{"results": [], "incomplete": false}`.<br>**vitest**: `ownAssetsView` con la lista vacía → `empty`; marcado con el texto y sin `ul` ni error.<br>**Navegador**: una cuenta aprobada sin bienes |
| RF-6 | **pytest**:<br>- selector y API: otra cuenta con un bien activo y uno pausado no aparece, y solo salen los dos de la cuenta;<br>- cada una ve solo los suyos;<br>- `?owner=<id ajeno>&user=<id ajeno>` no cambia nada;<br>- personal y superusuario ven solo los suyos.<br>**Mutaciones** M1 y M6.<br>**Navegador**: punta a punta con dos cuentas (ver «Riesgos») |
| RF-7 | **pytest**:<br>- selector: claves exactas de la fila (`OWN_FIELDS`); la cláusula `SELECT` sin `exact_location`, `public_location`, `privacy_radius`, `owner_id`, `"assets_asset"."id"`, `description`, `created_at` ni `users_user`;<br>- API: las raíces `{"results", "incomplete"}` y cada bien con exactamente las ocho claves; ninguna forma de las coordenadas centinela (`coordinate_forms` de `conftest.py`) en el cuerpo;<br>- contrato: `OwnAsset` con exactamente las ocho propiedades obligatorias; el diff de `openapi.json` solo añade.<br>**vitest** (`ownAssets.test.ts`):<br>- un bien con `latitude`, `privacy_radius` o `id` de más → `invalid`; con una clave de menos → `invalid`;<br>- las claves del esquema Zod coinciden con `openapi.json`.<br>**Mutaciones** M2, M3 y M8 |
| RF-8 | **vitest**:<br>- `ownAssets.test.ts`:<br>  - red → `network`; plazo de 10 s → `timeout` y la petición abortada; cuerpo cortado → `network`;<br>  - 500 → `server`; 429 → `throttled`; 403 o 404 → `server`;<br>  - HTML con 200 → `invalid`;<br>  - un campo de otro tipo, un `status` desconocido, el precio «12.3» o «NaN», la unidad «year» o la moneda «USD» → `invalid`;<br>  - ids duplicados → `invalid`;<br>  - `AbortError` de quien llama tal cual; un error inesperado se propaga;<br>- `profileState.test.ts`: el texto de cada motivo;<br>- `ProfileView.test.ts`: el error con «Reintentar» (`btn`) y sin `ul`.<br>**pytest**: 405 y 429 con su formato y `no-store`; HEAD con las cabeceras del GET y sin cuerpo.<br>**Navegador**: sin red emulada → mensaje anunciado y «Reintentar»; con red, «Reintentar» carga; dos pestañas (salir en una y reintentar en la otra) → `/login` con el anuncio de caducada |
| RF-9 | **pytest**:<br>- selector y API: 201 bienes → 200 y `incomplete` verdadero, los más recientes; exactamente 200 → completos;<br>- `OWN_LIST_LIMIT == PUBLIC_LIST_LIMIT == 200`.<br>**vitest**: `results` con `incomplete` → el texto con el recuento; Zod rechaza 201 elementos.<br>**Mutación** M5.<br>**Navegador**: no reproducible sin escribir en la BD (límite) |

**Límite de peticiones (decisión del plan; la spec lo deja aquí).** **pytest** con reloj falso (como `PublicListThrottle`):
- 60 peticiones de una cuenta pasan y la 61 da 429 con `retry_after`, `Retry-After` y `no-store`;
- otra cuenta tiene su contador;
- los rechazos del anónimo no cuentan;
- la clase es `UserRateThrottle` con su `scope` y su `rate`.

**Navegador**:
- Chrome DevTools a 375 × 667, 667 × 375 y 1280 × 800, con capturas;
- recorrido solo con teclado y consola sin errores;
- barra con sesión, menú cerrado y abierto, salida desde el menú, perfil con bienes, perfil sin bienes, error con «Reintentar», rechazo sin sesión y salida desde el perfil.

## Pruebas de mecanismo
Procedimiento de MEMORY.md (sección «Pruebas de mecanismo»):
- copias en una carpeta fuera del repositorio fijada por el responsable;
- `sha256sum` del fichero mutado antes y después y del test en la copia y en el repositorio;
- una mutación cada vez y la suite completa;
- en el backend, la copia con `docker compose run --rm --no-deps --entrypoint "" -v <copia>:/app backend …`, con la prueba de humo de la huella del plan 027 y autorización para `run`;
- en el frontend, la copia con `node_modules` enlazado y `npx vitest run --fsModuleCache=false`;
- si una sobrevive, se explica o se añade el test.

| # | Test | Mutación | Debe fallar | Tarea |
|---|---|---|---|---|
| M1 (obligatoria) | Selector y API: «solo los bienes de la cuenta» | `selectors.py`: quitar `.filter(owner_id=owner_id)` (`Asset.objects.all()`) | «another account's active and paused assets never appear» (selector y API) | T1, T2 |
| M2 | Selector: claves exactas | `selectors.py`: añadir `"privacy_radius"` a `OWN_FIELDS` | «a row has exactly the whitelisted keys» | T1 |
| M3 | API: ocho claves y sin coordenadas | `selectors.py`: `annotate(latitude=ST_Y(public_location))` y `"latitude"` en `OWN_FIELDS`; `serializers.py`: `latitude = FloatField(read_only=True)`. Las dos capas: solo el serializer no cambia nada, porque DRF salta un campo `read_only` ausente | «each asset has exactly the eight planned keys» y «no form of the coordinates reaches the body» | T2 |
| M4 | API: rechazo al anónimo | a) `permission_classes = [AllowAny]` (daría 200 `[]`); b) `authentication_classes = [SessionAuthentication]` (daría 403) | «the anonymous gets 401 without data and without touching the session» | T2 |
| M5 | Selector y API: tope | `selectors.py`: `queryset[:limit]` en lugar de `limit + 1` | «201 owned assets give 200 and incomplete» | T1, T2 |
| M6 | API: el propietario sale de la sesión | `views.py`: `owner_id=request.query_params.get("owner", request.user.pk)` | «a foreign owner in the query changes nothing» | T2 |
| M7 | API: no cacheable | `views.py`: quitar `patch_cache_control(no_store=True)` | «the list is never stored» | T2 |
| M8 | Cliente: respuesta estricta | `ownAssets.ts`: `z.object` en lugar de `z.strictObject` para el bien (Zod quita las claves de más y la daría por válida) | «un bien con latitude de más es una respuesta inválida» | T4 |
| M9 | Cliente: 401 es caducada | `ownAssets.ts`: tratar el 401 como `failed server` | «un 401 es expired y no lee el cuerpo» | T4 |
| M10 | Estado: tras salir no vuelve el email | `sessionState.ts`: `sessionAfterWhoAmI` devuelve siempre `result` | «una respuesta con sesión que llega tras salir no devuelve el email» | T3 |
| M11 | Acceso: sesión por comprobar | `profileState.ts`: `unknown` → `"leave"` | «con la sesión por comprobar ni se sale ni se pide nada» | T5 |

Los demás tests nuevos fallan antes de implementar porque la ruta, el módulo o el marcado no existen, y se ven en rojo por la razón esperada.

## Afirmaciones no verificadas
Se comprueban en el contenedor, en el navegador o con Context7 antes de la tarea que las usa.
- **DRF:**
  - `APIView.initial` autentica, comprueba permisos y después límites, así que el anónimo no cuenta en el límite;
  - el 405 se decide tras `initial`;
  - `UserRateThrottle` cuenta por `request.user.pk` y usa el `rate` de la clase;
  - un campo `read_only` ausente en el `dict` se omite (`SkipField`).
- **drf-spectacular:**
  - `auth=[{"cookieAuth": []}]` da `security: [{"cookieAuth": []}]`;
  - un `CharField` `read_only` sin enum no genera componentes de enum;
  - los ocho campos salen obligatorios;
  - HEAD no se documenta.
- **Django 5.2:** con la cuenta desactivada, `get_user` devuelve `AnonymousUser` sin vaciar ni borrar la sesión (la fila sigue).
- **Navegador:**
  - en Safari y Firefox de Mac un clic no enfoca el botón y `focusout` llega con `relatedTarget` nulo; no se prueba aquí (Chrome);
  - un escuchador de `pointerdown` en `document` en captura recibe el toque sobre el lienzo de MapLibre antes que el mapa.
- **Tailwind v4:** su preflight oculta `[hidden]` y el `ul` no lleva clase de `display` que lo anule.
- **Zod 4:** `publicAssetSchema.shape.<campo>` reutiliza los validadores; `z.strictObject` rechaza claves de más y `z.object` las quita.
- **openapi-typescript:** genera `components["schemas"]["OwnAsset"]` y `["OwnAssetList"]`.
- **React 19:**
  - `onBlur` del contenedor recibe el `focusout` de los hijos con su `relatedTarget`;
  - StrictMode monta dos veces el efecto en desarrollo.
- **MCP de Chrome DevTools:** puede emular la red sin conexión para provocar una salida fallida y el error de la lista.
- **Recuentos de la demostración:** el comando informa de «N activos, M pausado»; se supone que hay al menos un pausado.

## Skills que aplican
- `sdd`: flujo, plantillas, una tarea cada vez y validación.
- `django-drf`:
  - capas (selector y vista que traduce);
  - código del anónimo fijado por el test (401 por la clase configurada);
  - N+1 con `django_assert_max_num_queries`;
  - límites en `LocMemCache`;
  - pruebas de mecanismo;
  - sin reinicio, porque no hay módulos nuevos fuera de los tests.
- Frontend: no hay skill `react-ts` (pendiente en MEMORY.md); se siguen AGENTS.md («Tests solo donde un fallo no se ve en el navegador») y la constitución (principios 3, 6 y 7).
- Context7 para: DRF (`UserRateThrottle`, orden de `initial`), drf-spectacular (`auth`, enums), Zod 4 (`shape`, `strictObject`) y Tailwind v4 (preflight de `hidden`).

Comandos:
- pytest: `docker compose exec backend pytest -q`.
- ruff: `docker compose run --rm --no-deps --entrypoint "" backend sh -c "ruff check . && ruff format --check ."`; para formatear, `docker compose exec -u "$(id -u)" backend ruff format <ficheros>`.
- Frontend (en `frontend/`): `npx vitest run`, `npm run build`, `npx eslint <ficheros>`, `npm run api:gen` y `npm run api:check`.
- El stack no se levanta, para ni reinicia.
