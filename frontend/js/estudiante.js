/**
 * Módulos de Estudiante: dashboard, cursos + contenidos, motor interactivo
 * de ejercicios, progreso + logros y configuración de cuenta.
 */

import { apiFetch, escapeHtml, formatDate } from "./api.js";
import { createDialog, iconSvg, openAiModal, showToast } from "./components.js";
import { celebrateSuccess } from "./motion.js";
import {
  badge,
  emptyState,
  initPage,
  kpiCard,
  progressBar,
  td,
  tile,
  TIPO_CONTENIDO_LABELS,
  TIPO_EJERCICIO_LABELS,
} from "./layout.js";

async function initDashboard(user) {
  const welcomeTitle = document.getElementById("welcomeTitle");
  if (welcomeTitle) welcomeTitle.textContent = `¡Hola, ${user.nombre}!`;

  const kpiHost = document.getElementById("studentKpis");
  const tilesHost = document.getElementById("studentTiles");
  const recentHost = document.getElementById("studentRecentProgress");

  if (tilesHost) {
    tilesHost.innerHTML = [
      tile("estudiante_ver_cursos.html", "book", "Ver Mis Cursos", "Explora cursos, inscríbete y revisa los materiales de apoyo."),
      tile("estudiante_realizar_ejercicios.html", "pencil", "Realizar Ejercicios", "Practica lógica proposicional, series y conjuntos con feedback inmediato."),
      tile("estudiante_ver_progreso.html", "chart", "Ver Mi Progreso", "Consulta tu avance real, puntaje acumulado y logros desbloqueados."),
      tile("estudiante_configuracion_cuenta.html", "settings", "Configuración de Cuenta", "Actualiza tu nombre, correo electrónico y contraseña."),
    ].join("");
  }

  try {
    const data = await apiFetch("/api/estudiante/progreso");
    const r = data.resumen;
    if (kpiHost) {
      kpiHost.innerHTML = [
        kpiCard("book", "Cursos inscritos", r.cursos_inscritos, "Activos en tu ruta"),
        kpiCard("chart", "Avance promedio", `${r.promedio_avance}%`, "Calculado en SQLite"),
        kpiCard("star", "Puntaje acumulado", `${r.puntaje_total} pts`, `${r.ejercicios_correctos} ejercicios resueltos`),
        kpiCard("trophy", "Logros", `${r.logros_desbloqueados}/${r.logros_totales}`, "Desbloqueados por avance"),
      ].join("");
    }
    if (recentHost) {
      if (!data.cursos.length) {
        recentHost.innerHTML = emptyState("Aún no estás inscrito en ningún curso. Ve a «Ver Mis Cursos» para comenzar.");
      } else {
        recentHost.innerHTML = data.cursos
          .map(
            (c) => `
            <div class="progress-row">
              <div class="progress-row-head">
                <strong>${escapeHtml(c.nombre)}</strong>
                <span>${c.ejercicios_correctos}/${c.total_ejercicios} ejercicios · <strong>${Math.round(c.porcentaje_completado)}%</strong></span>
              </div>
              ${progressBar(c.porcentaje_completado, c.nombre)}
            </div>`,
          )
          .join("");
      }
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function initCursos() {
  const grid = document.getElementById("coursesGrid");
  const filterInput = document.getElementById("courseSearchInput");
  let allCourses = [];

  async function openCourseModal(idCurso) {
    try {
      const detail = await apiFetch(`/api/cursos/${idCurso}`);
      const contenidosHtml = detail.contenidos.length
        ? `<ul class="item-list">${detail.contenidos
            .map(
              (ct) => `
              <li>
                <div>
                  <strong>${escapeHtml(ct.titulo)}</strong>
                  <div class="field-hint">${escapeHtml(ct.descripcion)}</div>
                </div>
                <div style="display:flex;align-items:center;gap:0.5rem;">
                  ${badge(TIPO_CONTENIDO_LABELS[ct.tipo] || ct.tipo, "brand")}
                  ${
                    ct.url
                      ? `<a class="btn btn-sm btn-outline" href="${escapeHtml(ct.url)}" target="_blank" rel="noopener noreferrer">${iconSvg("link")} Abrir</a>`
                      : ""
                  }
                </div>
              </li>`,
            )
            .join("")}</ul>`
        : emptyState("Este curso aún no tiene materiales complementarios.");

      const ejerciciosHtml = detail.ejercicios.length
        ? `<ul class="item-list">${detail.ejercicios
            .map(
              (ej) => `
              <li>
                <div>
                  <strong>${escapeHtml(ej.titulo)}</strong>
                  <div class="field-hint">${escapeHtml(TIPO_EJERCICIO_LABELS[ej.tipo] || ej.tipo)} · ${ej.puntuacion} pts</div>
                </div>
                ${ej.resuelto_correctamente ? badge("Resuelto", "success") : badge("Pendiente", "neutral")}
              </li>`,
            )
            .join("")}</ul>`
        : emptyState("Aún no hay ejercicios publicados en este curso.");

      const dialog = createDialog({
        id: "courseDetailDialog",
        title: detail.nombre,
        iconName: detail.icono || "book",
        width: 720,
        bodyHtml: `
          <p style="margin-top:0;color:var(--text-secondary);">${escapeHtml(detail.descripcion)}</p>
          <div class="course-meta" style="margin-bottom:1rem;">
            ${badge(detail.categoria, "brand")}
            ${badge(detail.nivel, "neutral")}
            <span>Docente: <strong>${escapeHtml(detail.nombre_docente)}</strong></span>
          </div>
          <div class="progress-row" style="margin-bottom:1.25rem;">
            <div class="progress-row-head">
              <span>Tu progreso en este curso</span>
              <strong>${Math.round(detail.porcentaje_completado)}%</strong>
            </div>
            ${progressBar(detail.porcentaje_completado, detail.nombre)}
          </div>
          <h3 style="margin:0 0 0.6rem;">Material de Apoyo (${detail.contenidos.length})</h3>
          ${contenidosHtml}
          <h3 style="margin:1.25rem 0 0.6rem;">Ejercicios del Curso (${detail.ejercicios.length})</h3>
          ${ejerciciosHtml}
        `,
        footerHtml: `
          <button type="button" class="btn btn-secondary" data-close>Cerrar</button>
          <a class="btn btn-primary" href="estudiante_realizar_ejercicios.html?curso=${detail.id_curso}">${iconSvg("play")} Practicar ejercicios</a>
        `,
      });
      dialog.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => dialog.close()));
      dialog.showModal();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function render() {
    const q = (filterInput?.value || "").trim().toLowerCase();
    const list = allCourses.filter(
      (c) =>
        !q ||
        c.nombre.toLowerCase().includes(q) ||
        c.descripcion.toLowerCase().includes(q) ||
        c.categoria.toLowerCase().includes(q),
    );
    if (!list.length) {
      grid.innerHTML = emptyState("No se encontraron cursos con ese criterio.");
      return;
    }

    grid.innerHTML = list
      .map(
        (c) => `
        <article class="course-card">
          <div class="course-card-top">
            <span class="tile-icon">${iconSvg(c.icono || "brain")}</span>
            <div style="display:flex;gap:0.4rem;flex-wrap:wrap;justify-content:flex-end;">
              ${badge(c.nivel, "neutral")}
              ${c.inscrito ? badge("Inscrito", "success") : badge("Disponible", "brand")}
            </div>
          </div>
          <div>
            <h3>${escapeHtml(c.nombre)}</h3>
            <div class="field-hint">${escapeHtml(c.categoria)} · Prof. ${escapeHtml(c.nombre_docente)}</div>
          </div>
          <p>${escapeHtml(c.descripcion)}</p>
          <div class="course-meta">
            <span>${iconSvg("book")} ${c.total_contenidos} materiales</span>
            <span>${iconSvg("clipboard")} ${c.total_ejercicios} ejercicios</span>
          </div>
          ${
            c.inscrito
              ? `<div class="progress-row">
                  <div class="progress-row-head"><span>Avance</span><strong>${Math.round(c.porcentaje_completado)}%</strong></div>
                  ${progressBar(c.porcentaje_completado, c.nombre)}
                </div>`
              : ""
          }
          <div class="course-actions">
            ${
              c.inscrito
                ? `<a class="btn btn-primary btn-sm" href="estudiante_realizar_ejercicios.html?curso=${c.id_curso}">${iconSvg("play")} Practicar</a>`
                : `<button type="button" class="btn btn-success btn-sm" data-enroll="${c.id_curso}">${iconSvg("plus")} Inscribirme</button>`
            }
            <button type="button" class="btn btn-secondary btn-sm" data-detail="${c.id_curso}">${iconSvg("eye")} Ver contenido</button>
          </div>
        </article>`,
      )
      .join("");

    grid.querySelectorAll("[data-enroll]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        btn.disabled = true;
        try {
          const res = await apiFetch(`/api/cursos/${btn.dataset.enroll}/inscribir`, { method: "POST" });
          showToast(res.mensaje, "success");
          await load();
        } catch (err) {
          showToast(err.message, "error");
          btn.disabled = false;
        }
      });
    });

    grid.querySelectorAll("[data-detail]").forEach((btn) => {
      btn.addEventListener("click", () => openCourseModal(btn.dataset.detail));
    });
  }

  async function load() {
    try {
      allCourses = await apiFetch("/api/cursos");
      render();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  filterInput?.addEventListener("input", render);
  await load();
}

async function initEjercicios() {
  const courseSelect = document.getElementById("practiceCourseSelect");
  const sidebar = document.getElementById("exerciseSidebar");
  const stage = document.getElementById("exerciseStage");
  const courseProgressBox = document.getElementById("courseProgressSummary");

  const params = new URLSearchParams(window.location.search);
  let selectedCourseId = params.get("curso") ? Number(params.get("curso")) : null;
  let ejercicios = [];
  let activeIndex = 0;

  async function loadCourses() {
    const cursos = await apiFetch("/api/cursos");
    courseSelect.innerHTML =
      `<option value="">Todos los cursos (${cursos.length})</option>` +
      cursos.map((c) => `<option value="${c.id_curso}">${escapeHtml(c.nombre)} (${c.total_ejercicios})</option>`).join("");
    if (selectedCourseId) courseSelect.value = String(selectedCourseId);
  }

  function renderSidebar() {
    if (!ejercicios.length) {
      sidebar.innerHTML = emptyState("No hay ejercicios para este curso.");
      stage.innerHTML = emptyState("Selecciona otro curso o pide a tu docente que publique ejercicios.");
      return;
    }

    const solvedCount = ejercicios.filter((e) => e.resuelto_correctamente).length;
    const pct = Math.round((solvedCount / ejercicios.length) * 100);
    if (courseProgressBox) {
      courseProgressBox.innerHTML = `
        <div class="progress-row">
          <div class="progress-row-head">
            <span>Resueltos en esta vista: <strong>${solvedCount}/${ejercicios.length}</strong></span>
            <strong>${pct}%</strong>
          </div>
          ${progressBar(pct, "Progreso de práctica")}
        </div>`;
    }

    sidebar.innerHTML = ejercicios
      .map(
        (ej, idx) => `
        <button type="button" class="exercise-nav-item ${idx === activeIndex ? "active" : ""}" data-idx="${idx}">
          <div>
            <strong style="display:block;font-size:0.9rem;">${idx + 1}. ${escapeHtml(ej.titulo)}</strong>
            <span class="field-hint">${escapeHtml(ej.nombre_curso)} · ${ej.puntuacion} pts</span>
          </div>
          ${ej.resuelto_correctamente ? badge("OK", "success") : badge(ej.intentos ? `${ej.intentos} int.` : "Nuevo", "neutral")}
        </button>`,
      )
      .join("");

    sidebar.querySelectorAll("[data-idx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeIndex = Number(btn.dataset.idx);
        renderSidebar();
        renderStage();
      });
    });
  }

  function renderStage(feedback = null) {
    const ej = ejercicios[activeIndex];
    if (!ej) return;

    let inputHtml = "";
    if (ej.tipo === "opcion_multiple" || ej.tipo === "verdadero_falso") {
      const opts = ej.tipo === "verdadero_falso" ? ["Verdadero", "Falso"] : ej.opciones;
      inputHtml = `<div class="option-list" role="radiogroup" aria-label="Opciones de respuesta">
        ${opts
          .map(
            (opt, i) => `
            <label class="option-choice">
              <input type="radio" name="exerciseAnswer" value="${escapeHtml(opt)}" ${i === 0 ? "required" : ""}>
              <span>${escapeHtml(opt)}</span>
            </label>`,
          )
          .join("")}
      </div>`;
    } else {
      inputHtml = `
        <div class="field">
          <label for="shortAnswerInput">Tu respuesta</label>
          <input type="text" id="shortAnswerInput" name="exerciseAnswer" placeholder="Escribe tu respuesta..." required autocomplete="off">
        </div>`;
    }

    const feedbackHtml = feedback
      ? `<div class="feedback-box ${feedback.es_correcta ? "correct" : "incorrect"}" role="status">
          <strong>${feedback.es_correcta ? `¡Correcto! +${feedback.puntaje_obtenido} pts` : "Respuesta incorrecta"}</strong>
          <p style="margin:0.4rem 0 0;">${escapeHtml(feedback.explicacion)}</p>
        </div>`
      : ej.resuelto_correctamente && ej.explicacion
        ? `<div class="feedback-box correct">
            <strong>Ya resolviste este ejercicio correctamente (${ej.puntuacion} pts).</strong>
            <p style="margin:0.4rem 0 0;">${escapeHtml(ej.explicacion)}</p>
          </div>`
        : "";

    stage.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;">
        <div>
          ${badge(ej.nombre_curso, "brand")}
          ${badge(TIPO_EJERCICIO_LABELS[ej.tipo] || ej.tipo, "neutral")}
          ${badge(`${ej.puntuacion} pts`, "warning")}
        </div>
        <span class="field-hint">Ejercicio ${activeIndex + 1} de ${ejercicios.length}</span>
      </div>
      <div>
        <h2 style="margin:0 0 0.5rem;">${escapeHtml(ej.titulo)}</h2>
        <p style="margin:0;font-size:1.05rem;">${escapeHtml(ej.descripcion)}</p>
      </div>
      <form id="answerExerciseForm" class="styled-form">
        ${inputHtml}
        <div style="display:flex;flex-wrap:wrap;gap:0.6rem;justify-content:space-between;align-items:center;">
          <div style="display:flex;flex-wrap:wrap;gap:0.5rem;">
            <button type="submit" class="btn btn-primary">${iconSvg("check")} Verificar respuesta</button>
            <button type="button" class="btn btn-outline" id="askTutorHintBtn">${iconSvg("brain")} Pedir pista al Tutor IA</button>
          </div>
          <div style="display:flex;gap:0.5rem;">
            <button type="button" class="btn btn-secondary btn-sm" id="prevExerciseBtn" ${activeIndex === 0 ? "disabled" : ""}>Anterior</button>
            <button type="button" class="btn btn-secondary btn-sm" id="nextExerciseBtn" ${activeIndex >= ejercicios.length - 1 ? "disabled" : ""}>Siguiente</button>
          </div>
        </div>
      </form>
      ${feedbackHtml}
    `;

    stage.querySelector("#prevExerciseBtn")?.addEventListener("click", () => {
      if (activeIndex > 0) {
        activeIndex--;
        renderSidebar();
        renderStage();
      }
    });
    stage.querySelector("#nextExerciseBtn")?.addEventListener("click", () => {
      if (activeIndex < ejercicios.length - 1) {
        activeIndex++;
        renderSidebar();
        renderStage();
      }
    });
    stage.querySelector("#askTutorHintBtn")?.addEventListener("click", () => {
      openAiModal(`Necesito una explicación para este ejercicio de ${ej.nombre_curso}: "${ej.descripcion}"`);
    });

    stage.querySelector("#answerExerciseForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const form = e.currentTarget;
      let answer = "";
      if (ej.tipo === "respuesta_corta") {
        answer = form.querySelector("#shortAnswerInput").value.trim();
      } else {
        const checked = form.querySelector('input[name="exerciseAnswer"]:checked');
        answer = checked ? checked.value : "";
      }
      if (!answer) {
        showToast("Selecciona o escribe una respuesta primero.", "warning");
        return;
      }

      const btn = form.querySelector('button[type="submit"]');
      btn.disabled = true;
      try {
        const res = await apiFetch(`/api/ejercicios/${ej.id_ejercicio}/responder`, {
          method: "POST",
          body: JSON.stringify({ respuesta: answer }),
        });
        ej.intentos = (ej.intentos || 0) + 1;
        if (res.es_correcta) {
          ej.resuelto_correctamente = true;
          ej.explicacion = res.explicacion;
          celebrateSuccess(btn);
          showToast(`¡Excelente! Ganaste ${res.puntaje_obtenido} puntos.`, "success");
        } else {
          showToast("Respuesta incorrecta. Revisa la pista e inténtalo de nuevo.", "warning");
        }
        renderSidebar();
        renderStage(res);
      } catch (err) {
        showToast(err.message, "error");
        btn.disabled = false;
      }
    });
  }

  async function loadExercises() {
    const query = selectedCourseId ? `?id_curso=${selectedCourseId}` : "";
    try {
      ejercicios = await apiFetch(`/api/ejercicios${query}`);
      activeIndex = 0;
      renderSidebar();
      renderStage();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  courseSelect?.addEventListener("change", () => {
    selectedCourseId = courseSelect.value ? Number(courseSelect.value) : null;
    loadExercises();
  });

  await loadCourses();
  await loadExercises();
}

async function initProgreso() {
  const kpiHost = document.getElementById("progressKpis");
  const coursesHost = document.getElementById("progressCoursesList");
  const achievementsHost = document.getElementById("achievementsGrid");
  const historyBody = document.getElementById("historyTableBody");

  try {
    const data = await apiFetch("/api/estudiante/progreso");
    const r = data.resumen;

    if (kpiHost) {
      kpiHost.innerHTML = [
        kpiCard("chart", "Avance global", `${r.promedio_avance}%`, `${r.cursos_inscritos} cursos inscritos`),
        kpiCard("star", "Puntaje total", `${r.puntaje_total} pts`, "Acumulado en ejercicios"),
        kpiCard("check", "Ejercicios correctos", r.ejercicios_correctos, "Ejercicios distintos"),
        kpiCard("trophy", "Logros", `${r.logros_desbloqueados}/${r.logros_totales}`, "Desbloqueados"),
      ].join("");
    }

    if (coursesHost) {
      coursesHost.innerHTML = data.cursos.length
        ? data.cursos
            .map(
              (c) => `
              <div class="progress-row" style="margin-bottom:1rem;">
                <div class="progress-row-head">
                  <div>
                    <strong>${escapeHtml(c.nombre)}</strong>
                    <span class="field-hint"> · ${c.ejercicios_correctos}/${c.total_ejercicios} correctos · ${c.puntaje_total}/${c.puntaje_maximo} pts</span>
                  </div>
                  <strong>${Math.round(c.porcentaje_completado)}%</strong>
                </div>
                ${progressBar(c.porcentaje_completado, c.nombre)}
              </div>`,
            )
            .join("")
        : emptyState("Aún no tienes cursos inscritos. Comienza desde «Ver Mis Cursos».");
    }

    if (achievementsHost) {
      achievementsHost.innerHTML = data.logros
        .map(
          (l) => `
          <article class="achievement-card ${l.desbloqueado ? "unlocked" : "locked"}">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <span class="tile-icon">${iconSvg(l.desbloqueado ? l.icono : "lock")}</span>
              ${badge(l.desbloqueado ? "Desbloqueado" : l.progreso, l.desbloqueado ? "success" : "neutral")}
            </div>
            <h4>${escapeHtml(l.titulo)}</h4>
            <p>${escapeHtml(l.descripcion)}</p>
          </article>`,
        )
        .join("");
    }

    if (historyBody) {
      historyBody.innerHTML = data.historial_reciente.length
        ? data.historial_reciente
            .map(
              (h) => `
              <tr>
                ${td("Ejercicio", `<strong>${escapeHtml(h.ejercicio)}</strong>`)}
                ${td("Curso", escapeHtml(h.curso))}
                ${td("Tu respuesta", escapeHtml(h.respuesta))}
                ${td("Resultado", h.es_correcta ? badge("Correcta", "success") : badge("Incorrecta", "danger"))}
                ${td("Puntaje", `${h.puntaje_obtenido}/${h.puntaje_maximo}`)}
                ${td("Fecha", formatDate(h.fecha_respuesta))}
              </tr>`,
            )
            .join("")
        : `<tr><td colspan="6">${emptyState("Todavía no has enviado respuestas.")}</td></tr>`;
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function initConfiguracion(user) {
  const nameInput = document.getElementById("studentName");
  const emailInput = document.getElementById("studentEmail");
  const currentPass = document.getElementById("studentCurrentPassword");
  const newPass = document.getElementById("studentPassword");
  const confirmPass = document.getElementById("studentConfirmPassword");
  const form = document.getElementById("studentSettingsForm");

  if (nameInput) nameInput.value = user.nombre;
  if (emailInput) emailInput.value = user.correo;

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (newPass.value && newPass.value !== confirmPass.value) {
      showToast("La nueva contraseña y su confirmación no coinciden.", "error");
      return;
    }
    const btn = form.querySelector('button[type="submit"]');
    btn.disabled = true;
    try {
      const payload = {
        nombre: nameInput.value.trim(),
        correo: emailInput.value.trim(),
      };
      if (newPass.value) {
        payload.contrasena_actual = currentPass.value;
        payload.nueva_contrasena = newPass.value;
      }
      const res = await apiFetch("/api/auth/me", {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      localStorage.setItem("plm_current_user", JSON.stringify(res.usuario));
      document.querySelectorAll("[data-user-name]").forEach((el) => {
        el.textContent = res.usuario.nombre;
      });
      currentPass.value = "";
      newPass.value = "";
      confirmPass.value = "";
      showToast(res.mensaje, "success");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });
}

(async function bootstrap() {
  const user = await initPage(["estudiante"]);
  if (!user) return;
  const page = document.body.dataset.page;
  if (page === "estudiante_dashboard") await initDashboard(user);
  else if (page === "estudiante_cursos") await initCursos();
  else if (page === "estudiante_ejercicios") await initEjercicios();
  else if (page === "estudiante_progreso") await initProgreso();
  else if (page === "estudiante_configuracion") await initConfiguracion(user);
})();
