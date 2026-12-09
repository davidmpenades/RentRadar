# Plan 027 — Registro con aprobación, páginas legales y entrada con el aspecto de la página de inicio
Spec: specs/027-registration-approval/spec.md (aprobada)

## Resumen
Spec vertical, con backend y frontend. Sin dependencias nuevas. No se tocan `docker-compose.yml`, `.env.example` ni `package.json` con su fichero de bloqueo. Sin migraciones propias: la única que se aplica es la de `django.contrib.admin`, con `migrate`, una vez y por el responsable. El contrato cambia solo en la respuesta del registro (RF-1) y en el aviso de cuenta inactiva de la entrada (RF-3).

El plan se apoya en nueve ideas:
- **Pendiente es `is_active=False` (D-8).** `register_user` crea la cuenta inactiva. `create_user` y `create_superuser` siguen creándola activa, así que la demostración, las cuentas de prueba y el superusuario siguen entrando.
- **El registro no toca la sesión.** Sin `flush()` ni `login()`. Responde 201 `{"status": "pending_approval"}`, sin `Set-Cookie` y sin `Vary: Cookie`.
- **Un backend de autenticación propio.** Hereda de `ModelBackend` y solo cambia `authenticate`: devuelve también la cuenta inactiva si la contraseña es correcta, con un solo hash en todos los caminos. `get_user` (las sesiones) se hereda sin cambios y sigue admitiendo solo cuentas activas. La vista responde `account_inactive` sin abrir sesión y sin anotar un fallo.
- **Aviso por correo con espera máxima.** Tras crear la cuenta, el mensaje se prepara en la petición y se envía en un hilo; la petición espera como mucho `EMAIL_TIMEOUT`. Cualquier fallo se registra solo con el nombre de la clase de la excepción. Por defecto el correo sale por consola; con `RESEND_API_KEY`, que lee `config/env.py` y no está en `.env.example`, sale por el SMTP de Resend.
- **Panel de Django en `backoffice/`.** `ModelAdmin` propio por email, con la acción «Aprobar» y `is_active` como único campo editable. No permite altas ni borrados. La guarda CSRF del URLconf deja fuera solo el resolver del admin, y un test propio comprueba su CSRF.
- **`AppLink`, una sola pieza de navegación sin recarga.** La usan la barra, la página de inicio, el pie, los enlaces entre los dos formularios y la línea de privacidad. `onNavigate` llega por props.
- **`/legal` y `/privacy`.** Cada una con su redirección con barra final. `PhotoCredits` recibe la anotación por parámetro y pinta todo como texto.
- **Página de inicio.** «Crea una cuenta» lleva a `/register` y `contact.ts` desaparece. El pie gana «Aviso legal» y «Privacidad» y solo sale en la página de inicio.
- **Fotos en la entrada y el registro.** Desde 900 px, el collage de la página de inicio (extraído a `PhotoCollage`, su tercer uso) va detrás de la caja. Por debajo de 900 px no se pinta, así que no se pide ninguna foto.

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| `backend/apps/users/services.py` | Modifica (T1) | `_create_account(..., is_active)`; `register_user` pasa `False`; `create_user` y `create_superuser`, `True` | RF-1 |
| `backend/apps/users/serializers.py` | Modifica (T1) | `RegistrationPendingSerializer`: `status`, un `ChoiceField` de solo lectura con el único valor `pending_approval` | RF-1 |
| `backend/apps/users/views.py` | Modifica (T1, T2, T3) | `RegisterView`: sin sesión, cuerpo nuevo y aviso tras crear (T1, T3). `LoginView`: rama de cuenta inactiva (T2) | RF-1, RF-3, RF-5 |
| `backend/apps/users/login.py` | Modifica (T2) | `ACCOUNT_INACTIVE`; `check_credentials` puede devolver la cuenta inactiva | RF-3 |
| `backend/apps/users/backends.py` | Crea (T2) | `EmailPasswordBackend(ModelBackend)`: solo redefine `authenticate`. No importa `rest_framework.views` | RF-3, RF-4 |
| `backend/apps/users/selectors.py` | Crea (T3) | `notice_recipients()`: emails de los superusuarios activos | RF-5 |
| `backend/apps/users/notifications.py` | Crea (T3) | `pending_account_notice`, `send_within` y `notify_pending_account` (ver «Lógica») | RF-5, RF-6 |
| `backend/apps/users/admin.py` | Crea (T4) | `UserAdmin` propio y `admin.site.unregister(Group)` | RF-4 |
| `backend/config/settings/base.py` | Modifica (T2, T3, T4) | `AUTHENTICATION_BACKENDS` (T2). `EMAIL_*` por defecto y `smtp_email_settings(api_key)` (T3). `admin`, `messages` y `staticfiles` en `INSTALLED_APPS`, `MessageMiddleware` tras `AuthenticationMiddleware`, `TEMPLATES` y `STATIC_URL` (T4) | RF-3, RF-4, RF-5 |
| `backend/config/settings/development.py` | Modifica (T3) | SMTP de Resend solo si hay clave | RF-5 |
| `backend/config/settings/production.py` | Modifica (T3) | SMTP de Resend solo si hay clave; la clave entra en los secretos que tapa `build_production_logging` | RF-5 |
| `backend/config/env.py` | Modifica (T3) | `UNLISTED_VARIABLES = {"RESEND_API_KEY"}` (se lee si existe y no va en `.env.example`), también como secreto sin recortar; `read_mail_api_key(environ)` | RF-5 |
| `backend/config/urls.py` | Modifica (T4) | `path("backoffice/", admin.site.urls)` | RF-4 |
| `backend/openapi.json` | Modifica (T1) | Regenerado: el 201 del registro pasa a `RegistrationPending`, sin cabecera `Set-Cookie` | RF-1 |
| `backend/apps/users/tests/test_registration_service.py` | Modifica (T1) | Registro inactivo; altas por otras vías activas | RF-1 |
| `backend/apps/users/tests/test_register_api.py` | Modifica (T1, T3) | Ver «Blast radius»; aviso con fallo y carrera (T3) | RF-1, RF-5, RF-6 |
| `backend/apps/users/tests/test_session_api.py` | Modifica (T1) | Tras registrarse, «quién soy» da `null` | RF-1 |
| `backend/apps/users/tests/test_auth_contract.py` | Modifica (T1) | Componente del 201 y ausencia de `Set-Cookie` | RF-1 |
| `backend/apps/users/tests/test_login_api.py` | Modifica (T2) | Casos de cuenta inactiva | RF-3 |
| `backend/apps/users/tests/test_login_credentials.py` | Modifica (T2) | La inactiva con su contraseña sale del grupo «devuelve None» | RF-3 |
| `backend/apps/users/tests/test_backends.py` | Crea (T2) | Un hash por camino; `get_user` solo devuelve cuentas activas | RF-3, RF-4 |
| `backend/apps/users/tests/test_notifications.py` | Crea (T3) | Destinatarios, contenido, espera máxima, fallo y registro sin datos | RF-5, RF-6 |
| `backend/apps/users/tests/mail_backends.py` | Crea (T3) | Backends de correo de test: uno que falla con un error SMTP que lleva una marca y otro que espera a un evento | RF-5, RF-6 |
| `backend/apps/users/tests/test_admin.py` | Crea (T4) | Permisos, dirección, listado, acción, retirada de la aprobación y CSRF del panel | RF-4 |
| `backend/apps/core/tests/test_csrf_guard.py` | Modifica (T4) | El recorrido salta solo el resolver con `app_name == "admin"`; test de que es el único que salta | RF-4 |
| `backend/config/tests/test_auth_settings.py` | Modifica (T2, T4) | `AUTHENTICATION_BACKENDS` exacto; `MessageMiddleware` tras `SessionMiddleware` | RF-3, RF-4 |
| `backend/config/tests/test_email_settings.py` | Crea (T3) | Consola sin clave; SMTP de Resend con clave en desarrollo y producción; locmem en test; clave tapada en los logs de producción | RF-5 |
| `backend/config/tests/conftest.py` | Modifica (T3) | `load_settings` borra también `UNLISTED_VARIABLES` | RF-5 |
| `backend/config/tests/test_env_template.py` | Modifica (T3) | `UNLISTED_VARIABLES` es `{"RESEND_API_KEY"}` y no aparece en la plantilla | RF-5 |
| `frontend/src/api/schema.gen.ts` | Modifica (T1) | Regenerado con `npm run api:gen` | RF-1 |
| `frontend/src/api/session.ts` | Modifica (T5) | `RegisterOutcome` con `pending` y sin `registered`; el registro ya no pregunta «quién soy»; `LoginOutcome` con `accountInactive`; esquemas estrictos | RF-1, RF-2, RF-3 |
| `frontend/src/api/session.test.ts` | Modifica (T5) | Casos nuevos y retirada de los de «quién soy» tras registrar | RF-2, RF-3 |
| `frontend/src/session/sessionState.ts`, `SessionProvider.tsx` y `sessionState.test.ts` | Modifica (T5) | `authenticatedResult` y `markAuthenticated` solo con `loggedIn`; fuera `es.session.registered` | RF-2 |
| `frontend/src/register/registerForm.ts` y su test | Modifica (T5) | Tipos sin `registered` | RF-2 |
| `frontend/src/login/loginFormState.ts` y su test | Modifica (T5) | `accountInactive`: mensaje, contraseña borrada y foco en la región de estado | RF-3 |
| `frontend/src/register/RegistrationForm.tsx` y su test | Modifica (T5, T6, T9) | Prop `pending` (T5); enlace con `AppLink` y `onNavigate` (T6); `showPhotos`, envoltorio y línea de privacidad (T9) | RF-2, RF-11, RF-12 |
| `frontend/src/login/LoginForm.tsx` y su test | Modifica (T6, T9) | `AppLink` y `onNavigate` (T6); `showPhotos` y envoltorio (T9) | RF-11, RF-12 |
| `frontend/src/pages/RegisterPage.tsx` | Modifica (T5, T6, T9) | Estado pendiente; `onNavigate`; `useWideLayout` | RF-2, RF-11, RF-12 |
| `frontend/src/pages/LoginPage.tsx` | Modifica (T6, T9) | `onNavigate`; `useWideLayout` | RF-11, RF-12 |
| `frontend/src/app/AppLink.tsx` | Crea (T6) | `followAppLink(event, to, onNavigate)` (puro) y `AppLink` (`<a href>`, `ref` como prop) | RF-12 |
| `frontend/src/app/AppLink.test.ts` | Crea (T6) | Clic simple frente a modificadores, botón no principal y `defaultPrevented`; marcado | RF-12 |
| `frontend/src/app/TopBar.tsx` | Modifica (T6) | Usa `AppLink`; quita `followLink` | RF-12 |
| `frontend/src/app/route.ts` y `route.test.ts` | Modifica (T7) | `legal`, `privacy`, `redirectToLegal` y `redirectToPrivacy` | RF-7, RF-8 |
| `frontend/src/main.tsx` | Modifica (T7) | Redirecciones de `/legal/` y `/privacy/` | RF-7, RF-8 |
| `frontend/src/app/AppShell.tsx` | Modifica (T6, T7) | `onNavigate` a la entrada y al registro; páginas legales | RF-7, RF-8, RF-12 |
| `frontend/src/legal/LegalSections.tsx` | Crea (T7) | Secciones `{ title, paragraphs }` con h2, como texto | RF-7, RF-8 |
| `frontend/src/legal/PhotoCredits.tsx` | Crea (T7) | Sección «Créditos de las fotos» a partir de `credits` por parámetro | RF-7 |
| `frontend/src/pages/LegalPage.tsx` y `PrivacyPage.tsx` | Crea (T7) | Contenedor con desplazamiento, `main`, h1, secciones; sin pie | RF-7, RF-8 |
| `frontend/src/pages/LegalPages.test.ts` | Crea (T7) | Estructura, «pendiente del responsable», terceros, créditos y escapado | RF-7, RF-8 |
| `frontend/src/landing/PhotoCollage.tsx` | Crea (T9) | El collage (`aria-hidden`, 8 teselas), tercer uso | RF-11 |
| `frontend/src/pages/HomePage.tsx` y `HomePage.test.ts` | Modifica (T6, T8, T9) | `AppLink` (T6); textos, «Crea una cuenta» y pie con `onNavigate` (T8); `PhotoCollage` (T9) | RF-9, RF-10, RF-12 |
| `frontend/src/app/SiteFooter.tsx` | Modifica (T8) | Enlaces «Aviso legal» y «Privacidad» con `AppLink` | RF-9 |
| `frontend/src/landing/contact.ts` | Borra (T8) | Queda sin uso | RF-10 |
| `frontend/src/i18n/es.ts` | Modifica (T5, T7, T8, T9) | `register.pending`, `login.accountInactive` y fuera `session.registered` (T5); `legal` y `privacy` (T7); `home.demo` y `footer` (T8); `register.privacy` (T9) | RF-2, RF-3, RF-7 a RF-10 |
| `docs/architecture.md` | Modifica (T10) | Estructura de `users`; «Autenticación y sesión» (registro, entrada, señales, respuestas, orden); secciones nuevas «Panel de administración» y «Correo»; árbol del frontend (`AppLink`, `legal/`, páginas y `PhotoCollage`) | Todos |
| `docs/security.md` | Modifica (T10) | Panel activado (exposición y protección en la 011, entrada sin límite de intentos, 2FA); correo (clave, consola en producción, dominio y remitente) | RF-4, RF-5 |
| `specs/027-registration-approval/validation.md` | Crea (T10) | Evidencia y veredicto | Todos |
| `MEMORY.md` | Modifica | Solo al cerrar la spec | — |

