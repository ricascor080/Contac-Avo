# Publicar AvoControl en Railway (para pruebas con el cliente)

Guía para subir el sistema a internet de la forma más sencilla. No hace falta saber de servidores.

- **Costo aproximado:** plan *Hobby* de Railway, unos **$5 USD al mes** (incluye un crédito de uso; una app de este tamaño
  con pocos usuarios suele quedar cerca de esa cantidad). Revisa el precio vigente en railway.com/pricing.
- **Tiempo:** 20–30 minutos la primera vez.
- **Resultado:** una dirección con HTTPS tipo `https://avocontrol-production.up.railway.app` para tu cliente.

---

## 1. Subir el código a GitHub (privado)

1. Crea una cuenta en **github.com** (si no tienes).
2. Botón **New repository** → nombre `avocontrol-erp` → marca **Private** → **Create repository**.
   No agregues README ni .gitignore (el proyecto ya los tiene).
3. En la carpeta del proyecto (terminal de VS Code):

```bash
git add -A
git commit -m "AvoControl: módulos de campo y despliegue en Railway"
git branch -M main
git remote add origin https://github.com/TU-USUARIO/avocontrol-erp.git
git push -u origin main
```

> El archivo `.env` y la base `db.sqlite3` **no** se suben (están en `.gitignore`).

---

## 2. Crear el proyecto en Railway

1. Entra a **railway.com** → **Login with GitHub**.
2. Activa el plan **Hobby** (pide tarjeta).
3. **New Project** → **Deploy from GitHub repo** → elige `avocontrol-erp`.
   Railway detecta el `Dockerfile` y empieza a construir. **El primer intento fallará** porque aún faltan la base de datos y
   las variables; es normal.

## 3. Agregar la base de datos

En el proyecto: **+ New** (o **Create**) → **Database** → **PostgreSQL**. Se crea un servicio llamado `Postgres`.

## 4. Variables del servicio web

Abre el servicio de la app (no el de Postgres) → pestaña **Variables** → **New Variable** y agrega:

| Variable | Valor |
|---|---|
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` *(Railway lo autocompleta; enlaza con la base)* |
| `DJANGO_SECRET_KEY` | Una cadena larga aleatoria (ver abajo) |
| `DJANGO_SUPERUSER_EMAIL` | Tu email de administrador de plataforma |
| `DJANGO_SUPERUSER_PASSWORD` | Una contraseña fuerte (mín. 10 caracteres) |
| `USE_X_FORWARDED_FOR` | `true` |

Para generar `DJANGO_SECRET_KEY`, en la terminal del proyecto:

```bash
.venv\Scripts\python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Al guardar las variables, Railway vuelve a desplegar solo.

## 5. Darle una dirección pública

Servicio de la app → **Settings** → **Networking** → **Generate Domain**.
Si pregunta el puerto, usa el que aparece en los logs del despliegue (línea `Listening at: http://0.0.0.0:XXXX`).

La app acepta ese dominio automáticamente (variable `RAILWAY_PUBLIC_DOMAIN`), no hay que configurarlo.

## 6. Comprobar

1. Pestaña **Deployments** → el último debe estar en verde (**Active**). En **Logs** verás
   `Superadmin creado: tu@email` la primera vez.
2. Abre la dirección → pantalla de login → entra con `DJANGO_SUPERUSER_EMAIL` / `DJANGO_SUPERUSER_PASSWORD`.
3. Por seguridad, **borra la variable `DJANGO_SUPERUSER_PASSWORD`** después de entrar la primera vez
   (el usuario ya quedó creado; cambia tu contraseña en *Mi cuenta* si quieres).

## 7. Dar de alta a tu cliente

1. Como superadmin: **Empresas → Nueva empresa** → datos de la empresa del cliente + su **primer administrador**
   (nombre, email, contraseña inicial).
2. Envíale al cliente la dirección y su usuario/contraseña por un medio seguro.
3. Su administrador captura catálogos (productores, huertas, cuadrillas, transportistas) y crea a su equipo en **Usuarios**.

> **No cargues los datos demo** (`cargar_demo`) en este servidor: el cliente debe capturar sus datos reales.

---

## Actualizar a una nueva versión

Cada vez que hagas `git push` a `main`, Railway reconstruye y publica solo. Las migraciones de base de datos se aplican
automáticamente al arrancar (`docker/entrypoint.sh`).

## Respaldos (importante con datos reales)

- Revisa en el servicio **Postgres** la pestaña de **Backups** (disponible según el plan) y actívalos.
- Además, haz un respaldo manual periódico desde tu computadora (requiere tener instalado PostgreSQL client):
  en Postgres → **Variables** copia `DATABASE_PUBLIC_URL` y ejecuta
  `pg_dump "<DATABASE_PUBLIC_URL>" > respaldo_AAAA-MM-DD.sql`. Guarda el archivo fuera de tu computadora.

## Dominio propio (opcional)

Servicio de la app → **Settings → Networking → Custom Domain** → por ejemplo `erp.tuempresa.mx`. Railway te indica el
registro CNAME que debes crear donde compraste el dominio. Agrega también la variable
`DJANGO_ALLOWED_HOSTS=erp.tuempresa.mx` y `DJANGO_CSRF_TRUSTED_ORIGINS=https://erp.tuempresa.mx`.

## Si algo falla

| Síntoma | Causa probable | Solución |
|---|---|---|
| Despliegue en rojo con *"Define DJANGO_SECRET_KEY"* | Falta la variable | Paso 4 |
| *"Define DATABASE_URL"* | No está enlazada la base | `DATABASE_URL = ${{Postgres.DATABASE_URL}}` |
| Página "Bad Request (400)" | Dominio no aceptado | Si usas dominio propio, agrega `DJANGO_ALLOWED_HOSTS` |
| Error 403 CSRF al iniciar sesión | Origen no confiable | Agrega `DJANGO_CSRF_TRUSTED_ORIGINS=https://tu-dominio` |
| "Application failed to respond" | Puerto distinto | En Networking usa el puerto que muestran los logs |
