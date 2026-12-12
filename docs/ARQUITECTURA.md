# Documentación Técnica y Arquitectura

Este documento describe el modelo de datos **SQLite**, la arquitectura de la **API REST (FastAPI)**, el motor del **Chatbot / Tutor IA** y el diseño modular del **Frontend**.

---

## 1. Modelo de Datos SQLite (`backend/schema.sql`)

La base de datos se ejecuta con `PRAGMA foreign_keys = ON` y `PRAGMA journal_mode = WAL` para garantizar integridad referencial y lecturas concurrentes eficientes.

```mermaid
erDiagram
    usuarios ||--o{ cursos : "imparte (id_docente)"
    usuarios ||--o{ inscripciones : "se inscribe"
    cursos ||--o{ inscripciones : "tiene"
    cursos ||--o{ contenidos : "contiene"
    cursos ||--o{ ejercicios : "incluye"
    ejercicios ||--o{ respuestas : "recibe"
    usuarios ||--o{ respuestas : "envía"
    usuarios ||--o{ progreso : "registra"
    cursos ||--o{ progreso : "mide"
    usuarios ||--o{ tickets_soporte : "reporta"

    usuarios {
        INTEGER id_usuario PK
        TEXT nombre
        TEXT correo UK
        TEXT contrasena
        TEXT rol "estudiante | docente | administrador"
        INTEGER activo "0 | 1"
        TEXT fecha_creacion
    }

    cursos {
        INTEGER id_curso PK
        TEXT nombre
        TEXT descripcion
        TEXT categoria
        TEXT nivel "Inicial | Intermedio | Avanzado"
        TEXT icono
        INTEGER id_docente FK
        TEXT fecha_creacion
    }

    inscripciones {
        INTEGER id_inscripcion PK
        INTEGER id_estudiante FK
        INTEGER id_curso FK
        TEXT fecha_inscripcion
    }

    contenidos {
        INTEGER id_contenido PK
        TEXT titulo
        TEXT descripcion
        TEXT url
        TEXT tipo "video | pdf | enlace | lectura"
        INTEGER id_curso FK
        TEXT fecha_creacion
    }

    ejercicios {
        INTEGER id_ejercicio PK
        INTEGER id_curso FK
        TEXT titulo
        TEXT descripcion
        TEXT tipo "opcion_multiple | respuesta_corta | verdadero_falso"
        TEXT opciones "JSON array"
        TEXT respuesta_correcta
        TEXT explicacion
        INTEGER puntuacion
        TEXT fecha_creacion
    }

    respuestas {
        INTEGER id_respuesta PK
        INTEGER id_ejercicio FK
        INTEGER id_estudiante FK
        TEXT respuesta
        INTEGER es_correcta "0 | 1"
        INTEGER puntaje_obtenido
        TEXT fecha_respuesta
    }

    progreso {
        INTEGER id_progreso PK
        INTEGER id_estudiante FK
        INTEGER id_curso FK
        REAL porcentaje_completado
        INTEGER ejercicios_completados
        INTEGER ejercicios_correctos
        INTEGER puntaje_total
        TEXT fecha_actualizacion
    }

    configuracion {
        INTEGER id_configuracion PK
        TEXT clave UK
        TEXT valor
    }

    tickets_soporte {
        INTEGER id_ticket PK
        INTEGER id_usuario FK
        TEXT nombre_contacto
        TEXT correo_contacto
        TEXT asunto
        TEXT mensaje
        TEXT estado "abierto | en_proceso | resuelto"
        TEXT fecha_creacion
    }
```

### Reglas de integridad destacadas
- `inscripciones` y `progreso` tienen restricción `UNIQUE (id_estudiante, id_curso)`.
- Eliminar un `curso` elimina en cascada (`ON DELETE CASCADE`) sus contenidos, ejercicios, inscripciones, respuestas y progreso.
- Eliminar un `docente` deja `cursos.id_docente = NULL` (`ON DELETE SET NULL`) para no perder cursos históricos.
- El progreso en `progreso` se recalcula automáticamente en `backend/services/progress.py` tomando el mejor intento de cada ejercicio del curso, evitando doble conteo de puntos.

---

## 2. Seguridad y Autenticación (`backend/security.py`, `backend/dependencies.py`)

