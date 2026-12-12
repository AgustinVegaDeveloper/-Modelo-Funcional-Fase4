from __future__ import annotations

import sqlite3
from typing import Any


def recalculate_course_progress(
    conn: sqlite3.Connection,
    id_estudiante: int,
    id_curso: int,
) -> dict[str, Any]:
    """Recalcula y guarda el progreso real de un estudiante en un curso específico."""
    total_row = conn.execute(
        "SELECT COUNT(*) AS total FROM ejercicios WHERE id_curso = ?",
        (id_curso,),
    ).fetchone()
    total_ejercicios = int(total_row["total"]) if total_row else 0

    # Para cada ejercicio del curso, consideramos el mejor intento del estudiante
    stats = conn.execute(
        """
        SELECT
            COUNT(*) AS respondidos,
            COALESCE(SUM(mejor_correcta), 0) AS correctos,
            COALESCE(SUM(mejor_puntaje), 0) AS puntaje
        FROM (
            SELECT
                e.id_ejercicio,
                MAX(r.es_correcta) AS mejor_correcta,
                MAX(r.puntaje_obtenido) AS mejor_puntaje
            FROM ejercicios e
            INNER JOIN respuestas r
                ON r.id_ejercicio = e.id_ejercicio
               AND r.id_estudiante = ?
            WHERE e.id_curso = ?
            GROUP BY e.id_ejercicio
        )
        """,
        (id_estudiante, id_curso),
    ).fetchone()

    respondidos = int(stats["respondidos"]) if stats else 0
    correctos = int(stats["correctos"]) if stats else 0
    puntaje_total = int(stats["puntaje"]) if stats else 0

    porcentaje = round((correctos / total_ejercicios) * 100, 2) if total_ejercicios > 0 else 0.0

    # Asegurar inscripción implícita si el estudiante responde un ejercicio del curso
    conn.execute(
        """
        INSERT OR IGNORE INTO inscripciones (id_estudiante, id_curso)
        VALUES (?, ?)
        """,
        (id_estudiante, id_curso),
    )

    conn.execute(
        """
        INSERT INTO progreso (
            id_estudiante,
            id_curso,
            porcentaje_completado,
            ejercicios_completados,
            ejercicios_correctos,
            puntaje_total,
            fecha_actualizacion
        )
        VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(id_estudiante, id_curso) DO UPDATE SET
            porcentaje_completado = excluded.porcentaje_completado,
            ejercicios_completados = excluded.ejercicios_completados,
            ejercicios_correctos = excluded.ejercicios_correctos,
            puntaje_total = excluded.puntaje_total,
            fecha_actualizacion = datetime('now')
        """,
        (id_estudiante, id_curso, porcentaje, respondidos, correctos, puntaje_total),
    )

    return {
        "id_curso": id_curso,
        "total_ejercicios": total_ejercicios,
        "ejercicios_completados": respondidos,
        "ejercicios_correctos": correctos,
        "puntaje_total": puntaje_total,
        "porcentaje_completado": porcentaje,
    }


def compute_student_achievements(
    conn: sqlite3.Connection,
    id_estudiante: int,
) -> list[dict[str, Any]]:
    """Calcula logros dinámicos según la actividad real registrada en SQLite."""
    totals = conn.execute(
        """
        SELECT
            COUNT(DISTINCT id_ejercicio) AS ejercicios_intentados,
            COUNT(DISTINCT CASE WHEN es_correcta = 1 THEN id_ejercicio END) AS ejercicios_correctos,
            COALESCE(SUM(CASE WHEN es_correcta = 1 THEN 1 ELSE 0 END), 0) AS aciertos_totales
        FROM respuestas
        WHERE id_estudiante = ?
        """,
        (id_estudiante,),
    ).fetchone()

    cursos_row = conn.execute(
        """
        SELECT
            COUNT(*) AS inscritos,
            COALESCE(SUM(CASE WHEN p.porcentaje_completado >= 100 THEN 1 ELSE 0 END), 0) AS completados,
            COALESCE(SUM(p.puntaje_total), 0) AS puntaje_acumulado
        FROM inscripciones i
        LEFT JOIN progreso p
            ON p.id_estudiante = i.id_estudiante
           AND p.id_curso = i.id_curso
        WHERE i.id_estudiante = ?
        """,
        (id_estudiante,),
    ).fetchone()

    correctos = int(totals["ejercicios_correctos"]) if totals else 0
    intentados = int(totals["ejercicios_intentados"]) if totals else 0
    inscritos = int(cursos_row["inscritos"]) if cursos_row else 0
    completados = int(cursos_row["completados"]) if cursos_row else 0
    puntaje = int(cursos_row["puntaje_acumulado"]) if cursos_row else 0

    return [
        {
            "id": "primeros_pasos",
            "titulo": "Primeros Pasos",
            "descripcion": "Resuelve correctamente tu primer ejercicio lógico.",
            "icono": "star",
            "desbloqueado": correctos >= 1,
            "progreso": f"{min(correctos, 1)}/1",
        },
        {
            "id": "explorador_unad",
            "titulo": "Explorador UNAD",
            "descripcion": "Inscríbete en al menos 2 cursos de la plataforma.",
            "icono": "compass",
            "desbloqueado": inscritos >= 2,
            "progreso": f"{min(inscritos, 2)}/2",
        },
        {
            "id": "pensador_constante",
            "titulo": "Pensador Constante",
            "descripcion": "Completa correctamente 5 ejercicios distintos.",
            "icono": "flame",
            "desbloqueado": correctos >= 5,
            "progreso": f"{min(correctos, 5)}/5",
        },
        {
            "id": "curso_dominado",
            "titulo": "Dominio de Curso",
            "descripcion": "Alcanza el 100% de avance en cualquier curso.",
            "icono": "award",
            "desbloqueado": completados >= 1,
            "progreso": f"{min(completados, 1)}/1",
        },
        {
            "id": "maestro_logico",
            "titulo": "Maestro Lógico",
            "descripcion": "Acumula al menos 100 puntos en ejercicios resueltos.",
            "icono": "trophy",
            "desbloqueado": puntaje >= 100,
            "progreso": f"{min(puntaje, 100)}/100 pts",
        },
        {
            "id": "persistencia",
            "titulo": "Mente Curiosa",
            "descripcion": "Practica al menos 3 ejercicios diferentes.",
            "icono": "brain",
            "desbloqueado": intentados >= 3,
            "progreso": f"{min(intentados, 3)}/3",
        },
    ]
