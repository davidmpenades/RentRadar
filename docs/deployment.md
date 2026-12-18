# Despliegue en producción
Guía de procedimientos de la spec 011. Un servidor, Docker Compose de producción y un script que construye, envía, migra, arranca y comprueba. El estado y lo pendiente están en `docs/security.md` y `docs/architecture.md`.

## Qué hay y dónde
| Dónde | Qué |
|---|---|
| `deploy/docker-compose.prod.yml` | Los seis servicios: `proxy` (nginx, único que escucha en internet), `api` (gunicorn), `realtime` (Uvicorn, un proceso), `db`, `redis` y `certbot` (solo bajo demanda) |
| `deploy/proxy/` | Imagen del proxy (compila el frontend), `nginx.conf`, fragmentos y la plantilla del servidor |
| `deploy/bin/` | Los scripts de abajo |
| `deploy/cron/rentradar` | Tareas programadas del servidor |
| `/opt/rentradar` (servidor, de root) | Copia de `deploy/` que deja el despliegue |
| `/etc/rentradar` (servidor, 0700) | `app.env`, `db.env` y `redis.env` con secretos (0600) y `compose.env` sin secretos: etiqueta de la imagen, dominio, HSTS, registro abierto y límite de memoria de la API |
| `/var/backups/rentradar` (servidor, 0700) | Copias propias de la base |
| `/var/lib/rentradar-jobs` (servidor) | Estado de las tareas programadas y las etiquetas desplegadas |

Los secretos los genera el servidor y no salen de él: ni el repositorio, ni el equipo, ni los registros.

## Scripts
Todos son de `sh`. Los del servidor se lanzan con `sudo sh /opt/rentradar/bin/<script>`; los del equipo, desde el repositorio.

| Script | Dónde | Para qué |
|---|---|---|
| `deploy.sh <usuario@servidor> [--first] [--allow-db-recreate]` | equipo | Construye las dos imágenes del commit actual, las envía, despliega y comprueba |
| `rollback.sh <usuario@servidor>` | equipo | Vuelve a la versión anterior y repite la comprobación |
| `post-check.sh <dominio>` | equipo | Comprobación posterior desde fuera |
| `server-deploy.sh` | servidor | Copia, parada, migración y arranque; lo lanza `deploy.sh` |
| `generate-secrets.sh <dominio>` | servidor | Crea los ficheros de `/etc/rentradar`; no imprime valores y no sobrescribe |
| `backup.sh run`, `restore-check.sh` | servidor | Copia de la base con rotación y restauración de prueba |
| `run-job.sh <nombre> <orden>` | servidor | Envoltorio de las tareas programadas |
| `compose.sh <orden de compose>` | servidor | `docker compose` con los ficheros de producción |

El destino de SSH y sus opciones no viven en el repositorio:
- `RENTRADAR_SSH_OPTS`: opciones de SSH, por ejemplo `-i <clave>`.
- `RENTRADAR_DEPLOY_TARGET`: destino por defecto, si no se pasa como argumento.
- `RENTRADAR_HOST`: dominio, por defecto `rentradar.es`.

La comprobación posterior necesita `curl`, `nc`, `openssl` y `python3` en el equipo.

## Primera puesta
El orden importa: el registro no se abre hasta el último paso.
1. **Servidor.** Docker desde su repositorio oficial. Cortafuegos con entrada denegada por defecto y SSH, 80 y 443 abiertos antes de activarlo (IPv4 e IPv6); se abre una segunda conexión de SSH de prueba antes de cerrar la primera. Actualizaciones de seguridad automáticas. Protección contra fuerza bruta solo para SSH. Se anota la memoria del sistema (`free -m`).
2. **Correo.** Cuenta de Resend y verificación del dominio. Sin dominio verificado, Resend solo entrega al correo de su propia cuenta.
3. **`deploy.sh <usuario@servidor> --first`.** Copia la configuración, crea `/etc/rentradar` con secretos nuevos (la clave de Resend queda como un marcador), carga las imágenes, arranca la base y Redis, migra, recoge los estáticos y carga los municipios. No arranca la API ni el proxy.
4. **Catálogo de demostración.** Las fotos van a una carpeta temporal del servidor y se borran después:
   `sudo sh /opt/rentradar/bin/compose.sh run --rm -v <carpeta>:/fotos:ro api python manage.py load_demo_catalog --photos /fotos`. La orden se puede repetir sin duplicar nada.
