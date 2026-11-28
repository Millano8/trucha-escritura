import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from . import models  # noqa: F401  (registra las tablas)
from .db import Base, SessionLocal, engine
from .routers import admin, public
from .seed import seed
from .templating import BASE_DIR, templates


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    yield


app = FastAPI(title="TRUCHA · Universo creativo", lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SECRET_KEY", "cambiame-en-produccion"),
    session_cookie="trucha_session",
    same_site="lax",
    https_only=os.getenv("HTTPS_ONLY", "0") == "1",
    max_age=60 * 60 * 24 * 14,
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
app.include_router(public.router)
app.include_router(admin.router)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    if exc.status_code in (301, 302, 303, 307) and exc.headers:
        from fastapi.responses import RedirectResponse
        return RedirectResponse(exc.headers["Location"], status_code=exc.status_code)
    return templates.TemplateResponse(
        request, "error.html", {"user": None, "code": exc.status_code, "detail": exc.detail},
        status_code=exc.status_code,
    )
