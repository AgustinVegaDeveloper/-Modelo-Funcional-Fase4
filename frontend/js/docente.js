/**
 * Módulos de Docente: dashboard, gestión CRUD de cursos, constructor dinámico
 * de ejercicios, directorio/detalle de estudiantes y calificaciones con filtros.
 */

import { apiFetch, escapeHtml, formatDate } from "./api.js";
import { confirmAction, createDialog, iconSvg, showToast } from "./components.js";
import {
  badge,
  emptyState,
  initPage,
  kpiCard,
  progressBar,
  td,
  tile,
  TIPO_EJERCICIO_LABELS,
} from "./layout.js";

async function initDashboard(user) {
  const welcomeTitle = document.getElementById("welcomeTitle");
  if (welcomeTitle) welcomeTitle.textContent = `¡Bienvenido, Prof. ${user.nombre}!`;

  const kpiHost = document.getElementById("docenteKpis");
  const tilesHost = document.getElementById("docenteTiles");

  if (tilesHost) {
    tilesHost.innerHTML = [
      tile("docente_gestionar_cursos.html", "book", "Gestionar Cursos", "Crea, edita o elimina cursos de pensamiento lógico y herramientas digitales."),
      tile("docente_crear_ejercicios.html", "plus", "Crear Ejercicios", "Diseña preguntas de opción múltiple, verdadero/falso o respuesta corta."),
      tile("docente_ver_estudiantes.html", "users", "Ver Estudiantes", "Filtra estudiantes por curso y revisa su avance individual."),
      tile("docente_calificaciones.html", "clipboard", "Calificaciones", "Consulta respuestas enviadas, puntajes y precisión por curso."),
    ].join("");
  }

  try {
    const s = await apiFetch("/api/docente/resumen");
    if (kpiHost) {
      kpiHost.innerHTML = [
        kpiCard("book", "Cursos activos", s.total_cursos, "Publicados en SQLite"),
        kpiCard("clipboard", "Ejercicios creados", s.total_ejercicios, "Banco interactivo"),
        kpiCard("users", "Estudiantes", s.total_estudiantes, "Matriculados en plataforma"),
        kpiCard("chart", "Precisión promedio", `${s.precision_promedio}%`, `${s.total_respuestas} respuestas evaluadas`),
      ].join("");
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function initGestionarCursos() {
  const form = document.getElementById("addCourseForm");
  const tbody = document.getElementById("coursesTableBody");
  let cursos = [];

  function openEditCourseModal(curso) {
    const dialog = createDialog({
      id: "editCourseDialog",
      title: "Editar Curso",
      iconName: "pencil",
      bodyHtml: `
        <form id="editCourseForm" class="styled-form">
          <div class="field">
            <label for="editCourseName">Nombre del curso</label>
            <input type="text" id="editCourseName" value="${escapeHtml(curso.nombre)}" required>
          </div>
          <div class="form-grid">
            <div class="field">
              <label for="editCourseCategory">Categoría</label>
              <input type="text" id="editCourseCategory" value="${escapeHtml(curso.categoria)}" required>
            </div>
            <div class="field">
              <label for="editCourseLevel">Nivel</label>
              <select id="editCourseLevel">
                <option value="Inicial" ${curso.nivel === "Inicial" ? "selected" : ""}>Inicial</option>
                <option value="Intermedio" ${curso.nivel === "Intermedio" ? "selected" : ""}>Intermedio</option>
                <option value="Avanzado" ${curso.nivel === "Avanzado" ? "selected" : ""}>Avanzado</option>
              </select>
            </div>
          </div>
          <div class="field">
            <label for="editCourseDesc">Descripción</label>
            <textarea id="editCourseDesc" rows="3" required>${escapeHtml(curso.descripcion)}</textarea>
          </div>
        </form>`,
      footerHtml: `
        <button type="button" class="btn btn-secondary" data-close>Cancelar</button>
        <button type="submit" form="editCourseForm" class="btn btn-primary">${iconSvg("save")} Guardar cambios</button>
      `,
    });
    dialog.querySelector("[data-close]").addEventListener("click", () => dialog.close());
    dialog.querySelector("#editCourseForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await apiFetch(`/api/cursos/${curso.id_curso}`, {
          method: "PUT",
          body: JSON.stringify({
            nombre: dialog.querySelector("#editCourseName").value.trim(),
            categoria: dialog.querySelector("#editCourseCategory").value.trim(),
            nivel: dialog.querySelector("#editCourseLevel").value,
            descripcion: dialog.querySelector("#editCourseDesc").value.trim(),
          }),
        });
        showToast("Curso actualizado correctamente.", "success");
        dialog.close();
        await load();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
    dialog.showModal();
  }

  function render() {
    if (!cursos.length) {
      tbody.innerHTML = `<tr><td colspan="6">${emptyState("No hay cursos registrados todavía.")}</td></tr>`;
      return;
    }
    tbody.innerHTML = cursos
      .map(
        (c) => `
        <tr>
          ${td("Curso", `<strong>${escapeHtml(c.nombre)}</strong><div class="field-hint">${escapeHtml(c.categoria)}</div>`)}
          ${td("Descripción", escapeHtml(c.descripcion))}
          ${td("Nivel", badge(c.nivel, "brand"))}
          ${td("Ejercicios", String(c.total_ejercicios))}
          ${td("Estudiantes", String(c.total_estudiantes))}
          ${td(
            "Acciones",
            `<div class="table-actions">
              <button type="button" class="btn btn-warning btn-sm" data-edit="${c.id_curso}">${iconSvg("pencil")} Editar</button>
              <button type="button" class="btn btn-danger btn-sm" data-delete="${c.id_curso}">${iconSvg("trash")} Eliminar</button>
            </div>`,
          )}
        </tr>`,
      )
      .join("");

    tbody.querySelectorAll("[data-edit]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const curso = cursos.find((c) => c.id_curso === Number(btn.dataset.edit));
        if (curso) openEditCourseModal(curso);
      });
    });

    tbody.querySelectorAll("[data-delete]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const curso = cursos.find((c) => c.id_curso === Number(btn.dataset.delete));
        const ok = await confirmAction({
          title: "Eliminar curso",
          message: `¿Seguro que deseas eliminar «${curso?.nombre}»? También se eliminarán sus ejercicios y materiales asociados en SQLite.`,
          confirmLabel: "Eliminar curso",
        });
        if (!ok) return;
        try {
          await apiFetch(`/api/cursos/${btn.dataset.delete}`, { method: "DELETE" });
          showToast("Curso eliminado.", "success");
          await load();
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  }

  async function load() {
    cursos = await apiFetch("/api/cursos");
    render();
  }

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    btn.disabled = true;
    try {
      await apiFetch("/api/cursos", {
        method: "POST",
        body: JSON.stringify({
          nombre: document.getElementById("courseName").value.trim(),
          descripcion: document.getElementById("courseDescription").value.trim(),
          categoria: document.getElementById("courseCategory").value.trim() || "Pensamiento Lógico",
          nivel: document.getElementById("courseLevel").value,
          icono: document.getElementById("courseIcon").value,
        }),
      });
      showToast("Curso creado y guardado en SQLite.", "success");
      form.reset();
      await load();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  await load();
}

async function initCrearEjercicios() {
  const form = document.getElementById("addExerciseForm");
  const courseSelect = document.getElementById("exerciseCourse");
  const typeSelect = document.getElementById("exerciseType");
  const optionsContainer = document.getElementById("optionsContainer");
  const answerHint = document.getElementById("answerHint");
  const listEl = document.getElementById("exercisesList");
  const filterCourse = document.getElementById("filterExerciseCourse");

  let cursos = [];
  let ejercicios = [];
  let editingId = null;

  function syncTypeUI() {
    const tipo = typeSelect.value;
    optionsContainer.hidden = tipo !== "opcion_multiple";
    if (tipo === "verdadero_falso") {
      answerHint.textContent = "Escribe Verdadero o Falso.";
    } else if (tipo === "opcion_multiple") {
      answerHint.textContent = "Escribe el texto exacto de la opción correcta o su letra (A, B, C o D).";
    } else {
      answerHint.textContent = "La evaluación ignora mayúsculas, tildes y espacios extra.";
    }
  }

  typeSelect?.addEventListener("change", syncTypeUI);

  async function loadCourses() {
    cursos = await apiFetch("/api/cursos");
    const opts = cursos.map((c) => `<option value="${c.id_curso}">${escapeHtml(c.nombre)}</option>`).join("");
    courseSelect.innerHTML = `<option value="">-- Selecciona un curso --</option>${opts}`;
    filterCourse.innerHTML = `<option value="">Todos los cursos</option>${opts}`;
  }

  function resetFormMode() {
    editingId = null;
    form.reset();
    document.getElementById("exerciseSubmitLabel").textContent = "Guardar ejercicio";
    document.getElementById("cancelEditExerciseBtn").hidden = true;
    syncTypeUI();
  }

  document.getElementById("cancelEditExerciseBtn")?.addEventListener("click", resetFormMode);

  function renderList() {
    const courseFilterId = filterCourse.value ? Number(filterCourse.value) : null;
    const filtered = courseFilterId ? ejercicios.filter((e) => e.id_curso === courseFilterId) : ejercicios;
    if (!filtered.length) {
      listEl.innerHTML = emptyState("No hay ejercicios creados en esta selección.");
      return;
    }

    listEl.innerHTML = filtered
      .map(
        (ej) => `
        <li>
          <div style="flex:1 1 320px;">
            <div style="display:flex;gap:0.45rem;flex-wrap:wrap;align-items:center;margin-bottom:0.25rem;">
              <strong>${escapeHtml(ej.titulo)}</strong>
              ${badge(ej.nombre_curso, "brand")}
              ${badge(TIPO_EJERCICIO_LABELS[ej.tipo] || ej.tipo, "neutral")}
              ${badge(`${ej.puntuacion} pts`, "warning")}
            </div>
            <div class="field-hint">${escapeHtml(ej.descripcion)}</div>
            <div class="field-hint">Respuesta correcta: <strong>${escapeHtml(ej.respuesta_correcta)}</strong></div>
          </div>
          <div class="table-actions">
            <button type="button" class="btn btn-warning btn-sm" data-edit="${ej.id_ejercicio}">${iconSvg("pencil")} Editar</button>
            <button type="button" class="btn btn-danger btn-sm" data-delete="${ej.id_ejercicio}">${iconSvg("trash")} Eliminar</button>
          </div>
        </li>`,
      )
      .join("");

    listEl.querySelectorAll("[data-edit]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const ej = ejercicios.find((item) => item.id_ejercicio === Number(btn.dataset.edit));
        if (!ej) return;
        editingId = ej.id_ejercicio;
        courseSelect.value = String(ej.id_curso);
        document.getElementById("exerciseTitle").value = ej.titulo;
        typeSelect.value = ej.tipo;
        document.getElementById("exerciseStatement").value = ej.descripcion;
        document.getElementById("correctAnswer").value = ej.respuesta_correcta;
        document.getElementById("exerciseExplanation").value = ej.explicacion || "";
        document.getElementById("exercisePoints").value = ej.puntuacion;
        [1, 2, 3, 4].forEach((n, idx) => {
          document.getElementById(`option${n}`).value = ej.opciones?.[idx] || "";
        });
        syncTypeUI();
        document.getElementById("exerciseSubmitLabel").textContent = "Actualizar ejercicio";
        document.getElementById("cancelEditExerciseBtn").hidden = false;
        form.scrollIntoView({ behavior: "smooth" });
      });
    });

    listEl.querySelectorAll("[data-delete]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const ok = await confirmAction({
          title: "Eliminar ejercicio",
          message: "¿Deseas eliminar este ejercicio? Se recalculará el progreso de los estudiantes.",
          confirmLabel: "Eliminar",
        });
        if (!ok) return;
        try {
          await apiFetch(`/api/ejercicios/${btn.dataset.delete}`, { method: "DELETE" });
          showToast("Ejercicio eliminado.", "success");
          await loadExercises();
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  }

  async function loadExercises() {
    ejercicios = await apiFetch("/api/ejercicios");
    renderList();
  }

  filterCourse?.addEventListener("change", renderList);

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const tipo = typeSelect.value;
    const opciones =
      tipo === "opcion_multiple"
        ? [1, 2, 3, 4].map((n) => document.getElementById(`option${n}`).value.trim()).filter(Boolean)
        : [];
    const payload = {
      id_curso: Number(courseSelect.value),
      titulo: document.getElementById("exerciseTitle").value.trim(),
      descripcion: document.getElementById("exerciseStatement").value.trim(),
      tipo,
      opciones,
      respuesta_correcta: document.getElementById("correctAnswer").value.trim(),
      explicacion: document.getElementById("exerciseExplanation").value.trim(),
      puntuacion: Number(document.getElementById("exercisePoints").value) || 10,
    };

    const btn = form.querySelector('button[type="submit"]');
    btn.disabled = true;
    try {
      if (editingId) {
        await apiFetch(`/api/ejercicios/${editingId}`, { method: "PUT", body: JSON.stringify(payload) });
        showToast("Ejercicio actualizado correctamente.", "success");
      } else {
        await apiFetch("/api/ejercicios", { method: "POST", body: JSON.stringify(payload) });
        showToast("Ejercicio creado y disponible para los estudiantes.", "success");
      }
      resetFormMode();
      await loadExercises();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  syncTypeUI();
  await loadCourses();
  await loadExercises();
}

