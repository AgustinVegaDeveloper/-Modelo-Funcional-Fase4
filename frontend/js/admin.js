/**
 * Módulos de Administrador: dashboard, CRUD usuarios, gestión de contenidos,
 * estadísticas reales con gráficas nativas + soporte y configuración global.
 */

import { apiFetch, applyTheme, escapeHtml, formatDate } from "./api.js";
import { confirmAction, createDialog, iconSvg, showToast } from "./components.js";
import {
  badge,
  emptyState,
  initPage,
  kpiCard,
  progressBar,
  ROL_LABELS,
  td,
  tile,
  TIPO_CONTENIDO_LABELS,
} from "./layout.js";

async function initDashboard(user) {
  const welcomeTitle = document.getElementById("welcomeTitle");
  if (welcomeTitle) welcomeTitle.textContent = `Panel de Control — ${user.nombre}`;

  const kpiHost = document.getElementById("adminKpis");
  const tilesHost = document.getElementById("adminTiles");

  if (tilesHost) {
    tilesHost.innerHTML = [
      tile("admin_gestionar_usuarios.html", "users", "Gestionar Usuarios", "Crea cuentas, cambia roles o activa/desactiva usuarios."),
      tile("admin_gestionar_contenido.html", "folder", "Gestionar Contenido", "Publica videos, PDFs, lecturas y enlaces de apoyo en cada curso."),
      tile("admin_ver_estadisticas.html", "chart", "Ver Estadísticas y Soporte", "Analiza actividad real de SQLite, avances y tickets de soporte."),
      tile("admin_configuracion_plataforma.html", "settings", "Configuración Plataforma", "Personaliza nombre, tema visual (azul/verde/oscuro) y mantenimiento."),
    ].join("");
  }

  try {
    const stats = await apiFetch("/api/admin/estadisticas");
    const t = stats.totales;
    if (kpiHost) {
      kpiHost.innerHTML = [
        kpiCard("users", "Usuarios totales", t.usuarios, `${t.estudiantes} est. · ${t.docentes} doc. · ${t.administradores} admin.`),
        kpiCard("book", "Cursos y ejercicios", `${t.cursos} / ${t.ejercicios}`, `${t.contenidos} materiales publicados`),
        kpiCard("chart", "Avance promedio", `${t.tasa_finalizacion}%`, `Precisión global ${t.precision_global}%`),
        kpiCard("headset", "Tickets abiertos", t.tickets_abiertos, `${t.ejercicios_hoy} respuestas hoy`),
      ].join("");
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function initUsuarios(currentAdmin) {
  const form = document.getElementById("addUserForm");
  const tbody = document.getElementById("userTableBody");
  let usuarios = [];

  function openEditUserModal(u) {
    const dialog = createDialog({
      id: "editUserDialog",
      title: `Editar usuario`,
      iconName: "pencil",
      bodyHtml: `
        <form id="editUserForm" class="styled-form">
          <div class="field">
            <label for="editUserName">Nombre completo</label>
            <input type="text" id="editUserName" value="${escapeHtml(u.nombre)}" required>
          </div>
          <div class="field">
            <label for="editUserEmail">Correo electrónico</label>
            <input type="email" id="editUserEmail" value="${escapeHtml(u.correo)}" spellcheck="false" required>
          </div>
          <div class="form-grid">
            <div class="field">
              <label for="editUserRole">Rol</label>
              <select id="editUserRole">
                <option value="estudiante" ${u.rol === "estudiante" ? "selected" : ""}>Estudiante</option>
                <option value="docente" ${u.rol === "docente" ? "selected" : ""}>Docente</option>
                <option value="administrador" ${u.rol === "administrador" ? "selected" : ""}>Administrador</option>
              </select>
            </div>
            <div class="field">
              <label for="editUserPass">Nueva contraseña (opcional)</label>
              <input type="password" id="editUserPass" minlength="6" placeholder="Dejar vacío para mantener">
            </div>
          </div>
          <label class="form-checkbox">
            <input type="checkbox" id="editUserActive" ${u.activo ? "checked" : ""}>
            <span>Cuenta activa</span>
          </label>
        </form>`,
      footerHtml: `
        <button type="button" class="btn btn-secondary" data-close>Cancelar</button>
        <button type="submit" form="editUserForm" class="btn btn-primary">${iconSvg("save")} Guardar</button>
      `,
    });
    dialog.querySelector("[data-close]").addEventListener("click", () => dialog.close());
    dialog.querySelector("#editUserForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        nombre: dialog.querySelector("#editUserName").value.trim(),
        correo: dialog.querySelector("#editUserEmail").value.trim(),
        rol: dialog.querySelector("#editUserRole").value,
        activo: dialog.querySelector("#editUserActive").checked,
      };
      const newPass = dialog.querySelector("#editUserPass").value;
      if (newPass) payload.contrasena = newPass;

      try {
        await apiFetch(`/api/admin/usuarios/${u.id_usuario}`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
        showToast("Usuario actualizado.", "success");
        dialog.close();
        await load();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
    dialog.showModal();
  }

  function render() {
    if (!usuarios.length) {
      tbody.innerHTML = `<tr><td colspan="6">${emptyState("Sin usuarios registrados.")}</td></tr>`;
      return;
    }
    tbody.innerHTML = usuarios
      .map((u) => {
        const isSelf = u.id_usuario === currentAdmin.id_usuario;
        const roleKind = u.rol === "administrador" ? "danger" : u.rol === "docente" ? "brand" : "success";
        return `
          <tr>
            ${td("Nombre", `<strong>${escapeHtml(u.nombre)}</strong>${isSelf ? ' <span class="badge badge-neutral">Tú</span>' : ""}`)}
            ${td("Correo", escapeHtml(u.correo))}
            ${td("Rol", badge(ROL_LABELS[u.rol] || u.rol, roleKind))}
            ${td("Estado", u.activo ? badge("Activo", "success") : badge("Inactivo", "warning"))}
            ${td("Registro", formatDate(u.fecha_creacion))}
            ${td(
              "Acciones",
              `<div class="table-actions">
                <button type="button" class="btn btn-warning btn-sm" data-edit="${u.id_usuario}">${iconSvg("pencil")} Editar</button>
                <button type="button" class="btn btn-danger btn-sm" data-delete="${u.id_usuario}" ${isSelf ? "disabled" : ""}>${iconSvg("trash")} Eliminar</button>
              </div>`,
            )}
          </tr>`;
      })
      .join("");

    tbody.querySelectorAll("[data-edit]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const u = usuarios.find((x) => x.id_usuario === Number(btn.dataset.edit));
        if (u) openEditUserModal(u);
      });
    });

    tbody.querySelectorAll("[data-delete]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const u = usuarios.find((x) => x.id_usuario === Number(btn.dataset.delete));
        const ok = await confirmAction({
          title: "Eliminar usuario",
          message: `¿Seguro que deseas eliminar la cuenta de «${u?.nombre}» (${u?.correo})?`,
          confirmLabel: "Eliminar usuario",
        });
        if (!ok) return;
        try {
          await apiFetch(`/api/admin/usuarios/${btn.dataset.delete}`, { method: "DELETE" });
          showToast("Usuario eliminado de SQLite.", "success");
          await load();
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  }

  async function load() {
    usuarios = await apiFetch("/api/admin/usuarios");
    render();
  }

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    btn.disabled = true;
    try {
      await apiFetch("/api/admin/usuarios", {
        method: "POST",
        body: JSON.stringify({
          nombre: document.getElementById("userName").value.trim(),
          correo: document.getElementById("userEmail").value.trim(),
          contrasena: document.getElementById("userPassword").value,
          rol: document.getElementById("userRole").value,
          activo: true,
        }),
      });
      showToast("Usuario creado correctamente.", "success");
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

async function initContenido() {
  const form = document.getElementById("addContentForm");
  const courseSelect = document.getElementById("contentCourse");
  const filterCourse = document.getElementById("filterContentCourse");
  const listEl = document.getElementById("contentList");

  const cursos = await apiFetch("/api/cursos");
  const opts = cursos.map((c) => `<option value="${c.id_curso}">${escapeHtml(c.nombre)}</option>`).join("");
  courseSelect.innerHTML = `<option value="">-- Selecciona un curso --</option>${opts}`;
  filterCourse.innerHTML = `<option value="">Todos los cursos</option>${opts}`;

  let contenidos = [];

  function render() {
    const cid = filterCourse.value ? Number(filterCourse.value) : null;
    const filtered = cid ? contenidos.filter((c) => c.id_curso === cid) : contenidos;
    if (!filtered.length) {
      listEl.innerHTML = emptyState("No hay contenidos registrados para este filtro.");
      return;
    }
    listEl.innerHTML = filtered
      .map(
        (ct) => `
        <li>
          <div style="flex:1 1 320px;">
            <div style="display:flex;gap:0.45rem;flex-wrap:wrap;align-items:center;margin-bottom:0.25rem;">
              <strong>${escapeHtml(ct.titulo)}</strong>
              ${badge(ct.nombre_curso, "brand")}
              ${badge(TIPO_CONTENIDO_LABELS[ct.tipo] || ct.tipo, "neutral")}
            </div>
            <div class="field-hint">${escapeHtml(ct.descripcion)}</div>
            ${
              ct.url
                ? `<a class="field-hint" href="${escapeHtml(ct.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(ct.url)}</a>`
                : ""
            }
          </div>
          <button type="button" class="btn btn-danger btn-sm" data-delete="${ct.id_contenido}">${iconSvg("trash")} Eliminar</button>
        </li>`,
      )
      .join("");

    listEl.querySelectorAll("[data-delete]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const ok = await confirmAction({
          title: "Eliminar contenido",
          message: "¿Deseas eliminar este material de apoyo?",
          confirmLabel: "Eliminar",
        });
        if (!ok) return;
        try {
          await apiFetch(`/api/contenidos/${btn.dataset.delete}`, { method: "DELETE" });
          showToast("Contenido eliminado.", "success");
          await load();
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  }

  async function load() {
    contenidos = await apiFetch("/api/contenidos");
    render();
  }

  filterCourse?.addEventListener("change", render);

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    btn.disabled = true;
    try {
      await apiFetch("/api/contenidos", {
        method: "POST",
        body: JSON.stringify({
          id_curso: Number(courseSelect.value),
          titulo: document.getElementById("contentTitle").value.trim(),
          tipo: document.getElementById("contentType").value,
          url: document.getElementById("contentUrl").value.trim(),
          descripcion: document.getElementById("contentDescription").value.trim(),
        }),
      });
      showToast("Material publicado en el curso.", "success");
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

async function initEstadisticas() {
  const kpiHost = document.getElementById("statsKpis");
  const dailyChart = document.getElementById("dailyActivityChart");
  const courseChart = document.getElementById("courseProgressChart");
  const ticketsBody = document.getElementById("ticketsTableBody");
  const refreshBtn = document.getElementById("refreshStatsBtn");

  async function load() {
    const [stats, tickets] = await Promise.all([
      apiFetch("/api/admin/estadisticas"),
      apiFetch("/api/admin/tickets"),
    ]);
    const t = stats.totales;

    kpiHost.innerHTML = [
      kpiCard("users", "Usuarios registrados", t.usuarios, `${t.estudiantes} estudiantes · ${t.docentes} docentes`),
      kpiCard("clipboard", "Respuestas hoy", t.ejercicios_hoy, `${t.respuestas} en total`),
      kpiCard("chart", "Finalización promedio", `${t.tasa_finalizacion}%`, `Precisión: ${t.precision_global}%`),
      kpiCard("headset", "Tickets pendientes", t.tickets_abiertos, `${t.cursos} cursos activos`),
    ].join("");

    // Gráfica de barras: actividad diaria (últimos 7 días)
    if (!stats.actividad_diaria.length) {
      dailyChart.innerHTML = emptyState("Sin respuestas registradas en los últimos 7 días.");
    } else {
      const maxVal = Math.max(...stats.actividad_diaria.map((d) => d.respuestas), 1);
      dailyChart.innerHTML = `<div class="bar-chart">${stats.actividad_diaria
        .map((d) => {
          const pct = Math.max(8, Math.round((d.respuestas / maxVal) * 100));
          const shortDate = d.fecha.slice(5);
          return `
            <div class="bar-col" title="${d.fecha}: ${d.respuestas} respuestas (${d.correctas} correctas)">
              <span class="bar-value">${d.respuestas}</span>
              <div class="bar-fill" style="height:${pct}%"></div>
              <span class="bar-label">${escapeHtml(shortDate)}</span>
            </div>`;
        })
        .join("")}</div>`;
    }

    // Avance promedio por curso
    courseChart.innerHTML = stats.avance_por_curso.length
      ? stats.avance_por_curso
          .map(
            (c) => `
            <div class="progress-row" style="margin-bottom:0.85rem;">
              <div class="progress-row-head">
                <strong>${escapeHtml(c.nombre)}</strong>
                <span class="field-hint">${c.estudiantes} est. · ${c.ejercicios} ej. · <strong>${c.avance_promedio}%</strong></span>
              </div>
              ${progressBar(c.avance_promedio, c.nombre)}
            </div>`,
          )
          .join("")
      : emptyState("Sin cursos registrados.");

    // Tickets de soporte
    if (!tickets.length) {
      ticketsBody.innerHTML = `<tr><td colspan="6">${emptyState("No hay tickets de soporte registrados.")}</td></tr>`;
    } else {
      ticketsBody.innerHTML = tickets
        .map(
          (tk) => `
          <tr>
            ${td("Contacto", `<strong>${escapeHtml(tk.nombre_contacto)}</strong><div class="field-hint">${escapeHtml(tk.correo_contacto)}</div>`)}
            ${td("Asunto", `<strong>${escapeHtml(tk.asunto)}</strong>`)}
            ${td("Mensaje", escapeHtml(tk.mensaje))}
            ${td("Fecha", formatDate(tk.fecha_creacion))}
            ${td(
              "Estado",
              `<select class="ticket-status-select" data-ticket="${tk.id_ticket}" aria-label="Estado del ticket ${tk.id_ticket}">
                <option value="abierto" ${tk.estado === "abierto" ? "selected" : ""}>Abierto</option>
                <option value="en_proceso" ${tk.estado === "en_proceso" ? "selected" : ""}>En proceso</option>
                <option value="resuelto" ${tk.estado === "resuelto" ? "selected" : ""}>Resuelto</option>
              </select>`,
            )}
          </tr>`,
        )
        .join("");

      ticketsBody.querySelectorAll("[data-ticket]").forEach((sel) => {
        sel.addEventListener("change", async () => {
          try {
            await apiFetch(`/api/admin/tickets/${sel.dataset.ticket}`, {
              method: "PUT",
              body: JSON.stringify({ estado: sel.value }),
            });
            showToast("Estado del ticket actualizado.", "success");
            await load();
          } catch (err) {
            showToast(err.message, "error");
          }
        });
      });
    }
  }

  refreshBtn?.addEventListener("click", async () => {
    await load();
    showToast("Estadísticas actualizadas desde SQLite.", "success");
  });

  await load();
}

async function initConfiguracion() {
  const form = document.getElementById("settingsForm");
  const nameInput = document.getElementById("platformName");
  const themeSelect = document.getElementById("platformTheme");
  const welcomeInput = document.getElementById("platformWelcome");
  const maintenanceCheck = document.getElementById("maintenanceMode");
  const resetDemoBtn = document.getElementById("resetDemoBtn");

  const cfg = await apiFetch("/api/admin/configuracion");
  nameInput.value = cfg.nombre_plataforma;
  themeSelect.value = cfg.tema;
  welcomeInput.value = cfg.mensaje_bienvenida || "";
  maintenanceCheck.checked = Boolean(cfg.modo_mantenimiento);

  // Vista previa inmediata del tema al cambiar el selector
  themeSelect.addEventListener("change", () => applyTheme(themeSelect.value, { forceScheme: true }));

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    btn.disabled = true;
    try {
      const res = await apiFetch("/api/admin/configuracion", {
        method: "PUT",
        body: JSON.stringify({
          nombre_plataforma: nameInput.value.trim(),
          tema: themeSelect.value,
          modo_mantenimiento: maintenanceCheck.checked,
          mensaje_bienvenida: welcomeInput.value.trim(),
        }),
      });
      applyTheme(res.configuracion.tema, { forceScheme: true });
      document.querySelectorAll("[data-platform-name]").forEach((el) => {
        el.textContent = res.configuracion.nombre_plataforma;
      });
      showToast(res.mensaje, "success");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  resetDemoBtn?.addEventListener("click", async () => {
    const ok = await confirmAction({
      title: "Restaurar datos de demostración",
      message:
        "Esta acción restablecerá la base de datos SQLite a los usuarios, cursos, ejercicios y respuestas iniciales de demostración. ¿Deseas continuar?",
      confirmLabel: "Restaurar SQLite",
    });
    if (!ok) return;
    resetDemoBtn.disabled = true;
    try {
      const res = await apiFetch("/api/admin/reset-demo", { method: "POST" });
      showToast(res.mensaje, "success");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      resetDemoBtn.disabled = false;
    }
  });
}

(async function bootstrap() {
  const user = await initPage(["administrador"]);
  if (!user) return;
  const page = document.body.dataset.page;
  if (page === "admin_dashboard") await initDashboard(user);
  else if (page === "admin_usuarios") await initUsuarios(user);
  else if (page === "admin_contenido") await initContenido();
  else if (page === "admin_estadisticas") await initEstadisticas();
  else if (page === "admin_configuracion") await initConfiguracion();
})();
