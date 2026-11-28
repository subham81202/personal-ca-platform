const rotationDelay = 5000;

export function setupFeatureShowcase(root: HTMLElement, _reducedMotion: MediaQueryList) {
  const slides = [...root.querySelectorAll<HTMLElement>(".feature-slide")];
  const dots = [...root.querySelectorAll<HTMLButtonElement>(".feature-dots button")];
  const announcement = root.querySelector<HTMLElement>(".feature-announcement")!;
  const controls = root.querySelector<HTMLElement>(".feature-controls")!;
  const stage = root.querySelector<HTMLElement>(".feature-stage")!;
  let current = 0;
  let timer: number | undefined;

  function schedule() {
    window.clearTimeout(timer);
    if (!document.hidden) {
      timer = window.setTimeout(() => show(current + 1, false, "next"), rotationDelay);
    }
  }

  function show(index: number, manual: boolean, direction?: "next" | "prev") {
    const nextIndex = (index + slides.length) % slides.length;
    if (nextIndex === current && !manual) {
      schedule();
      return;
    }
    const prevIndex = current;
    const dir = direction ?? (nextIndex > prevIndex || (prevIndex === slides.length - 1 && nextIndex === 0) ? "next" : "prev");
    stage.dataset.dir = dir;
    current = nextIndex;
    slides.forEach((slide, i) => {
      slide.toggleAttribute("data-leaving", i === prevIndex && i !== current);
      slide.toggleAttribute("data-active", i === current);
      slide.inert = i !== current;
      if (i === current) dots[i].setAttribute("aria-current", "true");
      else dots[i].removeAttribute("aria-current");
    });
    if (manual) {
      announcement.textContent = `${current + 1} of ${slides.length}. ${slides[current].querySelector("h3")!.textContent}`;
    }
    schedule();
  }

  slides.forEach(slide => { slide.hidden = false; });
  controls.hidden = false;
  dots.forEach((dot, index) => dot.addEventListener("click", () => show(index, true)));
  for (const button of root.querySelectorAll<HTMLButtonElement>("[data-slide-offset]")) {
    button.addEventListener("click", () => {
      const offset = Number(button.dataset.slideOffset);
      show(current + offset, true, offset < 0 ? "prev" : "next");
    });
  }
  document.addEventListener("visibilitychange", schedule);
  schedule();
}
