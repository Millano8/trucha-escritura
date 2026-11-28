# TRUCHA · Universo creativo

Landing + campus de alumnos + panel de administración para TRUCHA (talleres de escritura).
FastAPI + SQLAlchemy (SQLite) + plantillas Jinja2. La identidad visual sale de la "Primera Entrega".

## Correr en local

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Abrí http://127.0.0.1:8000

La primera vez se crea `trucha.db` con:
- un usuario admin: **admin@trucha.com / trucha123** (cambialo con las variables de abajo antes del primer arranque),
- los 3 cursos (Grupos anuales, Autoficción, Humor) y los 5 PDFs como "Expedientes".

## Secciones

| URL | Qué es |
|---|---|
| `/` | Landing: hero, cursos, manifiesto, método, expedientes (PDFs), contacto |
| `/cursos/<slug>` | Detalle del curso con el PDF embebido |
| `/login` | Inicio de sesión (alumnos y admins) |
| `/mi-cuenta` | Alumno: sus cursos, estado de sus cuotas, cambio de contraseña |
| `/admin` | Resumen: alumnos, cobrado del mes, cuotas pendientes, generar cuotas |
| `/admin/alumnos` | Alta/edición de alumnos, inscripciones a cursos, pagos por inscripción |
| `/admin/pagos` | Todas las cuotas, filtros por estado/curso/período, check de pagado |
| `/admin/cursos` | ABM de cursos (precio, cupo, color de tarjeta, PDF) |
| `/admin/materiales` | PDFs que aparecen en "Expedientes" |

## Variables de entorno

| Variable | Default | Uso |
|---|---|---|
| `SECRET_KEY` | `cambiame-en-produccion` | Firma la cookie de sesión. **Cambiala en producción.** |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | `admin@trucha.com` / `trucha123` | Admin inicial (sólo si no existe ninguno) |
| `DATABASE_URL` | `sqlite:///./trucha.db` | Cualquier URL de SQLAlchemy (ej. Postgres) |
| `HTTPS_ONLY` | `0` | Ponelo en `1` detrás de HTTPS para cookie segura |

## Notas

- Tipografías: la marca usa Druk Wide / Monument Extended (pagas). En la web se usa **Archivo** expandida
  (Google Fonts) como sustituto; si tienen las licencias web, reemplazar `--f-display` en `app/static/css/style.css`.
- Los PDFs subidos se guardan en `app/static/pdfs/` y las tapas en `app/static/covers/`.
