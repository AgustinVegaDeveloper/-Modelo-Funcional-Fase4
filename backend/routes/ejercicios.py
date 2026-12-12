from __future__ import annotations

import json
import sqlite3
import unicodedata
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.database import get_db
from backend.dependencies import get_current_user, require_roles
from backend.schemas import EjercicioCreateRequest, EjercicioUpdateRequest, RespuestaSubmitRequest
from backend.services.progress import compute_student_achievements, recalculate_course_progress

router = APIRouter(prefix="/api/ejercicios", tags=["Ejercicios"])


def _normalize_text(value: str) -> str:
    cleaned = " ".join(value.strip().lower().split())
    decomposed = unicodedata.normalize("NFKD", cleaned)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _prepare_options(tipo: str, opciones: list[str]) -> list[str]:
    if tipo == "verdadero_falso":
        return ["Verdadero", "Falso"]
    if tipo == "opcion_multiple":
        cleaned = [opt.strip() for opt in opciones if opt.strip()]
        if len(cleaned) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Un ejercicio de opción múltiple requiere al menos 2 opciones.",
            )
        return cleaned
    return []


def _resolve_correct_answer(tipo: str, opciones: list[str], raw_answer: str) -> str:
    answer = raw_answer.strip()
    if tipo == "verdadero_falso":
        norm = _normalize_text(answer)
        if norm in ("v", "verdadero", "true", "si", "1"):
            return "Verdadero"
        if norm in ("f", "falso", "false", "no", "0"):
            return "Falso"
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Para Verdadero/Falso la respuesta correcta debe ser 'Verdadero' o 'Falso'.",
        )
    if tipo == "opcion_multiple":
        # Permite que el docente escriba la letra (A, B, C, D) o el texto exacto de la opción
        letters = ["a", "b", "c", "d", "e", "f"]
        if len(answer) == 1 and answer.lower() in letters:
            idx = letters.index(answer.lower())
            if idx < len(opciones):
                return opciones[idx]
        for opt in opciones:
            if _normalize_text(opt) == _normalize_text(answer):
                return opt
        return answer
    return answer


def _recalculate_all_students_for_course(conn: sqlite3.Connection, id_curso: int) -> None:
    students = conn.execute(
        """
        SELECT DISTINCT id_estudiante FROM (
            SELECT id_estudiante FROM inscripciones WHERE id_curso = ?
            UNION
            SELECT id_estudiante FROM progreso WHERE id_curso = ?
        )
        """,
        (id_curso, id_curso),
    ).fetchall()
    for row in students:
        recalculate_course_progress(conn, int(row["id_estudiante"]), id_curso)


@router.get("")
def list_ejercicios(
    id_curso: int | None = Query(default=None),
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, Any]]:
    params: list[Any] = [user["id_usuario"], user["id_usuario"], user["id_usuario"]]
    where_clause = ""
    if id_curso is not None:
        where_clause = "WHERE e.id_curso = ?"
        params.append(id_curso)

    rows = conn.execute(
        f"""
        SELECT
            e.id_ejercicio,
            e.id_curso,
            c.nombre AS nombre_curso,
            e.titulo,
            e.descripcion,
            e.tipo,
            e.opciones,
            e.respuesta_correcta,
            e.explicacion,
            e.puntuacion,
            e.fecha_creacion,
            (
                SELECT MAX(r.es_correcta)
                FROM respuestas r
                WHERE r.id_ejercicio = e.id_ejercicio AND r.id_estudiante = ?
            ) AS resuelto_correctamente,
            (
                SELECT COUNT(*)
                FROM respuestas r
                WHERE r.id_ejercicio = e.id_ejercicio AND r.id_estudiante = ?
            ) AS intentos,
            (
                SELECT r.respuesta
                FROM respuestas r
                WHERE r.id_ejercicio = e.id_ejercicio AND r.id_estudiante = ?
                ORDER BY r.id_respuesta DESC
                LIMIT 1
            ) AS ultima_respuesta
        FROM ejercicios e
        JOIN cursos c ON c.id_curso = e.id_curso
        {where_clause}
        ORDER BY e.id_curso ASC, e.id_ejercicio ASC
        """,
        params,
    ).fetchall()

    is_staff = user["rol"] in ("docente", "administrador")
    result: list[dict[str, Any]] = []
    for r in rows:
        item: dict[str, Any] = {
            "id_ejercicio": r["id_ejercicio"],
            "id_curso": r["id_curso"],
            "nombre_curso": r["nombre_curso"],
            "titulo": r["titulo"],
            "descripcion": r["descripcion"],
            "tipo": r["tipo"],
            "opciones": json.loads(r["opciones"]) if r["opciones"] else [],
            "puntuacion": int(r["puntuacion"]),
            "fecha_creacion": r["fecha_creacion"],
            "resuelto_correctamente": bool(r["resuelto_correctamente"]),
            "intentos": int(r["intentos"]),
            "ultima_respuesta": r["ultima_respuesta"],
        }
        if is_staff or bool(r["resuelto_correctamente"]):
            item["explicacion"] = r["explicacion"]
        if is_staff:
            item["respuesta_correcta"] = r["respuesta_correcta"]
        result.append(item)
    return result


