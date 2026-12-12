from __future__ import annotations

import itertools
import re
import sqlite3
from typing import Any

import httpx

from backend.config import AI_API_KEY, AI_API_URL, AI_MODEL

# --- Evaluador seguro de lógica proposicional (sin eval inseguro) ---

_TOKEN_REGEX = re.compile(
    r"\s*(<->|↔|->|→|∧|&{1,2}|\^|∨|\|{1,2}|¬|~|!|\(|\)|[A-Za-z]+)\s*"
)


def _tokenize_logic(expr: str) -> list[tuple[str, str]] | None:
    pos = 0
    tokens: list[tuple[str, str]] = []
    length = len(expr)
    while pos < length:
        match = _TOKEN_REGEX.match(expr, pos)
        if not match:
            return None
        raw = match.group(1)
        pos = match.end()
        low = raw.lower()
        if raw in ("(", ")"):
            tokens.append((raw, raw))
        elif raw in ("¬", "~", "!") or low == "not":
            tokens.append(("NOT", raw))
        elif raw in ("∧", "&", "&&", "^") or low == "and":
            tokens.append(("AND", raw))
        elif raw in ("∨", "|", "||") or low == "or":
            tokens.append(("OR", raw))
        elif raw in ("->", "→"):
            tokens.append(("IMP", raw))
        elif raw in ("<->", "↔"):
            tokens.append(("IFF", raw))
        elif len(raw) == 1 and raw.lower() in ("p", "q", "r", "s"):
            tokens.append(("VAR", raw.lower()))
        else:
            return None
    return tokens if tokens else None


class _LogicParser:
    def __init__(self, tokens: list[tuple[str, str]], env: dict[str, bool]) -> None:
        self.tokens = tokens
        self.env = env
        self.idx = 0

    def _peek(self) -> tuple[str, str] | None:
        return self.tokens[self.idx] if self.idx < len(self.tokens) else None

    def _consume(self, expected: str | None = None) -> tuple[str, str]:
        tok = self._peek()
        if tok is None or (expected and tok[0] != expected):
            raise ValueError("Sintaxis lógica inválida")
        self.idx += 1
        return tok

    def parse(self) -> bool:
        val = self._iff()
        if self._peek() is not None:
            raise ValueError("Tokens inesperados al final de la expresión")
        return val

    def _iff(self) -> bool:
        left = self._imp()
        while (tok := self._peek()) and tok[0] == "IFF":
            self._consume("IFF")
            right = self._imp()
            left = left == right
        return left

    def _imp(self) -> bool:
        left = self._or()
        if (tok := self._peek()) and tok[0] == "IMP":
            self._consume("IMP")
            right = self._imp()  # asociativa a la derecha
            return (not left) or right
        return left

    def _or(self) -> bool:
        left = self._and()
        while (tok := self._peek()) and tok[0] == "OR":
            self._consume("OR")
            right = self._and()
            left = left or right
        return left

    def _and(self) -> bool:
        left = self._not()
        while (tok := self._peek()) and tok[0] == "AND":
            self._consume("AND")
            right = self._not()
            left = left and right
        return left

    def _not(self) -> bool:
        if (tok := self._peek()) and tok[0] == "NOT":
            self._consume("NOT")
            return not self._not()
        return self._atom()

    def _atom(self) -> bool:
        tok = self._peek()
        if not tok:
            raise ValueError("Expresión incompleta")
        if tok[0] == "VAR":
            self._consume("VAR")
            return self.env[tok[1]]
        if tok[0] == "(":
            self._consume("(")
            val = self._iff()
            self._consume(")")
            return val
        raise ValueError("Símbolo inesperado")


