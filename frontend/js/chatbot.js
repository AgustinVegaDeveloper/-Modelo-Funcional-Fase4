/**
 * Chatbot flotante con Preguntas y Respuestas Rápidas por rol + Tutor IA en vivo.
 * Disponible en absolutamente todos los módulos (Portada, Estudiante, Docente y Admin).
 */

import { apiFetch, escapeHtml, getStoredUser } from "./api.js";
import { hideElementSmooth, showElementSmooth } from "./motion.js";

const CHAT_STORAGE_PREFIX = "plm_chatbot_history_v1_";

const ROLE_LABELS = {
  estudiante: "Estudiante",
  docente: "Docente",
  administrador: "Administrador",
  visitante: "Visitante",
};

/**
 * Banco de preguntas y respuestas rápidas organizado por rol y categoría.
 * - `answer`: respuesta instantánea local (opcional; si se omite consulta `/api/ia/chat` en vivo)
 * - `livePrompt`: consulta real al backend `/api/ia/chat` (ideal para tablas de verdad, series y datos en vivo de SQLite)
 * - `action`: botón de acceso directo opcional a un módulo o al modal de soporte
 * - `followUps`: ids de preguntas sugeridas para continuar la conversación en 1 clic
 */
const FAQ_ITEMS = {
  // --- Visitante / Login ---
  vis_como_ingresar: {
    category: "guia",
    roles: ["visitante"],
    question: "¿Cómo ingreso a la plataforma?",
    answer:
      "Puedes iniciar sesión con tu correo y contraseña en el panel derecho, o probar cualquiera de los **3 botones de acceso rápido** (Estudiante, Docente o Admin) que ya vienen precargados en SQLite.\n\nSi eres estudiante nuevo, cambia a la pestaña **Crear cuenta** para registrarte al instante.",
    followUps: ["vis_cuentas_demo", "vis_que_cursos", "log_tabla_verdad"],
  },
  vis_cuentas_demo: {
    category: "guia",
    roles: ["visitante"],
    question: "¿Cuáles son las cuentas de demostración?",
    answer:
      "Estas cuentas ya están creadas en la base de datos SQLite:\n• **Estudiante**: `estudiante@unad.edu.co` / `Estudiante123!`\n• **Docente**: `docente@unad.edu.co` / `Docente123!`\n• **Administrador**: `admin@unad.edu.co` / `Admin123!`\n\nTambién puedes hacer clic directo en los botones rápidos debajo del botón **Ingresar**.",
    followUps: ["vis_como_ingresar", "vis_que_cursos"],
  },
  vis_que_cursos: {
    category: "guia",
    roles: ["visitante"],
    question: "¿Qué cursos tiene la plataforma?",
    livePrompt: "¿Qué cursos disponibles hay?",
    followUps: ["log_tabla_verdad", "log_serie", "plat_soporte"],
  },

  // --- Estudiante ---
  est_inscribirse: {
    category: "guia",
    roles: ["estudiante"],
    question: "¿Cómo me inscribo y estudio un curso?",
    answer:
      "1. Entra a **Mis Cursos**.\n2. Haz clic en **Inscribirme** en el curso que quieras cursar.\n3. Pulsa **Ver contenido** para consultar videos, lecturas y PDFs, o **Practicar** para resolver los ejercicios evaluables.",
    action: { label: "Ir a Mis Cursos", href: "estudiante_ver_cursos.html" },
    followUps: ["est_ejercicios", "est_progreso_vivo", "est_logros"],
  },
  est_ejercicios: {
    category: "guia",
    roles: ["estudiante"],
    question: "¿Cómo funcionan los ejercicios y el puntaje?",
    answer:
      "En **Realizar Ejercicios** encontrarás preguntas de **opción múltiple**, **verdadero/falso** y **respuesta corta**.\n• Al verificar tu respuesta, SQLite registra tu resultado al instante.\n• Recibes una **explicación pedagógica** inmediata y los puntos del ejercicio se suman a tu avance del curso.\n• Si te equivocas, puedes volver a intentarlo sin problema.",
    action: { label: "Ir a Ejercicios", href: "estudiante_realizar_ejercicios.html" },
    followUps: ["est_logros", "log_tabla_verdad", "log_de_morgan"],
  },
  est_progreso_vivo: {
    category: "guia",
    roles: ["estudiante"],
    question: "¿Cómo va mi progreso actual?",
    livePrompt: "¿Cómo va mi progreso actual?",
    action: { label: "Ver Mi Progreso", href: "estudiante_ver_progreso.html" },
    followUps: ["est_logros", "est_ejercicios"],
  },
  est_logros: {
    category: "guia",
    roles: ["estudiante"],
    question: "¿Cómo desbloqueo los logros?",
    answer:
      "Los **6 logros** se desbloquean automáticamente según tu actividad real:\n• **Primeros Pasos**: resuelve tu primer ejercicio.\n• **Explorador UNAD**: inscríbete en al menos 2 cursos.\n• **Mente Curiosa**: practica 3 ejercicios distintos.\n• **Pensador Constante**: acierta 5 ejercicios distintos.\n• **Dominio de Curso**: alcanza el 100% en cualquier curso.\n• **Maestro Lógico**: acumula al menos 100 puntos.",
    action: { label: "Ver Mis Logros", href: "estudiante_ver_progreso.html" },
    followUps: ["est_ejercicios", "est_cuenta"],
  },
  est_cuenta: {
    category: "plataforma",
    roles: ["estudiante"],
    question: "¿Cómo cambio mi nombre o contraseña?",
    answer:
      "Abre **Configuración de Cuenta** desde tu Dashboard. Allí puedes editar tu nombre y correo, o cambiar tu contraseña escribiendo tu clave actual y la nueva (mínimo 6 caracteres).",
    action: { label: "Ir a Configuración", href: "estudiante_configuracion_cuenta.html" },
    followUps: ["plat_modo_oscuro", "plat_soporte"],
  },

  // --- Docente ---
  doc_crear_curso: {
    category: "guia",
    roles: ["docente"],
    question: "¿Cómo creo o edito un curso?",
    answer:
      "Ve a **Gestionar Cursos**:\n1. Completa el nombre, categoría, nivel (`Inicial`, `Intermedio` o `Avanzado`), ícono y descripción.\n2. Haz clic en **Añadir curso** para guardarlo en SQLite.\n3. En la tabla inferior puedes **Editar** cualquier curso o **Eliminarlo** con confirmación segura.",
    action: { label: "Ir a Gestionar Cursos", href: "docente_gestionar_cursos.html" },
    followUps: ["doc_crear_ej", "doc_ideas_ej", "doc_estudiantes"],
  },
  doc_crear_ej: {
    category: "guia",
    roles: ["docente"],
    question: "¿Cómo creo ejercicios y defino la respuesta correcta?",
    answer:
      "En **Crear Ejercicios**:\n• Selecciona el curso y el tipo (**Opción múltiple**, **Verdadero/Falso** o **Respuesta corta**).\n• En opción múltiple puedes escribir la letra (`A`, `B`, `C`, `D`) o el texto exacto como respuesta correcta.\n• En respuesta corta la plataforma normaliza mayúsculas, tildes y espacios.\n• Agrega una **explicación pedagógica** para reforzar el aprendizaje del estudiante.",
    action: { label: "Ir a Crear Ejercicios", href: "docente_crear_ejercicios.html" },
    followUps: ["doc_ideas_ej", "doc_calificaciones"],
  },
  doc_ideas_ej: {
    category: "guia",
    roles: ["docente"],
    question: "Dame ideas de ejercicios de pensamiento lógico",
    livePrompt: "Dame ideas de ejercicios de pensamiento lógico para primera matrícula",
    action: { label: "Diseñar ejercicio", href: "docente_crear_ejercicios.html" },
    followUps: ["doc_crear_ej", "log_tabla_verdad", "log_conjuntos"],
  },
  doc_estudiantes: {
    category: "guia",
    roles: ["docente"],
    question: "¿Cómo reviso el avance de mis estudiantes?",
    answer:
      "Entra a **Ver Estudiantes** para buscar por nombre o correo y filtrar por curso.\nPulsa el botón **Detalles** en cualquier fila para ver un desglose completo con sus porcentajes por curso y sus últimas respuestas.",
    action: { label: "Ver Estudiantes", href: "docente_ver_estudiantes.html" },
    followUps: ["doc_calificaciones", "doc_resumen_vivo"],
  },
  doc_calificaciones: {
    category: "guia",
    roles: ["docente"],
    question: "¿Cómo consulto las calificaciones?",
    answer:
      "En el módulo **Calificaciones** puedes filtrar todas las entregas por **curso**, **estudiante** y **resultado** (solo correctas o solo incorrectas), viendo la respuesta enviada, el puntaje y la fecha exacta.",
    action: { label: "Ver Calificaciones", href: "docente_calificaciones.html" },
    followUps: ["doc_estudiantes", "doc_resumen_vivo"],
  },
  doc_resumen_vivo: {
    category: "plataforma",
    roles: ["docente"],
    question: "Resumen de actividad de estudiantes",
    livePrompt: "Dame un resumen del progreso de la plataforma",
    followUps: ["doc_estudiantes", "doc_calificaciones"],
  },

  // --- Administrador ---
  adm_usuarios: {
    category: "guia",
    roles: ["administrador"],
    question: "¿Cómo gestiono usuarios y roles?",
    answer:
      "Desde **Gestionar Usuarios** puedes:\n• Crear cuentas nuevas de **Estudiante**, **Docente** o **Administrador**.\n• Pulsar **Editar** para cambiar nombre, correo, rol, contraseña o activar/desactivar una cuenta.\n• Eliminar cuentas (la plataforma protege tu propia sesión para evitar bloquearte).",
    action: { label: "Ir a Usuarios", href: "admin_gestionar_usuarios.html" },
    followUps: ["adm_contenido", "adm_stats_vivo", "adm_config"],
  },
  adm_contenido: {
    category: "guia",
    roles: ["administrador"],
    question: "¿Cómo publico videos, PDFs o lecturas?",
    answer:
      "Abre **Gestionar Contenido**, selecciona el **curso destino**, elige el tipo (`Lectura`, `Video`, `PDF` o `Enlace externo`), pega la URL y una descripción breve. El recurso aparece inmediatamente dentro de **Ver contenido** del curso.",
    action: { label: "Ir a Contenidos", href: "admin_gestionar_contenido.html" },
    followUps: ["adm_usuarios", "adm_stats_vivo"],
  },
  adm_stats_vivo: {
    category: "guia",
    roles: ["administrador"],
    question: "Ver resumen actual de la plataforma (SQLite)",
    livePrompt: "Dame las estadísticas y resumen actual de la plataforma",
    action: { label: "Abrir Estadísticas", href: "admin_ver_estadisticas.html" },
    followUps: ["adm_tickets", "adm_config"],
  },
  adm_tickets: {
    category: "guia",
    roles: ["administrador"],
    question: "¿Dónde reviso los tickets de soporte?",
    answer:
      "Al final del módulo **Ver Estadísticas y Soporte** tienes la tabla en vivo con todos los tickets enviados desde cualquier página. Puedes cambiar su estado entre **Abierto**, **En proceso** y **Resuelto** directamente desde el selector.",
    action: { label: "Ver Tickets", href: "admin_ver_estadisticas.html" },
    followUps: ["adm_stats_vivo", "adm_config"],
  },
  adm_config: {
    category: "guia",
    roles: ["administrador"],
    question: "¿Qué hace el modo mantenimiento y el reset demo?",
    answer:
      "En **Configuración Plataforma** puedes:\n• Cambiar el **nombre institucional**, el texto de portada y el **tema visual** global.\n• Activar el **Modo Mantenimiento**: bloquea temporalmente el acceso y registro de estudiantes y docentes mientras te permite seguir trabajando como Administrador.\n• Usar **Restaurar datos de demostración** para reiniciar SQLite al estado inicial antes de una presentación.",
    action: { label: "Ir a Configuración", href: "admin_configuracion_plataforma.html" },
    followUps: ["adm_usuarios", "plat_modo_oscuro"],
  },

  // --- Pensamiento Lógico (para TODOS los roles) ---
  log_tabla_verdad: {
    category: "logica",
    roles: ["visitante", "estudiante", "docente", "administrador"],
    question: "Tabla de verdad de (p ∧ q) -> r",
    livePrompt: "(p ∧ q) -> r",
    followUps: ["log_de_morgan", "log_conectores", "log_serie"],
  },
  log_serie: {
    category: "logica",
    roles: ["visitante", "estudiante", "docente", "administrador"],
    question: "Analizar la serie 2, 4, 8, 16",
    livePrompt: "¿Cuál es el siguiente número en la serie 2, 4, 8, 16?",
    followUps: ["log_tabla_verdad", "log_conjuntos", "log_inferencia"],
  },
  log_de_morgan: {
    category: "logica",
    roles: ["visitante", "estudiante", "docente", "administrador"],
    question: "Explícame las leyes de De Morgan",
    livePrompt: "Explícame las leyes de De Morgan",
    followUps: ["log_conectores", "log_tabla_verdad"],
  },
  log_conectores: {
    category: "logica",
    roles: ["visitante", "estudiante", "docente", "administrador"],
    question: "¿Cuáles son los conectores lógicos?",
    livePrompt: "Explícame los conectores lógicos y tablas de verdad",
    followUps: ["log_tabla_verdad", "log_de_morgan"],
  },
  log_conjuntos: {
    category: "logica",
    roles: ["visitante", "estudiante", "docente", "administrador"],
    question: "Guía rápida de Conjuntos y Venn",
    livePrompt: "Explícame operaciones entre conjuntos y diagramas de Venn",
    followUps: ["log_inferencia", "log_serie"],
  },
  log_inferencia: {
    category: "logica",
    roles: ["visitante", "estudiante", "docente", "administrador"],
    question: "Modus Ponens y Modus Tollens",
    livePrompt: "Explícame Modus Ponens y Modus Tollens",
    followUps: ["log_conectores", "log_conjuntos"],
  },

  // --- Plataforma (para TODOS los roles) ---
  plat_modo_oscuro: {
    category: "plataforma",
    roles: ["visitante", "estudiante", "docente", "administrador"],
    question: "¿Cómo activo o desactivo el modo oscuro?",
    answer:
      "Haz clic en el botón **Oscuro / Claro** ubicado en la barra superior de cualquier pantalla. Tu preferencia se guarda automáticamente en el navegador y se sincroniza en todas las pestañas.",
    followUps: ["plat_soporte", "log_tabla_verdad"],
  },
  plat_soporte: {
    category: "plataforma",
    roles: ["visitante", "estudiante", "docente", "administrador"],
    question: "¿Cómo contacto al equipo de soporte?",
    answer:
      "Puedes registrar una solicitud técnica o académica abriendo el formulario de soporte. Tu ticket quedará guardado en SQLite para seguimiento del equipo UNAD UDR Aguachica.",
    action: { label: "Abrir formulario de Soporte", openSupport: true },
    followUps: ["plat_modo_oscuro", "log_tabla_verdad"],
  },
};

