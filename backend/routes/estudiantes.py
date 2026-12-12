from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends

from backend.database import get_db
from backend.dependencies import require_roles
from backend.services.progress import compute_student_achievements, recalculate_course_progress

router = APIRouter(prefix="/api/estudiante", tags=["Estudiante"])


@router.get("/progreso")
def get_my_progress(
    user: dict[str, Any] = Depends(require_roles("estudiante", "docente", "administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    uid = user["id_usuario"]

    # Asegurar que cada curso inscrito tenga progreso calculado y al día
    enrolled_rows = conn.execute(
        "SELECT id_curso FROM inscripciones WHERE id_estudiante = ?",
        (uid,),
    ).fetchall()
    for row in enrolled_rows:
        recalculate_course_progress(conn, uid, int(row["id_curso"]))
    conn.commit()

    cursos_progreso = conn.execute(
        """
        SELECT
            c.id_curso,
            c.nombre,
            c.categoria,
            c.nivel,
            c.icono,
            COALESCE(p.porcentaje_completado, 0) AS porcentaje_completado,
            COALESCE(p.ejercicios_completados, 0) AS ejercicios_completados,
            COALESCE(p.ejercicios_correctos, 0) AS ejercicios_correctos,
            COALESCE(p.puntaje_total, 0) AS puntaje_total,
            (SELECT COUNT(*) FROM ejercicios e WHERE e.id_curso = c.id_curso) AS total_ejercicios,
            (SELECT COALESCE(SUM(e.puntuacion), 0) FROM ejercicios e WHERE e.id_curso = c.id_curso) AS puntaje_maximo,
            p.fecha_actualizacion
        FROM inscripciones i
        JOIN cursos c ON c.id_curso = i.id_curso
        LEFT JOIN progreso p ON p.id_curso = i.id_curso AND p.id_estudiante = i.id_estudiante
        WHERE i.id_estudiante = ?
        ORDER BY c.id_curso ASC
        """,
        (uid,),
    ).fetchall()

    cursos_list = [dict(r) for r in cursos_progreso]
    promedio_avance = (
        round(sum(c["porcentaje_completado"] for c in cursos_list) / len(cursos_list), 1)
        if cursos_list
        else 0.0
    )
    puntaje_global = sum(int(c["puntaje_total"]) for c in cursos_list)
    total_correctos = sum(int(c["ejercicios_correctos"]) for c in cursos_list)

    historial = [
        dict(r)
        for r in conn.execute(
            """
            SELECT
                r.id_respuesta,
                e.titulo AS ejercicio,
                c.nombre AS curso,
                r.respuesta,
                r.es_correcta,
                r.puntaje_obtenido,
                e.puntuacion AS puntaje_maximo,
                r.fecha_respuesta
            FROM respuestas r
            JOIN ejercicios e ON e.id_ejercicio = r.id_ejercicio
            JOIN cursos c ON c.id_curso = e.id_curso
            WHERE r.id_estudiante = ?
            ORDER BY r.id_respuesta DESC
            LIMIT 15
            """,
            (uid,),
        ).fetchall()
    ]

    logros = compute_student_achievements(conn, uid)

    return {
        "resumen": {
            "cursos_inscritos": len(cursos_list),
            "promedio_avance": promedio_avance,
            "puntaje_total": puntaje_global,
            "ejercicios_correctos": total_correctos,
            "logros_desbloqueados": sum(1 for l in logros if l["desbloqueado"]),
            "logros_totales": len(logros),
        },
        "cursos": cursos_list,
        "logros": logros,
        "historial_reciente": historial,
    }
