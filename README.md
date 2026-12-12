# Plataforma de Estudio Pensamiento Lógico-Matemático (UNAD UDR Aguachica)

> **Integración de tecnologías digitales en el pensamiento lógico y herramientas digitales para estudiantes de primera matrícula en la UNAD UDR Aguachica.**

- **Autores:** Agustín Alberto Vega Basto · Disnella Judith Manjarres Jiménez
- **Nivel:** Modelo Funcional Fase 4 (TRL5) — v2.0
- **Stack:** Python 3.11+ · FastAPI · **SQLite** · HTML5 / CSS3 moderno / JavaScript modular (ES Modules)

---

## Características principales

### 1. Base de datos SQLite lista para usar (`backend/schema.sql`)
- Migrada completamente a **SQLite** (un solo archivo portable `backend/data/plataforma.db`, sin necesidad de instalar motores externos).
- Esquema relacional normalizado de **9 tablas** (`usuarios`, `cursos`, `inscripciones`, `contenidos`, `ejercicios`, `respuestas`, `progreso`, `configuracion`, `tickets_soporte`) con claves foráneas reales (`PRAGMA foreign_keys = ON`), modo `WAL` e índices optimizados.
- **Semilla automática idempotente** (`backend/seed.py`): al arrancar por primera vez crea usuarios demo, 4 cursos (Lógica Proposicional, Secuencias y Series, Resolución de Acertijos y Matemática Discreta/Herramientas Digitales), materiales de apoyo y 14 ejercicios con explicaciones pedagógicas.

### 2. Backend FastAPI con seguridad real (`backend/`)
- Contraseñas protegidas con **`PBKDF2-HMAC-SHA256`** + salt aleatorio y sesiones firmadas con **JWT (`HS256`)**.
- Control de acceso por rol (`estudiante`, `docente`, `administrador`), registro de nuevos estudiantes y soporte real de **modo mantenimiento**.
- **27 endpoints REST** documentados automáticamente con Swagger (`/docs`) y ReDoc (`/redoc`).
- Cálculo automático de **progreso por curso** y **6 logros desbloqueables** según el desempeño real almacenado en SQLite.

### 3. Módulos completos para los 3 roles (`frontend/`)
- **Estudiante:** dashboard con métricas y avance, catálogo/inscripción de cursos con visor de materiales (videos, PDFs, lecturas y enlaces), motor interactivo de ejercicios (opción múltiple, verdadero/falso y respuesta corta con retroalimentación inmediata y celebración visual), historial de respuestas, logros y configuración de cuenta.
- **Docente:** dashboard con indicadores, CRUD completo de cursos, constructor dinámico de ejercicios (con edición y vista por curso), directorio de estudiantes con filtros y detalle individual, y consulta filtrable de calificaciones.
- **Administrador:** panel general, CRUD de usuarios (roles, contraseñas y activación/desactivación), publicación de contenidos de apoyo, estadísticas reales con gráficas de actividad y avance por curso, gestión de tickets de soporte, configuración global de la plataforma y restauración de datos demo.

### 4. Chatbot con Preguntas y Respuestas Rápidas + Tutor IA Híbrido
- **Visible en los 16 módulos** (portada, Estudiante, Docente y Administrador) mediante botón flotante en la esquina inferior derecha, botón en la barra superior y casilla inferior.
- Panel no-modal (no bloquea el ejercicio ni el formulario) con historial de sesión, pestañas de **preguntas rápidas adaptadas al rol**, botones de acceso directo a módulos y chips de seguimiento.
- **Motor híbrido (`backend/services/ai_tutor.py`):** funciona 100% offline evaluando **tablas de verdad** (ej. `(p ∧ q) -> r`), detectando **secuencias numéricas** (aritméticas, geométricas, cuadráticas y Fibonacci) y consultando datos reales de SQLite; opcionalmente se conecta a un modelo externo (OpenAI / Ollama / compatible) vía `.env`.

### 5. Diseño moderno con Modo Claro / Oscuro y animaciones
- Botón **Oscuro / Claro** accesible en todas las vistas, respetando por defecto el sistema operativo y guardando preferencia sin parpadeo al recargar (FOUC).
- Paletas modernas **Porcelain Crystal** (claro) y **Obsidian Aurora** (oscuro), superficies *glassmorphism*, acento institucional configurable (`azul`, `verde`, `oscuro`), encabezados diferenciados por rol e íconos SVG 100% offline.
- Animaciones en compositor (`opacity`/`transform`): fondo aurora suave, efecto *spotlight* al cursor en tarjetas, conteo animado en KPIs, *shimmer* en barras de progreso, modales `<dialog>` y panel de Chatbot con entrada/salida fluida y respeto estricto a `prefers-reduced-motion` y alto contraste.

---

## Estructura del proyecto

