from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.schemas import LoginRequest, ProfileUpdateRequest, RegisterRequest
from backend.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


def _is_maintenance_mode(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT valor FROM configuracion WHERE clave = 'modo_mantenimiento'"
    ).fetchone()
    return bool(row and row["valor"].lower() == "true")


@router.post("/login")
def login(payload: LoginRequest, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    correo = payload.correo.strip().lower()
    row = conn.execute(
        """
        SELECT id_usuario, nombre, correo, contrasena, rol, activo, fecha_creacion
        FROM usuarios
        WHERE correo = ?
        """,
        (correo,),
    ).fetchone()

    if not row or not verify_password(payload.contrasena, row["contrasena"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo o contraseña incorrectos.",
        )

    if not row["activo"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tu cuenta está desactivada. Contacta al administrador.",
        )

    if _is_maintenance_mode(conn) and row["rol"] != "administrador":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="La plataforma está en modo mantenimiento. Solo administradores pueden ingresar temporalmente.",
        )

    token = create_access_token({"sub": str(row["id_usuario"]), "rol": row["rol"]})
    return {
        "access_token": token,
        "token_type": "bearer",
        "usuario": {
            "id_usuario": row["id_usuario"],
            "nombre": row["nombre"],
            "correo": row["correo"],
            "rol": row["rol"],
            "activo": bool(row["activo"]),
            "fecha_creacion": row["fecha_creacion"],
        },
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    if _is_maintenance_mode(conn):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El registro está pausado temporalmente por modo mantenimiento.",
        )

    existing = conn.execute(
        "SELECT id_usuario FROM usuarios WHERE correo = ?",
        (payload.correo,),
    ).fetchone()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una cuenta registrada con ese correo electrónico.",
        )

    pwd_hash = hash_password(payload.contrasena)
    cur = conn.execute(
        """
        INSERT INTO usuarios (nombre, correo, contrasena, rol, activo)
        VALUES (?, ?, ?, 'estudiante', 1)
        """,
        (payload.nombre.strip(), payload.correo, pwd_hash),
    )
    user_id = int(cur.lastrowid)

    # Inscribir automáticamente en el primer curso inicial si existe
    first_course = conn.execute(
        "SELECT id_curso FROM cursos ORDER BY id_curso ASC LIMIT 1"
    ).fetchone()
    if first_course:
        conn.execute(
            "INSERT OR IGNORE INTO inscripciones (id_estudiante, id_curso) VALUES (?, ?)",
            (user_id, int(first_course["id_curso"])),
        )
    conn.commit()

    user_row = conn.execute(
        "SELECT id_usuario, nombre, correo, rol, activo, fecha_creacion FROM usuarios WHERE id_usuario = ?",
        (user_id,),
    ).fetchone()
    token = create_access_token({"sub": str(user_id), "rol": "estudiante"})
    return {
        "access_token": token,
        "token_type": "bearer",
        "usuario": {
            "id_usuario": user_row["id_usuario"],
            "nombre": user_row["nombre"],
            "correo": user_row["correo"],
            "rol": user_row["rol"],
            "activo": bool(user_row["activo"]),
            "fecha_creacion": user_row["fecha_creacion"],
        },
    }


@router.get("/me")
def get_me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {
        **user,
        "activo": bool(user["activo"]),
    }


@router.put("/me")
def update_me(
    payload: ProfileUpdateRequest,
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    duplicate = conn.execute(
        "SELECT id_usuario FROM usuarios WHERE correo = ? AND id_usuario != ?",
        (payload.correo, user["id_usuario"]),
    ).fetchone()
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ese correo electrónico ya está siendo usado por otra cuenta.",
        )

    if payload.nueva_contrasena:
        if not payload.contrasena_actual:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Debes ingresar tu contraseña actual para establecer una nueva contraseña.",
            )
        pwd_row = conn.execute(
            "SELECT contrasena FROM usuarios WHERE id_usuario = ?",
            (user["id_usuario"],),
        ).fetchone()
        if not pwd_row or not verify_password(payload.contrasena_actual, pwd_row["contrasena"]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="La contraseña actual no coincide.",
            )
        conn.execute(
            "UPDATE usuarios SET nombre = ?, correo = ?, contrasena = ? WHERE id_usuario = ?",
            (payload.nombre.strip(), payload.correo, hash_password(payload.nueva_contrasena), user["id_usuario"]),
        )
    else:
        conn.execute(
            "UPDATE usuarios SET nombre = ?, correo = ? WHERE id_usuario = ?",
            (payload.nombre.strip(), payload.correo, user["id_usuario"]),
        )
    conn.commit()

    updated = conn.execute(
        "SELECT id_usuario, nombre, correo, rol, activo, fecha_creacion FROM usuarios WHERE id_usuario = ?",
        (user["id_usuario"],),
    ).fetchone()
    return {
        "mensaje": "Perfil actualizado correctamente.",
        "usuario": {
            "id_usuario": updated["id_usuario"],
            "nombre": updated["nombre"],
            "correo": updated["correo"],
            "rol": updated["rol"],
            "activo": bool(updated["activo"]),
            "fecha_creacion": updated["fecha_creacion"],
        },
    }
