# Panel de Administración y Monitoreo de SQL Server

> Sistema web integral para el monitoreo de rendimiento, gestión de almacenamiento, respaldos, auditoría y control de acceso en instancias de SQL Server.

---

### Información General del Proyecto

| Recurso | Detalle / Enlace |
| :--- | :--- |
| **Institución** | Instituto Tecnológico de Tijuana (ITT) |
| **Carrera** | Ingeniería en Sistemas Computacionales |
| **Repositorio Oficial** | [Proyecto-ADB-2026](https://github.com/arce-miguel/Proyecto-ADB-2026) |
| **Video Demostrativo** | [Ver demostración (máx. 5 min)](URL_DEL_VIDEO) |
| **Stack Tecnológico** | Python 3.14 · Django · SQL Server 2025 · Windows Server 2025 |

---

### Equipo de Desarrollo

| Integrante | Rol y Responsabilidades |
| :--- | :--- |
| **[Nombre completo 1]** | Arquitectura del sistema, backend en Django e integración con SQL Server |
| **[Nombre completo 2]** | Diseño de interfaz (UI/UX), vistas del dashboard y pruebas funcionales |
| **[Nombre completo 3]** | Diseño de interfaz (UI/UX), vistas del dashboard y pruebas funcionales |
| **[Nombre completo 4]** | Administración de base de datos, validación de métricas y documentación |

---
Suite web para administrar y monitorear instancias de **Microsoft SQL Server** desde un solo lugar. Se conecta a servidores reales, lee su estado con las vistas de administración dinámica (DMV) y ejecuta operaciones reales de administración: respaldos, restauraciones, snapshots, análisis de consultas, lectura de errores y captura de eventos.

Proyecto integrador de la asignatura **Administración de Bases de Datos**. Toma como referencia funcional la plataforma AI-DBA (webinar de la versión 2.1); el diseño, la paleta, la navegación y las reglas de negocio son propios.

> **Entorno de desarrollo y pruebas:** Ubuntu 26.04 LTS (aplicación Django) · SQL Server 2025 Developer sobre Windows Server 2025 en una máquina virtual de VirtualBox.

## Contenido

1. [Qué hace](#1-qué-hace)
2. [Tecnologías y justificación](#2-tecnologías-y-justificación)
3. [Arquitectura](#3-arquitectura)
4. [Requisitos](#4-requisitos)
5. [Preparar SQL Server](#5-preparar-sql-server)
6. [Instalación del proyecto](#6-instalación-del-proyecto)
7. [Configuración](#7-configuración)
8. [Ejecución](#8-ejecución)
9. [Primer uso](#9-primer-uso)
10. [Roles y seguridad](#10-roles-y-seguridad)
11. [Estructura del repositorio](#11-estructura-del-repositorio)
12. [Rutas principales](#12-rutas-principales)
13. [Pruebas](#13-pruebas)
14. [Solución de problemas](#14-solución-de-problemas)
15. [Limitaciones conocidas](#15-limitaciones-conocidas)
16. [Referencias](#16-Referencias)

---

## 1. Qué hace

| Unidad | Módulo del menú | Funcionalidad implementada |
|---|---|---|
| 1. Perspectiva del DBA | **Inicio** y **Servidores** (Overview) | Accesos rápidos, instancias registradas, páginas recientes y favoritos. Vista general por instancia: alias, instancia, SO, motor, versión, edición, IP, host, procesador, memoria, almacenamiento, hora de arranque, último latido y estado del monitoreo (activo o en pausa). **Health Score** calculado con fórmula propia. **Etiquetas** configurables por servidor. |
| 2. Arquitectura e instalación | **Inicio de sesión** y **Enrolar servidor** | Login con usuario o correo, recuperación de contraseña y registro, con validación de campos. Listado de instancias enroladas (alias, versión, edición, número de bases, salud y último chequeo). Formulario de alta con prueba de conexión real. Edición y baja de instancias. |
| 3. Espacio en disco | **Bases de datos** y **Planeación de capacidad** | Bases por instancia con modelo de recuperación, estado, tamaño, memoria, CPU y latencia de E/S (IO stall). Copiar, generar snapshot, mover archivos de datos y log, y excluir del monitoreo. Comparativo de procesador, memoria y almacenamiento (disponible, utilizado y «lo ideal a tener») con semáforo y proyección de crecimiento. |
| 4. Operación y mantenimiento | **Consultas optimizadas** | Consultas y objetos analizados con identificador, base, % de mejora estimado y fecha, mediante reglas heurísticas propias. |
| 5. Seguridad | **Respaldo y recuperación** | Pestañas Activas, Historial e Insight. Respaldo completo, diferencial y de log, con compresión, solo copia y cifrado. Restauración y limpieza de respaldos antiguos con bitácora detallada. |
| 6. Monitoreo y auditoría | **Alertas**, **Errores severos**, **Análisis de trazas**, **Control de acceso** | Alertas con reglas propias, errores leídos del log del servidor con búsqueda y filtro, captura de eventos con correlación a objetos, contador de notificaciones, gráficas de CPU y de espacio (datos contra log). Usuarios con rol y expiración, acceso por instancia, bitácora de actividad y panel resumen. |
| Módulos adicionales | **Configuración**, **Recomendaciones**, **Desempeño**, **Clasificación de datos**, **Advertencias y predicciones** | Umbrales de alertas por instancia, recomendaciones con reglas propias, consultas con más CPU y lecturas y esperas principales, clasificación nativa de columnas sensibles y predicciones lineales. |

### Fórmulas y reglas propias

- **Health Score** = 100 − penalizaciones: alertas activas (−10 cada una, máximo −30), CPU (−5 por encima de 60 %, −15 por encima de 80 %), espacio libre del volumen más lleno (−12 por debajo de 20 %, −25 por debajo de 10 %) y errores severos de las últimas 24 horas (−3 cada uno, máximo −15). Semáforo: verde desde 85, amarillo desde 65.
- **Planeación de capacidad:** la capacidad ideal es la que mantiene el uso por debajo de 70 %. Semáforo de uso: verde hasta 70 %, amarillo hasta 85 %, rojo por encima. La latencia se compara contra su valor ideal (CPU 10 ms, memoria 2 ms, disco 20 ms) y se toma el riesgo más alto.
- **Proyección de crecimiento:** tendencia lineal (mínimos cuadrados) sobre los últimos 12 meses de uso, proyectada 6 meses. Semáforo: verde con más de 12 meses para llenarse, amarillo entre 6 y 12, rojo con menos de 6.
- **Mejora estimada de consultas:** índices faltantes (el porcentaje lo estima el optimizador de SQL Server), `SELECT *` (+20 %), más de 1 000 o 10 000 lecturas lógicas promedio por ejecución (+15 % o +30 %) y estadísticas con más de 20 % de cambios sin actualizar.
- **Alertas** (umbrales por defecto, ajustables en Configuración): volumen de disco 70 % (advertencia) y 85 % (crítica), procesador 90 %, memoria 95 %, servidor sin respuesta, más de 7 días sin respaldo, errores severos en 24 horas y saturación del almacenamiento prevista en menos de 12 meses.

---

## 2. Tecnologías y justificación

| Componente | Tecnología | Por qué |
|---|---|---|
| Lenguaje y framework | **Python 3 + Django** | Es el lenguaje que domina el equipo; Django aporta autenticación, ORM, migraciones, plantillas y protección CSRF ya probadas, lo que permite concentrar el esfuerzo en la administración de bases de datos. |
| Acceso a SQL Server | **pyodbc + Microsoft ODBC Driver 18** | Es el driver oficial de Microsoft; permite ejecutar consultas de catálogo y comandos (`BACKUP`, `RESTORE`, `CREATE DATABASE ... AS SNAPSHOT`, Extended Events) directamente, sin capa de abstracción que los oculte. |
| Metadatos del sistema | **SQLite** (incluido en Django) | Guarda usuarios, instancias, histórico, alertas y bitácoras. Es suficiente para el laboratorio y no requiere instalar otro servidor; cambiar a otro motor solo implica ajustar `DATABASES` en la configuración. |
| Interfaz | **HTML, CSS y JavaScript sin frameworks** | Interfaz ligera con diseño propio (tema oscuro y claro), separada en `templates/` y `static/`, que consume una API JSON de Django. |
| Contraseñas de usuarios | **Argon2** (`argon2-cffi`) | Hash recomendado actualmente; el PDF prohíbe guardar contraseñas en texto plano. |
| Contraseñas de las instancias | **Fernet** (`cryptography`) | Cifrado simétrico: la contraseña de cada servidor enrolado nunca se guarda en claro. |

---

## 3. Arquitectura

```
┌──────────────────────────┐     JSON / HTTP      ┌──────────────────────────────┐
│  Navegador               │ ───────────────────► │  Django (aplicación «project»)│
│  HTML + CSS + JavaScript │ ◄─────────────────── │  vistas · API · seguridad     │
└──────────────────────────┘                      └──────┬───────────────┬────────┘
                                                         │ ORM           │ pyodbc (ODBC 18)
                                                         ▼               ▼
                                              ┌────────────────┐   ┌─────────────────────┐
                                              │ SQLite         │   │ SQL Server (1..n)   │
                                              │ metadatos      │   │ instancias enroladas │
                                              └────────────────┘   └─────────────────────┘
        ▲
        │  python manage.py collect_all --cada 60   (recolector periódico: métricas, alertas, errores)
```

La capa de servicios (`project/services/`) concentra todo el acceso a SQL Server; las vistas solo validan, autorizan y serializan.

### Modelo de datos (metadatos)

| Tabla (modelo) | Contenido |
|---|---|
| `User` y `UserProfile` | Usuarios de la plataforma, rol (administrador o usuario), fecha de expiración y marca de contraseña temporal. |
| `Instance` | Instancias enroladas: conexión, credenciales cifradas, etiquetas, umbrales y última lectura del servidor. |
| `InstanceAccess` | Instancias que puede consultar cada usuario. |
| `Metric` y `StorageSnapshot` | Histórico de CPU y de almacenamiento (alimentan las gráficas y la proyección). |
| `DbSetting` | Bases excluidas del monitoreo. |
| `Operation` | Bitácora de operaciones de almacenamiento y de respaldo, restauración y limpieza. |
| `QueryAnalysis` | Hallazgos del análisis de consultas. |
| `Alert` y `ErrorEvent` | Alertas generadas y errores leídos del log del servidor. |
| `TraceEvent` | Eventos capturados con Extended Events y sus objetos involucrados. |
| `ActivityLog` | Bitácora de actividad: sesiones, configuración, operaciones críticas y usuarios. |

---

## 4. Requisitos

**Equipo donde corre la aplicación**

- Linux (probado en Ubuntu 26.04 LTS), Python 3.10 o superior (se recomienda 3.12 o superior) y `git`.
- Microsoft **ODBC Driver 18 for SQL Server**.
- Conexión de red al servidor SQL (puerto TCP 1433 por defecto).

**Servidor SQL Server**

- SQL Server 2019 o posterior (probado con **SQL Server 2025 Developer**). La clasificación de datos nativa requiere 2019 o posterior, y las snapshots requieren edición Developer o Enterprise.
- Un login con permisos de administración (ver [sección 5](#5-preparar-sql-server)).

---

## 5. Preparar SQL Server

Pasos para una máquina virtual de VirtualBox con Windows Server; en un servidor físico o en la nube solo cambia la parte de red.

**1. Red de la máquina virtual.** Con la VM apagada: Configuración → Red → Adaptador 1 → *Adaptador puente*. Anota su IP con `ipconfig`.

**2. Habilitar TCP/IP.** En *SQL Server Configuration Manager* → Configuración de red de SQL Server → Protocolos → habilita **TCP/IP**. En sus propiedades, pestaña *Direcciones IP*, deja el puerto TCP de **IPAll** en `1433` y reinicia el servicio de SQL Server.

**3. Autenticación mixta.** En SSMS: clic derecho en el servidor → Propiedades → Seguridad → *Modo de autenticación de SQL Server y Windows*. Reinicia el servicio.

**4. Firewall.** En PowerShell como administrador:

```powershell
New-NetFirewallRule -DisplayName "SQL Server 1433" -Direction Inbound -Protocol TCP -LocalPort 1433 -Action Allow
```

**5. Carpetas para respaldos, snapshots y movimiento de archivos.** Ajusta las letras de unidad a tus volúmenes. El nombre del servicio se consulta con `Get-Service MSSQL*`.

```powershell
$svc = "NT SERVICE\MSSQLSERVER"
foreach ($p in "G:\SQLBackups","E:\SQLSnapshots","E:\SQLMove","F:\SQLMove") {
  New-Item -ItemType Directory -Path $p -Force | Out-Null
  icacls $p /grant "${svc}:(OI)(CI)M" | Out-Null
}
```

**6. Usuario de la aplicación.** En SSMS:

```sql
CREATE LOGIN dba_monitor WITH PASSWORD = 'CambiaEstaClave#2026', CHECK_POLICY = ON;
ALTER SERVER ROLE sysadmin ADD MEMBER dba_monitor;
```

> **Simplificación de laboratorio.** El rol `sysadmin` cubre todas las operaciones (respaldo, restauración, snapshots, Extended Events, lectura del log). En producción conviene un usuario de mínimo privilegio: `VIEW SERVER STATE`, `VIEW ANY DEFINITION`, `VIEW ANY ERROR LOG`, `ALTER ANY EVENT SESSION`, `CONTROL SERVER` o roles específicos para las operaciones de escritura, y lectura sobre `msdb`.

---

## 6. Instalación del proyecto

```bash
# 1. Obtener el código
git clone <URL-DEL-REPOSITORIO> panel-servidores
cd panel-servidores

# 2. Instalar el driver ODBC de Microsoft (Ubuntu)
curl -sSL -O https://packages.microsoft.com/config/ubuntu/$(grep VERSION_ID /etc/os-release | cut -d '"' -f 2)/packages-microsoft-prod.deb
sudo dpkg -i packages-microsoft-prod.deb
rm packages-microsoft-prod.deb
sudo apt-get update
sudo ACCEPT_EULA=Y apt-get install -y msodbcsql18
sudo apt-get install -y unixodbc-dev python3-dev python3-venv build-essential

# 3. Entorno virtual y dependencias de Python
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Comprueba el driver y la conexión **antes** de arrancar la aplicación:

```bash
odbcinst -q -d      # debe listar [ODBC Driver 18 for SQL Server]
python - <<'EOF'
import pyodbc
cn = pyodbc.connect("DRIVER={ODBC Driver 18 for SQL Server};SERVER=IP_DE_LA_VM,1433;"
                    "UID=dba_monitor;PWD=CambiaEstaClave#2026;Encrypt=yes;TrustServerCertificate=yes", timeout=5)
print(cn.cursor().execute("SELECT @@VERSION").fetchone()[0])
EOF
```

Si imprime la versión de SQL Server, la infraestructura está lista.

---

## 7. Configuración

Agrega o ajusta lo siguiente en `config/settings.py`:

```python
INSTALLED_APPS = [..., 'project']

LANGUAGE_CODE = 'es-mx'
TIME_ZONE = 'America/Tijuana'      # ajústala a tu zona horaria
USE_TZ = True

# Autenticación
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'home'
LOGOUT_REDIRECT_URL = 'login'
AUTHENTICATION_BACKENDS = ['project.backends.EmailOrUsernameBackend']
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.Argon2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
]

# Correo: en desarrollo, el enlace de recuperación de contraseña se imprime en la terminal
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# Carpetas de la máquina del SQL Server (deben existir y el servicio necesita permiso de escritura)
SQLOPS_BACKUP_DIR = r'G:\SQLBackups'
SQLOPS_SNAPSHOT_DIR = r'E:\SQLSnapshots'
SQLOPS_MOVE_DATA_DIR = r'E:\SQLMove'
SQLOPS_MOVE_LOG_DIR = r'F:\SQLMove'
```

Y en `config/urls.py`:

```python
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('project.urls')),
]
```

**Claves y secretos (recomendado)**

- El cifrado de las contraseñas de las instancias se deriva de `SECRET_KEY`. **Si `SECRET_KEY` cambia, las contraseñas guardadas ya no se podrán descifrar.** Para separar ambas cosas, genera una clave propia y guárdala fuera del repositorio:

  ```bash
  python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
  ```

  ```python
  import os
  INSTANCE_ENCRYPTION_KEY = os.environ['INSTANCE_ENCRYPTION_KEY']
  ```

- `SQLOPS_CERT_PASSWORD` (opcional) define la contraseña del certificado con el que se cifran los respaldos; si no se define, se deriva de `SECRET_KEY`.
- Para cualquier uso fuera del laboratorio: `DEBUG = False`, `ALLOWED_HOSTS` explícito y `SECRET_KEY` en una variable de entorno.

---

## 8. Ejecución

```bash
python manage.py makemigrations project
python manage.py migrate
python manage.py make_admin tu_usuario     # tras registrar tu cuenta (ver «Primer uso»)
python manage.py runserver
```

Abre <http://127.0.0.1:8000/>. Si no has iniciado sesión te lleva a `/login/`.

**Recolector periódico.** Es el proceso que mantiene vivos el latido, las gráficas, las alertas y el log de errores. En otra terminal:

```bash
python manage.py collect_all --cada 60       # repite cada 60 segundos
python manage.py collect_all                 # una sola pasada
```

También puede programarse con cron (cada minuto):

```
* * * * * cd /ruta/al/proyecto && venv/bin/python manage.py collect_all
```

**Otros comandos**

| Comando | Para qué sirve |
|---|---|
| `python manage.py make_admin <usuario>` | Asigna el rol de administrador y habilita al usuario. |
| `python manage.py seed_historico <id_instancia> [--crecimiento N]` | Genera 12 meses de histórico de almacenamiento **de demostración** para probar la proyección. No uses estos datos como si fueran reales. |
| `python manage.py createsuperuser` | Opcional: acceso al panel `/admin/` de Django. |

---

## 9. Primer uso

1. Abre `/login/` → **Crear cuenta**. Registra tu usuario (la contraseña pide 8 caracteres, una mayúscula y un número).
2. Ejecuta `python manage.py make_admin tu_usuario` para que tu cuenta sea administradora.
3. Inicia sesión. En **Inicio** presiona **+ Enrolar servidor** y captura: alias, dirección, puerto, plataforma, usuario y contraseña (opciones avanzadas: cifrado de la conexión y confianza del certificado). El sistema prueba la conexión real antes de guardar.
4. Abre la instancia desde la tabla **Servidores enrolados**. Verás los datos reales del servidor.
5. Deja corriendo `collect_all --cada 60` para que se llenen las gráficas y las alertas.
6. En **Control de acceso** crea usuarios, asígnales rol, fecha de expiración y las instancias que podrán consultar.

---

## 10. Roles y seguridad

| Aspecto | Implementación |
|---|---|
| Contraseñas de usuarios | Hash Argon2; nunca en texto plano. Política: 8 caracteres, una mayúscula y un número, más los validadores de Django. |
| Credenciales de instancias | Cifradas con Fernet (AES) en la base de metadatos. |
| Roles | **Administrador:** todo. **Usuario:** solo consulta las instancias asignadas; no ve datos de conexión ni puede modificar. El servidor rechaza con error 403 cualquier acción de modificación de un usuario sin permiso. |
| Vigencia de cuentas | Fecha de expiración comprobada al iniciar sesión y en cada petición. Cuentas deshabilitables. |
| Contraseña temporal | Al crear un usuario o restablecer su contraseña se genera una temporal que se muestra una sola vez; debe cambiarla al entrar. |
| Acceso por instancia | Lista de verificación por usuario. Los administradores acceden a todas. |
| Protección de formularios | Token CSRF en formularios y en la API; los textos que vienen del servidor se escapan antes de mostrarse. |
| Bitácora de actividad | Inicios, cierres e intentos fallidos de sesión, cambios de configuración, operaciones críticas y cambios de usuarios, con usuario, instancia e IP. |
| Protecciones de operación | Confirmación escrita para mover archivos, sobrescribir una restauración y eliminar instancias. No se puede deshabilitar ni eliminar al último administrador. |

---

## 11. Estructura del repositorio

```
panel-servidores/
├── manage.py
├── requirements.txt
├── README.md
├── .gitignore
├── config/                          configuración de Django (settings.py, urls.py)
├── project/                         aplicación principal
│   ├── models.py                    modelos de metadatos
│   ├── views.py                     autenticación, panel y API de instancias
│   ├── views_admin.py               usuarios, bitácora y cambio de contraseña
│   ├── views_config.py              configuración, recomendaciones, desempeño, clasificación, predicciones
│   ├── urls.py
│   ├── ui.py                        serialización de instancias para la interfaz
│   ├── security.py · audit.py · crypto.py · backends.py
│   ├── services/                    todo el acceso a SQL Server
│   │   ├── sqlserver.py             conexión y lectura del estado del servidor
│   │   ├── monitor.py · alerts.py   lecturas, métricas y alertas
│   │   ├── storage_ops.py           copiar, snapshot y mover archivos
│   │   ├── backup_ops.py            respaldo, restauración y limpieza
│   │   ├── analysis.py              consultas optimizadas
│   │   ├── errorlog.py · trace.py   errores del log y Extended Events
│   │   └── recommendations.py · performance.py · classification.py · predictions.py
│   ├── management/commands/         collect_all · seed_historico · make_admin
│   ├── templates/practica/          index.html · login.html · reset.html
│   └── static/practica/
│       ├── css/                     auth.css · dashboard.css
│       └── js/                      auth.js · dashboard.js
└── docs/
    ├── pruebas/                     scripts SQL para generar datos de prueba
    └── capturas/                    capturas de pantalla para el manual de usuario
```

---

## 12. Rutas principales

**Páginas**

| Ruta | Descripción |
|---|---|
| `/` | Panel (requiere sesión) |
| `/login/` · `/registro/` · `/recuperar/` | Inicio de sesión, registro y recuperación de contraseña |
| `/restablecer/<uid>/<token>/` | Nueva contraseña desde el enlace de recuperación |
| `/salir/` | Cerrar sesión (POST) |

**API JSON** (todas requieren sesión; las marcadas con ★ requieren rol administrador)

| Ruta | Método | Descripción |
|---|---|---|
| `/api/instancias/` | GET | Instancias visibles para el usuario |
| `/api/instancias/enrolar/` ★ | POST | Enrolar un servidor (prueba la conexión) |
| `/api/instancias/<id>/refrescar/` | POST | Volver a leer el servidor |
| `/api/instancias/<id>/editar/` ★ · `/umbrales/` ★ · `/eliminar/` ★ | POST | Configuración de la instancia |
| `/api/instancias/<id>/actualizar/` ★ | POST | Etiquetas y estado del monitoreo |
| `/api/instancias/<id>/operaciones/` ★ | POST | Copiar, snapshot, mover archivos, excluir del monitoreo |
| `/api/instancias/<id>/consultas/` · `/consultas/analizar/` | GET · POST | Consultas optimizadas |
| `/api/instancias/<id>/respaldos/` | GET | Activas, historial e Insight |
| `/api/instancias/<id>/respaldos/nuevo/` ★ · `/restaurar/` ★ · `/limpiar/` ★ | POST | Respaldo, restauración y limpieza |
| `/api/instancias/<id>/alertas/` · `/errores/` · `/cpu/` | GET | Alertas, errores del log y serie de CPU |
| `/api/instancias/<id>/trazas/` · `/trazas/accion/` ★ | GET · POST | Análisis de trazas |
| `/api/instancias/<id>/recomendaciones/` · `/desempeno/` · `/clasificacion/` · `/predicciones/` | GET | Módulos de análisis |
| `/api/instancias/<id>/clasificacion/accion/` ★ | POST | Clasificar o quitar la clasificación de una columna |
| `/api/notificaciones/` · `/notificaciones/leer/` | GET · POST | Campana de notificaciones |
| `/api/usuarios/` ★ y rutas `guardar/`, `<id>/habilitar/`, `<id>/restablecer/`, `<id>/eliminar/` ★ | GET · POST | Administración de usuarios |
| `/api/bitacora/` ★ | GET | Bitácora de actividad |
| `/api/cuenta/contrasena/` | POST | Cambio de contraseña propio |

---

## 13. Pruebas

Los scripts de `docs/pruebas/` se ejecutan en SSMS y crean una base de datos propia (`PruebaConsultas`) con datos y actividad para que cada módulo tenga algo real que analizar:

| Script | Genera |
|---|---|
| `01_consultas_y_respaldos.sql` | Base con 200 000 filas, consultas sin índice y con `SELECT *`, estadísticas desactualizadas y movimiento en el log. |
| `02_monitoreo_y_trazas.sql` | Errores severos en el log, consulta lenta, interbloqueo (deadlock) y llenado de disco para la alerta. |
| `03_clasificacion_y_recomendaciones.sql` | Tabla con columnas de nombre sensible y carga para Desempeño. |

**Verificación rápida por módulo**

| Módulo | Cómo comprobarlo |
|---|---|
| Enrolar servidor | Con contraseña incorrecta debe mostrar «Usuario o contraseña incorrectos…»; con la correcta aparece la instancia con la versión real. |
| Latido y disponibilidad | Apagar el servicio de SQL Server y ejecutar `collect_all`: debe aparecer una alerta crítica de «El servidor no responde»; al encenderlo se resuelve sola. |
| Capacidad | Crear una base grande en un volumen y actualizar: el semáforo del volumen cambia a amarillo o rojo. |
| Copiar, snapshot y mover | Operar sobre una base de prueba y revisar la lista de bases y la bitácora de operaciones. |
| Consultas optimizadas | Tras ejecutar `01_consultas_y_respaldos.sql`, «Analizar ahora» debe mostrar índice faltante, `SELECT *` y estadísticas. |
| Respaldo y recuperación | Respaldo completo, diferencial y de log; restaurar con otro nombre; limpiar con 0 días y comprobar que los archivos desaparecen. |
| Errores severos | `RAISERROR('prueba', 17, 1) WITH LOG;` debe aparecer y generar una alerta. |
| Análisis de trazas | Iniciar la captura, ejecutar el error, la consulta lenta y el deadlock del script, y presionar «Leer eventos». |
| Control de acceso | Crear un usuario con rol Usuario, entrar con él y comprobar que solo ve sus instancias y que no ve acciones de modificación. |
| Clasificación de datos | Clasificar una columna sugerida y verificarlo con `SELECT * FROM sys.sensitivity_classifications;`. |
| Contraseñas con hash | `sqlite3 db.sqlite3 "select username, substr(password,1,8) from auth_user;"` debe mostrar `argon2$`. |

---

## 14. Solución de problemas

| Síntoma | Causa probable y solución |
|---|---|
| `Data source name not found` o `IM002` | El driver ODBC no está instalado: repite la instalación de `msodbcsql18` y revisa `odbcinst -q -d`. |
| «No se pudo conectar…» o `Login timeout expired` | IP o puerto incorrectos, TCP/IP apagado en SQL Server o firewall. Comprueba desde Linux con `nc -zv IP 1433`. Si cambió la IP de la máquina virtual, edítala en **Configuración**. |
| `Login failed for user` | Autenticación mixta sin activar o contraseña incorrecta. |
| Error de certificado SSL | Activa «Confiar en el certificado del servidor» en las opciones avanzadas del servidor. |
| «El usuario necesita el permiso VIEW SERVER STATE» | El login no tiene permisos suficientes: ver [sección 5](#5-preparar-sql-server). |
| Las operaciones de respaldo o snapshot fallan por ruta | La carpeta no existe o el servicio de SQL Server no tiene permiso de escritura (paso 5 de la sección 5). |
| Una operación queda «en curso» | Se reinició el servidor web durante el respaldo; se marca como interrumpida pasados 30 minutos. |
| Las gráficas de CPU están vacías | Falta ejecutar `collect_all`. |
| No se puede entrar a «Control de acceso» | Tu usuario no es administrador: ejecuta `python manage.py make_admin tu_usuario`. |
| Las contraseñas de las instancias dejaron de funcionar | Cambió `SECRET_KEY` (o `INSTANCE_ENCRYPTION_KEY`): vuelve a editar cada instancia con su contraseña. |

---

## 15. Limitaciones conocidas

- **Autenticación de Windows, túnel SSH y VPN** aparecen en el formulario de alta como «próximamente»; solo funciona la conexión directa con autenticación de SQL Server.
- **Restauración:** solo respaldos completos. Los diferenciales y de log requieren la cadena completa y no se restauran desde el panel.
- **Limpieza de respaldos:** usa `xp_delete_file`, que elimina de la carpeta los archivos de respaldo anteriores a la fecha de corte, aunque no los haya creado el panel. Si el servidor no lo permite, puede limpiarse solo el registro.
- **Respaldo remoto (ruta UNC):** requiere que el servicio de SQL Server tenga permiso de escritura en el recurso compartido.
- **Captura de trazas:** los eventos viven en la memoria del servidor hasta que se leen con «Leer eventos»; se pierden si se detiene la sesión o se reinicia el servicio. La correlación con objetos busca los nombres en el texto de la consulta y puede fallar con SQL dinámico.
- **Log de errores:** solo se lee el log actual y los últimos 7 días.
- **Proyecciones:** son lineales y no consideran estacionalidad. Necesitan al menos 3 meses de histórico (almacenamiento) o 3 días de lecturas (CPU); el histórico de demostración de `seed_historico` no es real.
- **Alertas y gráficas** solo se actualizan mientras hay lecturas (al actualizar manualmente o con `collect_all` corriendo).
- **Roles:** solo hay dos, y la separación es entre consulta y modificación.
- **Contraseña temporal:** el cambio obligatorio se aplica en la pantalla; una persona técnica podría llamar a la API sin cambiarla.
- **Metadatos en SQLite:** adecuado para el laboratorio; para varios usuarios simultáneos conviene otro motor.
- El usuario `sysadmin` del laboratorio es una simplificación (ver [sección 5](#5-preparar-sql-server)).

---

## 16. Referencias

- AI-DBA for SQL Server. (2024). *Webinar: Plataforma AI-DBA versión 2.1*. YouTube.
- AI-DBA Software Inc. Sitio oficial: <https://www.ai-dba.net>
- Microsoft. *Documentación de SQL Server: vistas de administración dinámica, BACKUP, RESTORE, Extended Events y clasificación de datos confidenciales*. <https://learn.microsoft.com/sql>
- Microsoft. *Microsoft ODBC Driver for SQL Server en Linux*. <https://learn.microsoft.com/sql/connect/odbc/linux-mac/installing-the-microsoft-odbc-driver-for-sql-server>
- Django Software Foundation. *Documentación de Django*. <https://docs.djangoproject.com>
