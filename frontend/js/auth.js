/**
 * Autenticación real (login, registro de estudiante y accesos rápidos demo).
 */

import {
  apiFetch,
  getDashboardUrlForRole,
  getToken,
  loadPlatformConfig,
  saveSession,
} from "./api.js";
import { initSharedWidgets, showToast } from "./components.js";

const DEMO_ACCOUNTS = {
  estudiante: { correo: "estudiante@unad.edu.co", contrasena: "Estudiante123!" },
  docente: { correo: "docente@unad.edu.co", contrasena: "Docente123!" },
  administrador: { correo: "admin@unad.edu.co", contrasena: "Admin123!" },
};

async function initAuthPage() {
  initSharedWidgets();
  const config = await loadPlatformConfig();

  if (config.modo_mantenimiento) {
    const banner = document.getElementById("maintenanceBanner");
    if (banner) banner.hidden = false;
  }
  if (config.mensaje_bienvenida) {
    const lead = document.getElementById("heroSubtitle");
    if (lead) lead.textContent = config.mensaje_bienvenida;
  }

  // Si ya hay una sesión válida en localStorage, ir directo al dashboard
  if (getToken()) {
    try {
      const me = await apiFetch("/api/auth/me", { skipAuthRedirect: true });
      window.location.href = getDashboardUrlForRole(me.rol);
      return;
    } catch {
      // Token expirado: quedarse en login
    }
  }

  // Tabs Iniciar sesión / Registrarse
  const tabs = document.querySelectorAll('[role="tab"]');
  const panels = document.querySelectorAll('[role="tabpanel"]');
  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      tabs.forEach((t) => t.setAttribute("aria-selected", String(t === tab)));
      panels.forEach((p) => {
        p.hidden = p.id !== tab.getAttribute("aria-controls");
      });
      const alertBox = document.getElementById("authAlert");
      if (alertBox) alertBox.hidden = true;
    });
  });

  const alertBox = document.getElementById("authAlert");
  const showError = (msg) => {
    alertBox.textContent = msg;
    alertBox.className = "form-alert error";
    alertBox.hidden = false;
  };

  async function doLogin(correo, contrasena) {
    alertBox.hidden = true;
    const data = await apiFetch("/api/auth/login", {
      method: "POST",
      skipAuthRedirect: true,
      body: JSON.stringify({ correo, contrasena }),
    });
    saveSession(data.access_token, data.usuario);
    showToast(`¡Bienvenido, ${data.usuario.nombre}!`, "success");
    window.location.href = getDashboardUrlForRole(data.usuario.rol);
  }

  // Formulario de Login
  document.getElementById("loginForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = e.currentTarget.querySelector('button[type="submit"]');
    btn.disabled = true;
    try {
      await doLogin(
        document.getElementById("loginEmail").value.trim(),
        document.getElementById("loginPassword").value,
      );
    } catch (err) {
      showError(err.message);
      btn.disabled = false;
    }
  });

  // Formulario de Registro (Estudiante)
  document.getElementById("registerForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    alertBox.hidden = true;
    const btn = e.currentTarget.querySelector('button[type="submit"]');
    btn.disabled = true;
    try {
      const data = await apiFetch("/api/auth/register", {
        method: "POST",
        skipAuthRedirect: true,
        body: JSON.stringify({
          nombre: document.getElementById("regName").value.trim(),
          correo: document.getElementById("regEmail").value.trim(),
          contrasena: document.getElementById("regPassword").value,
        }),
      });
      saveSession(data.access_token, data.usuario);
      showToast("Cuenta creada con éxito. ¡Bienvenido!", "success");
      window.location.href = getDashboardUrlForRole(data.usuario.rol);
    } catch (err) {
      showError(err.message);
      btn.disabled = false;
    }
  });

  // Botones de acceso demo rápido
  document.querySelectorAll("[data-demo-role]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const creds = DEMO_ACCOUNTS[btn.dataset.demoRole];
      if (!creds) return;
      document.getElementById("loginEmail").value = creds.correo;
      document.getElementById("loginPassword").value = creds.contrasena;
      btn.disabled = true;
      try {
        await doLogin(creds.correo, creds.contrasena);
      } catch (err) {
        showError(err.message);
        btn.disabled = false;
      }
    });
  });
}

initAuthPage();
