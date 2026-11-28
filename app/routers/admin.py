import secrets
from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import flash, hash_password, require_admin
from ..db import get_db
from ..files import make_cover, save_pdf, slugify
from ..models import Course, Enrollment, Material, Payment, User
from ..templating import templates

router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])

ESTADOS_INSCRIPCION = ["activa", "finalizada", "baja"]
METODOS_PAGO = ["transferencia", "efectivo", "mercadopago", "otro"]


def back(next_url: str | None, default: str) -> RedirectResponse:
    url = next_url if next_url and next_url.startswith("/admin") else default
    return RedirectResponse(url, status_code=303)


def periodo_actual() -> str:
    return date.today().strftime("%Y-%m")


def render(request: Request, name: str, **ctx):
    return templates.TemplateResponse(request, f"admin/{name}", ctx)


def get_or_404(db: Session, model, obj_id: int):
    obj = db.get(model, obj_id)
    if not obj:
        raise HTTPException(404)
    return obj


# ---------------------------------------------------------------- dashboard

@router.get("")
def dashboard(request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    hoy = periodo_actual()
    stats = {
        "alumnos": db.scalar(select(func.count(User.id)).where(User.is_admin.is_(False), User.activo.is_(True))),
        "cursos": db.scalar(select(func.count(Course.id)).where(Course.activo.is_(True))),
        "inscripciones": db.scalar(select(func.count(Enrollment.id)).where(Enrollment.estado == "activa")),
        "pendientes": db.scalar(select(func.count(Payment.id)).where(Payment.pagado.is_(False))),
        "deuda": db.scalar(select(func.coalesce(func.sum(Payment.monto), 0)).where(Payment.pagado.is_(False))),
        "cobrado_mes": db.scalar(
            select(func.coalesce(func.sum(Payment.monto), 0)).where(Payment.pagado.is_(True), Payment.periodo == hoy)
        ),
    }
    pendientes = db.scalars(
        select(Payment).where(Payment.pagado.is_(False)).order_by(Payment.periodo).limit(12)
    ).all()
    cursos = db.scalars(select(Course).order_by(Course.orden)).all()
    return render(request, "dashboard.html", user=admin, stats=stats, pendientes=pendientes,
                  cursos=cursos, periodo_hoy=hoy)


# ---------------------------------------------------------------- alumnos

@router.get("/alumnos")
def alumnos(request: Request, q: str = "", db: Session = Depends(get_db),
            admin: User = Depends(require_admin)):
    stmt = select(User).where(User.is_admin.is_(False)).order_by(User.nombre)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.nombre.ilike(like), User.email.ilike(like)))
    return render(request, "alumnos.html", user=admin, alumnos=db.scalars(stmt).all(), q=q)


@router.get("/alumnos/nuevo")
def alumno_nuevo(request: Request, admin: User = Depends(require_admin)):
    return render(request, "alumno_form.html", user=admin, alumno=None)


@router.post("/alumnos/nuevo")
def alumno_crear(request: Request, nombre: str = Form(...), email: str = Form(...),
                 telefono: str = Form(""), password: str = Form(""), notas: str = Form(""),
                 db: Session = Depends(get_db)):
    generated = not password
    password = password or secrets.token_urlsafe(8)
    alumno = User(nombre=nombre.strip(), email=email.strip().lower(), telefono=telefono.strip(),
                  notas=notas, password_hash=hash_password(password))
    db.add(alumno)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        flash(request, "Ya existe un usuario con ese email.", "error")
        return RedirectResponse("/admin/alumnos/nuevo", status_code=303)
    msg = f"Alumno creado."
    if generated:
        msg += f" Contraseña generada: {password} (compartila con el alumno)."
    flash(request, msg)
    return RedirectResponse(f"/admin/alumnos/{alumno.id}", status_code=303)