@router.post("", status_code=status.HTTP_201_CREATED)
def create_ejercicio(
    payload: EjercicioCreateRequest,
    user: dict[str, Any] = Depends(require_roles("docente", "administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    course = conn.execute("SELECT id_curso, nombre FROM cursos WHERE id_curso = ?", (payload.id_curso,)).fetchone()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="El curso seleccionado no existe.")

    opciones = _prepare_options(payload.tipo, payload.opciones)
    respuesta_correcta = _resolve_correct_answer(payload.tipo, opciones, payload.respuesta_correcta)

    cur = conn.execute(
        """
        INSERT INTO ejercicios (
            id_curso, titulo, descripcion, tipo, opciones,
            respuesta_correcta, explicacion, puntuacion
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload.id_curso,
            payload.titulo.strip(),
            payload.descripcion.strip(),
            payload.tipo,
            json.dumps(opciones, ensure_ascii=False),
            respuesta_correcta,
            payload.explicacion.strip(),
            payload.puntuacion,
        ),
    )
    new_id = int(cur.lastrowid)
    _recalculate_all_students_for_course(conn, payload.id_curso)
    conn.commit()

    return {
        "id_ejercicio": new_id,
        "id_curso": payload.id_curso,
        "nombre_curso": course["nombre"],
        "titulo": payload.titulo.strip(),
        "descripcion": payload.descripcion.strip(),
        "tipo": payload.tipo,
        "opciones": opciones,
        "respuesta_correcta": respuesta_correcta,
        "explicacion": payload.explicacion.strip(),
        "puntuacion": payload.puntuacion,
    }


@router.put("/{id_ejercicio}")
def update_ejercicio(
    id_ejercicio: int,
    payload: EjercicioUpdateRequest,
    _user: dict[str, Any] = Depends(require_roles("docente", "administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    existing = conn.execute("SELECT * FROM ejercicios WHERE id_ejercicio = ?", (id_ejercicio,)).fetchone()
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ejercicio no encontrado.")

    id_curso = payload.id_curso if payload.id_curso is not None else existing["id_curso"]
    course = conn.execute("SELECT id_curso, nombre FROM cursos WHERE id_curso = ?", (id_curso,)).fetchone()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="El curso seleccionado no existe.")

    tipo = payload.tipo if payload.tipo is not None else existing["tipo"]
    raw_opts = payload.opciones if payload.opciones is not None else json.loads(existing["opciones"] or "[]")
    opciones = _prepare_options(tipo, raw_opts)
    raw_answer = payload.respuesta_correcta if payload.respuesta_correcta is not None else existing["respuesta_correcta"]
    respuesta_correcta = _resolve_correct_answer(tipo, opciones, raw_answer)

    titulo = payload.titulo.strip() if payload.titulo is not None else existing["titulo"]
    descripcion = payload.descripcion.strip() if payload.descripcion is not None else existing["descripcion"]
    explicacion = payload.explicacion.strip() if payload.explicacion is not None else existing["explicacion"]
    puntuacion = payload.puntuacion if payload.puntuacion is not None else int(existing["puntuacion"])

    conn.execute(
        """
        UPDATE ejercicios
        SET id_curso = ?, titulo = ?, descripcion = ?, tipo = ?, opciones = ?,
            respuesta_correcta = ?, explicacion = ?, puntuacion = ?
        WHERE id_ejercicio = ?
        """,
        (
            id_curso,
            titulo,
            descripcion,
            tipo,
            json.dumps(opciones, ensure_ascii=False),
            respuesta_correcta,
            explicacion,
            puntuacion,
            id_ejercicio,
        ),
    )
    _recalculate_all_students_for_course(conn, id_curso)
    if id_curso != existing["id_curso"]:
        _recalculate_all_students_for_course(conn, int(existing["id_curso"]))
    conn.commit()

    return {
        "id_ejercicio": id_ejercicio,
        "id_curso": id_curso,
        "nombre_curso": course["nombre"],
        "titulo": titulo,
        "descripcion": descripcion,
        "tipo": tipo,
        "opciones": opciones,
        "respuesta_correcta": respuesta_correcta,
        "explicacion": explicacion,
        "puntuacion": puntuacion,
    }


@router.delete("/{id_ejercicio}")
def delete_ejercicio(
    id_ejercicio: int,
    _user: dict[str, Any] = Depends(require_roles("docente", "administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, str]:
    existing = conn.execute("SELECT id_curso FROM ejercicios WHERE id_ejercicio = ?", (id_ejercicio,)).fetchone()
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ejercicio no encontrado.")

    conn.execute("DELETE FROM ejercicios WHERE id_ejercicio = ?", (id_ejercicio,))
    _recalculate_all_students_for_course(conn, int(existing["id_curso"]))
    conn.commit()
    return {"mensaje": "Ejercicio eliminado correctamente."}


@router.post("/{id_ejercicio}/responder")
def submit_respuesta(
    id_ejercicio: int,
    payload: RespuestaSubmitRequest,
    user: dict[str, Any] = Depends(require_roles("estudiante")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    ej = conn.execute("SELECT * FROM ejercicios WHERE id_ejercicio = ?", (id_ejercicio,)).fetchone()
    if not ej:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ejercicio no encontrado.")

    submitted = payload.respuesta.strip()
    expected = ej["respuesta_correcta"].strip()
    es_correcta = _normalize_text(submitted) == _normalize_text(expected)
    puntaje = int(ej["puntuacion"]) if es_correcta else 0

    conn.execute(
        """
        INSERT INTO respuestas (id_ejercicio, id_estudiante, respuesta, es_correcta, puntaje_obtenido)
        VALUES (?, ?, ?, ?, ?)
        """,
        (id_ejercicio, user["id_usuario"], submitted, 1 if es_correcta else 0, puntaje),
    )

    progreso = recalculate_course_progress(conn, user["id_usuario"], int(ej["id_curso"]))
    logros = compute_student_achievements(conn, user["id_usuario"])
    conn.commit()

    return {
        "id_ejercicio": id_ejercicio,
        "es_correcta": es_correcta,
        "puntaje_obtenido": puntaje,
        "respuesta_enviada": submitted,
        "respuesta_correcta": expected if es_correcta else None,
        "explicacion": ej["explicacion"] or (
            "¡Excelente razonamiento lógico!"
            if es_correcta
            else "Revisa el enunciado e inténtalo nuevamente. Puedes consultar al Tutor IA si necesitas una pista."
        ),
        "progreso_curso": progreso,
        "logros": logros,
    }
