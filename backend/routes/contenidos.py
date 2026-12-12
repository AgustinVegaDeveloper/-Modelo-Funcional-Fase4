from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.database import get_db
from backend.dependencies import get_current_user, require_roles
from backend.schemas import ContenidoCreateRequest, ContenidoUpdateRequest

router = APIRouter(prefix="/api/contenidos", tags=["Contenidos"])


@router.get("")
def list_contenidos(
    id_curso: int | None = Query(default=None),
    _user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, Any]]:
    if id_curso is not None:
        rows = conn.execute(
            """
            SELECT ct.id_contenido, ct.titulo, ct.descripcion, ct.url, ct.tipo,
                   ct.id_curso, c.nombre AS nombre_curso, ct.fecha_creacion
            FROM contenidos ct
            JOIN cursos c ON c.id_curso = ct.id_curso
            WHERE ct.id_curso = ?
            ORDER BY ct.id_contenido DESC
            """,
            (id_curso,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT ct.id_contenido, ct.titulo, ct.descripcion, ct.url, ct.tipo,
                   ct.id_curso, c.nombre AS nombre_curso, ct.fecha_creacion
            FROM contenidos ct
            JOIN cursos c ON c.id_curso = ct.id_curso
            ORDER BY ct.id_contenido DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_contenido(
    payload: ContenidoCreateRequest,
    _user: dict[str, Any] = Depends(require_roles("docente", "administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    course = conn.execute("SELECT id_curso FROM cursos WHERE id_curso = ?", (payload.id_curso,)).fetchone()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="El curso seleccionado no existe.")

    cur = conn.execute(
        """
        INSERT INTO contenidos (id_curso, titulo, descripcion, url, tipo)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            payload.id_curso,
            payload.titulo.strip(),
            payload.descripcion.strip(),
            payload.url.strip(),
            payload.tipo,
        ),
    )
    conn.commit()
    row = conn.execute(
        """
        SELECT ct.id_contenido, ct.titulo, ct.descripcion, ct.url, ct.tipo,
               ct.id_curso, c.nombre AS nombre_curso, ct.fecha_creacion
        FROM contenidos ct
        JOIN cursos c ON c.id_curso = ct.id_curso
        WHERE ct.id_contenido = ?
        """,
        (int(cur.lastrowid),),
    ).fetchone()
    return dict(row)


@router.put("/{id_contenido}")
def update_contenido(
    id_contenido: int,
    payload: ContenidoUpdateRequest,
    _user: dict[str, Any] = Depends(require_roles("docente", "administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    existing = conn.execute("SELECT * FROM contenidos WHERE id_contenido = ?", (id_contenido,)).fetchone()
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contenido no encontrado.")

    id_curso = payload.id_curso if payload.id_curso is not None else existing["id_curso"]
    course = conn.execute("SELECT id_curso FROM cursos WHERE id_curso = ?", (id_curso,)).fetchone()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="El curso seleccionado no existe.")

    conn.execute(
        """
        UPDATE contenidos
        SET id_curso = ?, titulo = ?, descripcion = ?, url = ?, tipo = ?
        WHERE id_contenido = ?
        """,
        (
            id_curso,
            payload.titulo.strip() if payload.titulo is not None else existing["titulo"],
            payload.descripcion.strip() if payload.descripcion is not None else existing["descripcion"],
            payload.url.strip() if payload.url is not None else existing["url"],
            payload.tipo if payload.tipo is not None else existing["tipo"],
            id_contenido,
        ),
    )
    conn.commit()
    row = conn.execute(
        """
        SELECT ct.id_contenido, ct.titulo, ct.descripcion, ct.url, ct.tipo,
               ct.id_curso, c.nombre AS nombre_curso, ct.fecha_creacion
        FROM contenidos ct
        JOIN cursos c ON c.id_curso = ct.id_curso
        WHERE ct.id_contenido = ?
        """,
        (id_contenido,),
    ).fetchone()
    return dict(row)


@router.delete("/{id_contenido}")
def delete_contenido(
    id_contenido: int,
    _user: dict[str, Any] = Depends(require_roles("docente", "administrador")),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, str]:
    cur = conn.execute("DELETE FROM contenidos WHERE id_contenido = ?", (id_contenido,))
    conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contenido no encontrado.")
    return {"mensaje": "Contenido eliminado correctamente."}
