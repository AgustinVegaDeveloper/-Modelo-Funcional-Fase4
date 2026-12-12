from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

BACKEND_DIR = BASE_DIR / "backend"
FRONTEND_DIR = BASE_DIR / "frontend"
DATA_DIR = BACKEND_DIR / "data"
SCHEMA_PATH = BACKEND_DIR / "schema.sql"


def get_database_path() -> Path:
    custom = os.getenv("DATABASE_PATH")
    if custom:
        path = Path(custom)
        if not path.is_absolute():
            path = BASE_DIR / path
        return path
    return DATA_DIR / "plataforma.db"


JWT_SECRET = os.getenv("JWT_SECRET", "unad-udr-aguachica-pensamiento-logico-clave-dev-2026")
JWT_EXP_HOURS = int(os.getenv("JWT_EXP_HOURS", "24"))

# Configuración opcional para conectar un modelo de IA externo compatible con OpenAI / Ollama
AI_API_KEY = os.getenv("AI_API_KEY", "").strip()
AI_API_URL = os.getenv("AI_API_URL", "https://api.openai.com/v1/chat/completions").strip()
AI_MODEL = os.getenv("AI_MODEL", "gpt-4o-mini").strip()
