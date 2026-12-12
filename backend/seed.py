from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from backend.database import get_connection
from backend.security import hash_password
from backend.services.progress import recalculate_course_progress


def seed_database(db_path: Path | None = None, force: bool = False) -> bool:
    """Puebla SQLite con datos iniciales realistas si la tabla usuarios está vacía (o force=True)."""
    conn = get_connection(db_path)
    try:
        existing = conn.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
        if existing > 0 and not force:
            _ensure_default_config(conn)
            conn.commit()
            return False

        if force:
            for table in (
                "respuestas",
                "progreso",
                "inscripciones",
                "contenidos",
                "ejercicios",
                "cursos",
                "tickets_soporte",
                "usuarios",
                "configuracion",
            ):
                conn.execute(f"DELETE FROM {table}")
                conn.execute("DELETE FROM sqlite_sequence WHERE name = ?", (table,))

        _ensure_default_config(conn)

        # 1. Usuarios demo
        users = [
            ("Agustín Alberto Vega Basto", "admin@unad.edu.co", hash_password("Admin123!"), "administrador"),
            ("Disnella Judith Manjarres Jiménez", "docente@unad.edu.co", hash_password("Docente123!"), "docente"),
            ("Laura Gómez", "estudiante@unad.edu.co", hash_password("Estudiante123!"), "estudiante"),
            ("Pedro Martínez", "pedro.martinez@unad.edu.co", hash_password("Estudiante123!"), "estudiante"),
            ("Ana Pérez", "ana.perez@unad.edu.co", hash_password("Estudiante123!"), "estudiante"),
        ]
        user_ids: dict[str, int] = {}
        for nombre, correo, pwd_hash, rol in users:
            cur = conn.execute(
                "INSERT INTO usuarios (nombre, correo, contrasena, rol, activo) VALUES (?, ?, ?, ?, 1)",
                (nombre, correo, pwd_hash, rol),
            )
            user_ids[correo] = int(cur.lastrowid)

        docente_id = user_ids["docente@unad.edu.co"]
        laura_id = user_ids["estudiante@unad.edu.co"]
        pedro_id = user_ids["pedro.martinez@unad.edu.co"]
        ana_id = user_ids["ana.perez@unad.edu.co"]

        # 2. Cursos
        cursos_data = [
            (
                "Lógica Proposicional",
                "Fundamentos de proposiciones simples y compuestas, conectores lógicos, tablas de verdad y leyes de equivalencia.",
                "Pensamiento Lógico",
                "Inicial",
                "brain",
                docente_id,
            ),
            (
                "Secuencias y Series",
                "Identificación de patrones numéricos y lógicos: progresiones aritméticas, geométricas y sucesiones recursivas.",
                "Razonamiento Cuantitativo",
                "Inicial",
                "trending-up",
                docente_id,
            ),
            (
                "Resolución de Acertijos y Razonamiento",
                "Desarrollo del ingenio deductivo mediante silogismos, reglas de inferencia y problemas de lógica aplicada.",
                "Razonamiento Deductivo",
                "Intermedio",
                "puzzle",
                docente_id,
            ),
            (
                "Matemática Discreta y Herramientas Digitales",
                "Introducción a teoría de conjuntos, diagramas de Venn y uso de herramientas digitales para estudiantes de primera matrícula UNAD.",
                "Herramientas Digitales",
                "Inicial",
                "calculator",
                docente_id,
            ),
        ]
        curso_ids: list[int] = []
        for row in cursos_data:
            cur = conn.execute(
                """
                INSERT INTO cursos (nombre, descripcion, categoria, nivel, icono, id_docente)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                row,
            )
            curso_ids.append(int(cur.lastrowid))

        c_logica, c_secuencias, c_acertijos, c_discreta = curso_ids

        # 3. Contenidos de apoyo por curso
        contenidos_data = [
            (
                c_logica,
                "Guía introductoria: Proposiciones y Conectores Lógicos",
                "Resumen práctico de negación (¬), conjunción (∧), disyunción (∨), condicional (→) y bicondicional (↔).",
                "https://es.wikipedia.org/wiki/L%C3%B3gica_proposicional",
                "lectura",
            ),
            (
                c_logica,
                "Cómo construir Tablas de Verdad paso a paso",
                "Videotutorial orientado a estudiantes de primera matrícula para verificar tautologías y contingencias.",
                "https://www.youtube.com/results?search_query=tablas+de+verdad+logica+proposicional",
                "video",
            ),
            (
                c_secuencias,
                "Patrones numéricos: Progresiones Aritméticas y Geométricas",
                "Material descargable con ejemplos resueltos y fórmulas del término general.",
                "https://es.wikipedia.org/wiki/Progresi%C3%B3n_aritm%C3%A9tica",
                "pdf",
            ),
            (
                c_acertijos,
                "Reglas de Inferencia: Modus Ponens y Modus Tollens",
                "Lectura interactiva sobre argumentos válidos y falacias frecuentes.",
                "https://es.wikipedia.org/wiki/Regla_de_inferencia",
                "lectura",
            ),
            (
                c_discreta,
                "Diagramas de Venn y Operaciones entre Conjuntos",
                "Recurso de apoyo para resolver problemas de encuestas y cardinalidad con herramientas digitales.",
                "https://es.wikipedia.org/wiki/Diagrama_de_Venn",
                "enlace",
            ),
        ]
        conn.executemany(
            """
            INSERT INTO contenidos (id_curso, titulo, descripcion, url, tipo)
            VALUES (?, ?, ?, ?, ?)
            """,
            contenidos_data,
        )

        # 4. Ejercicios reales con retroalimentación pedagógica
        ejercicios_data = [
            # Lógica Proposicional
            (
                c_logica,
                "Evaluación del condicional (p → q)",
                "Si la proposición p es Verdadera (V) y la proposición q es Falsa (F), ¿cuál es el valor de verdad de la implicación (p → q)?",
                "opcion_multiple",
                json.dumps(["Verdadero", "Falso", "Indeterminado", "Depende de r"]),
                "Falso",
                "En lógica proposicional, el condicional (p → q) solo es Falso cuando el antecedente p es Verdadero y el consecuente q es Falso.",
                10,
            ),
            (
                c_logica,
                "Ley de De Morgan para la conjunción",
                "¿Cuál de las siguientes expresiones es lógicamente equivalente a ¬(p ∧ q)?",
                "opcion_multiple",
                json.dumps(["¬p ∧ ¬q", "¬p ∨ ¬q", "p ∨ ¬q", "p → q"]),
                "¬p ∨ ¬q",
                "Según la primera Ley de De Morgan, negar una conjunción equivale a la disyunción de las negaciones: ¬(p ∧ q) ≡ ¬p ∨ ¬q.",
                15,
            ),
            (
                c_logica,
                "Identificación de tautología",
                "La expresión (p ∨ ¬p) es siempre verdadera sin importar el valor de verdad de p (es una tautología).",
                "verdadero_falso",
                json.dumps(["Verdadero", "Falso"]),
                "Verdadero",
                "Por el principio del tercero excluido, si p es V entonces (V ∨ F) = V, y si p es F entonces (F ∨ V) = V.",
                10,
            ),
            (
                c_logica,
                "Filas en una tabla de verdad",
                "¿Cuántas filas de combinaciones de valores de verdad tiene una tabla con 3 proposiciones simples (p, q, r)? Escribe solo el número.",
                "respuesta_corta",
                json.dumps([]),
                "8",
                "Una tabla de verdad con n proposiciones simples tiene 2ⁿ filas. Para n = 3, 2³ = 8 filas.",
                15,
            ),
            # Secuencias y Series
            (
                c_secuencias,
                "Serie geométrica binaria",
                "¿Cuál es el siguiente número en la serie: 2, 4, 8, 16, ...?",
                "opcion_multiple",
                json.dumps(["18", "20", "32", "24"]),
                "32",
                "Cada término se obtiene multiplicando el anterior por 2 (razón r = 2). Por tanto, 16 × 2 = 32.",
                10,
            ),
            (
                c_secuencias,
                "Progresión aritmética creciente",
                "Observa la secuencia: 5, 11, 17, 23, ___. ¿Qué número completa la serie?",
                "respuesta_corta",
                json.dumps([]),
                "29",
                "La diferencia constante entre términos consecutivos es +6. Así que 23 + 6 = 29.",
                10,
            ),
            (
                c_secuencias,
                "Sucesión de Fibonacci",
                "En la sucesión 1, 1, 2, 3, 5, 8, 13, ..., ¿el siguiente término es 21?",
                "verdadero_falso",
                json.dumps(["Verdadero", "Falso"]),
                "Verdadero",
                "Cada término es la suma de los dos anteriores: 8 + 13 = 21.",
                10,
            ),
            (
                c_secuencias,
                "Patrón de cuadrados perfectos",
                "¿Qué número continúa en la serie: 1, 4, 9, 16, 25, ...?",
                "opcion_multiple",
                json.dumps(["30", "35", "36", "49"]),
                "36",
                "Corresponde a los cuadrados de los números naturales (1², 2², 3², 4², 5²), así que el siguiente es 6² = 36.",
                15,
            ),
            # Resolución de Acertijos y Razonamiento
            (
                c_acertijos,
                "Acertijo de las manzanas",
                "Si hay 3 manzanas sobre una mesa y tú tomas 2, ¿cuántas manzanas tienes tú?",
                "opcion_multiple",
                json.dumps(["1", "2", "3", "5"]),
                "2",
                "Si tomas 2 manzanas, las que tienes en tu poder son exactamente esas 2.",
                10,
            ),
            (
                c_acertijos,
                "Aplicación de Modus Ponens",
                "Premisa 1: Si estudias lógica diariamente, mejoras tu desempeño académico. Premisa 2: Estudias lógica diariamente. ¿Qué se concluye válidamente?",
                "opcion_multiple",
                json.dumps([
                    "Mejoras tu desempeño académico",
                    "No estudias lógica",
                    "El curso es muy difícil",
                    "No se puede concluir nada",
                ]),
                "Mejoras tu desempeño académico",
                "Por la regla de inferencia Modus Ponens (p → q, p ⊢ q), al cumplirse el antecedente se concluye el consecuente.",
                15,
            ),
            (
                c_acertijos,
                "Evaluación de silogismo",
                "Todos los ingenieros usan pensamiento lógico. Ana es ingeniera. Por lo tanto, Ana usa pensamiento lógico. ¿Es este argumento deductivamente válido?",
                "verdadero_falso",
                json.dumps(["Verdadero", "Falso"]),
                "Verdadero",
                "Es un silogismo categórico válido: la conclusión se desprende necesariamente de las premisas.",
                10,
            ),
            # Matemática Discreta y Herramientas Digitales
            (
                c_discreta,
                "Intersección de conjuntos",
                "Dados A = {1, 2, 3, 4} y B = {3, 4, 5, 6}, ¿cuál es el conjunto intersección A ∩ B?",
                "opcion_multiple",
                json.dumps(["{1, 2}", "{3, 4}", "{1, 2, 3, 4, 5, 6}", "{5, 6}"]),
                "{3, 4}",
                "La intersección A ∩ B contiene únicamente los elementos que pertenecen simultáneamente a ambos conjuntos: 3 y 4.",
                10,
            ),
            (
                c_discreta,
                "Cardinalidad de la unión",
                "En un grupo de primera matrícula, 12 estudiantes usan GeoGebra, 10 usan simuladores de tablas de verdad y 4 usan ambas herramientas. ¿Cuántos usan al menos una? Escribe solo el número.",
                "respuesta_corta",
                json.dumps([]),
                "18",
                "Por principio de inclusión-exclusión: |A ∪ B| = |A| + |B| − |A ∩ B| = 12 + 10 − 4 = 18.",
                15,
            ),
            (
                c_discreta,
                "Simulador y pensamiento computacional",
                "Descomponer un problema complejo en subproblemas más pequeños y manejables es uno de los pilares del pensamiento computacional.",
                "verdadero_falso",
                json.dumps(["Verdadero", "Falso"]),
                "Verdadero",
                "Los cuatro pilares del pensamiento computacional son descomposición, reconocimiento de patrones, abstracción y algoritmos.",
                10,
            ),
        ]

        ejercicio_ids: list[tuple[int, int, str, int]] = []
        for row in ejercicios_data:
            cur = conn.execute(
                """
                INSERT INTO ejercicios (
                    id_curso, titulo, descripcion, tipo, opciones,
                    respuesta_correcta, explicacion, puntuacion
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                row,
            )
            ejercicio_ids.append((int(cur.lastrowid), row[0], row[5], row[7]))

        # 5. Inscripciones iniciales
        inscripciones = [
            (laura_id, c_logica),
            (laura_id, c_secuencias),
            (laura_id, c_acertijos),
            (laura_id, c_discreta),
            (pedro_id, c_logica),
            (pedro_id, c_secuencias),
            (ana_id, c_logica),
            (ana_id, c_discreta),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO inscripciones (id_estudiante, id_curso) VALUES (?, ?)",
            inscripciones,
        )

        # 6. Respuestas de ejemplo distribuidas en días recientes para estadísticas y calificaciones reales
        sample_answers = [
            # Laura: buen avance en Lógica (3/4), Secuencias (2/4), Acertijos (3/3)
            (ejercicio_ids[0][0], laura_id, "Falso", 1, 10, "-4 days"),
            (ejercicio_ids[1][0], laura_id, "¬p ∨ ¬q", 1, 15, "-3 days"),
            (ejercicio_ids[2][0], laura_id, "Verdadero", 1, 10, "-2 days"),
            (ejercicio_ids[4][0], laura_id, "32", 1, 10, "-2 days"),
            (ejercicio_ids[5][0], laura_id, "29", 1, 10, "-1 days"),
            (ejercicio_ids[8][0], laura_id, "2", 1, 10, "-1 days"),
            (ejercicio_ids[9][0], laura_id, "Mejoras tu desempeño académico", 1, 15, "0 days"),
            (ejercicio_ids[10][0], laura_id, "Verdadero", 1, 10, "0 days"),
            # Pedro: avance intermedio
            (ejercicio_ids[0][0], pedro_id, "Falso", 1, 10, "-3 days"),
            (ejercicio_ids[1][0], pedro_id, "¬p ∧ ¬q", 0, 0, "-2 days"),
            (ejercicio_ids[2][0], pedro_id, "Verdadero", 1, 10, "-1 days"),
            (ejercicio_ids[4][0], pedro_id, "32", 1, 10, "0 days"),
            # Ana: iniciando
            (ejercicio_ids[0][0], ana_id, "Falso", 1, 10, "-1 days"),
            (ejercicio_ids[11][0], ana_id, "{3, 4}", 1, 10, "0 days"),
        ]
        for ej_id, est_id, resp, ok, pts, offset in sample_answers:
            conn.execute(
                """
                INSERT INTO respuestas (
                    id_ejercicio, id_estudiante, respuesta, es_correcta, puntaje_obtenido, fecha_respuesta
                )
                VALUES (?, ?, ?, ?, ?, datetime('now', ?))
                """,
                (ej_id, est_id, resp, ok, pts, offset),
            )

        # Recalcular progreso real para todas las inscripciones
        for est_id, c_id in inscripciones:
            recalculate_course_progress(conn, est_id, c_id)

        # Ticket de soporte de ejemplo
        conn.execute(
            """
            INSERT INTO tickets_soporte (id_usuario, nombre_contacto, correo_contacto, asunto, mensaje, estado)
            VALUES (?, ?, ?, ?, ?, 'abierto')
            """,
            (
                pedro_id,
                "Pedro Martínez",
                "pedro.martinez@unad.edu.co",
                "Consulta sobre Leyes de De Morgan",
                "Hola, me gustaría recibir más ejemplos prácticos sobre equivalencias lógicas antes del parcial.",
            ),
        )

        conn.commit()
        return True
    finally:
        conn.close()


def _ensure_default_config(conn: sqlite3.Connection) -> None:
    defaults = [
        ("nombre_plataforma", "Plataforma de Estudio Pensamiento Lógico-Matemático"),
        ("tema", "azul"),
        ("modo_mantenimiento", "false"),
        (
            "mensaje_bienvenida",
            "Integración de tecnologías digitales en el pensamiento lógico y herramientas digitales para estudiantes de primera matrícula en la UNAD UDR Aguachica.",
        ),
    ]
    for clave, valor in defaults:
        conn.execute(
            "INSERT OR IGNORE INTO configuracion (clave, valor) VALUES (?, ?)",
            (clave, valor),
        )
