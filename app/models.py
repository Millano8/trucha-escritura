from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    telefono: Mapped[str] = mapped_column(String(50), default="")
    password_hash: Mapped[str] = mapped_column(String(300))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    notas: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    inscripciones: Mapped[list["Enrollment"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    codigo: Mapped[str] = mapped_column(String(80), default="")  # ej: "OPERATIVO HUMOR"
    titulo: Mapped[str] = mapped_column(String(160))
    bajada: Mapped[str] = mapped_column(String(300), default="")
    descripcion: Mapped[str] = mapped_column(Text, default="")
    modalidad: Mapped[str] = mapped_column(String(120), default="Presencial · CABA")
    cuando: Mapped[str] = mapped_column(String(160), default="")
    precio: Mapped[int] = mapped_column(Integer, default=0)
    cupo: Mapped[int] = mapped_column(Integer, default=0)
    pdf: Mapped[str] = mapped_column(String(200), default="")
    color: Mapped[str] = mapped_column(String(20), default="lima")  # lima | negro | beige | crema
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    orden: Mapped[int] = mapped_column(Integer, default=0)

    inscripciones: Mapped[list["Enrollment"]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )

    @property
    def inscriptos_activos(self) -> int:
        return sum(1 for i in self.inscripciones if i.estado == "activa")


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("user_id", "course_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    estado: Mapped[str] = mapped_column(String(20), default="activa")  # activa | finalizada | baja
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    user: Mapped[User] = relationship(back_populates="inscripciones")
    course: Mapped[Course] = relationship(back_populates="inscripciones")
    pagos: Mapped[list["Payment"]] = relationship(
        back_populates="inscripcion", cascade="all, delete-orphan", order_by="Payment.periodo.desc()"
    )

    @property
    def al_dia(self) -> bool:
        return all(p.pagado for p in self.pagos)


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.id"))
    periodo: Mapped[str] = mapped_column(String(7))  # AAAA-MM
    monto: Mapped[int] = mapped_column(Integer, default=0)
    pagado: Mapped[bool] = mapped_column(Boolean, default=False)
    fecha_pago: Mapped[date | None] = mapped_column(Date, nullable=True)
    metodo: Mapped[str] = mapped_column(String(40), default="")  # transferencia | efectivo | mercadopago
    nota: Mapped[str] = mapped_column(String(300), default="")

    inscripcion: Mapped[Enrollment] = relationship(back_populates="pagos")


class Material(Base):
    """Piezas / expedientes en PDF visibles en la landing."""

    __tablename__ = "materials"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo: Mapped[str] = mapped_column(String(160))
    descripcion: Mapped[str] = mapped_column(String(400), default="")
    pdf: Mapped[str] = mapped_column(String(200))
    cover: Mapped[str] = mapped_column(String(200), default="")
    visible: Mapped[bool] = mapped_column(Boolean, default=True)
    orden: Mapped[int] = mapped_column(Integer, default=0)