5. **Copia y restauración de prueba.** `sudo sh /opt/rentradar/bin/backup.sh run` y `sudo sh /opt/rentradar/bin/restore-check.sh`: 8 132 municipios, 30 bienes y como mucho dos cuentas (la demo y el superusuario).
6. **Certificado.** Con el DNS ya apuntando al servidor:
   `sudo sh /opt/rentradar/bin/compose.sh run --rm -p 80:80 certbot certonly --standalone -d <dominio> -d www.<dominio>`.
   Se publica el 80 solo en esta orden: el servicio no lo publica.
7. **Arranque.** `sudo sh /opt/rentradar/bin/compose.sh up -d`. Después, `post-check.sh <dominio>` y la prueba de renovación:
   `sudo sh /opt/rentradar/bin/compose.sh run --rm certbot renew --dry-run --webroot -w /var/www/acme`.
8. **Limpieza de fotos en seco** (sin `--delete`):
   `sudo sh /opt/rentradar/bin/compose.sh run --rm api python manage.py clean_orphan_photos`. Se revisa la lista y, solo entonces, se instala el cron: `sudo cp /opt/rentradar/cron/rentradar /etc/cron.d/rentradar`.
9. **Cuentas.** El superusuario se crea a mano: `sudo sh /opt/rentradar/bin/compose.sh run --rm api python manage.py createsuperuser`. La demo tiene contraseña inutilizable: `... python manage.py changepassword demo@rentradar.es`.
10. **Correo real.** Se sustituye el marcador de `RESEND_API_KEY` en `/etc/rentradar/app.env` con `sudoedit`, se recrea la API (`compose.sh up -d api`) y se prueba con `compose.sh run --rm api python manage.py sendtestemail <correo>`.
11. **Reinicio del servidor.** Todo vuelve solo y `post-check.sh` pasa.
12. **Abrir el registro**, solo con lo anterior hecho y la política de privacidad desplegada (apartado de abajo).

## Desplegar
`deploy.sh <usuario@servidor>`, con el árbol limpio y el commit hecho. El script:
1. construye las imágenes desde `git archive` del commit (nunca del directorio de trabajo) y las etiqueta con él;
2. las envía por SSH y copia `deploy/` al servidor;
3. en el servidor hace la copia de la base, para la API y el canal, migra, recoge los estáticos, arranca todo con la etiqueta nueva y conserva las tres últimas versiones;
4. ejecuta `post-check.sh`.

Si la imagen de PostGIS cambia, el script se detiene antes de tocar nada y pide `--allow-db-recreate`; la copia ya está hecha. Si la migración falla, vuelve a arrancar la versión anterior.

Después de desplegar:
- los canales abiertos se cortan y los clientes reconectan solos;
- una pestaña con el frontend anterior da «respuesta inválida» hasta recargar;
- las sesiones **no** se invalidan, salvo que cambie la clave secreta de Django.

Nunca `docker system prune`, `--volumes` ni parar la base con `down`: los scripts no lo hacen y un test lo vigila.

## Vuelta atrás
`rollback.sh <usuario@servidor>` arranca la versión anterior (sus imágenes siguen en el servidor) y repite la comprobación.

Las migraciones **no se deshacen**. Si el esquema nuevo no lo admite la versión anterior, se restaura la copia previa al despliegue (apartado siguiente) y se vuelve a la versión anterior.

## Copias y restauración
`backup.sh run` hace una copia diaria (cron, 03:17) y rota: 7 diarias y la más reciente de cada una de las 3 semanas anteriores. Ninguna llega a 28 días, y la copia automática del proveedor del servidor guarda hasta 7 más: por eso `/privacy` habla de hasta 35 días en el peor caso.

`restore-check.sh` restaura la última copia en una base temporal, cuenta municipios, bienes y cuentas, comprueba la codificación y la borra.