Fuera de la tabla y quizá necesarios (si una tarea necesita otro fichero, se para y se avisa):
- `backend/apps/users/tests/test_leaks.py` (?): usa `register_user`; comprobar que no da por activa la cuenta.
- `backend/apps/users/tests/test_services.py` (?): caso de `create_user` activa.
- `backend/config/tests/test_production.py` y `test_logging.py` (?): si el test de la clave tapada encaja mejor allí.
- `backend/config/log_redaction.py` (?): no debería cambiar; ya filtra los secretos vacíos.
- `frontend/src/ui/useWideLayout.ts` (?): se reutiliza tal cual (su tipo viene de `FoldButtonProps`).
- `frontend/src/app/navigation.ts` (?): `isPlainLeftClick` se queda y lo usa solo `AppLink`.
- `frontend/src/styles/home.css` (?): solo si el envoltorio de la entrada necesita una regla.

No se tocan:
- `docker-compose.yml`, `.env.example`, `.github/workflows/ci.yml`, `backend/Dockerfile`, `credits.json` y `photos.test.ts`;
- `NotFoundPage.tsx`: no está entre los usos de RF-12.

## Modelo de datos y migraciones
- Ningún modelo cambia. «Pendiente» es `is_active=False`, que ya existe (`AbstractUser`).
- Sin `makemigrations`. `config/tests/test_migrations.py` debe seguir sin cambios pendientes: el admin trae sus migraciones (`admin.0001` a `0003`, tabla `django_admin_log`), y `messages` y `staticfiles` no tienen modelos.
- La BD de test se crea con todas las migraciones en cada ejecución (`pyproject.toml` no usa `--reuse-db`), así que los tests del panel tienen la tabla.
- BD de desarrollo: `manage.py migrate` una vez, por el responsable y con su orden en ese momento, antes de usar el panel. Sin esa migración, el índice del panel falla (consulta `django_admin_log`) y un guardado desde el formulario también.
- No hay bloqueo: no hace falta ninguna migración propia.

