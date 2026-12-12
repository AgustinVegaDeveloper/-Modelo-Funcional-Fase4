from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from backend.database import get_db
from backend.dependencies import require_roles
from backend.schemas import (
    ConfiguracionUpdateRequest,
    TicketSoporteUpdateRequest,
    UsuarioCreateRequest,
    UsuarioUpdateRequest,
)
from backend.security import hash_password
from backend.seed import seed_database

router = APIRouter(prefix="/api/admin", tags=["Administración"])


def read_config_dict(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = conn.execute("SELECT clave, valor FROM configuracion").fetchall()
    raw = {r["clave"]: r["valor"] for r in rows}
    return {
        "nombre_plataforma": raw.get("nombre_plataforma", "Plataforma de Estudio Pensamiento Lógico-Matemático"),
        "tema": raw.get("tema", "azul"),
        "modo_mantenimiento": raw.get("modo_mantenimiento", "false").lower() == "true",
        "mensaje_bienvenida": raw.get(
            "mensaje_bienvenida",
            "Integración de tecnologías digitales en el pensamiento lógico y herramientas digitales para estudiantes de primera matrícula en la UNAD UDR Aguachica.",
        ),
    }


@router.get("/usuarios")
def list_usuarios(
    _user: dict[str, Any] = Depends(require_roles("administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id_usuario, nombre, correo, rol, activo, fecha_creacion
        FROM usuarios
        ORDER BY
            CASE rol WHEN 'administrador' THEN 1 WHEN 'docente' THEN 2 ELSE 3 END,
            nombre ASC
        """
    ).fetchall()
    return [{**dict(r), "activo": bool(r["activo"])} for r in rows]


@router.post("/usuarios", status_code=status.HTTP_201_CREATED)
def create_usuario(
    payload: UsuarioCreateRequest,
    _user: dict[str, Any] = Depends(require_roles("administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    existing = conn.execute("SELECT id_usuario FROM usuarios WHERE correo = ?", (payload.correo,)).fetchone()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un usuario registrado con ese correo.",
        )

    cur = conn.execute(
        """
        INSERT INTO usuarios (nombre, correo, contrasena, rol, activo)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            payload.nombre.strip(),
            payload.correo,
            hash_password(payload.contrasena),
            payload.rol,
            1 if payload.activo else 0,
        ),
    )
    conn.commit()
    row = conn.execute(
        "SELECT id_usuario, nombre, correo, rol, activo, fecha_creacion FROM usuarios WHERE id_usuario = ?",
        (int(cur.lastrowid),),
    ).fetchone()
    return {**dict(row), "activo": bool(row["activo"])}


@router.put("/usuarios/{id_usuario}")
def update_usuario(
    id_usuario: int,
    payload: UsuarioUpdateRequest,
    admin_user: dict[str, Any] = Depends(require_roles("administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    existing = conn.execute("SELECT * FROM usuarios WHERE id_usuario = ?", (id_usuario,)).fetchone()
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado.")

    if id_usuario == admin_user["id_usuario"] and payload.activo is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes desactivar tu propia cuenta de administrador.",
        )

    correo = payload.correo if payload.correo is not None else existing["correo"]
    duplicate = conn.execute(
        "SELECT id_usuario FROM usuarios WHERE correo = ? AND id_usuario != ?",
        (correo, id_usuario),
    ).fetchone()
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ese correo ya está asignado a otro usuario.",
        )

    nombre = payload.nombre.strip() if payload.nombre is not None else existing["nombre"]
    rol = payload.rol if payload.rol is not None else existing["rol"]
    activo = (1 if payload.activo else 0) if payload.activo is not None else existing["activo"]
    contrasena = hash_password(payload.contrasena) if payload.contrasena else existing["contrasena"]

    conn.execute(
        """
        UPDATE usuarios
        SET nombre = ?, correo = ?, contrasena = ?, rol = ?, activo = ?
        WHERE id_usuario = ?
        """,
        (nombre, correo, contrasena, rol, activo, id_usuario),
    )
    conn.commit()

    row = conn.execute(
        "SELECT id_usuario, nombre, correo, rol, activo, fecha_creacion FROM usuarios WHERE id_usuario = ?",
        (id_usuario,),
    ).fetchone()
    return {**dict(row), "activo": bool(row["activo"])}


@router.delete("/usuarios/{id_usuario}")
def delete_usuario(
    id_usuario: int,
    admin_user: dict[str, Any] = Depends(require_roles("administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, str]:
    if id_usuario == admin_user["id_usuario"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes eliminar tu propia cuenta de administrador.",
        )
    cur = conn.execute("DELETE FROM usuarios WHERE id_usuario = ?", (id_usuario,))
    conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado.")
    return {"mensaje": "Usuario eliminado correctamente."}


@router.get("/estadisticas")
def get_estadisticas(
    _user: dict[str, Any] = Depends(require_roles("administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    usuarios_por_rol = {
        r["rol"]: int(r["total"])
        for r in conn.execute("SELECT rol, COUNT(*) AS total FROM usuarios GROUP BY rol").fetchall()
    }
    total_usuarios = sum(usuarios_por_rol.values())
    total_cursos = int(conn.execute("SELECT COUNT(*) FROM cursos").fetchone()[0])
    total_ejercicios = int(conn.execute("SELECT COUNT(*) FROM ejercicios").fetchone()[0])
    total_contenidos = int(conn.execute("SELECT COUNT(*) FROM contenidos").fetchone()[0])
    total_respuestas = int(conn.execute("SELECT COUNT(*) FROM respuestas").fetchone()[0])
    ejercicios_hoy = int(
        conn.execute(
            "SELECT COUNT(*) FROM respuestas WHERE date(fecha_respuesta) = date('now')"
        ).fetchone()[0]
    )
    tasa_finalizacion = float(
        conn.execute(
            "SELECT COALESCE(ROUND(AVG(porcentaje_completado), 1), 0) FROM progreso"
        ).fetchone()[0]
    )
    precision_global = float(
        conn.execute(
            "SELECT COALESCE(ROUND(AVG(es_correcta) * 100, 1), 0) FROM respuestas"
        ).fetchone()[0]
    )
    tickets_abiertos = int(
        conn.execute(
            "SELECT COUNT(*) FROM tickets_soporte WHERE estado != 'resuelto'"
        ).fetchone()[0]
    )

    actividad_diaria = [
        dict(r)
        for r in conn.execute(
            """
            SELECT
                date(fecha_respuesta) AS fecha,
                COUNT(*) AS respuestas,
                SUM(es_correcta) AS correctas
            FROM respuestas
            WHERE date(fecha_respuesta) >= date('now', '-6 days')
            GROUP BY date(fecha_respuesta)
            ORDER BY fecha ASC
            """
        ).fetchall()
    ]

    avance_por_curso = [
        dict(r)
        for r in conn.execute(
            """
            SELECT
                c.id_curso,
                c.nombre,
                (SELECT COUNT(*) FROM inscripciones i WHERE i.id_curso = c.id_curso) AS estudiantes,
                (SELECT COUNT(*) FROM ejercicios e WHERE e.id_curso = c.id_curso) AS ejercicios,
                COALESCE(ROUND(AVG(p.porcentaje_completado), 1), 0) AS avance_promedio
            FROM cursos c
            LEFT JOIN progreso p ON p.id_curso = c.id_curso
            GROUP BY c.id_curso
            ORDER BY c.id_curso ASC
            """
        ).fetchall()
    ]

    return {
        "totales": {
            "usuarios": total_usuarios,
            "estudiantes": usuarios_por_rol.get("estudiante", 0),
            "docentes": usuarios_por_rol.get("docente", 0),
            "administradores": usuarios_por_rol.get("administrador", 0),
            "cursos": total_cursos,
            "ejercicios": total_ejercicios,
            "contenidos": total_contenidos,
            "respuestas": total_respuestas,
            "ejercicios_hoy": ejercicios_hoy,
            "tasa_finalizacion": tasa_finalizacion,
            "precision_global": precision_global,
            "tickets_abiertos": tickets_abiertos,
        },
        "actividad_diaria": actividad_diaria,
        "avance_por_curso": avance_por_curso,
    }


@router.get("/configuracion")
def get_configuracion(
    _user: dict[str, Any] = Depends(require_roles("administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    return read_config_dict(conn)


@router.put("/configuracion")
def update_configuracion(
    payload: ConfiguracionUpdateRequest,
    _user: dict[str, Any] = Depends(require_roles("administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    entries = {
        "nombre_plataforma": payload.nombre_plataforma.strip(),
        "tema": payload.tema,
        "modo_mantenimiento": "true" if payload.modo_mantenimiento else "false",
    }
    if payload.mensaje_bienvenida is not None:
        entries["mensaje_bienvenida"] = payload.mensaje_bienvenida.strip()

    for clave, valor in entries.items():
        conn.execute(
            """
            INSERT INTO configuracion (clave, valor)
            VALUES (?, ?)
            ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor
            """,
            (clave, valor),
        )
    conn.commit()
    return {
        "mensaje": "Configuración actualizada correctamente.",
        "configuracion": read_config_dict(conn),
    }


@router.get("/tickets")
def list_tickets(
    _user: dict[str, Any] = Depends(require_roles("administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id_ticket, id_usuario, nombre_contacto, correo_contacto,
               asunto, mensaje, estado, fecha_creacion
        FROM tickets_soporte
        ORDER BY
            CASE estado WHEN 'abierto' THEN 1 WHEN 'en_proceso' THEN 2 ELSE 3 END,
            id_ticket DESC
        """
    ).fetchall()
    return [dict(r) for r in rows]


@router.put("/tickets/{id_ticket}")
def update_ticket(
    id_ticket: int,
    payload: TicketSoporteUpdateRequest,
    _user: dict[str, Any] = Depends(require_roles("administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    cur = conn.execute(
        "UPDATE tickets_soporte SET estado = ? WHERE id_ticket = ?",
        (payload.estado, id_ticket),
    )
    conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket no encontrado.")
    row = conn.execute("SELECT * FROM tickets_soporte WHERE id_ticket = ?", (id_ticket,)).fetchone()
    return dict(row)


@router.post("/reset-demo")
def reset_demo_database(
    _user: dict[str, Any] = Depends(require_roles("administrador")),
) -> dict[str, str]:
    seed_database(force=True)
    return {"mensaje": "Base de datos SQLite restaurada con los datos de demostración iniciales."}

