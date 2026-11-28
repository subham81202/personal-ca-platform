import { setupFeatureShowcase } from "./feature-showcase";

const examples = {
  review: { tag: "Form 16 · Part B", title: "Salary review", rows: [["Gross salary", "₹15,00,000"], ["Tax deducted", "₹1,10,000"], ["Source", "Page 1"]], status: "Ready for review" },
  compare: { tag: "Tax calculator · Sample inputs", title: "Regime comparison", rows: [["Gross salary", "₹15,00,000"], ["Section 80C input", "₹1,50,000"], ["Regimes compared", "Old and new"]], status: "Test-only rule pack" },
  prepare: { tag: "ITR-1 · Review copy", title: "Return draft", rows: [["Form", "ITR-1"], ["Approval scope", "Draft export"], ["Format", "JSON"]], status: "Awaiting approval" },
};
type Step = keyof typeof examples;
const phone = matchMedia("(max-width: 700px)");
const menuButton = document.querySelector<HTMLButtonElement>(".menu-toggle")!;
const nav = document.querySelector<HTMLElement>("#landing-nav")!;
const preview = document.querySelector<HTMLElement>(".specimen")!;
const previewHome = preview.parentElement!;

function setMenu(open: boolean) {
  menuButton.hidden = !phone.matches;
  menuButton.setAttribute("aria-expanded", String(open));
  nav.hidden = phone.matches && !open;
}
function placePreview() {
  const active = document.querySelector<HTMLDetailsElement>(".steps details[open]");
  if (phone.matches && active) active.append(preview);
  else previewHome.append(preview);
}
function syncLayout() {
  setMenu(false);
  placePreview();
}
menuButton.addEventListener("click", () => setMenu(nav.hidden));
nav.addEventListener("click", event => {
  const link = (event.target as Element).closest<HTMLAnchorElement>("a[href^='#']");
  if (!link || !phone.matches) return;
  setMenu(false);
  document.querySelector<HTMLElement>(link.hash)?.focus({ preventScroll: true });
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && phone.matches && !nav.hidden) {
    setMenu(false);
    menuButton.focus();
  }
});
document.addEventListener("pointerdown", event => {
  if (phone.matches && !nav.hidden && !(event.target as Element).closest(".nav-actions")) setMenu(false);
});
phone.addEventListener("change", syncLayout);
syncLayout();
function showExample(step: Step) {
  const example = examples[step];
  const title = document.querySelector<HTMLElement>("#sample-title")!;
  preview.dataset.step = step;
  title.textContent = example.title;
  document.querySelector("#sample-tag")!.textContent = example.tag;
  document.querySelector("#sample-status")!.textContent = example.status;
  document.querySelector("#sample-lines")!.replaceChildren(...example.rows.map(([name, value]) => {
    const row = document.createElement("div");
    const label = document.createElement("dt");
    const amount = document.createElement("dd");
    label.textContent = name;
    amount.textContent = value;
    row.append(label, amount);
    return row;
  }));
  placePreview();
}
for (const step of document.querySelectorAll<HTMLDetailsElement>(".steps details")) {
  step.addEventListener("toggle", () => { if (step.open) showExample(step.id as Step); });
}
function selectAnchor() {
  const key = location.hash.slice(1);
  if (Object.hasOwn(examples, key)) {
    (document.getElementById(key) as HTMLDetailsElement).open = true;
    showExample(key as Step);
  }
}
selectAnchor();
window.addEventListener("hashchange", selectAnchor);
document.querySelectorAll<HTMLAnchorElement>(".index-row a, .feature-copy a").forEach(link =>
  link.addEventListener("click", () => {
    const detail = document.querySelector<HTMLDetailsElement>(link.hash);
    if (detail) detail.open = true;
  })
);
const film = document.querySelector<HTMLVideoElement>(".art video")!;
const art = document.querySelector<HTMLElement>(".art")!;
const engraving = art.querySelector<HTMLButtonElement>(".engraving")!;
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
setupFeatureShowcase(document.querySelector<HTMLElement>(".feature-showcase")!, reduced);
const previewReveal = new IntersectionObserver(([entry]) => {
  if (!entry.isIntersecting) {
    preview.dataset.fade = "ready";
    return;
  }
  if (entry.intersectionRatio < .08 || preview.dataset.fade === "shown") return;
  preview.dataset.fade = "shown";
  preview.animate(
    [{ opacity: .12 }, { opacity: 1 }],
    { duration: reduced.matches ? 1700 : 2000, easing: "linear" },
  );
}, { threshold: [0, .08] });
previewReveal.observe(preview);

let visible = false;
let paused = false;
let pointerFrame = 0;
let pointerX = 0;
let pointerY = 0;

function resetLight() {
  cancelAnimationFrame(pointerFrame);
  pointerFrame = 0;
  engraving.style.removeProperty("--lean-x");
  engraving.style.removeProperty("--lean-y");
  engraving.style.removeProperty("--light-angle");
  engraving.classList.remove("lit");
  engraving.classList.remove("rupee-hover");
}

engraving.addEventListener("pointermove", event => {
  if (art.dataset.running !== "true" || event.pointerType !== "mouse") return;
  pointerX = event.offsetX;
  pointerY = event.offsetY;
  if (pointerFrame) return;
  pointerFrame = requestAnimationFrame(() => {
    pointerFrame = 0;
    const x = pointerX / engraving.clientWidth - .5;
    const y = pointerY / engraving.clientHeight - .5;
    const overRupee = Math.hypot(x, y * engraving.clientHeight / engraving.clientWidth) < .16;
    engraving.style.setProperty("--lean-x", `${-5 * y}deg`);
    engraving.style.setProperty("--lean-y", `${6 * x}deg`);
    engraving.style.setProperty("--light-angle", `${Math.atan2(y, x)}rad`);
    engraving.classList.add("lit");
    engraving.classList.toggle("rupee-hover", overRupee);
  });
}, { passive: true });
engraving.addEventListener("pointerleave", resetLight);
engraving.addEventListener("pointercancel", resetLight);

function syncFilm() {
  const running = !paused && visible && !document.hidden;
  art.dataset.running = String(running);
  const label = paused ? "Resume artwork motion" : "Pause artwork motion";
  engraving.setAttribute("aria-label", label);
  engraving.title = label;
  if (!running) resetLight();
  if (!running || reduced.matches) {
    film.pause();
    if (reduced.matches) film.classList.remove("playing");
    return;
  }
  if (!film.src) film.src = film.dataset.src!;
  if (!film.ended) void film.play().catch(() => film.classList.remove("playing"));
}
film.addEventListener("playing", () => film.classList.add("playing"));
engraving.disabled = false;
engraving.addEventListener("click", () => {
  paused = !paused;
  syncFilm();
});
new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; syncFilm(); }).observe(art);
document.addEventListener("visibilitychange", syncFilm);
reduced.addEventListener("change", syncFilm);