def _try_truth_table(message: str) -> str | None:
    # Buscar expresiones explícitas entre comillas, después de ":" o en todo el mensaje
    candidates: list[str] = []
    if ":" in message:
        candidates.append(message.split(":", 1)[1].strip().rstrip("?."))
    candidates.extend(re.findall(r"[`\"']([^`\"']+)[`\"']", message))
    # Buscar fragmentos que contengan conectores lógicos
    logic_matches = re.findall(
        r"[\(\)¬~!pqrspqrsPQRSPQRS\s]*(?:<->|↔|->|→|∧|∨|&&|\|\||\band\b|\bor\b|\bnot\b)[\(\)¬~!pqrsPQRS\s<>\-→↔∧∨&|andortNOTANDOR]*",
        message,
    )
    candidates.extend(m.strip().rstrip("?.") for m in logic_matches if m.strip())
    candidates.append(message.strip().rstrip("?."))

    for expr in candidates:
        if len(expr) < 3 or len(expr) > 80:
            continue
        tokens = _tokenize_logic(expr)
        if not tokens:
            continue
        variables = sorted({val for kind, val in tokens if kind == "VAR"})
        has_operator = any(kind in ("NOT", "AND", "OR", "IMP", "IFF") for kind, _ in tokens)
        if not variables or len(variables) > 4 or not has_operator:
            continue

        try:
            rows: list[tuple[tuple[bool, ...], bool]] = []
            for combo in itertools.product([True, False], repeat=len(variables)):
                env = dict(zip(variables, combo, strict=True))
                res = _LogicParser(tokens, env).parse()
                rows.append((combo, res))
        except ValueError:
            continue

        header = " | ".join(v.upper() for v in variables) + f" | {expr}"
        sep = "-" * len(header)
        lines = [header, sep]
        true_count = 0
        for combo, res in rows:
            if res:
                true_count += 1
            vals = " | ".join("V" if b else "F" for b in combo)
            lines.append(f"{vals} | {'V' if res else 'F'}")

        if true_count == len(rows):
            clasificacion = "Tautología (siempre es verdadera)."
        elif true_count == 0:
            clasificacion = "Contradicción (siempre es falsa)."
        else:
            false_count = len(rows) - true_count
            v_lbl = "verdadera" if true_count == 1 else "verdaderas"
            f_lbl = "falsa" if false_count == 1 else "falsas"
            clasificacion = f"Contingencia ({true_count} {v_lbl} y {false_count} {f_lbl})."

        table_str = "\n".join(lines)
        return (
            f"Aquí tienes la tabla de verdad para `{expr}`:\n\n"
            f"{table_str}\n\n"
            f"Clasificación: {clasificacion}"
        )
    return None


