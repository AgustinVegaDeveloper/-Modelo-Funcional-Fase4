from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.database import init_db
from backend.main import app
from backend.seed import seed_database


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_plataforma.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    init_db(db_file)
    seed_database(db_file)
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, correo: str, contrasena: str) -> dict:
    resp = client.post("/api/auth/login", json={"correo": correo, "contrasena": contrasena})
    assert resp.status_code == 200, resp.text
    return resp.json()


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health_and_frontend_served(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "sqlite"}

    home = client.get("/")
    assert home.status_code == 200
    assert "UNAD UDR Aguachica" in home.text


def test_auth_login_register_and_profile_update(client: TestClient):
    # Login inválido
    bad = client.post("/api/auth/login", json={"correo": "estudiante@unad.edu.co", "contrasena": "mal"})
    assert bad.status_code in (401, 422)

    # Registro nuevo estudiante
    reg = client.post(
        "/api/auth/register",
        json={
            "nombre": "María López",
            "correo": "maria.lopez@unad.edu.co",
            "contrasena": "ClaveSegura123",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    assert reg.json()["usuario"]["rol"] == "estudiante"

    # Duplicado debe fallar con 409
    dup = client.post(
        "/api/auth/register",
        json={
            "nombre": "María Duplicada",
            "correo": "maria.lopez@unad.edu.co",
            "contrasena": "ClaveSegura123",
        },
    )
    assert dup.status_code == 409

    # Actualizar perfil + cambiar contraseña
    upd = client.put(
        "/api/auth/me",
        headers=_headers(token),
        json={
            "nombre": "María Fernanda López",
            "correo": "maria.lopez@unad.edu.co",
            "contrasena_actual": "ClaveSegura123",
            "nueva_contrasena": "NuevaClave456",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["usuario"]["nombre"] == "María Fernanda López"

    # Verificar login con la nueva contraseña
    relogin = _login(client, "maria.lopez@unad.edu.co", "NuevaClave456")
    assert relogin["usuario"]["nombre"] == "María Fernanda López"


def test_role_authorization_guards(client: TestClient):
    est = _login(client, "estudiante@unad.edu.co", "Estudiante123!")
    h = _headers(est["access_token"])

    assert client.get("/api/admin/usuarios", headers=h).status_code == 403
    assert client.get("/api/docente/estudiantes", headers=h).status_code == 403
    assert client.post("/api/cursos", headers=h, json={"nombre": "Hack", "descripcion": "No permitido"}).status_code == 403


def test_student_courses_exercises_and_progress(client: TestClient):
    # Crear un estudiante limpio para validar progreso desde 0
    reg = client.post(
        "/api/auth/register",
        json={
            "nombre": "Carlos Nuevo",
            "correo": "carlos.nuevo@unad.edu.co",
            "contrasena": "Password123",
        },
    )
    token = reg.json()["access_token"]
    h = _headers(token)

    cursos = client.get("/api/cursos", headers=h).json()
    assert len(cursos) >= 4
    curso_secuencias = next(c for c in cursos if "Secuencias" in c["nombre"])

    # Inscribirse
    enroll = client.post(f"/api/cursos/{curso_secuencias['id_curso']}/inscribir", headers=h)
    assert enroll.status_code == 200

    # Verificar que a estudiantes no se les filtra la respuesta correcta
    ejs = client.get(f"/api/ejercicios?id_curso={curso_secuencias['id_curso']}", headers=h).json()
    assert len(ejs) >= 3
    assert "respuesta_correcta" not in ejs[0]

    # Responder mal y luego bien
    ej_serie = next(e for e in ejs if "2, 4, 8, 16" in e["descripcion"])
    wrong = client.post(
        f"/api/ejercicios/{ej_serie['id_ejercicio']}/responder",
        headers=h,
        json={"respuesta": "20"},
    )
    assert wrong.status_code == 200
    assert wrong.json()["es_correcta"] is False
    assert wrong.json()["puntaje_obtenido"] == 0

    right = client.post(
        f"/api/ejercicios/{ej_serie['id_ejercicio']}/responder",
        headers=h,
        json={"respuesta": "32"},
    )
    assert right.status_code == 200
    assert right.json()["es_correcta"] is True
    assert right.json()["puntaje_obtenido"] == ej_serie["puntuacion"]
    assert right.json()["progreso_curso"]["ejercicios_correctos"] == 1

    # Verificar progreso y logro "Primeros Pasos" desbloqueado
    prog = client.get("/api/estudiante/progreso", headers=h).json()
    assert prog["resumen"]["puntaje_total"] >= ej_serie["puntuacion"]
    primeros_pasos = next(l for l in prog["logros"] if l["id"] == "primeros_pasos")
    assert primeros_pasos["desbloqueado"] is True


def test_docente_crud_and_tracking(client: TestClient):
    doc = _login(client, "docente@unad.edu.co", "Docente123!")
    h = _headers(doc["access_token"])

    # Crear curso
    c_resp = client.post(
        "/api/cursos",
        headers=h,
        json={
            "nombre": "Inferencia Lógica Aplicada",
            "descripcion": "Curso de prueba para docente",
            "categoria": "Pensamiento Lógico",
            "nivel": "Intermedio",
            "icono": "brain",
        },
    )
    assert c_resp.status_code == 201
    curso_id = c_resp.json()["id_curso"]

    # Crear ejercicio con letra B como respuesta correcta
    e_resp = client.post(
        "/api/ejercicios",
        headers=h,
        json={
            "id_curso": curso_id,
            "titulo": "Modus Tollens",
            "descripcion": "Si p → q y ¬q, entonces:",
            "tipo": "opcion_multiple",
            "opciones": ["p", "¬p", "q", "p ∧ q"],
            "respuesta_correcta": "B",
            "explicacion": "Modus Tollens niega el antecedente.",
            "puntuacion": 15,
        },
    )
    assert e_resp.status_code == 201
    assert e_resp.json()["respuesta_correcta"] == "¬p"
    ej_id = e_resp.json()["id_ejercicio"]

    # Editar curso y eliminar ejercicio + curso
    upd = client.put(f"/api/cursos/{curso_id}", headers=h, json={"nivel": "Avanzado"})
    assert upd.status_code == 200
    assert upd.json()["nivel"] == "Avanzado"

    assert client.delete(f"/api/ejercicios/{ej_id}", headers=h).status_code == 200
    assert client.delete(f"/api/cursos/{curso_id}", headers=h).status_code == 200

    # Consultar estudiantes y calificaciones con filtros
    students = client.get("/api/docente/estudiantes?busqueda=Laura", headers=h).json()
    assert len(students) == 1
    assert students[0]["nombre"] == "Laura Gómez"

    detail = client.get(f"/api/docente/estudiantes/{students[0]['id_usuario']}", headers=h).json()
    assert len(detail["cursos"]) >= 1

    grades = client.get("/api/docente/calificaciones?solo_correctas=true", headers=h).json()
    assert len(grades) >= 1
    assert all(g["es_correcta"] for g in grades)


def test_admin_users_stats_config_support_and_maintenance(client: TestClient):
    adm = _login(client, "admin@unad.edu.co", "Admin123!")
    h = _headers(adm["access_token"])

    # No puede eliminarse a sí mismo
    self_del = client.delete(f"/api/admin/usuarios/{adm['usuario']['id_usuario']}", headers=h)
    assert self_del.status_code == 400

    # Crear y eliminar usuario
    new_u = client.post(
        "/api/admin/usuarios",
        headers=h,
        json={
            "nombre": "Docente Auxiliar",
            "correo": "auxiliar@unad.edu.co",
            "contrasena": "ClaveAux123",
            "rol": "docente",
        },
    )
    assert new_u.status_code == 201
    uid = new_u.json()["id_usuario"]
    assert client.delete(f"/api/admin/usuarios/{uid}", headers=h).status_code == 200

    # Estadísticas reales
    stats = client.get("/api/admin/estadisticas", headers=h).json()
    assert stats["totales"]["usuarios"] >= 5
    assert stats["totales"]["cursos"] >= 4
    assert len(stats["avance_por_curso"]) >= 4

    # Crear ticket de soporte y marcarlo resuelto
    tk = client.post(
        "/api/soporte",
        json={
            "nombre_contacto": "Visitante UNAD",
            "correo_contacto": "visitante@unad.edu.co",
            "asunto": "Prueba soporte",
            "mensaje": "Verificando persistencia en SQLite.",
        },
    )
    assert tk.status_code == 201
    ticket_id = tk.json()["id_ticket"]
    upd_tk = client.put(f"/api/admin/tickets/{ticket_id}", headers=h, json={"estado": "resuelto"})
    assert upd_tk.status_code == 200
    assert upd_tk.json()["estado"] == "resuelto"

    # Activar modo mantenimiento -> bloquea login de estudiante pero permite admin
    cfg = client.put(
        "/api/admin/configuracion",
        headers=h,
        json={
            "nombre_plataforma": "UNAD Lógica v2",
            "tema": "oscuro",
            "modo_mantenimiento": True,
        },
    )
    assert cfg.status_code == 200
    assert cfg.json()["configuracion"]["tema"] == "oscuro"

    blocked = client.post(
        "/api/auth/login",
        json={"correo": "estudiante@unad.edu.co", "contrasena": "Estudiante123!"},
    )
    assert blocked.status_code == 503
    assert _login(client, "admin@unad.edu.co", "Admin123!")["usuario"]["rol"] == "administrador"

    # Crear y eliminar contenido de apoyo
    cursos = client.get("/api/cursos", headers=h).json()
    ct = client.post(
        "/api/contenidos",
        headers=h,
        json={
            "id_curso": cursos[0]["id_curso"],
            "titulo": "Guía PDF de prueba",
            "descripcion": "Material complementario",
            "url": "https://example.com/guia.pdf",
            "tipo": "pdf",
        },
    )
    assert ct.status_code == 201
    ct_id = ct.json()["id_contenido"]
    assert client.delete(f"/api/contenidos/{ct_id}", headers=h).status_code == 200

    # Restaurar base de datos demo (apaga modo mantenimiento y repuebla)
    rst = client.post("/api/admin/reset-demo", headers=h)
    assert rst.status_code == 200
    assert _login(client, "estudiante@unad.edu.co", "Estudiante123!")["usuario"]["rol"] == "estudiante"


def test_ai_tutor_truth_table_and_sequence(client: TestClient):
    tt = client.post("/api/ia/chat", json={"mensaje": "(p ∧ q) -> r"})
    assert tt.status_code == 200
    text = tt.json()["respuesta"]
    assert "P | Q | R" in text
    assert "Contingencia" in text

    taut = client.post("/api/ia/chat", json={"mensaje": "p or not p"})
    assert taut.status_code == 200
    assert "Tautología" in taut.json()["respuesta"]

    seq = client.post("/api/ia/chat", json={"mensaje": "Siguiente en la serie 2, 4, 8, 16"})
    assert seq.status_code == 200
    assert "32" in seq.json()["respuesta"]
    assert "geométrica" in seq.json()["respuesta"]

    # Preguntas operativas rápidas por rol
    enroll_help = client.post("/api/ia/chat", json={"mensaje": "¿Cómo me inscribo en un curso?"})
    assert enroll_help.status_code == 200
    assert "Inscribirme" in enroll_help.json()["respuesta"]

    adm = _login(client, "admin@unad.edu.co", "Admin123!")
    adm_stats = client.post(
        "/api/ia/chat",
        headers=_headers(adm["access_token"]),
        json={"mensaje": "Dame las estadísticas y resumen actual"},
    )
    assert adm_stats.status_code == 200
    assert "SQLite" in adm_stats.json()["respuesta"]