1. **Hashing de contraseñas:** `PBKDF2-HMAC-SHA256` con 260 000 iteraciones, salt aleatorio de 16 bytes por usuario y comparación en tiempo constante (`hmac.compare_digest`).
2. **Tokens JWT (`HS256`):** firmados con `JWT_SECRET` (configurable vía `.env`), con vigencia por defecto de 24 horas (`JWT_EXP_HOURS`).
3. **Autorización por rol:** dependencia `require_roles(...)` aplicada en cada router; además los ejercicios ocultan `respuesta_correcta` cuando consulta un estudiante.
4. **Modo mantenimiento:** cuando `configuracion.modo_mantenimiento = 'true'`, `/api/auth/login` y `/api/auth/register` devuelven `503 Service Unavailable` a estudiantes y docentes, permitiendo únicamente el ingreso de administradores.

---

## 3. Referencia de Endpoints REST (27 rutas)

### Autenticación (`/api/auth`)
| Método | Ruta | Acceso | Descripción |
| --- | --- | --- | --- |
| `POST` | `/api/auth/login` | Público | Valida credenciales y retorna JWT + datos del usuario |
| `POST` | `/api/auth/register` | Público | Registra un nuevo estudiante y lo inscribe en el primer curso |
| `GET` | `/api/auth/me` | Autenticado | Devuelve el perfil del usuario actual |
| `PUT` | `/api/auth/me` | Autenticado | Actualiza nombre, correo y/o contraseña (verificando clave actual) |

### Cursos e Inscripciones (`/api/cursos`)
| Método | Ruta | Acceso | Descripción |
| --- | --- | --- | --- |
| `GET` | `/api/cursos` | Autenticado | Lista cursos con conteos y progreso del usuario |
| `GET` | `/api/cursos/{id_curso}` | Autenticado | Detalle del curso con contenidos y ejercicios |
| `POST` | `/api/cursos` | Docente / Admin | Crea un nuevo curso |
| `PUT` | `/api/cursos/{id_curso}` | Docente / Admin | Actualiza un curso existente |
| `DELETE` | `/api/cursos/{id_curso}` | Docente / Admin | Elimina un curso y sus dependencias |
| `POST` | `/api/cursos/{id_curso}/inscribir` | Estudiante | Inscribe al estudiante e inicializa progreso |
| `DELETE` | `/api/cursos/{id_curso}/inscribir` | Estudiante | Cancela inscripción del curso |

### Contenidos (`/api/contenidos`)
| Método | Ruta | Acceso | Descripción |
| --- | --- | --- | --- |
| `GET` | `/api/contenidos` | Autenticado | Lista contenidos (filtro opcional `?id_curso=`) |
| `POST` | `/api/contenidos` | Docente / Admin | Publica un material (`video`, `pdf`, `enlace`, `lectura`) |
| `PUT` | `/api/contenidos/{id_contenido}` | Docente / Admin | Edita un contenido |
| `DELETE` | `/api/contenidos/{id_contenido}` | Docente / Admin | Elimina un contenido |

### Ejercicios (`/api/ejercicios`)
| Método | Ruta | Acceso | Descripción |
| --- | --- | --- | --- |
| `GET` | `/api/ejercicios` | Autenticado | Lista ejercicios (filtro opcional `?id_curso=`) |
| `POST` | `/api/ejercicios` | Docente / Admin | Crea ejercicio y recalcula porcentajes del curso |
| `PUT` | `/api/ejercicios/{id_ejercicio}` | Docente / Admin | Edita ejercicio y recalcula progreso |
| `DELETE` | `/api/ejercicios/{id_ejercicio}` | Docente / Admin | Elimina ejercicio y recalcula progreso |
| `POST` | `/api/ejercicios/{id_ejercicio}/responder` | Estudiante | Evalúa respuesta, guarda intento, actualiza progreso y logros |

### Estudiante y Docente (`/api/estudiante`, `/api/docente`)
| Método | Ruta | Acceso | Descripción |
| --- | --- | --- | --- |
| `GET` | `/api/estudiante/progreso` | Autenticado | Resumen global, avance por curso, 6 logros e historial reciente |
| `GET` | `/api/docente/resumen` | Docente / Admin | KPIs generales para el dashboard docente |
| `GET` | `/api/docente/estudiantes` | Docente / Admin | Listado filtrable (`?busqueda=&id_curso=`) |
| `GET` | `/api/docente/estudiantes/{id}` | Docente / Admin | Detalle de cursos y últimas respuestas de un estudiante |
| `GET` | `/api/docente/calificaciones` | Docente / Admin | Entregas filtrables (`?id_curso=&estudiante=&solo_correctas=`) |

