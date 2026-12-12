from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


RolType = Literal["estudiante", "docente", "administrador"]
TipoEjercicio = Literal["opcion_multiple", "respuesta_corta", "verdadero_falso"]
TipoContenido = Literal["video", "pdf", "enlace", "lectura"]
NivelCurso = Literal["Inicial", "Intermedio", "Avanzado"]
EstadoTicket = Literal["abierto", "en_proceso", "resuelto"]


class LoginRequest(BaseModel):
    correo: str = Field(..., min_length=3, max_length=150)
    contrasena: str = Field(..., min_length=4, max_length=128)


class RegisterRequest(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=120)
    correo: str = Field(..., min_length=5, max_length=150)
    contrasena: str = Field(..., min_length=6, max_length=128)

    @field_validator("correo")
    @classmethod
    def validate_email(cls, v: str) -> str:
        email = v.strip().lower()
        if "@" not in email or "." not in email.split("@")[-1]:
            raise ValueError("Ingresa un correo electrónico válido.")
        return email


class ProfileUpdateRequest(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=120)
    correo: str = Field(..., min_length=5, max_length=150)
    contrasena_actual: str | None = Field(default=None, max_length=128)
    nueva_contrasena: str | None = Field(default=None, min_length=6, max_length=128)

    @field_validator("correo")
    @classmethod
    def validate_email(cls, v: str) -> str:
        email = v.strip().lower()
        if "@" not in email or "." not in email.split("@")[-1]:
            raise ValueError("Ingresa un correo electrónico válido.")
        return email


class UsuarioCreateRequest(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=120)
    correo: str = Field(..., min_length=5, max_length=150)
    contrasena: str = Field(..., min_length=6, max_length=128)
    rol: RolType = "estudiante"
    activo: bool = True

    @field_validator("correo")
    @classmethod
    def validate_email(cls, v: str) -> str:
        email = v.strip().lower()
        if "@" not in email or "." not in email.split("@")[-1]:
            raise ValueError("Ingresa un correo electrónico válido.")
        return email


class UsuarioUpdateRequest(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    correo: str | None = Field(default=None, min_length=5, max_length=150)
    contrasena: str | None = Field(default=None, min_length=6, max_length=128)
    rol: RolType | None = None
    activo: bool | None = None

    @field_validator("correo")
    @classmethod
    def validate_email(cls, v: str | None) -> str | None:
        if v is None:
            return None
        email = v.strip().lower()
        if "@" not in email or "." not in email.split("@")[-1]:
            raise ValueError("Ingresa un correo electrónico válido.")
        return email


class CursoCreateRequest(BaseModel):
    nombre: str = Field(..., min_length=3, max_length=140)
    descripcion: str = Field(default="", max_length=1000)
    categoria: str = Field(default="Pensamiento Lógico", max_length=80)
    nivel: NivelCurso = "Inicial"
    icono: str = Field(default="brain", max_length=40)
    id_docente: int | None = None


class CursoUpdateRequest(BaseModel):
    nombre: str | None = Field(default=None, min_length=3, max_length=140)
    descripcion: str | None = Field(default=None, max_length=1000)
    categoria: str | None = Field(default=None, max_length=80)
    nivel: NivelCurso | None = None
    icono: str | None = Field(default=None, max_length=40)
    id_docente: int | None = None


class ContenidoCreateRequest(BaseModel):
    id_curso: int
    titulo: str = Field(..., min_length=3, max_length=160)
    descripcion: str = Field(default="", max_length=1000)
    url: str = Field(default="", max_length=500)
    tipo: TipoContenido = "lectura"


class ContenidoUpdateRequest(BaseModel):
    id_curso: int | None = None
    titulo: str | None = Field(default=None, min_length=3, max_length=160)
    descripcion: str | None = Field(default=None, max_length=1000)
    url: str | None = Field(default=None, max_length=500)
    tipo: TipoContenido | None = None


class EjercicioCreateRequest(BaseModel):
    id_curso: int
    titulo: str = Field(..., min_length=3, max_length=160)
    descripcion: str = Field(..., min_length=5, max_length=2000)
    tipo: TipoEjercicio = "opcion_multiple"
    opciones: list[str] = Field(default_factory=list)
    respuesta_correcta: str = Field(..., min_length=1, max_length=500)
    explicacion: str = Field(default="", max_length=1000)
    puntuacion: int = Field(default=10, ge=1, le=100)


class EjercicioUpdateRequest(BaseModel):
    id_curso: int | None = None
    titulo: str | None = Field(default=None, min_length=3, max_length=160)
    descripcion: str | None = Field(default=None, min_length=5, max_length=2000)
    tipo: TipoEjercicio | None = None
    opciones: list[str] | None = None
    respuesta_correcta: str | None = Field(default=None, min_length=1, max_length=500)
    explicacion: str | None = Field(default=None, max_length=1000)
    puntuacion: int | None = Field(default=None, ge=1, le=100)


class RespuestaSubmitRequest(BaseModel):
    respuesta: str = Field(..., min_length=1, max_length=500)


class ConfiguracionUpdateRequest(BaseModel):
    nombre_plataforma: str = Field(..., min_length=3, max_length=140)
    tema: Literal["azul", "verde", "oscuro"] = "azul"
    modo_mantenimiento: bool = False
    mensaje_bienvenida: str | None = Field(default=None, max_length=400)


class TicketSoporteCreateRequest(BaseModel):
    nombre_contacto: str | None = Field(default=None, max_length=120)
    correo_contacto: str | None = Field(default=None, max_length=150)
    asunto: str = Field(..., min_length=3, max_length=160)
    mensaje: str = Field(..., min_length=5, max_length=2000)


class TicketSoporteUpdateRequest(BaseModel):
    estado: EstadoTicket


class AIChatRequest(BaseModel):
    mensaje: str = Field(..., min_length=1, max_length=1500)
    contexto_pagina: str | None = Field(default=None, max_length=100)
    id_curso: int | None = None