## Contrato de API
**`POST /api/v1/auth/register/`** (cambia).
- Permisos: anónimo o con sesión. No lee ni cambia la sesión.
- Cuerpo: igual que hoy.
- Orden: límite → método → CSRF → tamaño y forma → validación → creación → aviso. El aviso no cambia la respuesta.
- Respuestas:
  - 201 `{"status": "pending_approval"}`, con `Cache-Control: no-store`, sin `Set-Cookie` y sin `Vary: Cookie`. Componente `RegistrationPending`, con `status` obligatorio. Desaparece el parámetro `Set-Cookie` del 201.
  - 400 `invalid_fields` (también `email_taken` con una cuenta pendiente), 403 `csrf_failed`, 405, 413 y 429: como hoy.

**`POST /api/v1/auth/login/`** (cambia el comportamiento, no el esquema).
- 200: cuenta activa con su contraseña, como hoy.
- 400 `invalid_fields` con `{"non_field": ["credentials_invalid"]}`:
  - email desconocido, contraseña errónea, contraseña inutilizable y prefiltro, como hoy;
  - y ahora también cuenta inactiva con contraseña errónea.

  Anota un fallo en el par.
- 400 `invalid_fields` con `{"non_field": ["account_inactive"]}`: solo cuenta inactiva con su contraseña correcta. No abre sesión, no toca cookies y no anota fallo. `no-store`.
- 429: con el par bloqueado se rechaza sin comprobar la contraseña, como hoy.
- `openapi.json` no cambia: `LoginError` no enumera códigos, como el resto del contrato. Se regenera y se comprueba que no hay diferencias.

**Panel de administración** (no es API ni sale en `openapi.json`; drf-spectacular solo recorre vistas de DRF).

| Petición | Anónimo | Usuario activo sin `is_staff` | Personal sin permisos | Superusuario |
|---|---|---|---|---|
| `GET /backoffice/` | 302 a la entrada del panel | 302 a la entrada del panel | 200, sin el módulo de usuarios | 200 |
| `GET /backoffice/users/user/` | 302 | 302 | 403 | 200 |
| Acción «Aprobar» (POST con CSRF) | 302 | 302 | 403 | 302, cuentas activadas |
| `POST` sin token CSRF | 403 de Django | — | — | 403 |
| `/admin/` | 404 | 404 | 404 | 404 |

Sesión, salida y «quién soy»: sin cambios. Una sesión de cuenta inactiva da `{"user": null}`, como hoy.

## Lógica
**Backend.**
- `_create_account(email, password, *, is_admin, is_active=True, password_errors=...)`: `User(..., is_active=is_active)`. `register_user` pasa `is_active=False`.
- `EmailPasswordBackend.authenticate(request, username=None, password=None, **kwargs)`:
  - es la misma secuencia que `ModelBackend`: `username` o `kwargs[USERNAME_FIELD]`, `None` si falta alguno;
  - busca con `get_by_natural_key`; si la cuenta no existe, `User().set_password(password)` (un hash) y `None`;
  - si existe, devuelve la cuenta si `check_password` (un hash), sin mirar `is_active`.

  `get_user` y los permisos se heredan.
- `check_credentials`: igual; puede devolver una cuenta inactiva.
- `LoginView.post`, tras el límite del par:
  - `None` → `record_failure` y `credentials_invalid`;
  - cuenta inactiva → `account_inactive`, sin anotar fallo y sin sesión;
  - si no, sesión nueva como hoy.
- `notice_recipients()` (selector): `User.objects.filter(is_superuser=True, is_active=True).values_list("email", flat=True)`, ordenado.
- `pending_account_notice(new_email, recipients) -> EmailMessage`:
  - asunto fijo, sin datos del usuario (evita inyección de cabeceras);
  - cuerpo con el email nuevo y la indicación de aprobar en el panel, sin la dirección del panel;
  - `to=recipients`, sin `cc`, `bcc` ni `reply_to`; `from_email=DEFAULT_FROM_EMAIL`.
- `send_within(message, *, deadline_seconds, start=threading.Thread)`:
  - envía en un hilo `daemon` y espera `join(deadline_seconds)`; el hilo no toca la BD;
  - dentro del hilo, cualquier excepción → `logger.warning("registration_notice_failed", extra={"error": type(exc).__name__})`, sin `exc_info`: el mensaje de `SMTPRecipientsRefused` lleva direcciones;
  - si vence la espera, `registration_notice_pending` y la petición sigue;
  - devuelve el hilo para que los tests lo esperen.
- `notify_pending_account(new_email)`:
  - **los destinatarios se obtienen en la petición, antes de lanzar el hilo**; el hilo es `daemon` y **no hace ninguna consulta a la base de datos**;
  - **sin superusuarios activos: no se envía nada** y se registra un aviso (`registration_notice_skipped`) sin datos personales;
  - si no, `send_within(pending_account_notice(...), deadline_seconds=settings.EMAIL_TIMEOUT)`.

  La vista la llama tras `register_user` (que confirma en su propio `atomic`), así que una carrera con `email_taken` no avisa.
- Ajustes del correo:
  - `base.py`: `EMAIL_BACKEND` de consola, `EMAIL_TIMEOUT = 5` y `DEFAULT_FROM_EMAIL` fijo (D-P8);
  - `smtp_email_settings(api_key)` devuelve los valores SMTP de Resend: `smtp.resend.com`, 587, usuario `resend`, `EMAIL_USE_TLS=True` y contraseña igual a la clave. `development.py` y `production.py` los aplican si `read_mail_api_key(None)` no está vacía;
  - en test, pytest-django fuerza `locmem` y un test lo fija.
- `UserAdmin`:
  - `list_display = ("email", "is_active", "date_joined")`, `list_filter = ("is_active",)`, `search_fields = ("email",)` y `ordering = ("is_active", "-date_joined")` (pendientes primero);
  - `fields = ("email", "is_active", "date_joined", "last_login")`, con `readonly_fields` todos salvo `is_active`;
  - `has_add_permission` y `has_delete_permission` dan `False`;
  - acción `approve` con `@admin.action(description="Aprobar", permissions=["change"])`: `queryset.update(is_active=True)`, que no envía correo.