async function initVerEstudiantes() {
  const form = document.getElementById("filterStudentsForm");
  const searchInput = document.getElementById("studentNameSearch");
  const courseSelect = document.getElementById("studentCourseSearch");
  const tbody = document.getElementById("studentsTableBody");

  const cursos = await apiFetch("/api/cursos");
  courseSelect.innerHTML =
    `<option value="">Todos los cursos</option>` +
    cursos.map((c) => `<option value="${c.id_curso}">${escapeHtml(c.nombre)}</option>`).join("");

  async function openStudentDetail(idEstudiante) {
    try {
      const data = await apiFetch(`/api/docente/estudiantes/${idEstudiante}`);
      const est = data.estudiante;
      const cursosHtml = data.cursos.length
        ? data.cursos
            .map(
              (c) => `
              <div class="progress-row" style="margin-bottom:0.8rem;">
                <div class="progress-row-head">
                  <strong>${escapeHtml(c.nombre)}</strong>
                  <span>${c.ejercicios_correctos}/${c.total_ejercicios} · ${c.puntaje_total} pts (${Math.round(c.porcentaje_completado)}%)</span>
                </div>
                ${progressBar(c.porcentaje_completado, c.nombre)}
              </div>`,
            )
            .join("")
        : emptyState("Sin cursos inscritos.");

      const respHtml = data.respuestas.length
        ? `<ul class="item-list">${data.respuestas
            .slice(0, 8)
            .map(
              (r) => `
              <li>
                <div>
                  <strong>${escapeHtml(r.ejercicio)}</strong>
                  <div class="field-hint">${escapeHtml(r.curso)} · Respondió: «${escapeHtml(r.respuesta)}»</div>
                </div>
                ${r.es_correcta ? badge(`+${r.puntaje_obtenido} pts`, "success") : badge("Incorrecta", "danger")}
              </li>`,
            )
            .join("")}</ul>`
        : emptyState("Sin respuestas enviadas aún.");

      const dialog = createDialog({
        id: "studentDetailDialog",
        title: est.nombre,
        iconName: "graduation-cap",
        width: 720,
        bodyHtml: `
          <p class="field-hint" style="margin-top:0;">${escapeHtml(est.correo)} · Registrado el ${formatDate(est.fecha_creacion)}</p>
          <h3 style="margin:0.8rem 0 0.5rem;">Progreso por Curso</h3>
          ${cursosHtml}
          <h3 style="margin:1.25rem 0 0.5rem;">Últimas Respuestas</h3>
          ${respHtml}
        `,
        footerHtml: `<button type="button" class="btn btn-primary" data-close>Cerrar</button>`,
      });
      dialog.querySelector("[data-close]").addEventListener("click", () => dialog.close());
      dialog.showModal();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function loadStudents() {
    const qs = new URLSearchParams();
    if (searchInput.value.trim()) qs.set("busqueda", searchInput.value.trim());
    if (courseSelect.value) qs.set("id_curso", courseSelect.value);
    const list = await apiFetch(`/api/docente/estudiantes${qs.toString() ? `?${qs}` : ""}`);

    if (!list.length) {
      tbody.innerHTML = `<tr><td colspan="6">${emptyState("No se encontraron estudiantes con esos filtros.")}</td></tr>`;
      return;
    }

    tbody.innerHTML = list
      .map(
        (s) => `
        <tr>
          ${td("Estudiante", `<strong>${escapeHtml(s.nombre)}</strong>`)}
          ${td("Correo", escapeHtml(s.correo))}
          ${td("Cursos inscritos", escapeHtml(s.cursos_inscritos))}
          ${td("Progreso", `<div style="min-width:130px;"><div class="field-hint">${s.progreso_general}%</div>${progressBar(s.progreso_general, s.nombre)}</div>`)}
          ${td("Puntaje", `<strong>${s.puntaje_total} pts</strong>`)}
          ${td("Acciones", `<button type="button" class="btn btn-outline btn-sm" data-view="${s.id_usuario}">${iconSvg("eye")} Detalles</button>`)}
        </tr>`,
      )
      .join("");

    tbody.querySelectorAll("[data-view]").forEach((btn) => {
      btn.addEventListener("click", () => openStudentDetail(btn.dataset.view));
    });
  }

  form?.addEventListener("submit", (e) => {
    e.preventDefault();
    loadStudents();
  });
  courseSelect?.addEventListener("change", loadStudents);

  await loadStudents();
}

async function initCalificaciones() {
  const form = document.getElementById("filterGradesForm");
  const courseSelect = document.getElementById("gradeCourseSearch");
  const studentInput = document.getElementById("gradeStudentSearch");
  const resultSelect = document.getElementById("gradeResultFilter");
  const tbody = document.getElementById("gradesTableBody");

  const cursos = await apiFetch("/api/cursos");
  courseSelect.innerHTML =
    `<option value="">Todos los cursos</option>` +
    cursos.map((c) => `<option value="${c.id_curso}">${escapeHtml(c.nombre)}</option>`).join("");

  async function loadGrades() {
    const qs = new URLSearchParams();
    if (courseSelect.value) qs.set("id_curso", courseSelect.value);
    if (studentInput.value.trim()) qs.set("estudiante", studentInput.value.trim());
    if (resultSelect.value === "correctas") qs.set("solo_correctas", "true");
    if (resultSelect.value === "incorrectas") qs.set("solo_correctas", "false");

    const rows = await apiFetch(`/api/docente/calificaciones${qs.toString() ? `?${qs}` : ""}`);
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="7">${emptyState("No hay calificaciones registradas para estos filtros.")}</td></tr>`;
      return;
    }

    tbody.innerHTML = rows
      .map(
        (r) => `
        <tr>
          ${td("Estudiante", `<strong>${escapeHtml(r.estudiante)}</strong>`)}
          ${td("Curso", escapeHtml(r.curso))}
          ${td("Ejercicio", escapeHtml(r.ejercicio))}
          ${td("Respuesta", escapeHtml(r.respuesta))}
          ${td("Estado", r.es_correcta ? badge("Correcta", "success") : badge("Incorrecta", "danger"))}
          ${td("Puntaje", `<strong>${r.puntaje_obtenido}/${r.puntaje_maximo}</strong>`)}
          ${td("Fecha", formatDate(r.fecha_respuesta))}
        </tr>`,
      )
      .join("");
  }

  form?.addEventListener("submit", (e) => {
    e.preventDefault();
    loadGrades();
  });
  courseSelect?.addEventListener("change", loadGrades);
  resultSelect?.addEventListener("change", loadGrades);

  await loadGrades();
}

(async function bootstrap() {
  const user = await initPage(["docente", "administrador"]);
  if (!user) return;
  const page = document.body.dataset.page;
  if (page === "docente_dashboard") await initDashboard(user);
  else if (page === "docente_cursos") await initGestionarCursos();
  else if (page === "docente_ejercicios") await initCrearEjercicios();
  else if (page === "docente_estudiantes") await initVerEstudiantes();
  else if (page === "docente_calificaciones") await initCalificaciones();
})();
