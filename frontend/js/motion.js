/**
 * Motor de micro-interacciones modernas (60 fps, compositor + prefers-reduced-motion):
 * - Fondo aurora ambiental suave
 * - Spotlight direccional al cursor en tarjetas (estilo Linear/Stripe)
 * - Count-up fluido de métricas KPI
 * - Celebración sutil de partículas al acertar ejercicios
 * - Helpers de entrada/salida discreta (allow-discrete + fallback data-closing)
 */

const REDUCED_MOTION_MQ = window.matchMedia("(prefers-reduced-motion: reduce)");

export function prefersReducedMotion() {
  return REDUCED_MOTION_MQ.matches;
}

let _supportsDisplayTransition;
export function canTransitionDisplay() {
  if (_supportsDisplayTransition !== undefined) return _supportsDisplayTransition;
  if (!window.CSS?.supports?.("transition-behavior", "allow-discrete") || !document.body) {
    return false;
  }
  const probe = document.createElement("div");
  probe.style.cssText = "transition: display 1s allow-discrete !important; display: block;";
  document.body.appendChild(probe);
  getComputedStyle(probe).display;
  probe.style.display = "none";
  _supportsDisplayTransition = getComputedStyle(probe).display === "block";
  probe.remove();
  return _supportsDisplayTransition;
}

export function showElementSmooth(el) {
  if (!el) return;
  el.removeAttribute("data-closing");
  el.hidden = false;
}

export async function hideElementSmooth(el) {
  if (!el || el.hidden) return;
  if (canTransitionDisplay()) {
    el.hidden = true;
  } else {
    el.setAttribute("data-closing", "");
  }

  const animations = el.getAnimations ? el.getAnimations() : [];
  if (animations.length > 0) {
    await Promise.race([
      Promise.allSettled(animations.map((a) => a.finished)),
      new Promise((r) => setTimeout(r, 450)),
    ]);
  }

  if (el.hasAttribute("data-closing")) {
    el.removeAttribute("data-closing");
    el.hidden = true;
  }
}

export async function removeElementSmooth(el) {
  if (!el || !el.isConnected) return;
  await hideElementSmooth(el);
  el.remove();
}

/**
 * Inyecta la capa decorativa de orbes aurora detrás del contenido.
 */
function mountAuroraBackdrop() {
  if (document.getElementById("auroraBackdrop")) return;
  const layer = document.createElement("div");
  layer.id = "auroraBackdrop";
  layer.className = "aurora-backdrop";
  layer.setAttribute("aria-hidden", "true");
  layer.innerHTML = `
    <span class="aurora-orb orb-1"></span>
    <span class="aurora-orb orb-2"></span>
    <span class="aurora-orb orb-3"></span>
    <span class="aurora-grid"></span>
  `;
  document.body.prepend(layer);
}

/**
 * Spotlight interactivo: actualiza --mx y --my al mover el puntero sobre tarjetas.
 */
const SPOTLIGHT_SELECTOR =
  ".kpi-card, .dashboard-tile, .course-card, .hero-panel, .auth-card, .achievement-card, .chart-card";

function initCardSpotlight() {
  if (document.documentElement.dataset.spotlightBound === "1") return;
  document.documentElement.dataset.spotlightBound = "1";

  let activeCard = null;
  document.addEventListener(
    "pointermove",
    (e) => {
      if (prefersReducedMotion() || e.pointerType === "touch") return;
      const card = e.target.closest?.(SPOTLIGHT_SELECTOR);
      if (activeCard && activeCard !== card) {
        activeCard.style.removeProperty("--mx");
        activeCard.style.removeProperty("--my");
      }
      activeCard = card || null;
      if (!card) return;
      const rect = card.getBoundingClientRect();
      card.style.setProperty("--mx", `${Math.round(e.clientX - rect.left)}px`);
      card.style.setProperty("--my", `${Math.round(e.clientY - rect.top)}px`);
    },
    { passive: true },
  );
}

/**
 * Anima suavemente el conteo numérico de tarjetas .kpi-value recién renderizadas.
 */
