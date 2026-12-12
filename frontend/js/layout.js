/**
 * Layout compartido: header por rol, inicialización de página y helpers de UI.
 */

import { escapeHtml, loadPlatformConfig, requireAuth } from "./api.js";
import { iconSvg, initSharedWidgets, themeToggleHtml } from "./components.js";

const ROLE_META = {
  estudiante: { icon: "graduation-cap", label: "Estudiante" },
  docente: { icon: "spark", label: "Docente" },
  administrador: { icon: "shield", label: "Administrador" },
};

export const ROL_LABELS = {
  estudiante: "Estudiante",
  docente: "Docente",
  administrador: "Administrador",
};

export const TIPO_EJERCICIO_LABELS = {
  opcion_multiple: "Opción múltiple",
  respuesta_corta: "Respuesta corta",
  verdadero_falso: "Verdadero / Falso",
};

export const TIPO_CONTENIDO_LABELS = {
  video: "Video",
  pdf: "PDF",
  enlace: "Enlace",
  lectura: "Lectura",
};

export function renderHeader(user) {
  const header = document.querySelector("[data-app-header]");
  if (!header) return;
  const role = header.dataset.role || user.rol;
  const meta = ROLE_META[role] || ROLE_META.estudiante;
  const back = header.dataset.back;

  header.innerHTML = `
    <div class="header-brand">
      <span class="header-icon" aria-hidden="true">${iconSvg(meta.icon)}</span>
      <div>
        <h1>${escapeHtml(header.dataset.title || "")}</h1>
        <span class="header-subtitle"><span data-platform-name>Plataforma</span> · UNAD UDR Aguachica</span>
      </div>
    </div>
    <nav class="dashboard-nav" aria-label="Acciones de la cuenta">
      <span class="user-chip" title="${escapeHtml(ROL_LABELS[user.rol] || user.rol)}">${iconSvg("users")} <span data-user-name>${escapeHtml(user.nombre)}</span></span>
      ${themeToggleHtml()}
      <button type="button" class="nav-pill nav-pill-support" data-open-support>${iconSvg("headset")} Soporte</button>
      <button type="button" class="nav-pill nav-pill-light" data-open-ai>${iconSvg("chat")} Chatbot</button>
      ${
        back
          ? `<a class="nav-pill nav-pill-ghost" href="${escapeHtml(back)}">${iconSvg("arrow-left")} ${escapeHtml(header.dataset.backLabel || "Volver")}</a>`
          : ""
      }
      <a class="nav-pill nav-pill-light" href="index.html" data-logout>${iconSvg("logout")} Cerrar sesión</a>
    </nav>`;
}

/**
 * Inicializa una página privada: valida sesión y rol, pinta el header y los widgets comunes.
 */
export async function initPage(allowedRoles = []) {
  const user = await requireAuth(allowedRoles);
  if (!user) return null;
  renderHeader(user);
  initSharedWidgets();
  await loadPlatformConfig();
  return user;
}

export function td(label, html) {
  return `<td data-label="${escapeHtml(label)}">${html}</td>`;
}

export function badge(text, kind = "neutral") {
  return `<span class="badge badge-${kind}">${escapeHtml(text)}</span>`;
}

export function emptyState(message) {
  return `<div class="empty-state">${escapeHtml(message)}</div>`;
}

export function progressBar(pct, label = "Progreso") {
  const value = Math.max(0, Math.min(100, Number(pct) || 0));
  return `<div class="progress-track" role="progressbar" aria-valuenow="${value}" aria-valuemin="0" aria-valuemax="100" aria-label="${escapeHtml(
    label,
  )}"><div class="progress-fill" style="width:${value}%"></div></div>`;
}

export function kpiCard(iconName, label, value, sub = "") {
  return `<div class="kpi-card"><span class="kpi-label">${escapeHtml(label)} ${iconSvg(
    iconName,
  )}</span><span class="kpi-value">${escapeHtml(String(value))}</span>${
    sub ? `<span class="kpi-sub">${escapeHtml(sub)}</span>` : ""
  }</div>`;
}

export function tile(href, iconName, title, description) {
  return `<a class="dashboard-tile" href="${href}"><span class="tile-icon">${iconSvg(
    iconName,
  )}</span><h3>${escapeHtml(title)}</h3><p>${escapeHtml(description)}</p></a>`;
}

export async function fetchJson(url, options) {
  const { apiFetch } = await import("./api.js");
  return apiFetch(url, options);
}

export { escapeHtml, iconSvg };