**Frontend.**
- `followAppLink(event, to, onNavigate)`: si `isPlainLeftClick(event)`, `preventDefault()` y `onNavigate(to)`; si no, nada. `AppLink({ to, onNavigate, ref, ...props })` pinta `<a href={to} onClick>`.
- `interpretRegister`:
  - 5xx → `server`;
  - 201 con `{"status": "pending_approval"}` estricto → `pending`; un 201 con otra forma → `invalid`, sin preguntar «quién soy» (ya no prueba nada);
  - cuerpo cortado → `network`; tiempo vencido → `timeout`;
  - el resto, como hoy.
- `parsePending(json): RegistrationPending | null`: comprueba en compilación que el esquema cabe en el tipo generado.
- `interpretLogin`: 400 `invalid_fields` con `{"non_field": ["account_inactive"]}` estricto → `accountInactive`; `credentials_invalid` como hoy; cualquier otra forma → `invalid`.
- `formStateAfterLogin(accountInactive)`: `general = es.login.accountInactive`, `clearPassword: true`, foco en la región de estado.
- `resolveRoute`: añade `/legal` → `legal`, `/legal/` → `redirectToLegal`, `/privacy` → `privacy` y `/privacy/` → `redirectToPrivacy`. Comparación exacta; `/LEGAL` sigue siendo `notFound`.

## Interfaz
**Registro.**
- Envío: «Creando la cuenta…», como hoy.
- Éxito pendiente:
  - el formulario deja de pintar los campos, el ojo, «Crear cuenta» y la línea de privacidad;
  - la región de estado, que ya estaba montada, muestra `es.register.pending` sin indicador de error, y recibe el foco;
  - el email se vacía y la contraseña se borra del campo antes de desmontarlo;
  - se queda «¿Ya tienes cuenta? Entra»;
  - la barra sigue con «Entrar» y «Registrarse»; no se navega.
- Errores: como hoy.
- Línea de privacidad:
  - va bajo «Crear cuenta» y antes de «¿Ya tienes cuenta? Entra»;
  - es la frase entera como `AppLink` a `/privacy`, con `inline-flex min-h-11` y subrayado, igual que el enlace a la entrada;
  - sin casilla.

**Entrada.** Cuenta inactiva: `es.login.accountInactive` en la región de estado, con indicador, foco y la contraseña borrada. El resto, como hoy.

**Fotos (RF-11).**
- `LoginPage` y `RegisterPage` pasan `showPhotos = useWideLayout() === "wide"`.
- Los formularios cambian `<main className="h-full overflow-y-auto px-4 py-8 sm:py-16">` por:
  - `<main className="h-full overflow-y-auto">`;
  - dentro, `<div className="relative min-h-full px-4 py-8 sm:py-16">`, con `{showPhotos && <PhotoCollage />}`;
  - y la caja con `relative`.
- El relleno no cambia, así que la caja no se mueve. Desde 900 px, `.home-collage` es `absolute inset-0` del envoltorio y cubre también lo que se desplaza.
- Por debajo de 900 px no hay elemento de collage y el navegador no pide ninguna foto.
- Medidas que se comprueban: entrada 384 × 438 en (448, 120) a 1280 × 800; registro en (448, 120) con 384 de ancho y alto de 466 más la línea; las de 375 × 667 y 667 × 375; 899 y 900 px.

**Páginas legales.**
- `div h-full overflow-y-auto` > `main` con `mx-auto max-w-[40rem] p-4`, h1 y `section` con h2. Sin pie.
- Textos (borradores en `es.ts` que revisa el responsable):
  - `/legal`: «Titular» y «Condiciones de uso» con «Pendiente del responsable.»; después «Créditos de las fotos», con la presentación de RF-7 y una lista;
  - cada entrada de los créditos: `<a href={page} rel="noreferrer">` con el autor (`inline-flex min-h-11`), seguido de « (licencia)»;
  - `/privacy`: «Quién trata tus datos», «Qué datos tratamos y para qué» y «Cómo ejercer tus derechos», con «Pendiente del responsable.»; y «Terceros que reciben datos», con tres puntos: el servidor de teselas del mapa, al abrir el mapa; Unsplash y Pexels, al pulsar el crédito de una foto; y el servicio de correo (Resend), por el aviso que lleva el email de quien se registra.
- Sin LinkedIn y sin citar normas.

**Página de inicio.**
- Textos de RF-10 literales.
- «Crea una cuenta»: `AppLink` a `/register` con `btn btn-secondary`, en el sitio del enlace a LinkedIn.
- Pie, hermano de `main`:
  - la línea de créditos;
  - debajo, un `div` (no un `nav`, para no crear otra región) con «Aviso legal» y «Privacidad» como `AppLink`, con `inline-flex min-h-11`, subrayado, foco global y `gap-4`.

