import { setupFeatureShowcase } from "./feature-showcase";
const phone = matchMedia("(max-width: 700px)");
const menu = document.querySelector<HTMLButtonElement>(".menu-toggle")!;
const nav = document.querySelector<HTMLElement>("#landing-nav")!;
const mast = document.querySelector<HTMLElement>(".mast")!;

function setMenu(open: boolean) {
  menu.hidden = !phone.matches;
  menu.setAttribute("aria-expanded", String(open));
  nav.hidden = phone.matches && !open;
}
menu.addEventListener("click", () => setMenu(nav.hidden));
phone.addEventListener("change", () => setMenu(false));
nav.addEventListener("click", event => {
  const link = (event.target as Element).closest<HTMLAnchorElement>("a[href^='#']");
  if (!link) return;
  setMenu(false);
  document.querySelector<HTMLElement>(link.hash)?.focus({ preventScroll: true });
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && phone.matches && !nav.hidden) {
    setMenu(false);
    menu.focus();
  }
});
document.addEventListener("pointerdown", event => {
  if (phone.matches && !nav.hidden && !(event.target as Element).closest(".nav-actions")) setMenu(false);
});
// This is a navigation disclosure, not a modal: tabbing out closes it without trapping focus.
mast.addEventListener("focusout", event => {
  if (!mast.contains(event.relatedTarget as Node | null)) setMenu(false);
});
setMenu(false);

const sections = [...document.querySelectorAll<HTMLElement>("main > section[id]")];
const navLinks = [...nav.querySelectorAll<HTMLAnchorElement>("a")];
let scrollFrame = 0;
function updateNavigation() {
  scrollFrame = 0;
  mast.toggleAttribute("data-scrolled", scrollY > 20);
  const active = sections.filter(section => section.getBoundingClientRect().top <= 160).at(-1)?.id;
  navLinks.forEach(link => {
    if (link.hash === `#${active}`) link.setAttribute("aria-current", "location");
    else link.removeAttribute("aria-current");
  });
}
addEventListener("scroll", () => {
  if (!scrollFrame) scrollFrame = requestAnimationFrame(updateNavigation);
}, { passive: true });
addEventListener("resize", updateNavigation);
updateNavigation();
setupFeatureShowcase(document.querySelector<HTMLElement>(".feature-showcase")!);

const art = document.querySelector<HTMLElement>(".product-art")!;
const engraving = art.querySelector<HTMLElement>(".engraving")!;
const film = art.querySelector<HTMLVideoElement>("video")!;
let artVisible = false;
let pointerFrame = 0;
let pointerX = 0;
let pointerY = 0;
function resetLight() {
  cancelAnimationFrame(pointerFrame);
  pointerFrame = 0;
  engraving.style.removeProperty("--lean-x");
  engraving.style.removeProperty("--lean-y");
  engraving.style.removeProperty("--light-angle");
  engraving.classList.remove("lit", "rupee-hover");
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
    engraving.style.setProperty("--lean-x", `${-5 * y}deg`);
    engraving.style.setProperty("--lean-y", `${6 * x}deg`);
    engraving.style.setProperty("--light-angle", `${Math.atan2(y, x)}rad`);
    engraving.classList.add("lit");
    engraving.classList.toggle("rupee-hover", Math.hypot(x, y * engraving.clientHeight / engraving.clientWidth) < .16);
  });
}, { passive: true });
engraving.addEventListener("pointerleave", resetLight);
engraving.addEventListener("pointercancel", resetLight);
function syncArtwork() {
  const running = artVisible && !document.hidden;
  art.dataset.running = String(running);
  if (!running) {
    resetLight();
    film.pause();
    return;
  }
  if (!film.src) film.src = film.dataset.src!;
  if (!film.ended) void film.play().catch(() => film.classList.remove("playing"));
}
film.addEventListener("playing", () => {
  if (art.dataset.running === "true") film.classList.add("playing");
  else film.pause();
});
new IntersectionObserver(([entry]) => { artVisible = entry.isIntersecting; syncArtwork(); }).observe(art);
document.addEventListener("visibilitychange", syncArtwork);
syncArtwork();

// Native details remain functional without JS. WAAPI adds interruption-safe height transitions.
const accordionAnimations = new Map<HTMLDetailsElement, Animation>();
const accordionTargets = new Map<HTMLDetailsElement, boolean>();
for (const detail of document.querySelectorAll<HTMLDetailsElement>(".answers details")) {
  const summary = detail.querySelector<HTMLElement>("summary")!;
  summary.addEventListener("click", event => {
    event.preventDefault();
    const open = !(accordionTargets.get(detail) ?? detail.open);
    const fromHeight = detail.getBoundingClientRect().height;
    accordionAnimations.get(detail)?.cancel();
    accordionTargets.set(detail, open);
    detail.open = true;
    const toHeight = open ? detail.getBoundingClientRect().height : summary.getBoundingClientRect().height + 1;
    const animation = detail.animate([
      { height: `${fromHeight}px`, overflow: "hidden" },
      { height: `${toHeight}px`, overflow: "hidden" },
    ], { duration: 280, easing: "cubic-bezier(.22, 1, .36, 1)" });
    accordionAnimations.set(detail, animation);
    animation.onfinish = () => {
      detail.open = open;
      accordionAnimations.delete(detail);
      accordionTargets.delete(detail);
    };
  });
}

// Animate on arrival without leaving content hidden before JavaScript or on fast scroll.
const revealed = new WeakSet<Element>();
const revealElements = [...document.querySelectorAll("[data-reveal], .workflow-steps > li, .privacy-points > li")];
function reveal(element: Element) {
  if (revealed.has(element)) return;
  revealed.add(element);
  element.animate([
    { opacity: 0, transform: "translateY(14px)" },
    { opacity: 1, transform: "translateY(0)" },
  ], { duration: 600, easing: "cubic-bezier(.22, 1, .36, 1)" });
}
const observer = new IntersectionObserver(entries => {
  entries.forEach(entry => {
    if (!entry.isIntersecting) return;
    reveal(entry.target);
    observer.unobserve(entry.target);
  });
}, { threshold: .15 });
revealElements.forEach(element => observer.observe(element));