```text
.
├── pyproject.toml                  # Dependencias y configuración de pytest (uv)
├── .env.example                    # Plantilla de variables de entorno opcionales
├── README.md                       # Guía principal
├── docs/
│   └── ARQUITECTURA.md             # Diagrama ER SQLite, referencia de API y arquitectura
├── backend/
│   ├── main.py                     # App FastAPI, lifespan SQLite y entrega del frontend
│   ├── config.py                   # Rutas, JWT y configuración opcional de IA externa
│   ├── database.py                 # Conexión SQLite (foreign_keys=ON, WAL) e inicialización
│   ├── schema.sql                  # Esquema DDL completo para SQLite
│   ├── seed.py                     # Datos iniciales de demostración
│   ├── security.py                 # PBKDF2-HMAC-SHA256 y JWT HS256
│   ├── dependencies.py             # Autenticación y guardas de rol FastAPI
│   ├── schemas.py                  # Validación con Pydantic v2
│   ├── routes/
│   │   ├── auth.py                 # Login, registro y perfil
│   │   ├── cursos.py               # CRUD cursos e inscripciones
│   │   ├── contenidos.py           # CRUD materiales de apoyo
│   │   ├── ejercicios.py           # CRUD ejercicios y evaluación automática
│   │   ├── estudiantes.py          # Progreso, logros e historial
│   │   ├── docentes.py             # Resumen, estudiantes y calificaciones
│   │   ├── admin.py                # Usuarios, estadísticas, configuración, tickets y reset
│   │   └── plataforma.py           # Configuración pública, soporte y chat IA
│   └── services/
│       ├── progress.py             # Recálculo de progreso y logros dinámicos
│       └── ai_tutor.py             # Tutor lógico-matemático offline + conector LLM opcional
├── frontend/
│   ├── index.html                  # Portada UNAD + Login / Registro + accesos demo
│   ├── estudiante_*.html           # 5 vistas de Estudiante
│   ├── docente_*.html              # 5 vistas de Docente
│   ├── admin_*.html                # 5 vistas de Administrador
│   ├── css/
│   │   └── style.css               # Sistema visual claro/oscuro, glassmorphism y animaciones
│   └── js/
│       ├── api.js                  # Cliente fetch JWT, tema y guardas de sesión
│       ├── components.js           # Íconos SVG, toasts, modales <dialog> y soporte
│       ├── chatbot.js              # Chatbot flotante con FAQ por rol y Tutor IA
│       ├── motion.js               # Aurora, spotlight, count-up KPI y celebración
│       ├── layout.js               # Header compartido por rol y helpers UI
│       ├── auth.js                 # Lógica de autenticación
│       ├── estudiante.js           # Lógica de los 5 módulos de Estudiante
│       ├── docente.js              # Lógica de los 5 módulos de Docente
│       └── admin.js                # Lógica de los 5 módulos de Administrador
└── tests/
    └── test_api.py                 # Suite automatizada con pytest + TestClient
```

---

## Instalación y ejecución rápida

Requisitos: **Python 3.11+** y [`uv`](https://docs.astral.sh/uv/) (también funciona con `pip`/`venv`).

### Con `uv` (recomendado)

```bash
uv sync
uv run uvicorn backend.main:app --reload
```

> **Nota:** Si el puerto `8000` ya está ocupado por otro servicio en tu equipo, levántalo en otro puerto, por ejemplo el `8001`:
> ```bash
> uv run uvicorn backend.main:app --host 127.0.0.1 --port 8001 --reload
> ```

Abre en tu navegador:
- **Plataforma web:** http://127.0.0.1:8000 (o `8001` si elegiste ese puerto)
- **Documentación API (Swagger):** http://127.0.0.1:8000/docs
- **Estado del servicio:** http://127.0.0.1:8000/api/health

La base de datos SQLite se crea y siembra automáticamente en `backend/data/plataforma.db` en el primer arranque.

---

## Cuentas de demostración precargadas

También están disponibles como botones de acceso rápido en la pantalla de inicio (`index.html`):

| Rol | Correo | Contraseña |
| --- | --- | --- |
| **Estudiante** | `estudiante@unad.edu.co` | `Estudiante123!` |
| **Docente** | `docente@unad.edu.co` | `Docente123!` |
| **Administrador** | `admin@unad.edu.co` | `Admin123!` |

Otras cuentas de estudiantes incluidas en la semilla: `pedro.martinez@unad.edu.co` y `ana.perez@unad.edu.co` (contraseña `Estudiante123!`).

---

## Variables de entorno opcionales (`.env`)

Copia `.env.example` a `.env` si deseas personalizar el secreto JWT, la ruta de SQLite o conectar un proveedor de IA externo (OpenAI, Ollama o cualquier endpoint compatible con `/v1/chat/completions`):

```env
JWT_SECRET=tu-clave-secreta-segura
DATABASE_PATH=backend/data/plataforma.db

# Opcional: si se omite, el Chatbot/Tutor IA funciona 100% offline
AI_API_KEY=sk-...
AI_API_URL=https://api.openai.com/v1/chat/completions
AI_MODEL=gpt-4o-mini
```

---

## Pruebas automatizadas

```bash
uv run pytest -v
```

Las pruebas usan una base de datos SQLite temporal aislada por ejecución y cubren autenticación, permisos por rol, CRUD de cursos/contenidos/ejercicios/usuarios, cálculo de progreso y logros, tickets de soporte, modo mantenimiento, restauración demo y motor lógico del Chatbot/Tutor IA.

Para detalles técnicos de la base de datos (diagrama ER), todos los endpoints y arquitectura interna, consulta [`docs/ARQUITECTURA.md`](docs/ARQUITECTURA.md).