def _try_sequence_analyzer(message: str) -> str | None:
    # Detectar al menos 3 números separados por comas o espacios en consultas sobre series/secuencias
    nums_raw = re.findall(r"-?\d+(?:\.\d+)?", message)
    if len(nums_raw) < 3:
        return None
    has_seq_context = any(
        kw in message.lower()
        for kw in ("serie", "secuencia", "siguiente", "patrón", "patron", "sucesión", "sucesion", ",")
    )
    if not has_seq_context:
        return None

    nums = [float(x) for x in nums_raw[:12]]
    fmt = lambda n: str(int(n)) if n.is_integer() else f"{n:.2f}"

    # 1. Progresión aritmética (diferencia constante)
    diffs = [round(nums[i + 1] - nums[i], 6) for i in range(len(nums) - 1)]
    if len(set(diffs)) == 1:
        d = diffs[0]
        next_val = nums[-1] + d
        sign = "+" if d >= 0 else ""
        return (
            f"Detecté una **progresión aritmética** en {', '.join(fmt(n) for n in nums)}.\n"
            f"• Diferencia constante: {sign}{fmt(d)} entre cada término.\n"
            f"• Siguiente número: {fmt(nums[-1])} {sign}{fmt(d)} = **{fmt(next_val)}**."
        )

    # 2. Progresión geométrica (razón constante)
    if all(n != 0 for n in nums[:-1]):
        ratios = [round(nums[i + 1] / nums[i], 6) for i in range(len(nums) - 1)]
        if len(set(ratios)) == 1:
            r = ratios[0]
            next_val = nums[-1] * r
            return (
                f"Detecté una **progresión geométrica** en {', '.join(fmt(n) for n in nums)}.\n"
                f"• Razón constante: ×{fmt(r)} entre cada término.\n"
                f"• Siguiente número: {fmt(nums[-1])} × {fmt(r)} = **{fmt(next_val)}**."
            )

    # 3. Secuencia cuadrática (segunda diferencia constante)
    if len(diffs) >= 2:
        second_diffs = [round(diffs[i + 1] - diffs[i], 6) for i in range(len(diffs) - 1)]
        if len(set(second_diffs)) == 1:
            next_diff = diffs[-1] + second_diffs[0]
            next_val = nums[-1] + next_diff
            return (
                f"Detecté una **secuencia de segundo orden (cuadrática)** en {', '.join(fmt(n) for n in nums)}.\n"
                f"• Primeras diferencias: {', '.join(fmt(x) for x in diffs)} (crecen de {fmt(second_diffs[0])} en {fmt(second_diffs[0])}).\n"
                f"• Siguiente diferencia: {fmt(next_diff)}, así que el siguiente número es **{fmt(next_val)}**."
            )

    # 4. Tipo Fibonacci (cada término es la suma de los dos anteriores)
    if len(nums) >= 4 and all(
        abs(nums[i] - (nums[i - 1] + nums[i - 2])) < 1e-6 for i in range(2, len(nums))
    ):
        next_val = nums[-1] + nums[-2]
        return (
            f"Detecté un **patrón aditivo tipo Fibonacci** en {', '.join(fmt(n) for n in nums)}.\n"
            f"• Cada término es la suma de los dos anteriores.\n"
            f"• Siguiente número: {fmt(nums[-2])} + {fmt(nums[-1])} = **{fmt(next_val)}**."
        )

    return None