**Foco al navegar.** Va a la zona de contenido, como hoy.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| D-P1 Distinguir la cuenta inactiva con su contraseña (RF-3) | a) Backend propio que copia `authenticate` sin `user_can_authenticate`, con `get_user` heredado; b) `AllowAllUsersModelBackend` más `get_user` y `aget_user` solo para activas; c) `authenticate` y, si da `None`, buscar la cuenta y comprobar la contraseña otra vez; d) comprobar en `login.py` sin `authenticate` | a | b falla abierto: cualquier método nuevo que cargue sesiones admitiría inactivas. c calcula un segundo hash solo cuando la cuenta existe: tiempo distinto y enumeración. d duplica la mitigación de tiempo y deja el panel con otra regla | Unas 10 líneas copiadas de Django, que se revisan al actualizarlo (las fija el test de hashes). `aauthenticate` sigue rechazando inactivas (falla cerrado; no se usa) |
| D-P2 Dónde vive la rama de cuenta inactiva | a) `check_credentials` puede devolver la inactiva y la vista ramifica; b) extraer el servicio `attempt_login` (deuda de la 015) | a | b reescribe la decena de tests que parchean `views.check_credentials` (`forbid_credential_checks` y el del informe de error), fuera del alcance | La deuda de `attempt_login` sigue abierta y se anota |
| D-P3 Forma del aviso de cuenta inactiva | a) 400 `invalid_fields` con `non_field: ["account_inactive"]`; b) 403 con un código general nuevo; c) 200 con un estado | a | b choca con `csrf_failed` y `forbidden`, que el cliente trata aparte (reintento). c rompe «éxito es sesión abierta» | El código no se enumera en `openapi.json` (como los demás) |
| D-P4 Cuerpo del 201 del registro | a) `{"status": "pending_approval"}`; b) `{"user": null}`; c) 202 sin cuerpo; d) el email y `pending: true` | a | b se confunde con «quién soy» sin sesión. c deja al cliente sin forma que validar (principio 6). d devuelve un dato que no hace falta | Un componente nuevo en el contrato |
| D-P5 Tiempo máximo del aviso (RF-5; condiciones del responsable: destinatarios leídos antes del hilo, hilo `daemon` y sin consultas a la base de datos) | a) Envío síncrono con `EMAIL_TIMEOUT`; b) hilo con `join(EMAIL_TIMEOUT)`; c) hilo sin esperar | b | a: `EMAIL_TIMEOUT` vale por operación del socket y una conversación SMTP tiene unas nueve, así que no acota la respuesta. c deja casi todos los fallos sin registrar dentro de la petición y complica los tests | Un hilo `daemon` que puede seguir tras responder y perderse si el proceso termina; dos registros si vence la espera y luego falla |
| D-P6 Quién es el responsable que recibe el aviso | a) Superusuarios activos; b) `ADMINS` en settings; c) personal con permiso de cambio | a | b obliga a poner un email en el repositorio o a crear una variable nueva. c avisaría a personal que no aprueba | Hace falta un superusuario. Sin ninguno, no se envía y se registra |
| D-P7 Variables de Resend (condición del responsable: solo se lee si existe; nada en `docker-compose.yml` ni en `.env.example`; hallazgo para la 011, junto con el remitente) | a) Solo `RESEND_API_KEY`, en `UNLISTED_VARIABLES` de `env.py` (fuera de `KNOWN_VARIABLES`) y lo demás fijo en el código; b) varias variables (servidor, puerto, remitente); c) en `KNOWN_VARIABLES` y `.env.example` | a | b añade superficie sin necesidad. c está prohibido en esta spec (y `test_env_template` exige que `KNOWN_VARIABLES` y la plantilla coincidan) | Una variable que se lee y no está en la plantilla: lo fija un test y lo explica `architecture.md`. Compose no la pasa al contenedor, así que en la 027 solo la ejercen los tests |
| D-P8 Remitente | a) Fijo con el dominio propio (`RentRadar <avisos@rentradar.es>`); b) `onboarding@resend.dev` | a | b solo entrega a la cuenta de Resend y obliga a cambiar el código en la 011 | Hasta verificar el dominio (011), cualquier envío real fallaría (RF-6) |
| D-P9 Guarda CSRF con el panel montado | a) El recorrido salta solo el resolver con `app_name == "admin"`, más un test de que es el único y otro de CSRF del panel; b) lista de vistas del admin permitidas; c) no montar el panel | a | b se rompe con cada versión de Django. c incumple RF-4 | La guarda deja de cubrir el panel; lo cubre el middleware de CSRF, que fija su propio test |
| D-P10 Administrador de usuarios | a) `ModelAdmin` propio: solo `is_active` editable, sin alta ni borrado; b) `UserAdmin` adaptado al email | a | b edita contraseña, grupos, permisos y email saltándose los servicios, y permite borrar cuentas con bienes (`PROTECT`, 014) | Dar `is_staff` o restablecer la contraseña sigue siendo por consola |
| D-P11 Dirección del panel | a) Fija en el código: `backoffice/`; b) desde el entorno | a | b exige una variable nueva | Cambiarla es un commit. No protege nada (lo dice la spec) |
| D-P12 Fotos solo desde 900 px (RF-11) | a) No pintar el collage por debajo de 900 px (`useWideLayout`) y reutilizar `home.css`; b) solo CSS, con el collage en `display: none`; c) clases nuevas con los ocho fondos solo en la media query | a | b depende de que Chrome no pida el fondo de un elemento oculto (las fotos 1 a 4 se declaran fuera de la media query). c duplica los ocho `url()` | `useWideLayout` sigue sin test (límite de la 020); se mide en la red |
| D-P13 Cómo recibe `onNavigate` cada sitio (RF-12) | a) Por props: `Page` → páginas → formularios y pie; b) contexto de navegación | a | b es un patrón nuevo y obliga a envolver los tests de marcado con un proveedor | Una prop más en `LoginForm`, `RegistrationForm`, `SiteFooter`, `LoginPage` y `RegisterPage` |
| D-P14 Enlace de privacidad de 44 px | a) La frase entera como enlace `inline-flex min-h-11`; b) frase con un enlace corto agrandado | a | b o no llega a 44 px o descuadra la línea | El nombre accesible es la frase entera |
| D-P15 Forma de la anotación de las fotos | a) `PhotoCredits` recibe la anotación por parámetro y se fía de `photos.test.ts` (prefijos `https://unsplash.com/photos/` y `https://www.pexels.com/photo/` según la licencia); b) validarla con Zod en ejecución | a | b ocultaría un crédito sin avisar (RF-7 exige todos); el fichero es versionado y no es entrada externa | Una entrada nueva mal formada solo la detecta el test |
| D-P16 Nota «modificada» de la canoa | a) No mostrarla (RF-7 dice autor y licencia); b) mostrarla tras la licencia | a | b añade texto que la spec no pide | Si el responsable la quiere, /sdd-change |
| D-P17 Pantalla de «pendiente» | a) La misma región de estado, sin campos ni botón; b) un panel nuevo que sustituye el formulario; c) el anuncio global de la barra | a | b crea una región después del cambio y puede no anunciarse. c separa el anuncio del texto visible | La región de estado queda dentro de un `form` vacío de controles |
| D-P18 Collage compartido | a) Extraer `PhotoCollage` (tercer uso: inicio, entrada y registro) y dejar la caja de los formularios duplicada (segundo uso); b) extraer también la caja | a | b extrae en la segunda repetición (AGENTS.md) | El envoltorio va en los dos formularios |

## Blast radius
**Backend, tests que cambian de significado.**
- `test_register_api.py`:
  - salen los de la cookie de sesión, el token CSRF nuevo, «la sesión es de la cuenta creada», `Vary: Cookie` y «un fallo al abrir la sesión no deja cuenta», y los tres de «la sesión anterior se descarta siempre»;
  - entran «el registro no toca la sesión», con `untouchable_session_store`, para sin sesión, anónima, de otra cuenta y de personal;
  - la cookie mal formada pasa a borrarse, como en los rechazos;
  - «una clave bien formada sin fila se consulta» pasa a «no se consulta»;
  - el de campos privilegiados pasa a exigir `is_active False`;
  - los de cuerpo mínimo pasan a `{"status": "pending_approval"}`;
  - el de logs sigue y se amplía al aviso.
- `test_session_api.py:154`: tras registrarse, `{"user": null}`.
- `test_login_api.py`: el caso `inactive-account` de `WRONG_CREDENTIALS` cambia a contraseña errónea. Entran casos propios: inactiva con contraseña correcta, par bloqueado y seis intentos sin 429.
- `test_login_credentials.py`: `inactive_with_its_password` sale de la parametrización «devuelve None, un hash» y pasa a «devuelve la inactiva, un hash».
- `test_auth_contract.py`: componente del 201 y `Set-Cookie`.
- `test_csrf_guard.py`: el recorrido salta el admin.

**Backend, se tocan y deben seguir verdes.**
- `test_auth_settings.py`: orden del middleware (`MessageMiddleware` va tras `AuthenticationMiddleware`, que sigue justo tras CSRF).
- `test_api_settings.py` y `test_http_hardening.py`: los 404 y 500 genéricos con `TEMPLATES` activado.
- `test_migrations.py` y `test_env_reader.py`.
- `test_photos/test_permissions_api.py` (cuenta desactivada → 401) y `test_public_list_api.py` (bienes de cuentas desactivadas ocultos).
- `test_api_import.py`: `backends.py` no importa `rest_framework.views`.

