export interface PageMotion {
  readonly enabled: boolean;
  setEnabled(enabled: boolean): void;
  subscribe(listener: () => void): void;
}

// Respect the system by default; an explicit page choice takes precedence.
export function setupPageMotion(): PageMotion {
  const system = matchMedia("(prefers-reduced-motion: reduce)");
  const key = "personal-ca-motion";
  let preference: string | null = null;
  try { preference = localStorage.getItem(key); } catch { /* Storage can be disabled. */ }
  const listeners = new Set<() => void>();
  const button = document.querySelector<HTMLButtonElement>(".page-motion-toggle")!;
  const status = document.querySelector<HTMLElement>(".page-motion-status")!;
  const motion: PageMotion = {
    get enabled() { return preference === "full" || (preference !== "reduced" && !system.matches); },
    setEnabled(enabled) {
      preference = enabled ? "full" : "reduced";
      try { localStorage.setItem(key, preference); } catch { /* Keep the choice for this visit. */ }
      sync();
    },
    subscribe(listener) { listeners.add(listener); },
  };
  function sync() {
    document.documentElement.dataset.motion = motion.enabled ? "full" : "reduced";
    button.hidden = false;
    button.textContent = motion.enabled ? "Pause animations" : "Enable animations";
    button.setAttribute("aria-pressed", String(motion.enabled));
    status.textContent = !motion.enabled && preference === null && system.matches ? "System motion preference: reduced" : "";
    listeners.forEach(listener => listener());
  }
  button.addEventListener("click", () => motion.setEnabled(!motion.enabled));
  system.addEventListener("change", sync);
  sync();
  return motion;
}
