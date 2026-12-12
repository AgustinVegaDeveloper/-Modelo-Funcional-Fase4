from __future__ import annotations

import json
import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from backend.database import get_db
from backend.dependencies import get_current_user, require_roles
from backend.schemas import CursoCreateRequest, CursoUpdateRequest
from backend.services.progress import recalculate_course_progress

router = APIRouter(prefix="/api/cursos", tags=["Cursos"])


def _serialize_curso_row(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id_curso": row["id_curso"],
        "nombre": row["nombre"],
        "descripcion": row["descripcion"],
        "categoria": row["categoria"],
        "nivel": row["nivel"],
        "icono": row["icono"],
        "id_docente": row["id_docente"],
        "nombre_docente": row["nombre_docente"],
        "fecha_creacion": row["fecha_creacion"],
        "total_ejercicios": int(row["total_ejercicios"]),
        "total_contenidos": int(row["total_contenidos"]),
        "total_estudiantes": int(row["total_estudiantes"]),
        "inscrito": bool(row["inscrito"]),
        "porcentaje_completado": float(row["porcentaje_completado"]),
        "ejercicios_correctos": int(row["ejercicios_correctos"]),
    }


@router.get("")
def list_cursos(
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT
            c.id_curso,
            c.nombre,
            c.descripcion,
            c.categoria,
            c.nivel,
            c.icono,
            c.id_docente,
            COALESCE(u.nombre, 'Equipo UNAD') AS nombre_docente,
            c.fecha_creacion,
            (SELECT COUNT(*) FROM ejercicios e WHERE e.id_curso = c.id_curso) AS total_ejercicios,
            (SELECT COUNT(*) FROM contenidos ct WHERE ct.id_curso = c.id_curso) AS total_contenidos,
            (SELECT COUNT(*) FROM inscripciones i WHERE i.id_curso = c.id_curso) AS total_estudiantes,
            EXISTS(
                SELECT 1 FROM inscripciones i
                WHERE i.id_curso = c.id_curso AND i.id_estudiante = ?
            ) AS inscrito,
            COALESCE(p.porcentaje_completado, 0) AS porcentaje_completado,
            COALESCE(p.ejercicios_correctos, 0) AS ejercicios_correctos
        FROM cursos c
        LEFT JOIN usuarios u ON u.id_usuario = c.id_docente
        LEFT JOIN progreso p ON p.id_curso = c.id_curso AND p.id_estudiante = ?
        ORDER BY c.id_curso ASC
        """,
        (user["id_usuario"], user["id_usuario"]),
    ).fetchall()
    return [_serialize_curso_row(r) for r in rows]


@router.get("/{id_curso}")
def get_curso_detail(
    id_curso: int,
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT
            c.id_curso,
            c.nombre,
            c.descripcion,
            c.categoria,
            c.nivel,
            c.icono,
            c.id_docente,
            COALESCE(u.nombre, 'Equipo UNAD') AS nombre_docente,
            c.fecha_creacion,
            (SELECT COUNT(*) FROM ejercicios e WHERE e.id_curso = c.id_curso) AS total_ejercicios,
            (SELECT COUNT(*) FROM contenidos ct WHERE ct.id_curso = c.id_curso) AS total_contenidos,
            (SELECT COUNT(*) FROM inscripciones i WHERE i.id_curso = c.id_curso) AS total_estudiantes,
            EXISTS(
                SELECT 1 FROM inscripciones i
                WHERE i.id_curso = c.id_curso AND i.id_estudiante = ?
            ) AS inscrito,
            COALESCE(p.porcentaje_completado, 0) AS porcentaje_completado,
            COALESCE(p.ejercicios_correctos, 0) AS ejercicios_correctos
        FROM cursos c
        LEFT JOIN usuarios u ON u.id_usuario = c.id_docente
        LEFT JOIN progreso p ON p.id_curso = c.id_curso AND p.id_estudiante = ?
        WHERE c.id_curso = ?
        """,
        (user["id_usuario"], user["id_usuario"], id_curso),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso no encontrado.")

    contenidos = [
        dict(c)
        for c in conn.execute(
            """
            SELECT id_contenido, titulo, descripcion, url, tipo, id_curso, fecha_creacion
            FROM contenidos
            WHERE id_curso = ?
            ORDER BY id_contenido ASC
            """,
            (id_curso,),
        ).fetchall()
    ]

    ejercicios_rows = conn.execute(
        """
        SELECT
            e.id_ejercicio,
            e.id_curso,
            e.titulo,
            e.descripcion,
            e.tipo,
            e.opciones,
            e.puntuacion,
            e.explicacion,
            e.respuesta_correcta,
            (
                SELECT MAX(r.es_correcta)
                FROM respuestas r
                WHERE r.id_ejercicio = e.id_ejercicio AND r.id_estudiante = ?
            ) AS resuelto_correctamente,
            (
                SELECT COUNT(*)
                FROM respuestas r
                WHERE r.id_ejercicio = e.id_ejercicio AND r.id_estudiante = ?
            ) AS intentos
        FROM ejercicios e
        WHERE e.id_curso = ?
        ORDER BY e.id_ejercicio ASC
        """,
        (user["id_usuario"], user["id_usuario"], id_curso),
    ).fetchall()

    is_staff = user["rol"] in ("docente", "administrador")
    ejercicios: list[dict[str, Any]] = []
    for e in ejercicios_rows:
        item = {
            "id_ejercicio": e["id_ejercicio"],
            "id_curso": e["id_curso"],
            "titulo": e["titulo"],
            "descripcion": e["descripcion"],
            "tipo": e["tipo"],
            "opciones": json.loads(e["opciones"]) if e["opciones"] else [],
            "puntuacion": int(e["puntuacion"]),
            "resuelto_correctamente": bool(e["resuelto_correctamente"]),
            "intentos": int(e["intentos"]),
        }
        if is_staff:
            item["respuesta_correcta"] = e["respuesta_correcta"]
            item["explicacion"] = e["explicacion"]
        ejercicios.append(item)

    result = _serialize_curso_row(row)
    result["contenidos"] = contenidos
    result["ejercicios"] = ejercicios
    return result


@router.post("", status_code=status.HTTP_201_CREATED)
def create_curso(
    payload: CursoCreateRequest,
    user: dict[str, Any] = Depends(require_roles("docente", "administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    id_docente = payload.id_docente if (user["rol"] == "administrador" and payload.id_docente) else user["id_usuario"]
    cur = conn.execute(
        """
        INSERT INTO cursos (nombre, descripcion, categoria, nivel, icono, id_docente)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            payload.nombre.strip(),
            payload.descripcion.strip(),
            payload.categoria.strip() or "Pensamiento Lógico",
            payload.nivel,
            payload.icono.strip() or "brain",
            id_docente,
        ),
    )
    conn.commit()
    new_id = int(cur.lastrowid)
    return get_curso_detail(new_id, user, conn)


@router.put("/{id_curso}")
def update_curso(
    id_curso: int,
    payload: CursoUpdateRequest,
    user: dict[str, Any] = Depends(require_roles("docente", "administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    existing = conn.execute("SELECT * FROM cursos WHERE id_curso = ?", (id_curso,)).fetchone()
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso no encontrado.")

    nombre = payload.nombre.strip() if payload.nombre is not None else existing["nombre"]
    descripcion = payload.descripcion.strip() if payload.descripcion is not None else existing["descripcion"]
    categoria = payload.categoria.strip() if payload.categoria is not None else existing["categoria"]
    nivel = payload.nivel if payload.nivel is not None else existing["nivel"]
    icono = payload.icono.strip() if payload.icono is not None else existing["icono"]
    id_docente = (
        payload.id_docente
        if (user["rol"] == "administrador" and payload.id_docente is not None)
        else existing["id_docente"]
    )

    conn.execute(
        """
        UPDATE cursos
        SET nombre = ?, descripcion = ?, categoria = ?, nivel = ?, icono = ?, id_docente = ?
        WHERE id_curso = ?
        """,
        (nombre, descripcion, categoria, nivel, icono, id_docente, id_curso),
    )
    conn.commit()
    return get_curso_detail(id_curso, user, conn)


@router.delete("/{id_curso}")
def delete_curso(
    id_curso: int,
    _user: dict[str, Any] = Depends(require_roles("docente", "administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, str]:
    cur = conn.execute("DELETE FROM cursos WHERE id_curso = ?", (id_curso,))
    conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso no encontrado.")
    return {"mensaje": "Curso eliminado correctamente."}


@router.post("/{id_curso}/inscribir")
def enroll_in_curso(
    id_curso: int,
    user: dict[str, Any] = Depends(require_roles("estudiante")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    exists = conn.execute("SELECT id_curso, nombre FROM cursos WHERE id_curso = ?", (id_curso,)).fetchone()
    if not exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso no encontrado.")

    conn.execute(
        "INSERT OR IGNORE INTO inscripciones (id_estudiante, id_curso) VALUES (?, ?)",
        (user["id_usuario"], id_curso),
    )
    progreso = recalculate_course_progress(conn, user["id_usuario"], id_curso)
    conn.commit()
    return {
        "mensaje": f"Te has inscrito en «{exists['nombre']}».",
        "progreso": progreso,
    }


@router.delete("/{id_curso}/inscribir")
def unenroll_from_curso(
    id_curso: int,
    user: dict[str, Any] = Depends(require_roles("estudiante")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, str]:
    conn.execute(
        "DELETE FROM inscripciones WHERE id_estudiante = ? AND id_curso = ?",
        (user["id_usuario"], id_curso),
    )
    conn.commit()
    return {"mensaje": "Inscripción cancelada."}