**Frontend, tests que cambian de significado.**
- `HomePage.test.ts`: el enlace a LinkedIn pasa a «Crea una cuenta»; los textos literales de `home.demo`; «el pie no tiene enlaces» pasa a «tiene exactamente dos enlaces» (por eso desaparece la mutación 18 de la 024).
- `route.test.ts`: `/legal`, `/privacy`, `/legal/` y `/privacy/` salen de la lista de 404 (desaparece la mutación 17 de la 024); `/LEGAL` sigue.
- `session.test.ts`: los casos de «quién soy» tras el registro.
- `sessionState.test.ts`: `registered`.

**Frontend, se tocan y deben quedar idénticos en lo que prueban.**
- `TopBar.test.ts` (destinos, clases y `loginRef`).
- `LoginForm.test.ts` y `RegistrationForm.test.ts` (`href`, orden y clases de los enlaces).
- `photos.test.ts` y `navigation.test.ts`.
- El marcado del collage de la página de inicio.

**Comportamiento global.**
- `AUTHENTICATION_BACKENDS` cambia de ruta: las sesiones abiertas en desarrollo con `ModelBackend` dejan de valer (hay que volver a entrar).
- `runserver` recarga al cambiar `base.py`.

## Riesgos
| Riesgo | Mitigación |
|---|---|
| La entrada del panel no tiene límite de intentos: es una segunda puerta para fuerza bruta, y dice «cuenta inactiva» con la contraseña correcta | Se anota en `docs/security.md` para la 011 (exposición restringida, límite o 2FA). El aviso con la contraseña correcta es coherente con D-9 |
| En producción, sin la clave, el backend de consola escribe el email de quien se registra en los logs | `docs/security.md` (011): exigir la clave o cambiar el backend antes de abrir el registro |
| El hilo del aviso puede seguir hasta varias veces `EMAIL_TIMEOUT` tras responder y perderse si el proceso termina | Aceptado (sin cola, fuera de alcance); se registra y se anota en `security.md` |
| Un superusuario se retira a sí mismo la aprobación y se queda fuera | Aceptado: se recupera por consola. Se anota en la validación |
| Entre T1 y T5 el registro en el navegador muestra «error inesperado» (el cliente aún espera `user`); entre T2 y T5, igual con la entrada de una pendiente | No se valida en el navegador hasta T5; tests en verde en cada commit |
| `runserver` no recarga un módulo nuevo que aún no estaba importado (`admin.py`, `backends.py`, `notifications.py`) | Los carga la recarga que provoca editar `base.py`. Si la validación muestra código viejo, se para y se pide al responsable que reinicie (un implementer nunca lo hace) |
| El panel falla con 500 en desarrollo hasta aplicar la migración del admin | `migrate` por el responsable antes de T10; los tests no dependen de ello |
| El panel en `localhost:8000` y la aplicación en `localhost:5173` comparten cookies (van por host, no por puerto) | El panel no se abre en el navegador en esta spec. Se anota para quien lo haga |
| El nombre del componente del `ChoiceField` (`StatusEnum`) puede chocar o avisar con `--fail-on-warn` | Si avisa, `CharField` de solo lectura con `extend_schema_field` de un enum con nombre propio; lo detecta `test_auth_contract` |
| `docker compose run -v <copia>:/app` puede no sustituir el montaje del servicio | Prueba de humo antes de la primera mutación (ver «Pruebas de mecanismo») |
| Retirar la aprobación en el panel no deja rastro (`update()` no escribe `LogEntry`) | Aceptado; la acción de aprobar tampoco. Si se pide auditoría, `log_change` en la acción |

## Hallazgos para la 011
- **`RESEND_API_KEY`**: el código la lee si existe y no está en `.env.example` ni en el Compose; la 011 decide cómo se pasa al contenedor y cómo se documenta.
- **Remitente**: fijo en el código con el dominio propio; no entrega hasta verificar el dominio en el servicio de correo (SPF, DKIM y DMARC).
- **Panel**: exposición y protección en producción (restricción en el proxy, límite de intentos o doble factor) y quién sirve sus ficheros estáticos.
- **Consola en producción**: sin la clave, el backend de consola escribiría en los logs el email de quien se registra; hay que exigir la clave antes de abrir el registro.

## Estrategia de tests
| RF | Cómo se verifica |
|---|---|
| RF-1 | **pytest**:<br>- servicio: registro inactivo; `create_user` y `create_superuser` activos;<br>- API: 201 con el cuerpo exacto, sin cookies ni `Vary`, sesión intacta con `untouchable_session_store` para cuatro estados previos, campos extra (`is_active`, `is_staff`, `is_superuser`, `groups`…) ignorados y cuenta inactiva, `email_taken` con una pendiente, «quién soy» `null` tras registrar;<br>- contrato.<br>**CI**: desfase de `openapi.json` y `api:check`.<br>**Navegador**: pestaña de aplicación, cookies sin cambios tras registrarse |
| RF-2 | **vitest**:<br>- `session.ts`: 201 válido → `pending`; 201 con otra forma → `invalid` sin «quién soy»; tiempo vencido → `timeout`;<br>- `RegistrationForm`: con `pending`, sin campos, botón ni línea, y la región de estado con el texto; con la línea, `AppLink` a `/privacy`, `min-h-11`, después de `type="submit"` y sin `input type="checkbox"`.<br>**Navegador**: anuncio (árbol de accesibilidad y foco), barra con «Entrar» y «Registrarse», sin navegar, recarga con el formulario vacío, Tab hasta el enlace, foco visible y sin recarga (sin petición de documento) |
| RF-3 | **pytest**:<br>- inactiva con su contraseña → `account_inactive` sin sesión ni cookies;<br>- inactiva con contraseña errónea → `comparable()` igual al email desconocido, un hash (`counted_hashes`), mismas consultas (`CaptureQueriesContext`) y, tras cinco intentos, el mismo 429 con la misma espera;<br>- seis intentos correctos de una pendiente → seis `account_inactive`, ninguno 429;<br>- par bloqueado → 429 sin comprobar.<br>**vitest**: cliente y `loginFormState`.<br>**Navegador**: mensaje, foco y contraseña borrada |
| RF-4 | **pytest** (`test_admin.py`, cliente de pruebas):<br>- `/admin/` 404 y `reverse("admin:index") == "/backoffice/"`;<br>- anónimo y usuario sin `is_staff` → 302 a la entrada del panel; personal sin permisos → 403 en la lista; superusuario → lista con email, activo y fecha, filtro por activo y búsqueda;<br>- la acción «Aprobar» sobre dos cuentas las activa, no envía correo y deja entrar por la API;<br>- sin permiso de cambio, la acción no aparece;<br>- sin alta ni borrado; solo `is_active` editable;<br>- retirar la aprobación en el formulario → la sesión abierta da `{"user": null}` y la entrada da `account_inactive`;<br>- una pendiente no entra en el panel;<br>- `POST` sin CSRF → 403.<br>El panel no se abre en el navegador: límite registrado en la spec |
| RF-5 | **pytest**:<br>- un registro → un mensaje en `mail.outbox`, solo para los superusuarios activos (no para el personal ni para superusuarios inactivos), con el email nuevo en el cuerpo, sin contraseña en asunto, cuerpo y cabeceras, y sin `cc`, `bcc` ni `reply_to`;<br>- sin superusuarios: nada y un registro sin email;<br>- dos registros en carrera (`skip_validation`) → un mensaje;<br>- espera máxima: con un backend que espera a un evento y `EMAIL_TIMEOUT` pequeño, la respuesta llega antes de liberar el evento;<br>- ajustes: consola sin clave; SMTP de Resend con clave (desarrollo y producción); `locmem` en test; clave tapada en los logs de producción.<br>**Punta a punta**: el aviso en la salida del backend |
| RF-6 | **pytest**:<br>- un backend que lanza `SMTPRecipientsRefused` con un email marcado → 201, cuenta creada, un registro con el nombre de la clase y sin la marca ni la contraseña;<br>- SMTP real de Django hacia `smtp.resend.com` con la red bloqueada por el fixture → 201 y registro;<br>- espera vencida → 201 |
| RF-7 | **vitest** (`LegalPages.test.ts`):<br>- h1, `main` único, secciones con h2 y «Pendiente del responsable.» en titular y condiciones;<br>- créditos: cada entrada de `credits.json` una vez, con `href` igual a `page`, `rel` con `noreferrer` y « (licencia)»;<br>- presentación literal;<br>- un autor y un párrafo con `<b>` salen escapados.<br>**Navegador**: `/legal`, `/legal/` normalizada sin entrada nueva, sin pie, red sin terceros al cargar |
| RF-8 | **vitest**: los tres terceros con su momento, sin «LinkedIn», sin «Créditos de las fotos» y «Pendiente del responsable.» en las secciones del titular, los datos y los derechos. **Navegador**: `/privacy`, `/privacy/`, `/PRIVACY` (404) y sin pie |
| RF-9 | **vitest** (`HomePage.test.ts`): el pie con la cita y exactamente dos enlaces (`/legal` y `/privacy`, `min-h-11`), un solo `footer`, después de `</main>`. **Navegador**: Tab, foco visible, 44 px a tres anchos, sin recarga, y sin pie en `/legal`, `/privacy`, la entrada, el registro, el mapa y la página no encontrada |
| RF-10 | **vitest**: textos literales de `home.demo`, «Crea una cuenta» con `href="/register"` y `btn`, ningún `linkedin` en el marcado. **Build**: `contact.ts` borrado sin importaciones. **Navegador**: sin recarga; búsqueda de «linkedin» en `frontend/src` |
| RF-11 | **vitest**: con `showPhotos` en falso no hay `home-collage` ni `home-tile`; con verdadero, el collage `aria-hidden` va fuera del formulario y antes de la caja. **Navegador**:<br>- rectángulos de la caja a 375 × 667, 667 × 375, 899, 900 y 1280 × 800;<br>- red sin ninguna foto por debajo de 900 px y con las 8 desde 900;<br>- foto bloqueada sin icono roto;<br>- teclado y foco |
| RF-12 | **vitest**: `followAppLink` (clic simple, Ctrl, Meta, Mayúsculas, Alt, botón central y `defaultPrevented`) y los cinco usos con `href` correcto. **Navegador**: sin petición de documento al seguir cada enlace; Ctrl+clic abre otra pestaña y conserva lo escrito en el registro; búsqueda de `isPlainLeftClick` en el código (solo en `AppLink.tsx` y `navigation.ts`) |

