from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import FRONTEND_DIR
from backend.database import init_db
from backend.routes import admin, auth, contenidos, cursos, docentes, ejercicios, estudiantes, plataforma
from backend.seed import seed_database


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    seed_database()
    yield


app = FastAPI(
    title="Plataforma de Pensamiento Lógico-Matemático — UNAD UDR Aguachica",
    version="2.0.0",
    description="API REST con FastAPI y SQLite para estudiantes, docentes y administradores.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(cursos.router)
app.include_router(contenidos.router)
app.include_router(ejercicios.router)
app.include_router(estudiantes.router)
app.include_router(docentes.router)
app.include_router(admin.router)
app.include_router(plataforma.router)


@app.get("/api/health", tags=["Plataforma"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "database": "sqlite"}


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