Restaurar de verdad (rara vez):
1. `compose.sh stop api realtime`.
2. Restaurar la copia sobre una base nueva (`createdb`, `pg_restore --no-owner`), comprobarla y sustituir la actual solo cuando se haya revisado.
3. `compose.sh up -d`.
4. **Repetir los borrados de cuentas posteriores a la copia**: restaurar devuelve cuentas ya eliminadas. El responsable lleva la lista.

## Rotación de claves
- **Clave de Django** (`DJANGO_SECRET_KEY` en `app.env`): invalida todas las sesiones. Se cambia con `sudoedit` y `compose.sh up -d api realtime`.
- **Contraseña de Redis**: se cambia el mismo valor en `app.env` (`REDIS_PASSWORD`) y en `redis.env` (`REDIS_PASSWORD` y `REDISCLI_AUTH`); después `compose.sh up -d redis api realtime`. Redis no guarda nada: se pierden los contadores de los límites.
- **Contraseña de la base**: hay que cambiarla en la propia base (`ALTER USER`, dentro del contenedor) y en `app.env` y `db.env` a la vez, y recrear `api` y `realtime`.
- **Clave de Resend**: `sudoedit` de `app.env` y `compose.sh up -d api`.

`generate-secrets.sh` no rota nada: se niega a sobrescribir. Para empezar de cero hay que borrar los ficheros a mano, sabiendo que la base ya tiene la contraseña antigua.

## Panel de administración
No se sirve por el dominio público. El proxy lo escucha solo en el bucle local del servidor, en el puerto 8081:
1. `ssh -L 8081:127.0.0.1:8081 <usuario@servidor>`.
2. Entrar en `http://localhost:8081/backoffice/` con la cuenta de superusuario.

El host `localhost` y el puerto 8081 son los únicos que Django acepta para el túnel; ese host no es un origen válido del canal. Safari no guarda cookies seguras en `http`: se usa Chrome o Firefox.

## Abrir el registro
Cerrado por defecto: el proxy responde 503 a la ruta de registro mientras `REGISTRATION_OPEN` no sea exactamente `true`.

Antes de abrirlo:
- la clave real de Resend puesta y el dominio verificado (`sendtestemail` llega al buzón);
- superusuario creado y contraseña de la demo puesta;
- restauración de prueba hecha y la copia diaria en marcha.

Para abrirlo: `REGISTRATION_OPEN=true` en `/etc/rentradar/compose.env`, `compose.sh up -d proxy` (un corte de un segundo) y `post-check.sh`. Para cerrarlo, el valor contrario y lo mismo.

## Subir HSTS
Arranca en 86 400 s (un día). Se sube por tramos y solo después de comprobar que nada necesita `http`: 604 800, 2 592 000 y 31 536 000. Se cambia `HSTS_SECONDS` en `compose.env` y se recrean la API y el proxy: `compose.sh up -d api proxy`. No se usa `includeSubDomains` ni `preload`.

## Tareas programadas
`deploy/cron/rentradar` se instala en `/etc/cron.d/rentradar`. Cada tarea pasa por `run-job.sh`, que deja su estado en `/var/lib/rentradar-jobs/<nombre>.status` y su última salida en `<nombre>.log`; la comprobación posterior muestra las que fallaron la última vez.

| Tarea | Cuándo | Qué hace |
|---|---|---|
| `backup` | 03:17 | Copia y rotación |
| `photo-cleanup` | 03:43 | Borra los ficheros de fotos que ningún registro referencia (edad mínima de 24 horas) |
| `access-logs` | 04:05 | Borra los registros de acceso del proxy de más de 7 días |
| `session-cleanup` | 04:12 | Borra las sesiones caducadas (`clearsessions`); las de una cuenta borrada se borran con ella |
| `certificates` | 04:31 y 16:31 | Renueva el certificado si falta poco y recarga el proxy |

## Registros
El proxy escribe un fichero de acceso por día en un volumen, con la fecha, la dirección IP, el método, la ruta sin parámetros, el resultado, el tamaño y el tiempo. No lleva la línea de petición, el referer ni el agente: el texto que alguien busca no se registra en ningún sitio. La API y el canal no registran accesos. `json-file` rota por tamaño (10 MB × 3), no por tiempo.
