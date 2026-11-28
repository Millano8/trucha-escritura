from pathlib import Path

from fastapi import Request
from fastapi.templating import Jinja2Templates

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

MESES = ["", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
         "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]


def pop_flashes(request: Request) -> list[dict]:
    return request.session.pop("_flashes", [])


def pesos(value: int | None) -> str:
    if not value:
        return "—"
    return "$ " + f"{value:,}".replace(",", ".")


def periodo(value: str) -> str:
    try:
        y, m = value.split("-")
        return f"{MESES[int(m)]} {y}"
    except (ValueError, IndexError):
        return value


templates.env.globals["pop_flashes"] = pop_flashes
templates.env.filters["pesos"] = pesos
templates.env.filters["periodo"] = periodo