@router.get("/alumnos/{alumno_id}")
def alumno_detalle(alumno_id: int, request: Request, db: Session = Depends(get_db),
                   admin: User = Depends(require_admin)):
    alumno = get_or_404(db, User, alumno_id)
    inscriptos = {i.course_id for i in alumno.inscripciones}
    cursos_disponibles = [c for c in db.scalars(select(Course).order_by(Course.orden)) if c.id not in inscriptos]
    return render(request, "alumno_form.html", user=admin, alumno=alumno,
                  cursos_disponibles=cursos_disponibles, estados=ESTADOS_INSCRIPCION,
                  metodos=METODOS_PAGO, periodo_hoy=periodo_actual())


@router.post("/alumnos/{alumno_id}")
def alumno_editar(alumno_id: int, request: Request, nombre: str = Form(...), email: str = Form(...),
                  telefono: str = Form(""), password: str = Form(""), notas: str = Form(""),
                  activo: bool = Form(False), db: Session = Depends(get_db)):
    alumno = get_or_404(db, User, alumno_id)
    alumno.nombre, alumno.email = nombre.strip(), email.strip().lower()
    alumno.telefono, alumno.notas, alumno.activo = telefono.strip(), notas, activo
    if password:
        alumno.password_hash = hash_password(password)
    try:
        db.commit()
        flash(request, "Datos guardados.")
    except IntegrityError:
        db.rollback()
        flash(request, "Ya existe un usuario con ese email.", "error")
    return RedirectResponse(f"/admin/alumnos/{alumno_id}", status_code=303)


@router.post("/alumnos/{alumno_id}/eliminar")
def alumno_eliminar(alumno_id: int, request: Request, db: Session = Depends(get_db)):
    alumno = get_or_404(db, User, alumno_id)
    if alumno.is_admin:
        raise HTTPException(400, "No se puede eliminar un admin desde acá.")
    db.delete(alumno)
    db.commit()
    flash(request, f"Se eliminó a {alumno.nombre}.")
    return RedirectResponse("/admin/alumnos", status_code=303)


# ---------------------------------------------------------------- inscripciones

@router.post("/alumnos/{alumno_id}/inscribir")
def inscribir(alumno_id: int, request: Request, course_id: int = Form(...),
              db: Session = Depends(get_db)):
    get_or_404(db, User, alumno_id)
    get_or_404(db, Course, course_id)
    db.add(Enrollment(user_id=alumno_id, course_id=course_id))
    try:
        db.commit()
        flash(request, "Inscripción creada.")
    except IntegrityError:
        db.rollback()
        flash(request, "El alumno ya está inscripto en ese curso.", "error")
    return RedirectResponse(f"/admin/alumnos/{alumno_id}", status_code=303)


@router.post("/inscripciones/{insc_id}/estado")
def inscripcion_estado(insc_id: int, request: Request, estado: str = Form(...),
                       db: Session = Depends(get_db)):
    insc = get_or_404(db, Enrollment, insc_id)
    if estado not in ESTADOS_INSCRIPCION:
        raise HTTPException(400)
    insc.estado = estado
    db.commit()
    flash(request, "Estado de inscripción actualizado.")
    return RedirectResponse(f"/admin/alumnos/{insc.user_id}", status_code=303)


@router.post("/inscripciones/{insc_id}/eliminar")
def inscripcion_eliminar(insc_id: int, request: Request, db: Session = Depends(get_db)):
    insc = get_or_404(db, Enrollment, insc_id)
    user_id = insc.user_id
    db.delete(insc)
    db.commit()
    flash(request, "Inscripción eliminada (junto con sus pagos).")
    return RedirectResponse(f"/admin/alumnos/{user_id}", status_code=303)


# ---------------------------------------------------------------- pagos

