# AvoControl ERP — Documentación

> ERP web multiempresa para empaques, bodegas y comercializadoras de aguacate:
> de la báscula al contenedor y a la cédula fiscal.

Este documento se actualiza **con cada módulo nuevo**. Cada módulo agrega su sección en
[§9 Módulos](#9-módulos) siguiendo la [plantilla](#plantilla-para-documentar-un-módulo).

| | |
|---|---|
| **Versión** | 0.3 — Módulos 1-3 y dashboard por semana; se quitó todo lo que no está en el proceso del cliente |
| **Última actualización** | 08/12/2026 |
| **Stack** | Django 5.1 · PostgreSQL 16 · HTML + CSS propio · Docker + Caddy |

---

## Índice

1. [Qué es y para quién](#1-qué-es-y-para-quién)
2. [Arranque rápido (desarrollo)](#2-arranque-rápido-desarrollo)
3. [Arquitectura](#3-arquitectura)
4. [Multiempresa (tenants)](#4-multiempresa-tenants)
5. [Usuarios, roles y permisos](#5-usuarios-roles-y-permisos)
6. [Seguridad del login](#6-seguridad-del-login)
7. [Guía de diseño (UI)](#7-guía-de-diseño-ui)
8. [Dashboard ejecutivo: cómo se calcula cada número](#8-dashboard-ejecutivo-cómo-se-calcula-cada-número)
9. [Módulos](#9-módulos)
10. [Despliegue a producción (Docker)](#10-despliegue-a-producción-docker)
11. [Pruebas](#11-pruebas)
12. [Convenciones para desarrollar](#12-convenciones-para-desarrollar)
13. [Hoja de ruta](#13-hoja-de-ruta)
14. [Glosario](#14-glosario)
15. [Bitácora de cambios](#15-bitácora-de-cambios)

---

## 1. Qué es y para quién

AvoControl concentra la operación de un empaque de aguacate siguiendo el proceso del cliente (§9.0):

1. **Huertas visitadas**: qué huertas se revisaron y cuáles se programan.
2. **Programación de cortes**: el corte (lote con folio único), su programación para compartir y sus resultados.
3. **Cuadrillas y fletes**: costos de corte por semana; abrir y cerrar semana.
4. **Facturación**: documentos del productor, convenio de compraventa y programación de pagos.
5. **Operaciones empaque**: clasificación por calidades, proceso y desecho, armado de palets.
6. **Almacén y despacho**: materiales con stock mínimo, acomodo de tarimas en cámara fría, despacho y embarque.
7. **Cierre semanal**: entradas, salidas, inventario y utilidad o pérdida.

Una sola instalación atiende a **varias empresas** (tenants). Cada empresa ve solo sus datos.

**Tipos de usuario**

| Quién | Qué hace en el sistema |
|---|---|
| Superadmin (nosotros, el proveedor) | Da de alta empresas y su primer administrador; puede "entrar" a cualquier empresa para soporte. |
| Administrador de la empresa | Todo dentro de su empresa, incluida la gestión de usuarios y la bitácora. |
| Operador | Captura y consulta la operación (visitas, cortes, resultados, catálogos...). |
| Consulta | Solo lectura (dirección, contador externo, auditor). |

---

## 2. Arranque rápido (desarrollo)

Requisitos: Python 3.11+ (en desarrollo no se necesita Docker ni PostgreSQL; se usa SQLite).

```bash
# 1. Entorno virtual e instalación
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt

# 2. Base de datos y datos de demostración
python manage.py migrate
python manage.py cargar_demo      # --reset para recrear la operación demo

# 3. Levantar el servidor
python manage.py runserver
```

Abrir **http://127.0.0.1:8000** → redirige al login.

**Usuarios demo** (contraseña de todos: `Avocontrol2026!`)

| Email | Rol | Empresa |
|---|---|---|
| `superadmin@avocontrol.mx` | Superadmin | — (elige empresa) |
| `admin@valleuruapan.mx` | Administrador | Aguacates Selectos del Valle de Uruapan |
| `operador@valleuruapan.mx` | Operador | Aguacates Selectos del Valle de Uruapan |
| `consulta@valleuruapan.mx` | Consulta | Aguacates Selectos del Valle de Uruapan |
| `admin@losreyes.mx` | Administrador | Empacadora Los Reyes |

> La segunda empresa (Los Reyes) existe para **comprobar el aislamiento**: entra con cada admin y verás datos distintos.

**Comandos útiles**

| Comando | Para qué |
|---|---|
| `python manage.py test` | Corre las pruebas automáticas |
| `python manage.py createsuperuser` | Crea un superadmin de plataforma |
| `python manage.py makemigrations` / `migrate` | Cambios al modelo de datos |
| `python manage.py cargar_demo --reset` | Reinicia los datos demo |

Panel técnico de Django (solo superadmin): `/django-admin/`.

---

## 3. Arquitectura

### 3.1 Vista general

```
Navegador ──HTTPS──▶ Caddy (TLS, gzip) ──▶ Gunicorn + Django ──▶ PostgreSQL
                                             │
                                             ├─ TenantMiddleware → request.empresa
                                             ├─ Vistas (decoradores de permiso)
                                             ├─ Servicios (cálculos, siempre por empresa)
                                             └─ Plantillas HTML + app.css
```

Es una **aplicación renderizada en servidor** (Django templates). No hay frontend separado: una
sola base de código, un solo despliegue. Para interacciones más ricas (filtros, modales,
recargas parciales) se agregará **HTMX** cuando un módulo lo necesite.

### 3.2 Estructura de carpetas

```
config/
  settings/base.py      Configuración común (lee variables de entorno)
  settings/dev.py       Desarrollo: DEBUG, SQLite
  settings/prod.py      Producción: PostgreSQL obligatorio, cookies seguras, HSTS
  urls.py               Rutas raíz
apps/
  core/                 Empresas (tenants), middleware, permisos, menú, íconos y filtros
    models.py           Empresa, TenantModel, TenantQuerySet.de()
    middleware.py       Resuelve request.empresa
    permisos.py         @requiere_empresa, @requiere_rol, @solo_superadmin
    menu.py             Menú lateral (agregar módulos aquí)
    templatetags/ui.py  {% icon %}, |num, |money, |pct, |iniciales
    views.py            Empresas (superadmin) y página "módulo en construcción"
  accounts/             Usuarios, login, bloqueo por intentos, bitácora
    models.py           Usuario, EventoAcceso, registrar_evento()
    backends.py         Autenticación por email + empresa activa
    seguridad.py        Reglas de bloqueo de login
  campo/                Catálogos y módulos 1-3 (visitas, cortes, cuadrillas y fletes, configuración)
    models.py           Huerta, Corredor, Cuadrilla, Transportista, VisitaHuerta, Corte, SemanaCerrada, ...
    servicios.py        Semanas, costo de cuadrilla, resumen semanal
    catalogos.py        Definición de los catálogos genéricos
  operacion/            Modelos operativos (productores, recepciones, corridas, ...)
    management/commands/cargar_demo.py
  dashboard/            Dashboard ejecutivo
    servicios.py        Cálculo de indicadores (sin HTML)
templates/              HTML (base.html = layout con sidebar)
static/css/app.css      Hoja de estilos única con tokens de diseño
static/js/app.js        Comportamiento mínimo (menú, mostrar contraseña)
docker/                 entrypoint.sh, Caddyfile
docs/                   Esta documentación
```

### 3.3 Flujo de una petición

1. `SessionMiddleware` + `AuthenticationMiddleware` → identifican al usuario.
2. `TenantMiddleware` → pone `request.empresa` (ver §4).
3. Decorador de la vista (`@requiere_empresa` / `@requiere_rol`) → valida acceso.
4. La vista llama a un **servicio** que consulta con `.de(request.empresa)`.
5. Se renderiza la plantilla, que extiende `base.html`.

---

## 4. Multiempresa (tenants)

### 4.1 Modelo elegido: una base de datos, columna `empresa`

Todas las tablas con datos de negocio tienen una columna `empresa_id`. Se eligió sobre "un
esquema por empresa" porque es más simple de migrar, respaldar y reportar. Si un cliente
llegara a exigir aislamiento físico, se puede migrar a `django-tenants` (esquemas de
PostgreSQL) sin cambiar las pantallas.

### 4.2 Cómo se resuelve la empresa activa

| Usuario | `request.empresa` |
|---|---|
| Rol admin / operador / consulta | Siempre **su** empresa. No la puede cambiar. |
| Superadmin | La que eligió en *Empresas → Entrar* (guardada en sesión). Si no ha elegido, se le manda a la lista de empresas. |
| Empresa desactivada | Se cierra la sesión del usuario y ya no puede volver a entrar. |

### 4.3 La regla de oro

> **Todo modelo de negocio hereda de `TenantModel` y se consulta con `.de(request.empresa)`.**
> Nunca `Modelo.objects.all()` en una vista.

```python
from apps.core.models import TenantModel

class Huerta(TenantModel):          # agrega el campo `empresa` automáticamente
    nombre = models.CharField(max_length=120)

# En la vista:
huertas = Huerta.objects.de(request.empresa)
huerta  = get_object_or_404(Huerta.objects.de(request.empresa), pk=pk)   # nunca get(pk=pk) a secas
```

- `.de(None)` devuelve vacío: si algo falla, **falla cerrado** (no muestra datos de nadie).
- Al **crear**, asignar `empresa=request.empresa` en la vista; nunca tomarla del formulario.
- Folios únicos **por empresa**: `UniqueConstraint(fields=["empresa", "folio"])`.

---

## 5. Usuarios, roles y permisos

### 5.1 Modelo `Usuario`

- Inicia sesión con **email** (sin distinguir mayúsculas). No hay "username".
- Pertenece a **una** empresa y tiene **un** rol.
- Restricción en base de datos: *superadmin ⇔ sin empresa*; cualquier otro rol **debe** tener empresa.

### 5.2 Matriz de permisos actual

| Acción | Superadmin | Admin | Operador | Consulta |
|---|:-:|:-:|:-:|:-:|
| Ver dashboard | ✔ (empresa elegida) | ✔ | ✔ | ✔ |
| Ver módulos de operación | ✔ | ✔ | ✔ | ✔ |
| Capturar / editar operación *(próximos módulos)* | ✔ | ✔ | ✔ | — |
| Catálogos, visitas y cortes: capturar / editar | ✔ | ✔ | ✔ | — |
| Configuración (tarifas, semana, folio) | ✔ | ✔ | — | — |
| Cerrar / reabrir semana | ✔ | ✔ | — | — |
| Usuarios de la empresa | ✔ | ✔ | — | — |
| Bitácora de accesos | ✔ | ✔ | — | — |
| Empresas (alta, edición, entrar) | ✔ | — | — | — |

### 5.3 Proceso: dar de alta una empresa nueva

1. El superadmin entra a **Empresas → Nueva empresa**.
2. Captura datos de la empresa + nombre, email y contraseña inicial de su **primer administrador**.
3. Se crean ambos en una sola transacción (si algo falla, no se crea nada).
4. Se le entregan las credenciales al administrador por un medio seguro.
5. El administrador entra y da de alta a su equipo en **Usuarios**.

### 5.4 Proceso: alta de un usuario (lo hace el admin de la empresa)

1. **Usuarios → Nuevo usuario**: nombre, email, rol y contraseña inicial (mín. 10 caracteres, no común, no solo números).
2. El usuario queda ligado automáticamente a la empresa del admin (no se puede elegir otra).
3. El admin solo puede asignar *Administrador, Operador o Consulta* (nunca superadmin).
4. Se registra en la bitácora (`Usuario creado`).

### 5.5 Proceso: baja, cambio de rol, contraseña olvidada

- **Baja**: editar el usuario y desmarcar *Activo*. No se borra (se conserva su historial).
- **Cambio de rol**: editar el usuario. Un admin **no puede** cambiar su propio rol ni desactivarse (evita quedarse sin administradores).
- **Contraseña olvidada**: el admin edita al usuario y escribe una contraseña nueva. Cada usuario puede cambiar la suya en **Mi cuenta** (clic en su email, abajo del menú).
  *(Recuperación por email: pendiente, requiere configurar servidor SMTP.)*

### 5.6 Cómo proteger una vista nueva

```python
from apps.core.permisos import requiere_empresa, requiere_rol
from apps.accounts.models import Usuario

@requiere_empresa                                   # cualquier usuario con empresa
def lista_huertas(request): ...

@requiere_rol(Usuario.Rol.ADMIN, Usuario.Rol.OPERADOR)   # solo quien captura
def nueva_huerta(request): ...
```

En plantillas: `{% if user.puede_editar %}` para mostrar/ocultar botones de captura.

---

## 6. Seguridad del login

| Medida | Detalle |
|---|---|
| Contraseñas | Hash PBKDF2 de Django (nunca se guardan en claro). Mínimo 10 caracteres + validadores. |
| Bloqueo por intentos | 5 fallos en 15 min para un email ⇒ bloqueado 15 min (aun con la contraseña correcta). Por IP: 20 fallos. Configurable con `LOGIN_MAX_INTENTOS` y `LOGIN_VENTANA_MINUTOS`. |
| Mensaje genérico | "Email o contraseña incorrectos" — no revela si el email existe. El tiempo de respuesta es igual exista o no. |
| CSRF | Todos los formularios llevan token. Cerrar sesión solo por POST. |
| Sesión | "Mantener sesión iniciada" = 12 h; sin marcar = expira al cerrar el navegador. Cookie `HttpOnly`, `SameSite=Lax`, y `Secure` en producción. |
| Redirección segura | El parámetro `next` solo acepta rutas del mismo sitio. |
| Bitácora | Cada login, fallo, bloqueo, logout, alta/edición de usuario y entrada de superadmin queda en **Administración → Bitácora de accesos** con fecha, IP y navegador. |
| HTTPS | Caddy obtiene el certificado automáticamente; Django fuerza HTTPS y HSTS en producción. |

---

## 7. Guía de diseño (UI)

El diseño sigue la referencia aprobada del *Dashboard ejecutivo*. **Toda medida y color está en
variables CSS al inicio de `static/css/app.css`**; no escribir colores sueltos.

### 7.1 Colores

| Token | Valor | Uso |
|---|---|---|
| `--green-950` | `#11281a` | Fondo del menú lateral y panel del login |
| `--green-800` | `#1c4229` | Ítem activo del menú |
| `--green-700` | `#1f5a34` | Primario: botones, barras, tarjeta destacada |
| `--lime` | `#d6ea8a` | Acento de marca (logo) |
| `--bg` | `#f7f6f1` | Fondo de página (crema) |
| `--surface` | `#ffffff` | Tarjetas |
| `--c-fruta` / `--c-cuadrilla` / `--c-flete` | verde / verde claro / ámbar | Distribución del costo (siempre en ese orden) |
| `--warn` / `--crit` / `--ok` | ámbar / rojo / verde | Estados y etiquetas de alertas |

### 7.2 Tipografía

- **Manrope** para texto. **JetBrains Mono** para **todas las cifras** (kg, $, %, folios, RFC) con números tabulares, para que alineen.
- Títulos de tarjeta en MAYÚSCULAS, 14.5px, peso 700.

### 7.3 Componentes disponibles

| Componente | Clase / uso |
|---|---|
| Tarjeta | `.card`, título `.card-title` |
| KPI | `.card.kpi` (+ `.kpi--primary` destacada, `.kpi--warn` con pendiente) |
| Tabla | `.table-wrap > table.table`, columnas numéricas `.num` |
| Etiqueta | `.tag.tag--ok / --warn / --crit / --info / --muted` |
| Botón | `.btn.btn-primary`, `.btn.btn-ghost`, tamaño `.btn-sm` |
| Formulario | `.card.form-card > .form-grid`, campos con `{% include "partials/field.html" with f=form.campo %}` |
| Ícono | `{% icon "nombre" %}` (lista en `apps/core/templatetags/ui.py`) |
| Números | `{{ v\|num }}` → 29,690.00 · `{{ v\|money }}` → $329,325.40 · `{{ v\|pct }}` → 77.10% |

### 7.4 Responsivo (celular, tablet, laptop y computadora)

| Ancho | Dispositivo típico | Comportamiento |
|---|---|---|
| ≥ 1700 px | Monitor grande | Contenido hasta 1560 px de ancho, centrado a la izquierda. |
| 1181 – 1699 px | Computadora | Menú lateral completo, tablas normales. |
| 901 – 1280 px | Laptop chica / tablet horizontal | Menú lateral más angosto (244 px). |
| 761 – 1180 px | Tablet / laptop chica | **Tablas → tarjetas** con los datos en 2 columnas. |
| ≤ 900 px | Tablet vertical y celular | Menú **deslizable** (botón de arriba a la izquierda); logo en la barra superior; botón Guardar fijo al pie del formulario; login sin panel verde; formularios en una columna. |
| ≤ 760 px | Celular | **Tablas → tarjetas** de una columna (cada dato con su etiqueta); botones a lo ancho; pestañas deslizables. |
| ≤ 520 px | Celular chico | Indicadores en una columna, márgenes reducidos, campos con letra de 16 px (evita el zoom automático del iPhone). |

- **Tablas responsivas automáticas**: `static/js/app.js` copia el título de cada columna a sus celdas (`data-label`) y el CSS
  las muestra como tarjetas. Cualquier tabla nueva con `class="table"` lo hereda sin hacer nada; para excluir una, agregar `no-rt`.
- En computadora el menú se puede **colapsar** a solo íconos (se recuerda por navegador).
- **Caché del navegador**: el CSS y el JS se cargan con `{% static_v "..." %}`, que agrega la fecha del archivo a la URL;
  así los cambios de diseño se ven sin tener que borrar la caché.

---

## 8. Dashboard: cómo se calcula cada número

Código: `apps/dashboard/servicios.py → indicadores(empresa, fecha)`. Todo se calcula **por semana** (según el día de inicio de
Configuración) y solo con los cortes de la empresa activa. Con las flechas se cambia de semana.

| Elemento | Cálculo |
|---|---|
| **Flujo del proceso** (franja superior) | Accesos directos a los módulos 1-7 con su dato principal: visitas por decidir, cortes programados en la semana, costo de cuadrillas + fletes. Los módulos aún no construidos aparecen en gris. |
| **Kg netos cortados** | Σ kg netos de los cortes **Cortados** con fecha en la semana. Incluye # cortes, # cajas y variación % contra la semana anterior. |
| **Costo de fruta** | Σ (kg netos × precio por kg) de esos cortes. *Precio promedio* = costo de fruta ÷ kg. |
| **Cuadrillas + fletes** | Σ costo de cuadrilla + Σ costo de flete. *Por kg cortado* = ese total ÷ kg. |
| **Cortes programados** | Cortes en estado Programado con fecha en la semana (aún sin resultados) + visitas pendientes de decidir. |
| **Kg cortados por día** | Kg netos por día de la semana; el día de hoy va resaltado. El eje se redondea a pasos de 1, 2, 2.5 o 5 × 10ⁿ. |
| **Distribución del costo** | Fruta, cuadrillas y fletes como % del costo total de la semana. |
| **Próximos cortes** | Los siguientes 6 cortes programados desde hoy, con cuadrilla y chofer. |
| **Semana** (barra superior) | Semana en curso y si está abierta o cerrada; lleva a Cuadrillas y fletes. |

### 8.1 Alertas de control

| Alerta | Se dispara cuando | Gravedad |
|---|---|---|
| Corte sin resultados | Un corte programado ya pasó su fecha y no tiene resultados | Roja |
| Visita sin decidir | Una visita lleva 3 días o más como pendiente | Ámbar |
| Bajo mínimo por día | Corte de la semana pagado por día con menos kg que el mínimo configurado | Ámbar |
| Costo manual | Corte de la semana con costo de cuadrilla capturado a mano | Ámbar |
| Semana sin cerrar | La semana anterior tiene cortes y no se ha cerrado | Ámbar |

Cuando existan los módulos 4-7 se agregarán sus indicadores (documentos pendientes, inventario, ventas, utilidad).

---

## 9. Módulos

Estado: ✅ terminado · 🚧 en construcción · ⏳ pendiente

### 9.0 Flujo general del proceso (según el diagrama del cliente)

```
INICIO → 1. Huerta visitada ──¿se programa?── NO → queda «No se programa»
                 │ SÍ
         2. Programación de corte (fase 1) ── folio del LOTE ── compartir imagen (WhatsApp)
                 │
         2. Resultados del corte (fase 2): kg netos, cajas, precio, cuadrilla, flete
                 ├──► 3. Cuadrillas y fletes (costos por semana, abrir/cerrar semana)
                 ├──► 4. Facturación (documentos del productor → revisión → programación de pago)
                 └──► 5. Clasificación (corrida por calidades A y B + proceso y desecho)
                          ├─ calidades → armado de palets → cámara fría → 6. embarque (tráiler de 26 palets)
                          └─ proceso y desecho → 6. venta por nota
                                                            ▼
                                             7. CIERRE SEMANAL (entradas, salidas, inventario, utilidad)
```

**El lote (folio del corte) es el eje de todo el sistema**: cada módulo posterior trabaja sobre él.

| # | Módulo | Estado | Sección |
|---|---|---|---|
| — | Login, empresas, usuarios, bitácora | ✅ | §5, §6 |
| — | Dashboard (por semana, con datos de cortes) | ✅ | §8 |
| — | Catálogos: productores, huertas, corredores, cuadrillas, transportistas | ✅ | §9.1 |
| 1 | Huertas visitadas | ✅ | §9.2 |
| 2 | Programación de cortes (fase 1 y 2) | ✅ | §9.3 |
| 3 | Cuadrillas y fletes | ✅ | §9.4 |
| — | Configuración (tarifas, semana, folio) | ✅ | §9.5 |
| 4 | Facturación | ⏳ | — |
| 5 | Clasificación (corridas) y armado de palets | ⏳ | — |
| 6 | Materiales, cámara fría, embarques y ventas | ⏳ | — |
| 7 | Cierre semanal | ⏳ | — |
| — | Catálogo de clientes | ⏳ | — |

### 9.0.1 Supuestos pendientes de confirmar con el cliente

Se avanzó con estos supuestos. **Todos se pueden cambiar sin rehacer código** (son configuración o datos editables):

| # | Tema | Supuesto actual | Dónde se cambia |
|---|---|---|---|
| S1 | Folio | Nace al **programar** el corte: `C-AAAA-0001`, consecutivo por empresa y año; un folio cancelado no se reutiliza. | Configuración → prefijo |
| S2 | Cuadrilla por caja | $22 × caja + $2,500 de vehículo | Configuración |
| S3 | Cuadrilla por kilo | $1.40 × kg + **$0** de vehículo (¿lleva vehículo?) | Configuración |
| S4 | Cuadrilla por día | $500 + $2,500 de vehículo, **monto fijo por cuadrilla**. Si se cortan menos de 4,200 kg solo se avisa, no se cambia el monto. (¿Los $500 son por persona?) | Configuración |
| S5 | Costo de cuadrilla | El sistema lo sugiere; el usuario puede escribir otro monto y queda marcado como **manual**. | — |
| S6 | Flete | Monto capturado a mano por corte (¿fijo por viaje, por km o por kg?). | — |
| S7 | Precio de la fruta | Precio por kg acordado al corte. Importe de fruta = kg netos × precio. (¿Se paga con este precio o con el «precio a la banda» de la clasificación?) | — |
| S8 | Semana | Lunes a domingo. | Configuración |
| S9 | Cerrar semana | Lo hace solo el **administrador**. Bloquea editar/cancelar cortes de esa semana y programar cortes en ella. El administrador puede reabrirla. | — |
| S10 | ¿Quién paga cuadrilla y flete? | El empaque (no se descuenta al productor). | Pendiente para Facturación/Liquidación |

### 9.1 Catálogos

**Objetivo:** datos que se reutilizan en todos los módulos, para no volver a escribirlos.
**Quién lo usa:** Administrador y Operador capturan; Consulta solo ve. **Ruta:** `/catalogos/<catálogo>/` · **App:** `apps/campo` (`catalogos.py`)

| Catálogo | Campos | Notas |
|---|---|---|
| Productores | nombre, RFC, teléfono, activo | |
| Huertas | nombre, productor, domicilio, municipio, ubicación (liga de mapa), registro SENASICA, hectáreas, activo | Cada huerta pertenece a un productor. El registro SENASICA es obligatorio para exportar a EE. UU. |
| Corredores | nombre, teléfono, activo | |
| Cuadrillas | nombre, jefe de cuadrilla, teléfono, activo | El teléfono sale en la imagen de programación. |
| Transportistas | chofer, camión/placas, teléfono, activo | |

- No se borran registros: se marcan **inactivos** (dejan de aparecer en las listas para elegir, pero se conservan en los cortes viejos).
- Agregar un catálogo nuevo = una entrada en `CATALOGOS` (`apps/campo/catalogos.py`) + una línea en el menú.

### 9.2 Módulo 1 — Huertas visitadas

**Objetivo:** registrar las huertas que se revisan y decidir si se programa corte.
**Ruta:** `/campo/visitas/` · **Modelo:** `VisitaHuerta`

**Proceso**
1. **Registrar visita**: fecha, huerta (del catálogo; el domicilio sale de la huerta), responsable de la visita, toneladas aproximadas, notas.
2. La visita queda **Pendiente**.
3. Decisión «¿se programa?»:
   - **Sí** → botón **Programar corte**: abre la programación con la huerta y ubicación ya llenas. Al guardar, la visita pasa a **Programada**.
   - **No** → botón **No se programa**: la visita queda como descartada (se conserva el registro).

### 9.3 Módulo 2 — Programación de cortes (el LOTE)

**Objetivo:** programar el corte, compartirlo con cuadrilla y chofer, y registrar lo que se cortó.
**Ruta:** `/campo/cortes/` · **Modelo:** `Corte` (cada corte es un lote)

**Estados del lote:** `Programado` → `Cortado` (y `Cancelado`). Las siguientes etapas (clasificado, documentado, pagado) se agregan con sus módulos.

**Fase 1 — Programar**
1. **Programar corte** (desde una visita o directo): fecha de corte, huerta, corredor, tipo de corte, ubicación de la huerta, báscula, punto de reunión, cuadrilla, camión/chofer, días de plazo de pago, notas.
   - El **productor** se toma automáticamente de la huerta.
   - Si la ubicación se deja vacía, se usa la de la huerta.
2. Al **Guardar** se genera el **folio único** (S1).
3. En la ficha del corte, botón **Compartir imagen**: genera un PNG de la programación (folio, fecha, huerta, productor, ubicación, báscula, punto de reunión, cuadrilla y chofer con teléfonos).
   En celular abre el menú de compartir (WhatsApp); en computadora lo descarga.
4. **Editar programación** mientras la semana esté abierta. **Cancelar** solo si sigue programado (pide motivo; el folio no se reutiliza).

**Fase 2 — Resultados del corte**
1. Botón **Capturar resultados**: # cajas, kg netos, precio por kg, # nota de báscula, forma de pago de cuadrilla (caja / kilo / día), costo de cuadrilla, costo de flete.
2. Mientras se captura, la pantalla muestra el **costo sugerido de cuadrilla** con la fórmula y el **importe de fruta**.
3. Al guardar, el corte pasa a **Cortado** y sus montos aparecen en el Módulo 3.
4. Se puede **Editar resultados** mientras la semana esté abierta.

**Reglas**
- Folio único por empresa (restricción en base de datos).
- No se puede programar, editar ni cancelar en una semana cerrada.
- Kg netos > 0; ningún monto negativo.
- **Historial de cambios**: cada programación, edición (campo: antes → después), captura de resultados y cancelación queda registrada con usuario y fecha, visible en la ficha del corte.

### 9.4 Módulo 3 — Cuadrillas y fletes

**Objetivo:** ver y controlar el costo de corte por semana.
**Ruta:** `/campo/cuadrillas-fletes/` · **Modelo:** `SemanaCerrada` + datos de `Corte`

**Qué muestra (por semana)**
- Totales: kg netos cortados (y cajas), total de cuadrillas, total de fletes, costo de fruta.
- Detalle por corte: fecha, folio, huerta, cuadrilla (y forma de pago), kg netos, costo cuadrilla (marca **M** si fue manual), chofer, costo flete, total.
- Subtotales **por cuadrilla** y **por transportista** (lo que hay que pagarle a cada uno).
- Aviso de cortes programados de la semana que aún no tienen resultados.

**Proceso**
1. Navegar entre semanas con las flechas o el calendario.
2. Corregir un corte con **Editar** (lleva a los resultados del corte).
3. **Cerrar semana** (administrador): desde ese momento la semana queda bloqueada.
4. **Abrir semana** (administrador): la reabre para correcciones; queda en el historial.
5. **Imprimir**: versión limpia para papel.

> Estos totales alimentarán el Módulo 7 (Cierre semanal).

### 9.5 Configuración

**Ruta:** `/configuracion/` (solo administrador) · **Modelo:** `ConfiguracionCampo` (una por empresa)

Prefijo del folio, día en que inicia la semana y tarifas de cuadrilla (por caja, por kilo, por día y kg mínimos por día).
Un cambio de tarifas aplica a los resultados que se capturen o editen después; los cortes ya guardados conservan su monto.

### Plantilla para documentar un módulo

Copiar al final de esta sección al terminar cada módulo:

```markdown
### 9.x Nombre del módulo

**Objetivo:** qué problema resuelve, en una línea.
**Quién lo usa:** roles que capturan / consultan.
**Ruta:** /modulo/...    **App:** apps/...

**Proceso paso a paso**
1. ...
2. ...

**Datos (modelo)**
| Campo | Tipo | Regla |
|---|---|---|

**Reglas de negocio y validaciones**
- ...

**Impacto en otros módulos / dashboard**
- ...

**Pendientes conocidos**
- ...
```

---

## 10. Despliegue a producción (Docker)

> **Opciones sencillas para pruebas con el cliente:** Render con Blueprint ([DESPLIEGUE_RENDER.md](DESPLIEGUE_RENDER.md)) o Railway ([DESPLIEGUE_RAILWAY.md](DESPLIEGUE_RAILWAY.md)).
> Lo de abajo es para un servidor propio (VPS) con Docker Compose.

### 10.1 Servicios

| Servicio | Imagen | Función |
|---|---|---|
| `db` | postgres:16-alpine | Base de datos (volumen `pgdata`) |
| `web` | Dockerfile del proyecto | Django + Gunicorn (3 workers). Aplica migraciones al arrancar. |
| `caddy` | caddy:2-alpine | HTTPS automático (Let's Encrypt), gzip, cabeceras de seguridad |

### 10.2 Primer despliegue

Requisitos en el servidor: Docker + Docker Compose, un dominio apuntando a la IP del servidor, puertos 80 y 443 abiertos.

```bash
git clone <repo> avocontrol && cd avocontrol
cp .env.example .env
# Editar .env: DOMINIO, DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS,
#              DJANGO_CSRF_TRUSTED_ORIGINS, POSTGRES_PASSWORD
python3 -c "import secrets; print(secrets.token_urlsafe(50))"   # genera DJANGO_SECRET_KEY

docker compose up -d --build
docker compose exec web python manage.py createsuperuser        # superadmin de plataforma
```

Entrar a `https://<dominio>` con el superadmin → **Empresas → Nueva empresa**.

### 10.3 Actualizar a una nueva versión

```bash
git pull
docker compose up -d --build        # reconstruye y aplica migraciones
```

### 10.4 Respaldos (obligatorio)

```bash
# Respaldo diario (programar con cron)
docker compose exec -T db pg_dump -U avocontrol avocontrol | gzip > respaldo_$(date +%F).sql.gz

# Restaurar
gunzip -c respaldo_2026-11-24.sql.gz | docker compose exec -T db psql -U avocontrol avocontrol
```

Guardar los respaldos **fuera** del servidor (S3, Drive, otro equipo).

### 10.5 Desarrollo vs. producción

| | Desarrollo | Producción |
|---|---|---|
| Settings | `config.settings.dev` | `config.settings.prod` |
| Base de datos | SQLite (`db.sqlite3`) | PostgreSQL (obligatorio) |
| DEBUG | Sí | No |
| HTTPS / cookies seguras | No | Sí (Caddy + HSTS) |
| Estáticos | Django | WhiteNoise (comprimidos, con hash) |

---

## 11. Pruebas

```bash
python manage.py test
```

Cubren hoy (40 pruebas):

- Login correcto, email sin mayúsculas, contraseña incorrecta, bloqueo por intentos.
- Usuario inactivo y empresa inactiva (incluida la expulsión de una sesión abierta).
- `next` externo ignorado; logout solo por POST.
- **Aislamiento**: un admin no ve ni edita usuarios de otra empresa (404).
- Un operador no administra usuarios (403); un admin no crea superadmins ni se quita su rol.
- Flujo del superadmin al elegir empresa.
- Dashboard: totales de la semana iguales a la suma de sus cortes, kg por día, alerta de corte vencido, semana sin datos, escala del eje, empresas que no se mezclan y carga para cada rol.
- **Campo**: costo de cuadrilla por caja/kilo/día (y aviso bajo el mínimo), inicio de semana, folio único y consecutivo,
  productor tomado de la huerta, no elegir huertas de otra empresa, no ver cortes ajenos, rol Consulta no programa,
  programar desde visita, costo sugerido vs. manual, semana cerrada bloquea edición, solo admin cierra/reabre semana,
  catálogos aislados por empresa y que todas las pantallas cargan.

**Regla:** cada módulo nuevo agrega al menos una prueba de aislamiento entre empresas.

---

## 12. Convenciones para desarrollar

- **Idioma**: código de negocio, modelos y pantallas en español (`Recepcion`, `kg_netos`); nombres técnicos de Django en inglés.
- **Dinero y kilos**: siempre `DecimalField` (nunca `float`). Kg 2 decimales, MXN/USD 2, tipo de cambio 4.
- **Cálculos** en `servicios.py` de cada app, no en vistas ni plantillas.
- **Multiempresa**: ver la regla de oro (§4.3).
- **Permisos**: toda vista lleva un decorador de `apps/core/permisos.py`.
- **Auditoría**: accesos y usuarios → `registrar_evento(...)`; cambios a registros que afectan pagos → `registrar_cambio(request, obj, accion, form)` (`apps/core/historial.py`).
- **Formularios de negocio**: heredan de `TenantModelForm` (`apps/core/forms.py`): filtra las listas desplegables por empresa y asigna la empresa al guardar.
- **Nuevo módulo**: 1) app o modelos, 2) vistas + plantillas, 3) en `apps/core/menu.py` cambiar `slug` por `url`, 4) pruebas, 5) documentar en §9.

---

## 13. Hoja de ruta

| Etapa | Contenido |
|---|---|
| **0.1** ✅ | Base: login, multiempresa, usuarios y roles, bitácora, dashboard, Docker |
| **0.2** ✅ | Catálogos + Módulo 1 (huertas visitadas), 2 (programación de cortes) y 3 (cuadrillas y fletes) |
| **0.3** ✅ | Limpieza al proceso del cliente + dashboard por semana con datos de cortes |
| 0.4 | Módulo 5 (operaciones empaque: clasificación por calidades A/B + proceso y desecho, precio a la banda, historial por lote) y Módulo 4 (facturación: enlace seguro para el contador, validación de documentos, convenio firmado, programación de pagos) |
| 0.5 | Armado de palets, 6.1 materiales con stock mínimo, 6.2 acomodo de tarimas (arrastrar y soltar), 6.3 despacho y embarque (tráiler de 26 palets) y notas de proceso/desecho |
| 0.6 | Módulo 7 (cierre semanal: entradas, salidas, inventario, utilidad o pérdida) e indicadores de empaque en el dashboard |
| Después | Recuperación de contraseña por email, 2FA, exportar a Excel/PDF |

---

## 14. Glosario

| Término | Significado |
|---|---|
| **Tenant / Empresa** | Cada cliente que usa el ERP; sus datos están aislados. |
| **Lote / corte** | Fruta de una huerta cortada en una fecha. Tiene folio único y es la base de todos los módulos. |
| **Folio** | Identificador único del lote (`C-AAAA-0001`). Nace al programar el corte. |
| **Corredor** | Intermediario que consigue la fruta con el productor. |
| **Cuadrilla** | Grupo de corte; se paga por caja, por kilo o por día. |
| **Flete** | Pago al transportista por llevar la fruta de la huerta al empaque. |
| **Kg netos** | Peso de la fruta en báscula (sin tara). |
| **Semana cerrada** | Semana cuyos cortes ya no se pueden modificar (la cierra el administrador). |
| **Corrida** | Clasificación de un lote en el empaque por calidades (Super extra, Extra, Primera… y su versión «semi»), más proceso y desecho. *(Módulo 5)* |
| **Precio a la banda** | Precio promedio del lote según su clasificación y el precio de cada calidad. *(Módulo 5)* |
| **Proceso / desecho** | Fruta que no va a empaque; se vende aparte por nota. *(Módulos 5 y 6)* |

---

## 15. Bitácora de cambios

| Fecha | Versión | Cambio |
|---|---|---|
| 24/11/2026 | 0.1 | Proyecto Django + Docker. Login con bloqueo, multiempresa, usuarios/roles, bitácora, panel de empresas, dashboard ejecutivo, datos demo, 19 pruebas. |
| 08/12/2026 | 0.2 | Menú reorganizado según el flujo del cliente (módulos 1-7). Catálogos, huertas visitadas, programación de cortes con folio e imagen para compartir, resultados con costo de cuadrilla calculado, cuadrillas y fletes por semana con cierre/reapertura, configuración de tarifas, historial de cambios. 37 pruebas. |
| 08/12/2026 | 0.3 | Se quitó lo que no está en el proceso del cliente: recepciones/corridas por calibre, embarques, liquidaciones, compras/CFDI/IVA, opinión 32-D y tipo de cambio DOF. Menú con los nombres del documento (5. Operaciones empaque, 6.1 Materiales, 6.2 Acomodo de tarimas, 6.3 Despacho y embarque). Dashboard nuevo por semana (flujo del proceso, kg por día, distribución del costo, próximos cortes, alertas del flujo). Barra superior con la semana en curso. Login con el flujo del proceso. 40 pruebas. |
| 08/12/2026 | 0.3.1 | Diseño responsivo para celular, tablet, laptop y computadora: tablas que se vuelven tarjetas, menú deslizable, botones y filtros adaptados; pestañas segmentadas y barra de filtros; versión en la URL del CSS/JS para evitar caché vieja. |
| 08/12/2026 | 0.3.2 | Listo para Railway: Gunicorn usa el puerto `PORT` de la plataforma, se acepta `RAILWAY_PUBLIC_DOMAIN`, el superadmin se crea solo con `DJANGO_SUPERUSER_EMAIL/PASSWORD`. Guía `docs/DESPLIEGUE_RAILWAY.md`. |
| 10/12/2026 | 0.3.3 | Blueprint de Render (`render.yaml`): crea app + PostgreSQL de una vez; se acepta `RENDER_EXTERNAL_HOSTNAME`. Guía `docs/DESPLIEGUE_RENDER.md`. |
