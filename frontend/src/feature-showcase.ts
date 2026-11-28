const rotationDelay = 6000;

export function setupFeatureShowcase(root: HTMLElement, reducedMotion: MediaQueryList) {
  const slides = [...root.querySelectorAll<HTMLElement>(".feature-slide")];
  const dots = [...root.querySelectorAll<HTMLButtonElement>(".feature-dots button")];
  const rotation = root.querySelector<HTMLButtonElement>(".feature-rotation")!;
  const announcement = root.querySelector<HTMLElement>(".feature-announcement")!;
  const controls = root.querySelector<HTMLElement>(".feature-controls")!;
  const stage = root.querySelector<HTMLElement>(".feature-stage")!;
  let current = 0;
  let playing = !reducedMotion.matches;
  let visible = false;
  let hovered = false;
  let timer: number | undefined;

  function schedule() {
    window.clearTimeout(timer);
    rotation.textContent = playing ? "Pause slides" : "Play slides";
    const focused = document.activeElement;
    if (playing && visible && !hovered && (!root.contains(focused) || focused === rotation) && !document.hidden) {
      timer = window.setTimeout(() => show(current + 1, false), rotationDelay);
    }
  }

  function show(index: number, manual: boolean) {
    if (manual) playing = false;
    current = (index + slides.length) % slides.length;
    slides.forEach((slide, i) => {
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
    button.addEventListener("click", () => show(current + Number(button.dataset.slideOffset), true));
  }
  rotation.addEventListener("click", () => {
    playing = !playing;
    schedule();
  });
  stage.addEventListener("pointerenter", event => {
    if (event.pointerType !== "mouse") return;
    hovered = true;
    schedule();
  });
  stage.addEventListener("pointerleave", () => {
    hovered = false;
    schedule();
  });
  root.addEventListener("focusin", schedule);
  root.addEventListener("focusout", () => queueMicrotask(schedule));
  document.addEventListener("visibilitychange", schedule);
  reducedMotion.addEventListener("change", () => {
    if (reducedMotion.matches) playing = false;
    schedule();
  });
  new IntersectionObserver(([entry]) => {
    visible = entry.intersectionRatio >= .35;
    schedule();
  }, { threshold: .35 }).observe(stage);
  schedule();
}
