from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.database import get_db
from backend.dependencies import require_roles

router = APIRouter(prefix="/api/docente", tags=["Docente"])


@router.get("/resumen")
def get_docente_summary(
    _user: dict[str, Any] = Depends(require_roles("docente", "administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    cursos = conn.execute("SELECT COUNT(*) FROM cursos").fetchone()[0]
    ejercicios = conn.execute("SELECT COUNT(*) FROM ejercicios").fetchone()[0]
    estudiantes = conn.execute("SELECT COUNT(*) FROM usuarios WHERE rol = 'estudiante'").fetchone()[0]
    respuestas = conn.execute("SELECT COUNT(*) FROM respuestas").fetchone()[0]
    precision_row = conn.execute(
        "SELECT COALESCE(AVG(es_correcta) * 100, 0) AS pct FROM respuestas"
    ).fetchone()
    return {
        "total_cursos": int(cursos),
        "total_ejercicios": int(ejercicios),
        "total_estudiantes": int(estudiantes),
        "total_respuestas": int(respuestas),
        "precision_promedio": round(float(precision_row["pct"]), 1),
    }


@router.get("/estudiantes")
def list_estudiantes(
    busqueda: str | None = Query(default=None),
    id_curso: int | None = Query(default=None),
    _user: dict[str, Any] = Depends(require_roles("docente", "administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, Any]]:
    conditions = ["u.rol = 'estudiante'"]
    params: list[Any] = []

    if busqueda and busqueda.strip():
        like = f"%{busqueda.strip()}%"
        conditions.append("(u.nombre LIKE ? OR u.correo LIKE ?)")
        params.extend([like, like])

    if id_curso is not None:
        conditions.append(
            "EXISTS (SELECT 1 FROM inscripciones i2 WHERE i2.id_estudiante = u.id_usuario AND i2.id_curso = ?)"
        )
        params.append(id_curso)

    where_sql = " AND ".join(conditions)
    rows = conn.execute(
        f"""
        SELECT
            u.id_usuario,
            u.nombre,
            u.correo,
            u.activo,
            u.fecha_creacion,
            COALESCE(
                (
                    SELECT GROUP_CONCAT(c.nombre, ', ')
                    FROM inscripciones i
                    JOIN cursos c ON c.id_curso = i.id_curso
                    WHERE i.id_estudiante = u.id_usuario
                ),
                'Sin cursos inscritos'
            ) AS cursos_inscritos,
            (
                SELECT COUNT(*)
                FROM inscripciones i
                WHERE i.id_estudiante = u.id_usuario
            ) AS total_cursos,
            COALESCE(
                (
                    SELECT ROUND(AVG(p.porcentaje_completado), 1)
                    FROM progreso p
                    WHERE p.id_estudiante = u.id_usuario
                ),
                0
            ) AS progreso_general,
            COALESCE(
                (
                    SELECT SUM(p.puntaje_total)
                    FROM progreso p
                    WHERE p.id_estudiante = u.id_usuario
                ),
                0
            ) AS puntaje_total,
            (
                SELECT COUNT(*)
                FROM respuestas r
                WHERE r.id_estudiante = u.id_usuario
            ) AS total_intentos
        FROM usuarios u
        WHERE {where_sql}
        ORDER BY u.nombre ASC
        """,
        params,
    ).fetchall()

    return [
        {
            "id_usuario": r["id_usuario"],
            "nombre": r["nombre"],
            "correo": r["correo"],
            "activo": bool(r["activo"]),
            "fecha_creacion": r["fecha_creacion"],
            "cursos_inscritos": r["cursos_inscritos"],
            "total_cursos": int(r["total_cursos"]),
            "progreso_general": float(r["progreso_general"]),
            "puntaje_total": int(r["puntaje_total"]),
            "total_intentos": int(r["total_intentos"]),
        }
        for r in rows
    ]


@router.get("/estudiantes/{id_estudiante}")
def get_estudiante_detail(
    id_estudiante: int,
    _user: dict[str, Any] = Depends(require_roles("docente", "administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    student = conn.execute(
        """
        SELECT id_usuario, nombre, correo, rol, activo, fecha_creacion
        FROM usuarios
        WHERE id_usuario = ? AND rol = 'estudiante'
        """,
        (id_estudiante,),
    ).fetchone()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Estudiante no encontrado.")

    cursos = [
        dict(r)
        for r in conn.execute(
            """
            SELECT
                c.id_curso,
                c.nombre,
                COALESCE(p.porcentaje_completado, 0) AS porcentaje_completado,
                COALESCE(p.ejercicios_correctos, 0) AS ejercicios_correctos,
                (SELECT COUNT(*) FROM ejercicios e WHERE e.id_curso = c.id_curso) AS total_ejercicios,
                COALESCE(p.puntaje_total, 0) AS puntaje_total
            FROM inscripciones i
            JOIN cursos c ON c.id_curso = i.id_curso
            LEFT JOIN progreso p ON p.id_curso = i.id_curso AND p.id_estudiante = i.id_estudiante
            WHERE i.id_estudiante = ?
            ORDER BY c.id_curso ASC
            """,
            (id_estudiante,),
        ).fetchall()
    ]

    respuestas = [
        dict(r)
        for r in conn.execute(
            """
            SELECT
                r.id_respuesta,
                c.nombre AS curso,
                e.titulo AS ejercicio,
                r.respuesta,
                e.respuesta_correcta,
                r.es_correcta,
                r.puntaje_obtenido,
                e.puntuacion AS puntaje_maximo,
                r.fecha_respuesta
            FROM respuestas r
            JOIN ejercicios e ON e.id_ejercicio = r.id_ejercicio
            JOIN cursos c ON c.id_curso = e.id_curso
            WHERE r.id_estudiante = ?
            ORDER BY r.id_respuesta DESC
            LIMIT 25
            """,
            (id_estudiante,),
        ).fetchall()
    ]

    return {
        "estudiante": {
            "id_usuario": student["id_usuario"],
            "nombre": student["nombre"],
            "correo": student["correo"],
            "activo": bool(student["activo"]),
            "fecha_creacion": student["fecha_creacion"],
        },
        "cursos": cursos,
        "respuestas": respuestas,
    }


@router.get("/calificaciones")
def list_calificaciones(
    id_curso: int | None = Query(default=None),
    estudiante: str | None = Query(default=None),
    solo_correctas: bool | None = Query(default=None),
    _user: dict[str, Any] = Depends(require_roles("docente", "administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, Any]]:
    conditions: list[str] = []
    params: list[Any] = []

    if id_curso is not None:
        conditions.append("e.id_curso = ?")
        params.append(id_curso)

    if estudiante and estudiante.strip():
        like = f"%{estudiante.strip()}%"
        conditions.append("(u.nombre LIKE ? OR u.correo LIKE ?)")
        params.extend([like, like])

    if solo_correctas is not None:
        conditions.append("r.es_correcta = ?")
        params.append(1 if solo_correctas else 0)

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    rows = conn.execute(
        f"""
        SELECT
            r.id_respuesta,
            u.id_usuario AS id_estudiante,
            u.nombre AS estudiante,
            u.correo AS correo_estudiante,
            c.id_curso,
            c.nombre AS curso,
            e.id_ejercicio,
            e.titulo AS ejercicio,
            e.tipo AS tipo_ejercicio,
            r.respuesta,
            e.respuesta_correcta,
            r.es_correcta,
            r.puntaje_obtenido,
            e.puntuacion AS puntaje_maximo,
            r.fecha_respuesta
        FROM respuestas r
        JOIN usuarios u ON u.id_usuario = r.id_estudiante
        JOIN ejercicios e ON e.id_ejercicio = r.id_ejercicio
        JOIN cursos c ON c.id_curso = e.id_curso
        {where_sql}
        ORDER BY r.fecha_respuesta DESC, r.id_respuesta DESC
        LIMIT 200
        """,
        params,
    ).fetchall()

    return [
        {
            **dict(r),
            "es_correcta": bool(r["es_correcta"]),
        }
        for r in rows
    ]
