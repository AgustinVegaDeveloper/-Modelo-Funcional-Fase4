/**
 * Cliente API, gestión de sesión JWT, modo claro/oscuro (color-scheme),
 * configuración global y utilidades seguras.
 */

const TOKEN_KEY = "plm_access_token";
const USER_KEY = "plm_current_user";
const SCHEME_KEY = "color-scheme";
const ACCENT_KEY = "plm_accent_cache";

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser() {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function saveSession(token, usuario) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(usuario));
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getDashboardUrlForRole(rol) {
  if (rol === "administrador") return "admin_dashboard.html";
  if (rol === "docente") return "docente_dashboard.html";
  return "estudiante_dashboard.html";
}

function getColorSchemeMeta() {
  let meta = document.querySelector('meta[name="color-scheme"]');
  if (!meta) {
    meta = document.createElement("meta");
    meta.name = "color-scheme";
    meta.content = "light dark";
    document.head.append(meta);
  }
  return meta;
}

export function getSystemScheme() {
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function getStoredScheme() {
  try {
    const val = localStorage.getItem(SCHEME_KEY);
    return val === "dark" || val === "light" ? val : null;
  } catch {
    return null;
  }
}

export function getRenderedScheme() {
  return getStoredScheme() || getSystemScheme();
}

/**
 * Sincroniza <meta name="color-scheme"> y data-scheme (fallback) con el valor elegido.
 */
export function syncColorSchemeDOM(schemeOrNull) {
  const meta = getColorSchemeMeta();
  if (schemeOrNull === "dark" || schemeOrNull === "light") {
    meta.content = schemeOrNull;
    document.documentElement.dataset.scheme = schemeOrNull;
  } else {
    meta.content = "light dark";
    delete document.documentElement.dataset.scheme;
  }
}

/**
 * Toggle de 2 estados según Modern Web Guidance:
 * cambia al opuesto del esquema actualmente visible; si coincide con el sistema, limpia el override.
 */
export function toggleColorScheme() {
  const target = getRenderedScheme() === "dark" ? "light" : "dark";
  const system = getSystemScheme();
  try {
    if (target === system) {
      localStorage.removeItem(SCHEME_KEY);
      syncColorSchemeDOM(null);
    } else {
      localStorage.setItem(SCHEME_KEY, target);
      syncColorSchemeDOM(target);
    }
  } catch {
    syncColorSchemeDOM(target);
  }
  return target;
}

/**
 * Aplica el tema institucional configurado por el administrador (azul / verde / oscuro).
 * Respeta el override manual de modo claro/oscuro que el usuario haya elegido en su navegador.
 */
export function applyTheme(theme, { forceScheme = false } = {}) {
  const valid = ["azul", "verde", "oscuro"].includes(theme) ? theme : "azul";
  const accent = valid === "verde" ? "verde" : "azul";
  document.documentElement.dataset.accent = accent;
  try {
    localStorage.setItem(ACCENT_KEY, accent);
  } catch {
    // Ignorar en entornos sin storage
  }

  const userOverride = getStoredScheme();
  if (forceScheme) {
    if (valid === "oscuro") {
      try { localStorage.setItem(SCHEME_KEY, "dark"); } catch {}
      syncColorSchemeDOM("dark");
    } else {
      try { localStorage.setItem(SCHEME_KEY, "light"); } catch {}
      syncColorSchemeDOM("light");
    }
  } else if (!userOverride) {
    if (valid === "oscuro") {
      syncColorSchemeDOM("dark");
    } else {
      syncColorSchemeDOM(null);
    }
  }
}

// Sincronización inicial y entre pestañas
syncColorSchemeDOM(getStoredScheme());
try {
  const cachedAccent = localStorage.getItem(ACCENT_KEY);
  if (cachedAccent) document.documentElement.dataset.accent = cachedAccent;
} catch {
  // noop
}

window.addEventListener("storage", (event) => {
  if (event.key === SCHEME_KEY) {
    syncColorSchemeDOM(getStoredScheme());
  }
});

export async function apiFetch(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const token = getToken();
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(path, {
    ...options,
    headers,
  });

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    if (response.status === 401 && !options.skipAuthRedirect) {
      clearSession();
      if (!window.location.pathname.endsWith("index.html") && window.location.pathname !== "/") {
        window.location.href = "index.html";
      }
    }
    const detail =
      typeof data === "object" && data !== null
        ? data.detail || data.mensaje || "Ocurrió un error al procesar la solicitud."
        : String(data || "Error de comunicación con el servidor.");
    const error = new Error(Array.isArray(detail) ? detail.map((d) => d.msg).join(", ") : detail);
    error.status = response.status;
    throw error;
  }

  return data;
}

let cachedConfig = null;

export function getCachedConfig() {
  return cachedConfig;
}

export async function loadPlatformConfig() {
  try {
    const config = await apiFetch("/api/public/config", { skipAuthRedirect: true });
    cachedConfig = config;
    applyTheme(config.tema);
    document.querySelectorAll("[data-platform-name]").forEach((el) => {
      el.textContent = config.nombre_plataforma;
    });
    return config;
  } catch {
    return {
      nombre_plataforma: "Plataforma de Estudio Pensamiento Lógico-Matemático",
      tema: "azul",
      modo_mantenimiento: false,
    };
  }
}

/**
 * Verifica que exista una sesión válida en el backend y que el rol esté autorizado.
 */
export async function requireAuth(allowedRoles = []) {
  const token = getToken();
  if (!token) {
    window.location.href = "index.html";
    return null;
  }

  try {
    const user = await apiFetch("/api/auth/me");
    localStorage.setItem(USER_KEY, JSON.stringify(user));

    if (allowedRoles.length > 0 && !allowedRoles.includes(user.rol)) {
      window.location.href = getDashboardUrlForRole(user.rol);
      return null;
    }

    document.querySelectorAll("[data-user-name]").forEach((el) => {
      el.textContent = user.nombre;
    });
    document.querySelectorAll("[data-user-role]").forEach((el) => {
      el.textContent = user.rol;
    });
    return user;
  } catch {
    clearSession();
    window.location.href = "index.html";
    return null;
  }
}

export function formatDate(isoString) {
  if (!isoString) return "—";
  const normalized = isoString.includes("T") ? isoString : isoString.replace(" ", "T") + "Z";
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return isoString;
  return new Intl.DateTimeFormat("es-CO", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}
