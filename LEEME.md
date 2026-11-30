# Fases 1 a 3: login real, enrolamiento y conexión a SQL Server

## 1. Copiar archivos a tu proyecto (haz copia de seguridad antes)

| De este paquete | A tu proyecto |
|---|---|
| `project/models.py`, `views.py`, `urls.py`, `ui.py`, `crypto.py`, `backends.py` | `project/` (reemplaza `models.py`, `views.py`, `urls.py`) |
| `project/services/` | `project/services/` |
| `project/management/` | `project/management/` |
| `project/templates/practica/index.html`, `login.html`, `reset.html` | `project/templates/practica/` (reemplaza los dos primeros) |
| `project/static/practica/css/auth.css`, `dashboard.css` | `project/static/practica/css/` |
| `project/static/practica/js/auth.js`, `dashboard.js` | `project/static/practica/js/` |
| `config/settings_agregar.py` | **No se copia**: son líneas para agregar a `config/settings.py` |
| `config/urls_ejemplo.py` | **No se copia**: muestra cómo debe quedar `config/urls.py` |

## 2. Dependencias

    pip install cryptography argon2-cffi

## 3. Migraciones y arranque

    python manage.py makemigrations project
    python manage.py migrate
    python manage.py runserver

Abre http://127.0.0.1:8000/ (te manda a /login/).

## 4. Datos de demostración para la proyección (opcional)

Después de enrolar una instancia (su id aparece en el admin o con `python manage.py shell`):

    python manage.py seed_historico 1

Genera 12 meses de histórico **de demostración**. Debe declararse como tal en el reporte.