function getCurrentRole() {
  const user = getStoredUser();
  return user?.rol || "visitante";
}

function getStorageKey() {
  const user = getStoredUser();
  return `${CHAT_STORAGE_PREFIX}${user ? user.id_usuario : "guest"}`;
}

function getQuestionsFor(role, category) {
  return Object.entries(FAQ_ITEMS)
    .filter(([, item]) => item.roles.includes(role) && item.category === category)
    .map(([id, item]) => ({ id, ...item }));
}

function formatMessageSafe(text) {
  return escapeHtml(text)
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, "<code>$1</code>");
}

function loadHistory() {
  try {
    const raw = sessionStorage.getItem(getStorageKey());
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.slice(-30) : [];
  } catch {
    return [];
  }
}

function saveHistory(messages) {
  try {
    sessionStorage.setItem(getStorageKey(), JSON.stringify(messages.slice(-30)));
  } catch {
    // noop
  }
}

export function initChatbot({ iconSvg, openSupportModal }) {
  if (document.getElementById("chatbotPanel")) return window.__plmChatbot;

  const role = getCurrentRole();
  const user = getStoredUser();
  const pageContext = document.body.dataset.page || document.title;

  let activeCategory = "guia";
  let faqVisible = true;
  let history = loadHistory();

  // Botón flotante moderno en la esquina inferior derecha
  let fab = document.querySelector("[data-open-ai].ai-chat-float-bubble");
  if (!fab) {
    fab = document.createElement("button");
    fab.type = "button";
    fab.className = "ai-chat-float-bubble";
    fab.setAttribute("data-open-ai", "");
    document.body.append(fab);
  }
  fab.className = "chatbot-fab";
  fab.setAttribute("aria-expanded", "false");
  fab.setAttribute("aria-controls", "chatbotPanel");
  fab.setAttribute("aria-label", "Abrir Chatbot de preguntas rápidas y Tutor IA");
  fab.innerHTML = `
    <span class="chatbot-fab-dot" aria-hidden="true"></span>
    ${iconSvg("chat")}
    <span class="chatbot-fab-label">Chatbot</span>
  `;

  // Panel flotante del Chatbot (no bloquea el contenido del módulo)
  const panel = document.createElement("aside");
  panel.id = "chatbotPanel";
  panel.className = "chatbot-panel";
  panel.setAttribute("aria-labelledby", "chatbotTitle");
  panel.hidden = true;

  panel.innerHTML = `
    <div class="chatbot-header">
      <div class="chatbot-header-info">
        <span class="chatbot-avatar" aria-hidden="true">${iconSvg("brain")}</span>
        <div>
          <h2 id="chatbotTitle">Asistente UNAD</h2>
          <span class="chatbot-status">
            <span class="chatbot-status-dot" aria-hidden="true"></span>
            En línea · Modo ${escapeHtml(ROLE_LABELS[role] || "General")}
          </span>
        </div>
      </div>
      <div class="chatbot-header-actions">
        <button type="button" class="chatbot-icon-btn" id="chatbotToggleFaqBtn" title="Mostrar u ocultar preguntas rápidas" aria-expanded="true">FAQ</button>
        <button type="button" class="chatbot-icon-btn" id="chatbotResetBtn" title="Reiniciar conversación" aria-label="Reiniciar conversación">${iconSvg("refresh")}</button>
        <button type="button" class="chatbot-icon-btn" id="chatbotCloseBtn" title="Cerrar chatbot" aria-label="Cerrar chatbot">&times;</button>
      </div>
    </div>

    <div class="chatbot-quick-section" id="chatbotQuickSection">
      <div class="chatbot-cat-tabs" role="tablist" aria-label="Categorías de preguntas rápidas">
        <button type="button" class="chatbot-cat-tab" role="tab" data-cat="guia" aria-selected="true">Mi guía (${escapeHtml(ROLE_LABELS[role])})</button>
        <button type="button" class="chatbot-cat-tab" role="tab" data-cat="logica" aria-selected="false">Pensamiento Lógico</button>
        <button type="button" class="chatbot-cat-tab" role="tab" data-cat="plataforma" aria-selected="false">Plataforma</button>
      </div>
      <div class="chatbot-quick-list" id="chatbotQuickList"></div>
    </div>

    <div class="chatbot-messages" id="chatbotMessages" aria-live="polite"></div>

    <form class="chatbot-composer" id="chatbotForm">
      <input type="text" id="chatbotInput" placeholder="Escribe una pregunta, serie o fórmula lógica..." autocomplete="off" aria-label="Escribe tu mensaje al chatbot">
      <button type="submit" class="btn btn-primary btn-sm" id="chatbotSendBtn" aria-label="Enviar mensaje">${iconSvg("send")}</button>
    </form>
  `;
  document.body.append(panel);

  const quickSection = panel.querySelector("#chatbotQuickSection");
  const quickList = panel.querySelector("#chatbotQuickList");
  const messagesEl = panel.querySelector("#chatbotMessages");
  const form = panel.querySelector("#chatbotForm");
  const input = panel.querySelector("#chatbotInput");
  const sendBtn = panel.querySelector("#chatbotSendBtn");
  const toggleFaqBtn = panel.querySelector("#chatbotToggleFaqBtn");

  function renderQuickQuestions() {
    const items = getQuestionsFor(role, activeCategory);
    quickList.innerHTML = items
      .map(
        (item) =>
          `<button type="button" class="chat-prompt-chip" data-faq-id="${escapeHtml(item.id)}">${escapeHtml(item.question)}</button>`,
      )
      .join("");

    quickList.querySelectorAll("[data-faq-id]").forEach((btn) => {
      btn.addEventListener("click", () => handleFaqClick(btn.dataset.faqId));
    });
  }

  function createWelcomeEntry() {
    const firstName = user ? user.nombre.split(" ")[0] : "";
    const greeting = firstName ? `¡Hola, **${firstName}**!` : "¡Hola!";
    return {
      sender: "assistant",
      text: `${greeting} Soy el **Chatbot Asistente** para el módulo de **${ROLE_LABELS[role]}**.\n\nToca cualquiera de las **preguntas rápidas** de arriba para obtener respuestas inmediatas, o escríbeme libremente (por ejemplo una tabla de verdad como \`(p ∧ q) -> r\` o una serie como \`3, 6, 12, 24\`).`,
      followUps: getQuestionsFor(role, "guia").slice(0, 2).map((q) => q.id),
    };
  }

  function appendMessageNode(entry) {
    const wrapper = document.createElement("div");
    wrapper.className = `chatbot-msg-wrap ${entry.sender}`;

    const bubble = document.createElement("div");
    bubble.className = `chat-bubble ${entry.sender}`;
    if (entry.sender === "assistant") {
      bubble.innerHTML = formatMessageSafe(entry.text);
    } else {
      bubble.textContent = entry.text;
    }
    wrapper.append(bubble);

    // Botón de acción directa si la respuesta incluye acceso a un módulo o soporte
    if (entry.action) {
      const actionBar = document.createElement("div");
      actionBar.className = "chatbot-msg-actions";
      if (entry.action.openSupport) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-outline btn-sm";
        btn.textContent = entry.action.label;
        btn.addEventListener("click", () => openSupportModal());
        actionBar.append(btn);
      } else if (entry.action.href) {
        const link = document.createElement("a");
        link.className = "btn btn-outline btn-sm";
        link.href = entry.action.href;
        link.textContent = entry.action.label;
        actionBar.append(link);
      }
      wrapper.append(actionBar);
    }

    // Chips de preguntas sugeridas de seguimiento
    if (Array.isArray(entry.followUps) && entry.followUps.length > 0) {
      const validFollowUps = entry.followUps
        .map((id) => (FAQ_ITEMS[id] && FAQ_ITEMS[id].roles.includes(role) ? { id, ...FAQ_ITEMS[id] } : null))
        .filter(Boolean);
      if (validFollowUps.length > 0) {
        const followWrap = document.createElement("div");
        followWrap.className = "chatbot-followups";
        validFollowUps.forEach((f) => {
          const chip = document.createElement("button");
          chip.type = "button";
          chip.className = "chatbot-followup-chip";
          chip.textContent = f.question;
          chip.addEventListener("click", () => handleFaqClick(f.id));
          followWrap.append(chip);
        });
        wrapper.append(followWrap);
      }
    }

    messagesEl.append(wrapper);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return wrapper;
  }

  function renderHistory() {
    messagesEl.innerHTML = "";
    if (!history.length) {
      history = [createWelcomeEntry()];
      saveHistory(history);
    }
    history.forEach(appendMessageNode);
  }

  function showTypingIndicator() {
    const node = document.createElement("div");
    node.className = "chatbot-msg-wrap assistant";
    node.innerHTML = `<div class="chat-bubble assistant chatbot-typing" aria-label="Escribiendo respuesta"><span></span><span></span><span></span></div>`;
    messagesEl.append(node);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return node;
  }

  async function askLiveBackend(promptText, extra = {}) {
    sendBtn.disabled = true;
    const typing = showTypingIndicator();
    try {
      const res = await apiFetch("/api/ia/chat", {
        method: "POST",
        skipAuthRedirect: true,
        body: JSON.stringify({ mensaje: promptText, contexto_pagina: pageContext }),
      });
      typing.remove();
      const entry = {
        sender: "assistant",
        text: res.respuesta,
        action: extra.action || null,
        followUps: extra.followUps || [],
      };
      history.push(entry);
      saveHistory(history);
      appendMessageNode(entry);
    } catch (err) {
      typing.remove();
      const entry = {
        sender: "assistant",
        text: `No pude conectar con el servidor en este momento (${err.message}). Puedes intentar de nuevo o usar las preguntas rápidas.`,
      };
      history.push(entry);
      saveHistory(history);
      appendMessageNode(entry);
    } finally {
      sendBtn.disabled = false;
    }
  }

  async function handleFaqClick(faqId) {
    const item = FAQ_ITEMS[faqId];
    if (!item) return;

    const userEntry = { sender: "user", text: item.question };
    history.push(userEntry);
    saveHistory(history);
    appendMessageNode(userEntry);

    if (item.livePrompt) {
      await askLiveBackend(item.livePrompt, {
        action: item.action,
        followUps: item.followUps,
      });
      return;
    }

    const typing = showTypingIndicator();
    await new Promise((r) => setTimeout(r, 220));
    typing.remove();

    const botEntry = {
      sender: "assistant",
      text: item.answer,
      action: item.action || null,
      followUps: item.followUps || [],
    };
    history.push(botEntry);
    saveHistory(history);
    appendMessageNode(botEntry);
  }

  async function sendFreeText(text) {
    const clean = text.trim();
    if (!clean) return;

    const userEntry = { sender: "user", text: clean };
    history.push(userEntry);
    saveHistory(history);
    appendMessageNode(userEntry);

    // Si coincide casi exactamente con una FAQ del rol, responder al instante
    const norm = clean.toLowerCase();
    const matched = Object.entries(FAQ_ITEMS).find(
      ([, item]) => item.roles.includes(role) && item.question.toLowerCase() === norm,
    );
    if (matched && !matched[1].livePrompt) {
      const botEntry = {
        sender: "assistant",
        text: matched[1].answer,
        action: matched[1].action || null,
        followUps: matched[1].followUps || [],
      };
      history.push(botEntry);
      saveHistory(history);
      appendMessageNode(botEntry);
      return;
    }

    await askLiveBackend(clean);
  }

  function openPanel(initialMessage = "") {
    showElementSmooth(panel);
    panel.classList.add("is-open");
    fab.setAttribute("aria-expanded", "true");
    fab.classList.add("is-open");
    messagesEl.scrollTop = messagesEl.scrollHeight;
    if (initialMessage.trim()) {
      sendFreeText(initialMessage);
    } else {
      input.focus();
    }
  }

  function closePanel() {
    panel.classList.remove("is-open");
    fab.setAttribute("aria-expanded", "false");
    fab.classList.remove("is-open");
    hideElementSmooth(panel);
  }

  function togglePanel() {
    if (panel.hidden || panel.hasAttribute("data-closing")) openPanel();
    else closePanel();
  }

  // Eventos de UI del Chatbot
  fab.addEventListener("click", togglePanel);
  panel.querySelector("#chatbotCloseBtn").addEventListener("click", closePanel);

  toggleFaqBtn.addEventListener("click", () => {
    faqVisible = !faqVisible;
    quickSection.hidden = !faqVisible;
    toggleFaqBtn.setAttribute("aria-expanded", String(faqVisible));
  });

  panel.querySelector("#chatbotResetBtn").addEventListener("click", () => {
    history = [createWelcomeEntry()];
    saveHistory(history);
    renderHistory();
  });

  panel.querySelectorAll(".chatbot-cat-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      activeCategory = tab.dataset.cat;
      panel.querySelectorAll(".chatbot-cat-tab").forEach((t) => {
        t.setAttribute("aria-selected", String(t === tab));
      });
      renderQuickQuestions();
    });
  });

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const val = input.value;
    input.value = "";
    sendFreeText(val);
  });

  panel.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closePanel();
      fab.focus();
    }
  });

  renderQuickQuestions();
  renderHistory();

  const api = { open: openPanel, close: closePanel, toggle: togglePanel, send: sendFreeText };
  window.__plmChatbot = api;
  return api;
}
