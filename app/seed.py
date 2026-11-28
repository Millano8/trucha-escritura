"""Datos iniciales: admin, cursos y materiales tomados de las piezas de TRUCHA."""
import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import hash_password
from .files import PDF_DIR, make_cover
from .models import Course, Material, User

CURSOS = [
    dict(
        slug="grupos-anuales",
        codigo="OPERATIVO ANUAL",
        titulo="Grupos anuales de escritura",
        bajada="Un espacio grupal para escribir todas las semanas. Podés empezar en cualquier momento.",
        descripcion=(
            "El entusiasmo no es un proyecto. Necesitás un plan, un espacio de trabajo que te dé "
            "constancia y otras personas para reflejar, refinar, mejorar y descartar tus ideas.\n\n"
            "Nos reunimos una vez por semana. Escribimos. Leemos en voz alta. Recibimos opiniones "
            "fundadas de los compañeros. Volvemos la semana siguiente.\n\n"
            "No hace falta experiencia previa. Puntos de partida múltiples aceptados."
        ),
        cuando="Semanal · todo el año",
        color="lima",
        pdf="el-entusiasmo-no-es-un-proyecto.pdf",
        orden=1,
    ),
    dict(
        slug="autoficcion",
        codigo="OPERATIVO AUTOFICCIÓN",
        titulo="Autoficción",
        bajada="Taller de cuatro encuentros para escribir ficción autobiográfica.",
        descripcion=(
            "La literatura es la primera inteligencia artificial de la historia: entra en la "
            "conciencia, altera la percepción, moldea la realidad.\n\n"
            "En cuatro encuentros tomamos lo vivido (y lo leído), le buscamos una forma y "
            "generamos algo que antes no existía. Promptear no es escribir."
        ),
        cuando="4 encuentros · septiembre",
        color="negro",
        pdf="la-literatura-como-ia.pdf",
        orden=2,
    ),
    dict(
        slug="taller-de-humor",
        codigo="OPERATIVO HUMOR",
        titulo="Seminario de escritura de humor",
        bajada="Taller de escritura de humor. Cuatro encuentros. Último llamado.",
        descripcion=(
            "Personas que te podés encontrar en un taller de escritura de humor: la que nunca "
            "entiende de qué carajo te reís, el que encontró un personaje que funciona y va a "
            "robar con eso de por vida.\n\n"
            "Cuatro encuentros para trabajar el chiste, el personaje y el ritmo en la escritura."
        ),
        cuando="4 encuentros · agosto",
        color="beige",
        pdf="seminario-de-humor.pdf",
        orden=3,
    ),
]

MATERIALES = [
    dict(titulo="Centro de contrainteligencia literaria",
         descripcion="Asunto: reclutamiento activo. Orden de difusión.",
         pdf="contrainteligencia.pdf", orden=1),
    dict(titulo="El entusiasmo no es un proyecto",
         descripcion="Sobre las ganas, el buen gusto y la necesidad de un plan.",
         pdf="el-entusiasmo-no-es-un-proyecto.pdf", orden=2),
    dict(titulo="La literatura como IA",
         descripcion="La literatura es la primera inteligencia artificial de la historia.",
         pdf="la-literatura-como-ia.pdf", orden=3),
    dict(titulo="Seminario de humor",
         descripcion="Personas que te podés encontrar en un taller de escritura de humor.",
         pdf="seminario-de-humor.pdf", orden=4),
    dict(titulo="Posters",
         descripcion="Antes de que se termine el mundo.",
         pdf="trucha-posters.pdf", orden=5),
]


def seed(db: Session) -> None:
    admin_email = os.getenv("ADMIN_EMAIL", "admin@trucha.com").lower()
    if not db.scalar(select(User).where(User.is_admin.is_(True))):
        db.add(User(
            nombre="Admin TRUCHA",
            email=admin_email,
            password_hash=hash_password(os.getenv("ADMIN_PASSWORD", "trucha123")),
            is_admin=True,
        ))

    if not db.scalar(select(Course).limit(1)):
        for data in CURSOS:
            db.add(Course(**data))

    if not db.scalar(select(Material).limit(1)):
        for data in MATERIALES:
            if (PDF_DIR / data["pdf"]).exists():
                db.add(Material(**data, cover=make_cover(data["pdf"])))

    db.commit()
