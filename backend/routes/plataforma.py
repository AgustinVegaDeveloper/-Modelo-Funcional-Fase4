from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from backend.database import get_db
from backend.dependencies import get_optional_user
from backend.routes.admin import read_config_dict
from backend.schemas import AIChatRequest, TicketSoporteCreateRequest
from backend.services.ai_tutor import generate_ai_reply

router = APIRouter(prefix="/api", tags=["Plataforma"])


@router.get("/public/config")
def get_public_config(conn: sqlite3.Connection = Depends(get_db)) -> dict[str, Any]:
    return read_config_dict(conn)


@router.post("/soporte", status_code=status.HTTP_201_CREATED)
def create_support_ticket(
    payload: TicketSoporteCreateRequest,
    user: dict[str, Any] | None = Depends(get_optional_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    nombre = (payload.nombre_contacto or (user["nombre"] if user else "")).strip()
    correo = (payload.correo_contacto or (user["correo"] if user else "")).strip().lower()
    if not nombre or not correo or "@" not in correo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Proporciona un nombre y un correo electrónico válido para responderte.",
        )

    cur = conn.execute(
        """
        INSERT INTO tickets_soporte (id_usuario, nombre_contacto, correo_contacto, asunto, mensaje, estado)
        VALUES (?, ?, ?, ?, ?, 'abierto')
        """,
        (
            user["id_usuario"] if user else None,
            nombre,
            correo,
            payload.asunto.strip(),
            payload.mensaje.strip(),
        ),
    )
    conn.commit()
    return {
        "id_ticket": int(cur.lastrowid),
        "mensaje": "Tu solicitud de soporte fue registrada. El equipo UNAD UDR Aguachica te responderá pronto.",
    }


@router.post("/ia/chat")
async def chat_with_ai(
    payload: AIChatRequest,
    user: dict[str, Any] | None = Depends(get_optional_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    return await generate_ai_reply(
        conn=conn,
        message=payload.mensaje,
        user=user,
        contexto_pagina=payload.contexto_pagina,
    )