### Administración y Plataforma (`/api/admin`, `/api`)
| Método | Ruta | Acceso | Descripción |
| --- | --- | --- | --- |
| `GET` / `POST` | `/api/admin/usuarios` | Admin | Lista o crea usuarios de cualquier rol |
| `PUT` / `DELETE` | `/api/admin/usuarios/{id}` | Admin | Edita/activa/desactiva o elimina usuarios (protege cuenta propia) |
| `GET` | `/api/admin/estadisticas` | Admin | Métricas globales, serie diaria (7 días) y avance por curso |
| `GET` / `PUT` | `/api/admin/configuracion` | Admin | Consulta o guarda nombre, tema, mensaje y modo mantenimiento |
| `GET` / `PUT` | `/api/admin/tickets` (`/{id}`) | Admin | Lista tickets de soporte y actualiza su estado |
| `POST` | `/api/admin/reset-demo` | Admin | Restaura SQLite a los datos iniciales de demostración |
| `GET` | `/api/public/config` | Público | Configuración pública (nombre, tema, modo mantenimiento) |
| `POST` | `/api/soporte` | Público / Auth | Registra un ticket de soporte en SQLite |
| `POST` | `/api/ia/chat` | Público / Auth | Consulta al Chatbot / Tutor IA híbrido |
| `GET` | `/api/health` | Público | Verificación de salud (`{"status":"ok","database":"sqlite"}`) |

---

## 4. Motor del Chatbot y Tutor IA (`backend/services/ai_tutor.py`, `frontend/js/chatbot.js`)

El asistente combina dos capas:
1. **Capa de Preguntas y Respuestas Rápidas en el cliente (`frontend/js/chatbot.js`):**
   - Inyectada automáticamente en las **16 páginas** desde `initSharedWidgets()`.
   - Agrupa preguntas rápidas en 3 pestañas (*Mi guía por rol*, *Pensamiento Lógico*, *Plataforma*), muestra respuestas inmediatas con botones de navegación a módulos, chips de seguimiento y guarda el historial en `sessionStorage` por usuario.
2. **Motor lógico-matemático e IA en el servidor (`backend/services/ai_tutor.py`):**
   - **Evaluador de tablas de verdad:** parser descendente recursivo propio (sin `eval()`) para variables `p, q, r, s` y operadores `¬/~/!/not`, `∧/&/and`, `∨/|/or`, `->/→`, `<->/↔`. Clasifica automáticamente en *Tautología*, *Contradicción* o *Contingencia*.
   - **Analizador de secuencias numéricas:** identifica progresiones aritméticas, geométricas, cuadráticas de segundo orden y patrones aditivos tipo Fibonacci.
   - **Consultas SQLite en vivo:** responde sobre cursos disponibles, progreso del estudiante y métricas generales.
   - **Conector LLM opcional:** si `AI_API_KEY` está configurada en `.env`, consulta el endpoint externo con fallback automático al tutor integrado ante cualquier fallo de red.

---

## 5. Arquitectura del Frontend (`frontend/`)

- **Cero dependencias de compilación:** HTML5 semántico + CSS3 moderno + ES Modules servidos directamente por FastAPI.
- **Modo Claro/Oscuro sin FOUC:** `<meta name="color-scheme" content="light dark">` + script inline mínimo en `<head>`, tokens `light-dark()` con fallback `@media (prefers-color-scheme: dark)` y sincronización entre pestañas con `window.addEventListener("storage")`.
- **Seguridad XSS:** todos los valores provenientes de la API se escapan mediante `escapeHtml()` o `textContent` antes de insertarse en el DOM.
- **Accesibilidad y rendimiento:** diálogos nativos `<dialog closedby="any">`, tablas responsivas con Container Queries (`@container (width < 640px)`), validación `:user-invalid` / `:user-valid`, animaciones en compositor (`frontend/js/motion.js`) y respeto automático a `prefers-reduced-motion` y `forced-colors`.