**Navegador**:
- Chrome DevTools a 375 × 667, 667 × 375 y 1280 × 800 (más 899 y 900 en la entrada y el registro), con capturas, un recorrido solo con teclado y la consola sin errores;
- sin contraste: no hay colores nuevos ni nada sobre el mapa.

## Pruebas de mecanismo
Reglas:
- una mutación cada vez, sobre una copia fuera del repositorio, en `$MUT`, la carpeta de mutaciones fuera del repositorio (subcarpeta de esta spec), con `backend/openapi.json` junto a la copia;
- `sha256sum` del test igual en el repositorio y en la copia;
- `sha256sum` del fichero mutado de la copia igual al del repositorio antes de mutar y después de restaurarlo;
- la suite completa tras cada una;
- si una mutación sobrevive, se explica o se añade el test.

Copia del backend (sin reiniciar el stack; con `run` se crea un contenedor aparte con el UID 10001 y el fixture de red, contra la BD de test del servicio `db` ya levantado; necesita la autorización del responsable para usar `run` en vez de `exec`):
```
rsync -a --delete --exclude .venv --exclude __pycache__ backend/ "$MUT/backend/"
chmod -R a+rX "$MUT/backend"
docker compose run --rm --no-deps --entrypoint "" -v "$MUT/backend:/app" backend sh -c "sha256sum /app/<fichero mutado> && pytest -q"
```
La primera vez se hace una prueba de humo: la huella que imprime el contenedor debe ser la de la copia mutada, no la del repositorio. `--entrypoint ""` evita `wait_for_db`, que abriría la BD de desarrollo.

Copia del frontend, con vitest en el host:
```
rsync -a --delete --exclude node_modules frontend/ "$MUT/repo/frontend/"
mkdir -p "$MUT/repo/backend" && cp backend/openapi.json "$MUT/repo/backend/"
ln -s "$PWD/frontend/node_modules" "$MUT/repo/frontend/node_modules"
cd "$MUT/repo/frontend" && npx vitest run --fsModuleCache=false
```

