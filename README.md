
# Panel de Administración y Monitoreo de SQL Server

> Sistema web para la administración, monitoreo y mantenimiento de instancias de Microsoft SQL Server desde una interfaz centralizada.

---

### Información General del Proyecto

| Recurso | Detalle / Enlace |
| :--- | :--- |
| **Institución** | Instituto Tecnológico de Tijuana |
| **Carrera** | Ingeniería en Sistemas Computacionales |
| **Asignatura** | Administración de Bases de Datos |
| **Proyecto** | Panel de Administración y Monitoreo de SQL Server |
| **Repositorio** | [Proyecto-ADB-2026](https://github.com/arce-miguel/Proyecto-ADB-2026) |
| **Video demostrativo** | Pendiente de agregar |

---

### Equipo de Desarrollo

| Integrante | Rol y Responsabilidades |
| :--- | :--- |
| **Arce Benitez Miguel Angel** | Desarrollo e implementación del sistema. |
| **Perez Ramirez Uber Mauricio** | README, manual técnico y diagrama de arquitectura. |
| **Peña Gonzales Isaac Hilario** | Manual de usuario y bitácora de pruebas. |
| **Velazquez Montiel Jose Alberto** | Diagrama entidad-relación y reporte final. |

---

## Contenido

1. [Descripción del proyecto](#1-descripción-del-proyecto)
2. [Objetivo general](#2-objetivo-general)
3. [Funcionalidades principales](#3-funcionalidades-principales)
4. [Tecnologías utilizadas](#4-tecnologías-utilizadas)
5. [Arquitectura del sistema](#5-arquitectura-del-sistema)
6. [Requisitos del sistema](#6-requisitos-del-sistema)
7. [Instalación y ejecución](#7-instalación-y-ejecución)
8. [Seguridad del sistema](#8-seguridad-del-sistema)
9. [Limitaciones](#9-limitaciones)
10. [Documentación del proyecto](#10-documentación-del-proyecto)
11. [Referencias](#11-referencias)

---

## 1. Descripción del proyecto

El proyecto consiste en una aplicación web que permite administrar y monitorear instancias de SQL Server, facilitando la consulta de información, el análisis del rendimiento, la gestión del almacenamiento, la generación de respaldos y el control de acceso de usuarios.

El sistema fue desarrollado como proyecto integrador de la asignatura Administración de Bases de Datos, tomando como referencia funcional la plataforma AI-DBA presentada en el webinar de la versión 2.1.

## 2. Objetivo general

Desarrollar una herramienta web que facilite la administración de bases de datos mediante la centralización de operaciones de monitoreo, mantenimiento, seguridad y análisis del rendimiento de instancias de SQL Server.

## 3. Funcionalidades principales

- Registro y administración de instancias de SQL Server.
- Monitoreo del procesador, memoria y almacenamiento.
- Consulta del estado de las bases de datos.
- Planeación de capacidad y proyección de crecimiento.
- Análisis y optimización de consultas.
- Generación de respaldos completos, diferenciales y de log.
- Restauración de respaldos completos.
- Administración de snapshots.
- Generación de alertas y notificaciones.
- Consulta de errores severos.
- Análisis de trazas mediante Extended Events.
- Clasificación de datos sensibles.
- Administración de usuarios y permisos.
- Registro de actividades y operaciones.
- Recomendaciones de rendimiento.

## 4. Tecnologías utilizadas

| Tecnología | Función |
|---|---|
| Python | Lenguaje de programación del sistema. |
| Django | Framework para el desarrollo de la aplicación web. |
| HTML | Estructura de la interfaz de usuario. |
| CSS | Diseño y presentación visual. |
| JavaScript | Interacción y actualización de información. |
| SQL Server 2025 Developer | Motor de bases de datos administrado. |
| SQLite | Almacenamiento de los datos internos de la aplicación. |
| pyodbc | Comunicación entre Python y SQL Server. |
| Microsoft ODBC Driver 18 | Controlador de conexión con SQL Server. |
| Argon2 | Protección de contraseñas mediante hash. |
| Fernet | Cifrado de credenciales de las instancias. |
| Windows Server 2025 | Sistema operativo del servidor de bases de datos. |
| Ubuntu | Entorno de desarrollo y ejecución de la aplicación. |
| VirtualBox | Virtualización del servidor. |
| GitHub | Control de versiones y almacenamiento del código fuente. |

## 5. Arquitectura del sistema

El sistema se encuentra organizado en tres capas principales:

- **Capa de presentación:** interfaz web desarrollada con HTML, CSS y JavaScript.
- **Capa de aplicación:** desarrollada con Python y Django, encargada de procesar solicitudes, validar permisos y ejecutar las operaciones del sistema.
- **Capa de datos:** integrada por SQLite para los datos internos de la aplicación y SQL Server para las instancias administradas.

La comunicación con SQL Server se realiza mediante pyodbc y Microsoft ODBC Driver 18.

### Diagrama de arquitectura

```text
              ┌──────────────────────────┐
              │         Usuario          │
              └────────────┬─────────────┘
                           │
                           ▼
              ┌──────────────────────────┐
              │      Navegador web       │
              │ HTML + CSS + JavaScript  │
              └────────────┬─────────────┘
                           │
                      HTTP / JSON
                           │
                           ▼
              ┌──────────────────────────┐
              │     Python + Django      │
              │  Vistas, API y seguridad │
              └──────┬────────────┬──────┘
                     │            │
                    ORM           ▼
                     │    ┌──────────────────┐
                     │    │ Capa de servicios│
                     │    └────────┬─────────┘
                     │             │
                     │      pyodbc / ODBC 18
                     ▼             ▼
          ┌──────────────┐  ┌────────────────┐
          │    SQLite    │  │   SQL Server   │
          │  Metadatos   │  │   Instancias   │
          │   Usuarios   │  │  administradas │
          │   Bitácoras  │  │                │
          └──────────────┘  └────────────────┘
```

El sistema cuenta con un recolector periódico encargado de actualizar las métricas de rendimiento, alertas y registros de errores de las instancias administradas.

La capa de servicios centraliza la comunicación con SQL Server, mientras que Django procesa las solicitudes, valida los permisos y proporciona la información a la interfaz web.

## 6. Requisitos del sistema

### Equipo de la aplicación

- Python 3.10 o superior.
- Python 3.12 o superior recomendado.
- Git.
- Django y dependencias del proyecto.
- Microsoft ODBC Driver 18 for SQL Server.
- Navegador web.
- Conexión de red con el servidor de bases de datos.

### Servidor de bases de datos

- SQL Server 2019 o posterior.
- SQL Server 2025 Developer como entorno de referencia.
- Protocolo TCP/IP habilitado.
- Puerto TCP 1433 o el puerto configurado en la instancia.
- Autenticación de SQL Server habilitada.
- Usuario con los permisos necesarios para las operaciones.
- Carpetas configuradas para respaldos y snapshots.

## 7. Instalación y ejecución

Las siguientes instrucciones corresponden al entorno Linux descrito en la documentación original del proyecto.

### 7.1. Clonar el repositorio

```bash
git clone https://github.com/arce-miguel/Proyecto-ADB-2026.git
cd Proyecto-ADB-2026
```

### 7.2. Crear un entorno virtual

```bash
python3 -m venv venv
source venv/bin/activate
```

### 7.3. Instalar las dependencias

Instalar previamente Microsoft ODBC Driver 18 y las dependencias del sistema operativo.

Si el repositorio contiene el archivo requirements.txt, ejecutar:

```bash
pip install -r requirements.txt
```

### 7.4. Configurar la aplicación

Revisar el archivo `config/settings.py` y verificar los siguientes elementos:

- Configuración de Django.
- Zona horaria.
- Autenticación de usuarios.
- Claves de seguridad.
- Rutas de respaldos y snapshots.
- Configuración de la base de datos interna.

### 7.5. Aplicar las migraciones

```bash
python manage.py makemigrations project
python manage.py migrate
```

### 7.6. Ejecutar el servidor web

```bash
python manage.py runserver
```

Abrir la siguiente dirección en el navegador:

http://127.0.0.1:8000/

### 7.7. Configurar el usuario administrador

Registrar una cuenta desde la interfaz de la aplicación y ejecutar:

```bash
python manage.py make_admin nombre_usuario
```

### 7.8. Iniciar el monitoreo periódico

Desde otra terminal, con el entorno virtual activado, ejecutar:

```bash
python manage.py collect_all --cada 60
```

Este comando permite actualizar periódicamente las métricas, alertas y registros de las instancias.

## 8. Seguridad del sistema

El sistema contempla los siguientes mecanismos de seguridad:

- Protección de contraseñas mediante Argon2.
- Cifrado de credenciales mediante Fernet.
- Autenticación de usuarios.
- Control de acceso basado en roles.
- Asignación de instancias por usuario.
- Expiración de cuentas.
- Protección CSRF.
- Registro de actividades.
- Confirmación de operaciones críticas.

### Roles de usuario

| Rol | Permisos |
|---|---|
| Administrador | Administración de instancias, usuarios, configuración y operaciones del sistema. |
| Usuario | Consulta de información de las instancias asignadas. |

Las credenciales y claves de seguridad no deben publicarse en el repositorio.

## 9. Limitaciones

- La conexión utiliza autenticación de SQL Server.
- La autenticación de Windows, SSH y VPN no se encuentran implementadas.
- La restauración desde el panel se limita a respaldos completos.
- Las gráficas y alertas requieren lecturas periódicas.
- Las predicciones utilizan tendencias lineales y requieren datos históricos.
- SQLite se utiliza como base de datos interna para el entorno de laboratorio.
- El uso de permisos administrativos amplios en SQL Server corresponde al entorno de pruebas y no se recomienda para producción.

## 10. Documentación del proyecto

La documentación complementaria del proyecto contempla:

- Manual técnico.
- Manual de usuario con capturas de pantalla.
- Diagrama de arquitectura.
- Diagrama entidad-relación.
- Bitácora de pruebas.
- Reporte final del proyecto.
- Video demostrativo de máximo cinco minutos.

## 11. Referencias

- AI-DBA for SQL Server. (2024). *Webinar: Plataforma AI-DBA versión 2.1*. YouTube.

- AI-DBA Software Inc. *Sitio oficial*. https://www.ai-dba.net

- Microsoft. *Documentación de SQL Server: vistas de administración dinámica, BACKUP, RESTORE, Extended Events y clasificación de datos confidenciales*. https://learn.microsoft.com/sql

- Microsoft. *Microsoft ODBC Driver for SQL Server en Linux*. https://learn.microsoft.com/sql/connect/odbc/linux-mac/installing-the-microsoft-odbc-driver-for-sql-server

- Django Software Foundation. *Documentación de Django*. https://docs.djangoproject.com

- Python Software Foundation. *Documentación de Python*. https://docs.python.org/

---

Proyecto académico desarrollado para la asignatura Administración de Bases de Datos del Instituto Tecnológico de Tijuana.
