# Publicar AvoControl en Render

El proyecto trae un **Blueprint** (`render.yaml`) que crea de una sola vez la **base de datos PostgreSQL** y la
**app web**, con sus variables ya conectadas.

| | Plan en `render.yaml` | Costo aprox. | Nota |
|---|---|---|---|
| App web | `starter` | ~$7 USD/mes | Siempre encendida. Con `free` funciona, pero se duerme tras 15 min sin uso y tarda ~1 min en despertar. |
| Base de datos | `basic-256mb` | ~$6 USD/mes | **No uses `free` con datos del cliente: Render la borra a los 30 días.** |

Revisa precios vigentes en render.com/pricing. Para una demostración corta sin datos reales puedes cambiar ambos
`plan:` a `free` en `render.yaml`.

---

## 1. Subir la última versión a GitHub

El Blueprint lee el repositorio `ricascor080/Contac-Avo`; los cambios deben estar subidos (`git push`).

## 2. Crear el Blueprint

1. En Render: botón **New** (arriba a la derecha) → **Blueprint**.
   *(No uses "Servicio web" ni "Postgres" por separado: el Blueprint crea los dos.)*
2. Conecta tu cuenta de GitHub si te lo pide y elige el repositorio **Contac-Avo**.
3. Render lee `render.yaml` y muestra lo que va a crear: `avocontrol-db` (Postgres) y `avocontrol` (web).
4. Te pedirá dos valores:
   - `DJANGO_SUPERUSER_EMAIL`: tu email de administrador de plataforma.
   - `DJANGO_SUPERUSER_PASSWORD`: una contraseña fuerte (mínimo 10 caracteres).
5. **Apply** (pide tarjeta si los planes son de pago).

La primera publicación tarda 5–10 minutos (construye la imagen Docker).

## 3. Comprobar

1. Servicio **avocontrol** → **Logs**: al final deben aparecer las migraciones, `Superadmin creado: tu@email` y
   `Listening at: http://0.0.0.0:10000`.
2. Arriba del servicio está la dirección pública, tipo `https://avocontrol.onrender.com` (la app la acepta sola).
3. Ábrela → login → entra con el email y contraseña del paso 2.
4. Por seguridad, en **Environment** borra `DJANGO_SUPERUSER_PASSWORD` después de entrar la primera vez.

## 4. Dar de alta a tu cliente

**Empresas → Nueva empresa** → datos de la empresa + su primer administrador. Envíale la dirección y su acceso.
**No cargues los datos demo** en este servidor.

## Actualizar

Cada `git push` a la rama principal publica la nueva versión sola (`autoDeploy: true`).
Las migraciones se aplican al arrancar.

## Respaldos

Con el plan de pago de Postgres, Render hace respaldos automáticos (ver la pestaña **Recovery** de `avocontrol-db`).
Además puedes descargar un respaldo: `avocontrol-db` → **Connect** → *External Database URL* →
`pg_dump "<URL>" > respaldo_AAAA-MM-DD.sql`.

## Si algo falla

| Síntoma | Solución |
|---|---|
| Build en rojo | Copia el log completo y revísalo (o pásalo a soporte). |
| "Define DJANGO_SECRET_KEY" / "Define DATABASE_URL" | Se creó el servicio sin Blueprint: bórralo y créalo con **New → Blueprint**. |
| "Bad Request (400)" con dominio propio | Agrega `DJANGO_ALLOWED_HOSTS=tu-dominio` y `DJANGO_CSRF_TRUSTED_ORIGINS=https://tu-dominio`. |
| La primera carga tarda ~1 min | Plan `free` dormido: cambia a `starter`. |
