import type { PageMotion } from "./page-motion";

const rotationDelay = 5000;

export function setupFeatureShowcase(root: HTMLElement, motion: PageMotion) {
  const slides = [...root.querySelectorAll<HTMLElement>(".feature-slide")];
  const dots = [...root.querySelectorAll<HTMLButtonElement>(".feature-dots button")];
  const announcement = root.querySelector<HTMLElement>(".feature-announcement")!;
  const stage = root.querySelector<HTMLElement>(".feature-stage")!;
  const rotation = root.querySelector<HTMLButtonElement>(".feature-rotation")!;
  let current = 0;
  let timer: number | undefined;
  let paused = false;
  let hovered = false;
  let focused = false;
  let visible = false;
  let explicitPlayback = false;
  let touchStart: { x: number; y: number } | undefined;

  function schedule() {
    window.clearTimeout(timer);
    const readingSlide = slides.some(slide => slide.contains(document.activeElement));
    const interactionPaused = (hovered || focused) && !explicitPlayback;
    if (!paused && !interactionPaused && !readingSlide && visible && !document.hidden && motion.enabled) {
      timer = window.setTimeout(() => show(current + 1, false), rotationDelay);
    }
  }

  function show(index: number, manual = true) {
    current = (index + slides.length) % slides.length;
    slides.forEach((slide, i) => {
      slide.toggleAttribute("data-active", i === current);
      slide.inert = i !== current;
      slide.setAttribute("aria-hidden", String(i !== current));
      if (i === current) dots[i].setAttribute("aria-current", "true");
      else dots[i].removeAttribute("aria-current");
    });
    if (manual) {
      announcement.textContent = `${current + 1} of ${slides.length}. ${slides[current].querySelector("h3")!.textContent}`;
    }
    schedule();
  }

  function selectAnchor() {
    const index = slides.findIndex(slide => `#${slide.id}` === location.hash);
    if (index < 0) return;
    show(index);
    // Hidden-slide anchors need to be activated before scrolling and focus can work.
    slides[index].scrollIntoView({ block: "center", behavior: motion.enabled ? "smooth" : "instant" });
    slides[index].focus({ preventScroll: true });
  }

  slides.forEach(slide => { slide.hidden = false; });
  root.dataset.enhanced = "true";
  root.querySelector<HTMLElement>(".feature-controls")!.hidden = false;
  dots.forEach((dot, index) => dot.addEventListener("click", () => show(index)));
  root.querySelectorAll<HTMLButtonElement>("[data-slide-offset]").forEach(button => {
    button.addEventListener("click", () => show(current + Number(button.dataset.slideOffset)));
  });
  root.addEventListener("keydown", event => {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    // Do not leave focus inside a slide when making that slide inert.
    if (slides.some(slide => slide.contains(document.activeElement))) stage.focus({ preventScroll: true });
    show(current + (event.key === "ArrowLeft" ? -1 : 1));
  });
  stage.addEventListener("touchstart", event => {
    if (event.touches.length !== 1) { touchStart = undefined; return; }
    touchStart = { x: event.touches[0].clientX, y: event.touches[0].clientY };
  }, { passive: true });
  stage.addEventListener("touchend", event => {
    if (!touchStart) return;
    const dx = event.changedTouches[0].clientX - touchStart.x;
    const dy = event.changedTouches[0].clientY - touchStart.y;
    touchStart = undefined;
    if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy) * 1.5) show(current + (dx < 0 ? 1 : -1));
  }, { passive: true });
  stage.addEventListener("touchcancel", () => { touchStart = undefined; }, { passive: true });
  root.addEventListener("mouseenter", () => { hovered = true; explicitPlayback = false; schedule(); });
  root.addEventListener("mouseleave", () => { hovered = false; schedule(); });
  root.addEventListener("focusin", () => { focused = true; explicitPlayback = false; schedule(); });
  root.addEventListener("focusout", event => {
    focused = root.contains(event.relatedTarget as Node | null);
    schedule();
  });
  rotation.addEventListener("click", () => {
    const starting = paused || !motion.enabled;
    paused = !starting;
    explicitPlayback = starting;
    if (starting && !motion.enabled) motion.setEnabled(true);
    syncMotion();
  });
  function syncMotion() {
    const stopped = paused || !motion.enabled;
    rotation.hidden = false;
    rotation.setAttribute("aria-label", stopped ? "Play slides" : "Pause slides");
    rotation.textContent = stopped ? "▷" : "Ⅱ";
    schedule();
  }
  new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; schedule(); }, { threshold: .25 }).observe(stage);
  document.addEventListener("visibilitychange", schedule);
  motion.subscribe(syncMotion);
  window.addEventListener("hashchange", selectAnchor);
  document.querySelectorAll<HTMLAnchorElement>(".index-row a").forEach(link => {
    link.addEventListener("click", () => {
      const index = slides.findIndex(slide => `#${slide.id}` === link.hash);
      if (index >= 0) show(index);
      if (location.hash === link.hash) selectAnchor();
    });
  });
  show(0, false);
  syncMotion();
  selectAnchor();
}