function animateKpiValue(el) {
  if (prefersReducedMotion() || el.dataset.counted === "1") return;
  const text = (el.textContent || "").trim();
  // Solo anima valores simples como "75%", "120 pts", "4" (no fracciones tipo "4 / 14")
  const match = text.match(/^(\d+(?:\.\d+)?)\s*(%|pts)?$/i);
  if (!match) return;
  el.dataset.counted = "1";

  const target = parseFloat(match[1]);
  const suffix = match[2] ? (match[2] === "%" ? "%" : ` ${match[2]}`) : "";
  const decimals = match[1].includes(".") ? match[1].split(".")[1].length : 0;
  if (target === 0) return;

  const duration = 620;
  const start = performance.now();
  const easeOutExpo = (t) => (t === 1 ? 1 : 1 - Math.pow(2, -10 * t));

  function tick(now) {
    const progress = Math.min(1, (now - start) / duration);
    const current = target * easeOutExpo(progress);
    el.textContent = `${decimals ? current.toFixed(decimals) : Math.round(current)}${suffix}`;
    if (progress < 1) {
      requestAnimationFrame(tick);
    } else {
      el.textContent = text;
    }
  }
  requestAnimationFrame(tick);
}

function initKpiCounterObserver() {
  if (document.documentElement.dataset.kpiObserverBound === "1") return;
  document.documentElement.dataset.kpiObserverBound = "1";

  const scan = (root) => {
    if (!(root instanceof Element || root instanceof Document)) return;
    if (root instanceof Element && root.matches(".kpi-value")) animateKpiValue(root);
    root.querySelectorAll?.(".kpi-value").forEach(animateKpiValue);
  };

  scan(document);

  const observer = new MutationObserver((mutations) => {
    for (const m of mutations) {
      for (const node of m.addedNodes) {
        if (node.nodeType === 1) scan(node);
      }
    }
  });
  observer.observe(document.body, { childList: true, subtree: true });
}

/**
 * Celebración elegante y ligera con partículas Web Animations API al acertar un ejercicio.
 */
export function celebrateSuccess(originEl = null) {
  if (prefersReducedMotion()) return;
  const colors = ["#6366f1", "#06b6d4", "#10b981", "#f59e0b", "#a855f7", "#ec4899"];
  const rect = originEl?.getBoundingClientRect?.();
  const cx = rect ? rect.left + rect.width / 2 : window.innerWidth / 2;
  const cy = rect ? rect.top + rect.height / 2 : window.innerHeight * 0.45;

  const container = document.createElement("div");
  container.className = "confetti-burst";
  container.setAttribute("aria-hidden", "true");
  document.body.append(container);

  const count = 22;
  for (let i = 0; i < count; i++) {
    const dot = document.createElement("span");
    dot.className = "confetti-particle";
    const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.45;
    const distance = 65 + Math.random() * 95;
    const dx = Math.cos(angle) * distance;
    const dy = Math.sin(angle) * distance - 28;
    const rot = (Math.random() - 0.5) * 420;
    const size = 6 + Math.random() * 5;

    dot.style.left = `${cx}px`;
    dot.style.top = `${cy}px`;
    dot.style.width = `${size}px`;
    dot.style.height = `${size * (Math.random() > 0.5 ? 1 : 0.6)}px`;
    dot.style.backgroundColor = colors[i % colors.length];
    container.append(dot);

    dot.animate(
      [
        { transform: "translate(-50%, -50%) scale(0.4) rotate(0deg)", opacity: 1 },
        { transform: `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px)) scale(1.05) rotate(${rot}deg)`, opacity: 1, offset: 0.65 },
        { transform: `translate(calc(-50% + ${dx * 1.15}px), calc(-50% + ${dy + 55}px)) scale(0.3) rotate(${rot * 1.3}deg)`, opacity: 0 },
      ],
      {
        duration: 780 + Math.random() * 320,
        easing: "cubic-bezier(0.16, 1, 0.3, 1)",
        fill: "forwards",
      },
    );
  }

  setTimeout(() => container.remove(), 1200);
}

export function initMotionEnhancements() {
  mountAuroraBackdrop();
  initCardSpotlight();
  initKpiCounterObserver();
}