def _offline_tutor_reply(
    conn: sqlite3.Connection,
    message: str,
    user: dict[str, Any] | None,
    contexto_pagina: str | None,
) -> dict[str, Any]:
    low = message.lower().strip()

    # 1. Evaluador de tablas de verdad
    truth_table = _try_truth_table(message)
    if truth_table:
        return {"respuesta": truth_table, "modo": "tutor_integrado"}

    # 2. Analizador de secuencias numéricas
    seq_answer = _try_sequence_analyzer(message)
    if seq_answer:
        return {"respuesta": seq_answer, "modo": "tutor_integrado"}

    # 3. Conocimiento pedagógico estructurado
    if any(k in low for k in ("tabla de verdad", "tablas de verdad", "conector", "implicaci", "bicondicional", "proposici")):
        return {
            "respuesta": (
                "En **Lógica Proposicional**, los conectores básicos son:\n"
                "• **Negación (¬p)**: invierte el valor de verdad.\n"
                "• **Conjunción (p ∧ q)**: verdadera solo si ambas son verdaderas.\n"
                "• **Disyunción (p ∨ q)**: falsa solo si ambas son falsas.\n"
                "• **Condicional (p -> q)**: falsa únicamente cuando p es Verdadera y q es Falsa.\n"
                "• **Bicondicional (p <-> q)**: verdadera cuando p y q tienen el mismo valor.\n\n"
                "Tip: Escríbeme cualquier expresión como `(p ∧ q) -> r` o `p -> q` y te construyo su tabla de verdad al instante."
            ),
            "modo": "tutor_integrado",
        }

    if any(k in low for k in ("de morgan", "equivalencia", "equivalencias", "contrarrec")):
        return {
            "respuesta": (
                "Las **Equivalencias Lógicas** más útiles en primera matrícula UNAD son:\n"
                "• **Leyes de De Morgan**: `¬(p ∧ q) ≡ ¬p ∨ ¬q` y `¬(p ∨ q) ≡ ¬p ∧ ¬q`.\n"
                "• **Condicional como disyunción**: `p -> q ≡ ¬p ∨ q`.\n"
                "• **Contrarrecíproca**: `p -> q ≡ ¬q -> ¬p`.\n"
                "• **Doble negación**: `¬(¬p) ≡ p`.\n\n"
                "Puedes verificar cualquiera probando su bicondicional aquí, por ejemplo: `!(p and q) <-> (!p or !q)`."
            ),
            "modo": "tutor_integrado",
        }

    if any(k in low for k in ("conjunto", "venn", "intersecci", "uni", "subconjunto", "discreta")):
        return {
            "respuesta": (
                "En **Teoría de Conjuntos y Diagramas de Venn**:\n"
                "• **Unión (A ∪ B)**: elementos que están en A, en B o en ambos.\n"
                "• **Intersección (A ∩ B)**: elementos comunes a A y B.\n"
                "• **Diferencia (A − B)**: elementos que están en A pero no en B.\n"
                "• **Cardinalidad**: `|A ∪ B| = |A| + |B| − |A ∩ B|`.\n\n"
                "Consejo práctico: al resolver problemas con diagramas de Venn, llena siempre primero la intersección central y ve restando hacia afuera."
            ),
            "modo": "tutor_integrado",
        }

    if any(k in low for k in ("silogismo", "premisa", "modus ponens", "modus tollens", "inferencia", "acertijo")):
        return {
            "respuesta": (
                "Claves para **Razonamiento Deductivo y Reglas de Inferencia**:\n"
                "• **Modus Ponens**: si `p -> q` y sabemos `p`, entonces concluimos `q`.\n"
                "• **Modus Tollens**: si `p -> q` y sabemos `¬q`, entonces concluimos `¬p`.\n"
                "• **Silogismo Hipotético**: si `p -> q` y `q -> r`, entonces `p -> r`.\n\n"
                "Para acertijos: lista primero las condiciones fijas, descarta contradicciones y organiza los datos en una tabla pequeña."
            ),
            "modo": "tutor_integrado",
        }

    if any(k in low for k in ("inscrib", "matricular", "unirme")):
        return {
            "respuesta": (
                "Para **inscribirte en un curso**:\n"
                "1. Entra a **Ver Mis Cursos** desde tu Dashboard.\n"
                "2. Busca el curso que deseas cursar y haz clic en **Inscribirme**.\n"
                "3. Luego pulsa **Ver contenido** para revisar las guías o **Practicar** para resolver los ejercicios."
            ),
            "modo": "tutor_integrado",
        }

    if any(k in low for k in ("curso", "cursos", "estudiar", "empezar", "temario")):
        rows = conn.execute(
            """
            SELECT c.nombre, c.nivel, COUNT(e.id_ejercicio) AS ejercicios
            FROM cursos c
            LEFT JOIN ejercicios e ON e.id_curso = c.id_curso
            GROUP BY c.id_curso
            ORDER BY c.id_curso
            """
        ).fetchall()
        listado = "\n".join(
            f"• **{r['nombre']}** ({r['nivel']}) — {r['ejercicios']} ejercicios disponibles"
            for r in rows
        )
        return {
            "respuesta": (
                f"Actualmente la plataforma tiene estos cursos activos en SQLite:\n{listado}\n\n"
                "Te sugiero comenzar por **Lógica Proposicional** si estás iniciando el curso de Pensamiento Lógico y Matemático."
            ),
            "modo": "tutor_integrado",
        }

    if any(k in low for k in ("progreso", "avance", "calificaci", "puntaje", "logro")) and user:
        if user["rol"] == "estudiante":
            rows = conn.execute(
                """
                SELECT c.nombre, COALESCE(p.porcentaje_completado, 0) AS pct, COALESCE(p.puntaje_total, 0) AS pts
                FROM inscripciones i
                JOIN cursos c ON c.id_curso = i.id_curso
                LEFT JOIN progreso p ON p.id_curso = i.id_curso AND p.id_estudiante = i.id_estudiante
                WHERE i.id_estudiante = ?
                """,
                (user["id_usuario"],),
            ).fetchall()
            if rows:
                resumen = "\n".join(
                    f"• **{r['nombre']}**: {r['pct']:.0f}% completado ({r['pts']} pts)"
                    for r in rows
                )
                return {
                    "respuesta": f"Este es tu avance actual, {user['nombre']}:\n{resumen}\n\nPuedes seguir subiendo puntaje desde *Realizar Ejercicios*.",
                    "modo": "tutor_integrado",
                }
        else:
            est_count = conn.execute("SELECT COUNT(*) FROM usuarios WHERE rol = 'estudiante'").fetchone()[0]
            resp_count = conn.execute("SELECT COUNT(*) FROM respuestas").fetchone()[0]
            return {
                "respuesta": (
                    f"Resumen rápido de la plataforma: hay **{est_count} estudiantes** registrados "
                    f"y **{resp_count} respuestas** registradas en SQLite. "
                    "Puedes filtrar el detalle completo en los módulos de Estudiantes, Calificaciones o Estadísticas."
                ),
                "modo": "tutor_integrado",
            }

    if any(k in low for k in ("ejercicio", "crear", "docente", "pregunta")) and user and user["rol"] in ("docente", "administrador"):
        return {
            "respuesta": (
                "Ideas de ejercicios de alto valor para primera matrícula UNAD:\n"
                "1. **Opción múltiple**: traducir un enunciado cotidiano a lenguaje simbólico (`p -> q`).\n"
                "2. **Verdadero/Falso**: identificar si una fórmula como `p ∨ ¬p` es tautología.\n"
                "3. **Respuesta corta**: encontrar el siguiente término en una secuencia o calcular `|A ∩ B|`.\n\n"
                "Recuerda incluir siempre una breve **explicación** al crear el ejercicio para darle retroalimentación inmediata al estudiante."
            ),
            "modo": "tutor_integrado",
        }

    # 4. Ayuda operativa de la plataforma (para los 3 roles)
    if any(k in low for k in ("contrase", "clave", "perfil", "correo", "cuenta")):
        return {
            "respuesta": (
                "Para **actualizar tu perfil o contraseña**:\n"
                "• Si eres **Estudiante**, ingresa a **Configuración de Cuenta**, escribe tu contraseña actual y define la nueva (mínimo 6 caracteres).\n"
                "• Si eres **Administrador**, también puedes restablecer la contraseña o editar cualquier cuenta desde **Gestionar Usuarios**."
            ),
            "modo": "tutor_integrado",
        }

    if any(k in low for k in ("mantenimiento", "tema", "oscuro", "claro", "configuraci")):
        return {
            "respuesta": (
                "Sobre **temas y configuración de la plataforma**:\n"
                "• Cualquier usuario puede alternar entre **Modo Claro y Modo Oscuro** con el botón **Oscuro / Claro** en la barra superior.\n"
                "• El **Administrador** puede cambiar el nombre global, el tema institucional (`azul`, `verde`, `oscuro`), activar el **Modo Mantenimiento** o restaurar los datos demo desde **Configuración Plataforma**."
            ),
            "modo": "tutor_integrado",
        }

    if any(k in low for k in ("soporte", "ticket", "ayuda", "problema", "error")):
        return {
            "respuesta": (
                "Si necesitas ayuda técnica o académica, haz clic en el botón **Soporte** en la barra superior para registrar un ticket.\n"
                "Tu solicitud queda guardada en SQLite y el **Administrador** puede darle seguimiento y cambiar su estado desde **Ver Estadísticas y Soporte**."
            ),
            "modo": "tutor_integrado",
        }

    if any(k in low for k in ("usuario", "rol", "docente", "administrador", "desactivar")) and user and user["rol"] == "administrador":
        return {
            "respuesta": (
                "Desde **Gestionar Usuarios** puedes:\n"
                "• Crear nuevas cuentas de **Estudiante**, **Docente** o **Administrador**.\n"
                "• Editar nombre, correo, rol o cambiar contraseñas.\n"
                "• Activar o desactivar cuentas sin borrar su historial en SQLite."
            ),
            "modo": "tutor_integrado",
        }

    if any(k in low for k in ("estad", "grafica", "gráfica", "resumen", "metrica", "métrica")) and user and user["rol"] == "administrador":
        tot_u = conn.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
        tot_c = conn.execute("SELECT COUNT(*) FROM cursos").fetchone()[0]
        tot_e = conn.execute("SELECT COUNT(*) FROM ejercicios").fetchone()[0]
        tot_r = conn.execute("SELECT COUNT(*) FROM respuestas").fetchone()[0]
        tot_t = conn.execute("SELECT COUNT(*) FROM tickets_soporte WHERE estado != 'resuelto'").fetchone()[0]
        return {
            "respuesta": (
                f"Resumen en vivo desde SQLite:\n"
                f"• **Usuarios**: {tot_u}\n"
                f"• **Cursos / Ejercicios**: {tot_c} cursos y {tot_e} ejercicios\n"
                f"• **Respuestas registradas**: {tot_r}\n"
                f"• **Tickets de soporte abiertos**: {tot_t}\n\n"
                "Puedes explorar las gráficas detalladas en **Ver Estadísticas y Soporte**."
            ),
            "modo": "tutor_integrado",
        }

    saludo = f"Hola {user['nombre'].split()[0]}" if user else "Hola"
    contexto_hint = f" (estás en *{contexto_pagina}*)" if contexto_pagina else ""
    return {
        "respuesta": (
            f"{saludo}{contexto_hint}, soy tu **Tutor de Pensamiento Lógico y Herramientas Digitales**.\n"
            "Puedo ayudarte en tiempo real con:\n"
            "• **Tablas de verdad**: escríbeme una fórmula como `(p ∧ q) -> r` o `p <-> q`.\n"
            "• **Secuencias numéricas**: pásame una serie como `2, 4, 8, 16` o `3, 7, 11, 15`.\n"
            "• **Conceptos clave**: leyes de De Morgan, conectores lógicos, diagramas de Venn o reglas de inferencia.\n"
            "• **Tu plataforma**: pregúntame por los cursos disponibles o tu progreso."
        ),
        "modo": "tutor_integrado",
    }