| # | Test | Mutación (fichero y cambio) | Debe fallar | Tarea |
|---|---|---|---|---|
| 11 | `LegalPages.test.ts`: un párrafo con `<b>` sale escapado | `LegalSections.tsx`: `<p dangerouslySetInnerHTML={{ __html: paragraph }} />` | «el texto legal se pinta como texto» | T7 |
| 12 | `HomePage.test.ts`: el pie, hermano de `main` y después | `HomePage.tsx`: mover `<SiteFooter …/>` dentro de `<main>` | «es un solo pie, hermano de la región principal» | T8 |
| 14 | `LegalPages.test.ts`: cada entrada de `credits.json` aparece | `PhotoCredits.tsx`: `credits.slice(1).map(…)` | «cada crédito aparece una vez» | T7 |
| 15 | `LegalPages.test.ts`: `/privacy` sin créditos | `PrivacyPage.tsx`: pintar `<PhotoCredits credits={credits} />` | «privacidad sin créditos» | T7 |
| 16 | `LegalPages.test.ts`: autor con `<b>` escapado | `PhotoCredits.tsx`: `<a … dangerouslySetInnerHTML={{ __html: entry.author }} />` | «el autor se pinta como texto» | T7 |
| 19 | `test_register_api.py`: el registro no toca la sesión | `views.py`: tras `register_user`, `http_request.session.flush()` y `login(http_request, user)` | «a successful registration leaves the session untouched» (×4) y «sin Set-Cookie» | T1 |
| 20 | `test_login_credentials.py` y `test_login_api.py`: inactiva con contraseña errónea = email desconocido (cuerpo, cabeceras, cookies, un hash, mismas consultas) | `backends.py`: con la cuenta inactiva y la contraseña errónea, `User().set_password(password)` antes de devolver `None` | «each kind of wrong credentials computes exactly one hash [inactive-wrong]» y «same queries» | T2 |
| 21 | `test_login_api.py`: el aviso de espera solo con la contraseña correcta | `backends.py`: `if not user.is_active: return user` antes de `check_password` | «every wrong credential gets the same answer [inactive-wrong-password]» | T2 |
| 22 | `test_register_api.py`: campos extra no dan permisos ni aprueban | `views.py`: tras crear, `for name in ("is_active", "is_staff", "is_superuser"): setattr(user, name, data.get(name, getattr(user, name)))` y `user.save()` | «privileged fields are ignored and the account stays pending» | T1 |
| 23 | `test_admin.py`: solo el personal con permiso | a) `admin.py`: `admin.site.has_permission = lambda request: request.user.is_active`; b) `UserAdmin.has_change_permission = lambda self, request, obj=None: True` y lo mismo con `has_view_permission` | a) «a member without staff is sent to the login»; b) «staff without permissions gets 403» | T4 |
| 24 | `test_register_api.py` y `test_notifications.py`: la cuenta se crea aunque el aviso falle | `views.py`: llamar a `pending_account_notice(...).send()` en la petición, sin `send_within` | «a failing notice still answers 201 and keeps the account» | T3 |
| 25 | `test_notifications.py`: el aviso no lleva la contraseña | `views.py` y `notifications.py`: pasar `password` y añadirla al cuerpo | «the notice carries the email and never the password» | T3 |
| 26 | `test_session_api.py:170`, `test_backends.py` y `test_admin.py`: la sesión de una cuenta desactivada deja de valer | `backends.py`: heredar de `AllowAllUsersModelBackend` (o `user_can_authenticate` → `True`) | «a deactivated account gets a null user», «get_user returns only active accounts» y «revoking the approval ends the open session» | T2 |
| 27 | `test_login_api.py`: el aviso de cuenta inactiva no cuenta para el límite | `views.py`: `failures.record_failure(pair_key)` también en la rama inactiva | «six correct attempts of a pending account are never throttled» | T2 |
| 28 | `test_registration_service.py`: el registro crea la cuenta pendiente | `services.py`: `register_user` sin `is_active=False` | «register_user creates an inactive account» | T1 |
| 29 | `test_notifications.py`: el fallo se registra sin datos | `notifications.py`: `logger.warning("registration_notice_failed: %r", exc)` | «the failure log has the class name and no email» | T3 |
| 30 | `test_csrf_guard.py`: solo se salta el resolver del admin | `config/urls.py`: añadir una ruta a una vista función (sin `CsrfEnforcedMixin`) fuera del panel | «the admin is the only skipped resolver» | T4 |
| 31 | `session.test.ts`: un 201 sin la forma exacta no es `pending` | `session.ts`: devolver `pending` con cualquier 201 sin parsear | «201 con otra forma es una respuesta inválida» | T5 |
| 32 | `AppLink.test.ts`: con modificador no se intercepta | `AppLink.tsx`: quitar la comprobación de `isPlainLeftClick` | «Ctrl, Meta, Mayúsculas, Alt y botón central siguen al navegador» | T6 |
| 33 | `LoginForm.test.ts` y `RegistrationForm.test.ts`: sin fotos por debajo de 900 px | `LoginForm.tsx`: pintar `<PhotoCollage />` sin mirar `showPhotos` | «sin showPhotos no hay collage» | T9 |

Los demás tests nuevos fallan antes de implementar porque el módulo, la ruta o el marcado no existen; se ven en rojo por la razón esperada.

## Afirmaciones no verificadas
Se comprueban en el contenedor o con Context7 antes de la tarea que las usa.
- **Django 5.2.18, autenticación:**
  - `ModelBackend.authenticate` busca con `get_by_natural_key`, hace `UserModel().set_password` si la cuenta no existe y devuelve la cuenta si `check_password and user_can_authenticate`;
  - `get_user` y `aget_user` filtran con `user_can_authenticate`;
  - `django.contrib.auth.authenticate` no mira `is_active` y solo emite `user_login_failed` si ningún backend devuelve cuenta. Por eso una inactiva con su contraseña no emite la señal.
- **Django 5.2.18, panel:**
  - `AdminAuthenticationForm` rechaza la cuenta inactiva y la que no es personal;
  - `AdminSite.register` ignora el `auth.User` sustituido y registra `Group`;
  - el índice del panel consulta `django_admin_log`;
  - el admin no trae `404.html` ni `500.html` de primer nivel, así que `test_http_hardening` no cambia;
  - el panel exige los procesadores `request`, `auth` y `messages` y `MessageMiddleware` (comprobaciones `admin.E4xx`).
- **drf-spectacular:** no recorre las vistas función del panel; un `ChoiceField` de un valor da un enum `StatusEnum` sin avisos con `--fail-on-warn`.
- **pytest-django:** fuerza `EMAIL_BACKEND` a `locmem`.
- **Correo:**
  - el backend SMTP de Django aplica `EMAIL_TIMEOUT` a cada operación del socket;
  - `smtplib` conecta con `socket.create_connection`, que el fixture bloquea con `NetworkBlockedError`;
  - el SMTP de Resend usa `smtp.resend.com`, 587 con STARTTLS, usuario `resend` y la clave como contraseña.
- **Docker:** `docker compose run -v <copia>:/app` sustituye el montaje `./backend:/app` del servicio. La copia del frontend con `node_modules` enlazado funciona con vitest.
- **React 19:**
  - pasa `ref` como prop a través de `AppLink` (`loginRef` de la barra);
  - mantiene el nodo de la región de estado al dejar de pintar los campos, así que el texto nuevo se anuncia. Se comprueba en el árbol de accesibilidad; no hay lector de pantalla real;
  - `useSyncExternalStore` lee `matchMedia` en el primer pintado, así que no hay un instante con collage por debajo de 900 px. Se comprueba en la red.
- **Alto de la línea de privacidad:** a 375 px ocupa dos líneas y la caja del registro sigue entera a 375 × 667 (unos 88 + 534 = 622 px, por debajo de 667).
- **Recarga de `runserver`:** al editar `base.py` carga las aplicaciones nuevas sin reiniciar el contenedor.

## Skills que aplican
- `sdd`: flujo, plantillas, una tarea cada vez y validación.
- `django-drf`: capas, autorización, migraciones (aviso: aplicar la del admin), pruebas de mecanismo y la nota de reinicio al añadir aplicaciones (aquí no se puede: ver «Riesgos»).
- Context7 para: Django (backends de autenticación, admin, correo SMTP), drf-spectacular (enum de `ChoiceField`), React 19 (`ref` como prop) y el SMTP de Resend.
- `react-ts` y `testing` aún no existen; se siguen AGENTS.md y la constitución.

Comandos:
- pytest: `docker compose exec backend pytest -q`.
- ruff: `docker compose run --rm --no-deps --entrypoint "" backend sh -c "ruff check . && ruff format --check ."`; para formatear, el mismo patrón con `-u "$(id -u)"` y `ruff format <ficheros>`.
- `manage.py check`: `docker compose run --rm --no-deps -e DB_HOST=db-inexistente.invalid --entrypoint "" backend python manage.py check`.
- Regenerar el contrato:
  ```
  docker compose run --rm -T --no-deps -e DB_HOST=db-inexistente.invalid --entrypoint "" -u "$(id -u)" backend python manage.py spectacular --format openapi-json --file openapi.json --validate --fail-on-warn --lang en
  ```
- Comprobar el desfase: el mismo patrón sin `-u`, con `--file /tmp/openapi.json && diff /tmp/openapi.json openapi.json` (como la CI).
- Tipos del frontend: `npm run api:gen` y `npm run api:check`.