@router.get("/pagos")
def pagos(request: Request, estado: str = "pendiente", curso: int | None = None, periodo: str = "",
          db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    stmt = (select(Payment).join(Payment.inscripcion).join(Enrollment.user)
            .order_by(Payment.periodo.desc(), User.nombre))
    if estado == "pendiente":
        stmt = stmt.where(Payment.pagado.is_(False))
    elif estado == "pagado":
        stmt = stmt.where(Payment.pagado.is_(True))
    if curso:
        stmt = stmt.where(Enrollment.course_id == curso)
    if periodo:
        stmt = stmt.where(Payment.periodo == periodo)
    lista = db.scalars(stmt).all()
    cursos = db.scalars(select(Course).order_by(Course.orden)).all()
    return render(request, "pagos.html", user=admin, pagos=lista, cursos=cursos, estado=estado,
                  curso=curso, periodo=periodo, periodo_hoy=periodo_actual(),
                  total=sum(p.monto for p in lista))


@router.post("/inscripciones/{insc_id}/pagos")
def pago_crear(insc_id: int, request: Request, periodo: str = Form(...), monto: int = Form(0),
               pagado: bool = Form(False), metodo: str = Form(""), nota: str = Form(""),
               db: Session = Depends(get_db)):
    insc = get_or_404(db, Enrollment, insc_id)
    db.add(Payment(enrollment_id=insc.id, periodo=periodo, monto=monto, pagado=pagado,
                   metodo=metodo, nota=nota, fecha_pago=date.today() if pagado else None))
    db.commit()
    flash(request, "Pago registrado.")
    return RedirectResponse(f"/admin/alumnos/{insc.user_id}", status_code=303)


@router.post("/pagos/generar")
def pagos_generar(request: Request, periodo: str = Form(...), course_id: int | None = Form(None),
                  db: Session = Depends(get_db)):
    """Crea un pago pendiente del período para cada inscripción activa que no lo tenga."""
    stmt = select(Enrollment).where(Enrollment.estado == "activa")
    if course_id:
        stmt = stmt.where(Enrollment.course_id == course_id)
    creados = 0
    for insc in db.scalars(stmt):
        if not any(p.periodo == periodo for p in insc.pagos):
            db.add(Payment(enrollment_id=insc.id, periodo=periodo, monto=insc.course.precio))
            creados += 1
    db.commit()
    flash(request, f"Se generaron {creados} cuotas pendientes para {periodo}.")
    return RedirectResponse(f"/admin/pagos?estado=todos&periodo={periodo}", status_code=303)


@router.post("/pagos/{pago_id}/toggle")
def pago_toggle(pago_id: int, request: Request, metodo: str = Form(""), next: str = Form(""),
                db: Session = Depends(get_db)):
    pago = get_or_404(db, Payment, pago_id)
    pago.pagado = not pago.pagado
    pago.fecha_pago = date.today() if pago.pagado else None
    if pago.pagado and metodo:
        pago.metodo = metodo
    db.commit()
    return back(next, "/admin/pagos")


@router.post("/pagos/{pago_id}/eliminar")
def pago_eliminar(pago_id: int, request: Request, next: str = Form(""), db: Session = Depends(get_db)):
    pago = get_or_404(db, Payment, pago_id)
    db.delete(pago)
    db.commit()
    flash(request, "Pago eliminado.")
    return back(next, "/admin/pagos")


# ---------------------------------------------------------------- cursos

@router.get("/cursos")
def cursos(request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    lista = db.scalars(select(Course).order_by(Course.orden)).all()
    return render(request, "cursos.html", user=admin, cursos=lista)


@router.get("/cursos/nuevo")
def curso_nuevo(request: Request, admin: User = Depends(require_admin)):
    return render(request, "curso_form.html", user=admin, curso=None)


async def _guardar_curso(request: Request, curso: Course, db: Session, form_pdf: UploadFile | None,
                         **campos) -> RedirectResponse:
    for k, v in campos.items():
        setattr(curso, k, v)
    curso.slug = slugify(campos.get("slug") or campos["titulo"])
    try:
        pdf = await save_pdf(form_pdf)
    except ValueError as e:
        flash(request, str(e), "error")
        pdf = None
    if pdf:
        curso.pdf = pdf
    if curso.id is None:
        db.add(curso)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        flash(request, "Ya existe un curso con ese slug (URL).", "error")
        return RedirectResponse("/admin/cursos", status_code=303)
    flash(request, "Curso guardado.")
    return RedirectResponse(f"/admin/cursos/{curso.id}", status_code=303)


@router.post("/cursos/nuevo")
async def curso_crear(request: Request, titulo: str = Form(...), slug: str = Form(""),
                      codigo: str = Form(""), bajada: str = Form(""), descripcion: str = Form(""),
                      modalidad: str = Form(""), cuando: str = Form(""), precio: int = Form(0),
                      cupo: int = Form(0), color: str = Form("lima"), orden: int = Form(0),
                      activo: bool = Form(False), pdf: UploadFile | None = File(None),
                      db: Session = Depends(get_db)):
    return await _guardar_curso(request, Course(), db, pdf, titulo=titulo, slug=slug, codigo=codigo,
                                bajada=bajada, descripcion=descripcion, modalidad=modalidad,
                                cuando=cuando, precio=precio, cupo=cupo, color=color, orden=orden,
                                activo=activo)


@router.get("/cursos/{curso_id}")
def curso_detalle(curso_id: int, request: Request, db: Session = Depends(get_db),
                  admin: User = Depends(require_admin)):
    return render(request, "curso_form.html", user=admin, curso=get_or_404(db, Course, curso_id))


@router.post("/cursos/{curso_id}")
async def curso_editar(curso_id: int, request: Request, titulo: str = Form(...), slug: str = Form(""),
                       codigo: str = Form(""), bajada: str = Form(""), descripcion: str = Form(""),
                       modalidad: str = Form(""), cuando: str = Form(""), precio: int = Form(0),
                       cupo: int = Form(0), color: str = Form("lima"), orden: int = Form(0),
                       activo: bool = Form(False), pdf: UploadFile | None = File(None),
                       db: Session = Depends(get_db)):
    curso = get_or_404(db, Course, curso_id)
    return await _guardar_curso(request, curso, db, pdf, titulo=titulo, slug=slug, codigo=codigo,
                                bajada=bajada, descripcion=descripcion, modalidad=modalidad,
                                cuando=cuando, precio=precio, cupo=cupo, color=color, orden=orden,
                                activo=activo)


@router.post("/cursos/{curso_id}/eliminar")
def curso_eliminar(curso_id: int, request: Request, db: Session = Depends(get_db)):
    curso = get_or_404(db, Course, curso_id)
    db.delete(curso)
    db.commit()
    flash(request, f"Curso «{curso.titulo}» eliminado.")
    return RedirectResponse("/admin/cursos", status_code=303)


# ---------------------------------------------------------------- materiales (PDFs de la landing)

@router.get("/materiales")
def materiales(request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    lista = db.scalars(select(Material).order_by(Material.orden)).all()
    return render(request, "materiales.html", user=admin, materiales=lista)


@router.post("/materiales")
async def material_crear(request: Request, titulo: str = Form(...), descripcion: str = Form(""),
                         orden: int = Form(0), pdf: UploadFile = File(...),
                         db: Session = Depends(get_db)):
    try:
        nombre = await save_pdf(pdf)
    except ValueError as e:
        flash(request, str(e), "error")
        return RedirectResponse("/admin/materiales", status_code=303)
    if not nombre:
        flash(request, "Tenés que subir un PDF.", "error")
        return RedirectResponse("/admin/materiales", status_code=303)
    db.add(Material(titulo=titulo, descripcion=descripcion, orden=orden, pdf=nombre,
                    cover=make_cover(nombre)))
    db.commit()
    flash(request, "Material publicado.")
    return RedirectResponse("/admin/materiales", status_code=303)


@router.post("/materiales/{mat_id}")
def material_editar(mat_id: int, request: Request, titulo: str = Form(...), descripcion: str = Form(""),
                    orden: int = Form(0), visible: bool = Form(False), db: Session = Depends(get_db)):
    mat = get_or_404(db, Material, mat_id)
    mat.titulo, mat.descripcion, mat.orden, mat.visible = titulo, descripcion, orden, visible
    db.commit()
    flash(request, "Material actualizado.")
    return RedirectResponse("/admin/materiales", status_code=303)


@router.post("/materiales/{mat_id}/eliminar")
def material_eliminar(mat_id: int, request: Request, db: Session = Depends(get_db)):
    db.delete(get_or_404(db, Material, mat_id))
    db.commit()
    flash(request, "Material eliminado.")
    return RedirectResponse("/admin/materiales", status_code=303)