async def generate_ai_reply(
    conn: sqlite3.Connection,
    message: str,
    user: dict[str, Any] | None = None,
    contexto_pagina: str | None = None,
) -> dict[str, Any]:
    """Usa LLM externo si AI_API_KEY está configurada; si no (o si falla), usa el tutor integrado."""
    if AI_API_KEY:
        cursos = conn.execute("SELECT nombre, nivel FROM cursos ORDER BY id_curso").fetchall()
        cursos_str = ", ".join(f"{c['nombre']} ({c['nivel']})" for c in cursos)
        rol = user["rol"] if user else "visitante"
        system_prompt = (
            "Eres el Tutor Académico de la Plataforma de Pensamiento Lógico-Matemático y "
            "Herramientas Digitales de la UNAD UDR Aguachica. Responde en español claro, "
            "pedagógico y conciso. "
            f"Rol actual del usuario: {rol}. Página: {contexto_pagina or 'general'}. "
            f"Cursos disponibles en la plataforma: {cursos_str}."
        )
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    AI_API_URL,
                    headers={
                        "Authorization": f"Bearer {AI_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": AI_MODEL,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": message},
                        ],
                        "temperature": 0.4,
                        "max_tokens": 500,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                text = data["choices"][0]["message"]["content"].strip()
                if text:
                    return {"respuesta": text, "modo": f"ia_externa ({AI_MODEL})"}
        except Exception:
            # Fallback silencioso al tutor integrado para nunca romper la experiencia
            pass

    return _offline_tutor_reply(conn, message, user, contexto_pagina)
