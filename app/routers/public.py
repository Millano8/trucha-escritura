from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import flash, get_current_user, hash_password, require_user, verify_password
from ..db import get_db
from ..models import Course, Material, User
from ..templating import templates

router = APIRouter()


@router.get("/")
def landing(request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    cursos = db.scalars(select(Course).where(Course.activo.is_(True)).order_by(Course.orden)).all()
    materiales = db.scalars(
        select(Material).where(Material.visible.is_(True)).order_by(Material.orden)
    ).all()
    return templates.TemplateResponse(
        request, "landing.html", {"user": user, "cursos": cursos, "materiales": materiales}
    )


@router.get("/cursos/{slug}")
def curso_detalle(slug: str, request: Request, db: Session = Depends(get_db),
                  user=Depends(get_current_user)):
    curso = db.scalar(select(Course).where(Course.slug == slug, Course.activo.is_(True)))
    if not curso:
        raise HTTPException(404, "Curso no encontrado")
    inscripto = user is not None and any(i.course_id == curso.id for i in user.inscripciones)
    return templates.TemplateResponse(
        request, "curso.html", {"user": user, "curso": curso, "inscripto": inscripto}
    )


@router.get("/login")
def login_form(request: Request, user=Depends(get_current_user)):
    if user:
        return RedirectResponse("/admin" if user.is_admin else "/mi-cuenta", status_code=303)
    return templates.TemplateResponse(request, "login.html", {"user": None})


@router.post("/login")
def login(request: Request, email: str = Form(...), password: str = Form(...),
          db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if not user or not user.activo or not verify_password(password, user.password_hash):
        return templates.TemplateResponse(
            request, "login.html",
            {"user": None, "error": "Email o contraseña incorrectos.", "email": email},
            status_code=401,
        )
    request.session.clear()
    request.session["uid"] = user.id
    return RedirectResponse("/admin" if user.is_admin else "/mi-cuenta", status_code=303)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/", status_code=303)


@router.get("/mi-cuenta")
def mi_cuenta(request: Request, user: User = Depends(require_user)):
    return templates.TemplateResponse(request, "cuenta.html", {"user": user})


@router.post("/mi-cuenta/password")
def cambiar_password(request: Request, actual: str = Form(...), nueva: str = Form(...),
                     user: User = Depends(require_user), db: Session = Depends(get_db)):
    if not verify_password(actual, user.password_hash):
        flash(request, "La contraseña actual no es correcta.", "error")
    elif len(nueva) < 8:
        flash(request, "La nueva contraseña tiene que tener al menos 8 caracteres.", "error")
    else:
        user.password_hash = hash_password(nueva)
        db.commit()
        flash(request, "Contraseña actualizada.")
    return RedirectResponse("/mi-cuenta", status_code=303)
