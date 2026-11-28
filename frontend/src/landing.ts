import { setupFeatureShowcase } from "./feature-showcase";

const reduced = matchMedia("(prefers-reduced-motion: reduce)");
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
setupFeatureShowcase(document.querySelector<HTMLElement>(".feature-showcase")!, reduced);

const art = document.querySelector<HTMLElement>(".product-art")!;
const motionButton = document.querySelector<HTMLButtonElement>(".motion-toggle")!;
let artVisible = true;
let artPaused = false;
function syncArtwork() {
  motionButton.hidden = reduced.matches;
  art.toggleAttribute("data-paused", artPaused || reduced.matches || !artVisible || document.hidden);
  motionButton.setAttribute("aria-label", artPaused ? "Resume artwork motion" : "Pause artwork motion");
  motionButton.setAttribute("aria-pressed", String(artPaused));
  motionButton.firstElementChild!.textContent = artPaused ? "▷" : "Ⅱ";
}
motionButton.addEventListener("click", () => { artPaused = !artPaused; syncArtwork(); });
new IntersectionObserver(([entry]) => { artVisible = entry.isIntersecting; syncArtwork(); }).observe(art);
document.addEventListener("visibilitychange", syncArtwork);
reduced.addEventListener("change", syncArtwork);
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
    if (reduced.matches) { detail.open = open; accordionTargets.delete(detail); return; }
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

// Animate only as content enters; nothing is hidden before JavaScript or left invisible on fast scroll.
const reveals = new Set<Animation>();
const observer = new IntersectionObserver(entries => {
  entries.forEach(entry => {
    if (!entry.isIntersecting) return;
    observer.unobserve(entry.target);
    if (reduced.matches) return;
    const animation = entry.target.animate([
      { opacity: .3, transform: "translateY(12px)" },
      { opacity: 1, transform: "translateY(0)" },
    ], { duration: 550, easing: "cubic-bezier(.22, 1, .36, 1)" });
    reveals.add(animation);
    animation.onfinish = () => reveals.delete(animation);
  });
}, { threshold: .12 });
document.querySelectorAll("[data-reveal]").forEach(element => observer.observe(element));
reduced.addEventListener("change", () => {
  if (!reduced.matches) return;
  reveals.forEach(animation => animation.cancel());
  reveals.clear();
  accordionAnimations.forEach((animation, detail) => {
    animation.cancel();
    detail.open = accordionTargets.get(detail) ?? detail.open;
  });
  accordionAnimations.clear();
  accordionTargets.clear();
});
