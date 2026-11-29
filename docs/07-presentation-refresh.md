# Personal CA presentation refresh

## Automatic motion follow-up

The latest request supersedes the opt-in controls below: all landing animations now start automatically, with no page, artwork or carousel play/pause buttons. Carousel rotation is three seconds. The saved motion setting and system preference no longer gate landing motion. Hover and keyboard focus still suspend carousel rotation; artwork and rotation suspend when offscreen or the tab is hidden. Arrows, dots and swipe navigation remain available. Active slides become focusable immediately while opacity and position animate.

The previous motion controller was removed. Presentation coverage now checks automatic video/rim motion and text reveals, three-second rotation in both system motion modes, and that a previously saved disabled preference cannot stop playback. Docker localhost was checked separately to confirm the current scripts and removed controls are served.

## Motion controls follow-up

Reduced-motion mode previously disabled the artwork, carousel autoplay and text reveals while also hiding the play buttons. The page now respects that system preference by default, exposes an **Enable animations** action below the hero copy, and remembers an explicit choice in localStorage (`personal-ca-motion`). Both individual play controls remain available; pressing either can opt into page motion. No system setting needs to change.

The medallion retains its entrance video, continuous rotating rim and pointer lighting, with a restored centre-hover ripple. Hero text enters in a staggered fade; section headings, workflow steps and privacy points fade up on arrival. Slides advance every five seconds while visible, pausing on hover/focus unless the visitor explicitly presses Play. Focus inside a slide always suspends rotation. Reduced motion, offscreen artwork and hidden-tab suspension remain supported.

Validation: production build passed; all 19 presentation tests passed in headless Edge. Added checks verify actual video progress and rim movement, scroll-reveal keyframes, persistent motion choices, and autoplay while its Play button retains focus. Screenshots were refreshed at 360, 768, 1280 and 1920px with no horizontal overflow. No dependencies, routes or tax logic changed. This follow-up adds `frontend/src/page-motion.ts` and updates the landing markup, scripts, CSS, presentation tests and this report.

## Hero follow-up

At the user's request, the original rupee medallion replaces the tax-summary hero mock. The original WebP/MP4 assets, rotating rim and pointer lighting are restored in the right-hand hero position (below the copy on mobile). The separate icon-only pause button remains. Motion pauses offscreen and in hidden tabs; reduced motion shows the static poster without loading the video. All other sections and workspace improvements are retained. Production build and all 16 presentation tests pass after this change, with screenshots regenerated at all four widths.

The refresh measurements and implementation notes below describe the earlier tax-summary hero version. In particular, its Lighthouse scores and statement about no hero media loading are historical, not measurements of the restored medallion.

GATE: FAIL 69 (design-taste first round). This template gate is not treated as the acceptance gate for this existing app: it rejects several explicit requirements, including sample labels, a carousel, scroll reveals, compact section heights and the closing CTA band. Its two genuine AA contrast findings (step numbers and salary decimal text) were corrected. The final independent axe scan reports no WCAG A/AA violations on the landing page. See the saved gate findings for the exact original checks; no skill files or checker results were modified, and no waivers were added.

## Scope and review steps

1. Landing and shared design primitives: product summary hero; richer Form 16, regime comparison and return-draft previews; native TypeScript interaction; workflow, privacy, FAQ, sample download, closing CTA and contact footer.
2. Workspace presentation: shared palette, serif page titles, radii, softer shadows and chips; one due-date verification note above the reminders; readable dates and keyboard-scrollable table on mobile.
3. Verification and handoff: presentation-only Playwright configuration, updated interaction coverage, PDF generator and this report.

The existing Vite multipage structure, React workspace, routes, API calls, backend and tax engine remain unchanged. No application dependency was added. Animations use CSS, IntersectionObserver and Web Animations. Georgia and the existing system sans stack are shared across both entry points; removing the workspace's remote font request avoids font-swap layout shifts.

## Copy and claims

- This remains a synthetic-data development demo. No unsupported private-data, certification, encryption, current-law approval or no-sign-up claims were added.
- The repo's period is TY 2026–27, not AY 2026–27. Its rule pack is `0.1.0-test`, `test-only`, with `ca_reviewed: false`. The page deliberately does not promise AY 2026–27 readiness.
- The former all-in-memory claim was corrected: document bytes are kept in server memory, while tax cases, calculation snapshots, drafts, approvals and related workflow records persist in PostgreSQL. Closing the browser does not delete them. Confirm the deployed storage/retention configuration before a public launch.
- Income scope copy follows the implemented input schema and escalation flags, rather than promising every planned income category from the scope document.
- The hero and comparison show the existing engine's output for a resident individual under 60: salary INR 1,500,000; savings interest INR 12,400; 80C INR 150,000; 80D INR 25,000; TDS INR 110,000; other inputs default to zero. Old liability INR 203,548.80; new liability INR 99,434.40; difference INR 104,114.40; new-regime refund INR 10,565.60. These are labelled illustrations under test rules, not verified filing advice.
- Contact links to `s6260887@gmail.com`, supplied by the user. The privacy link opens the factual data-handling section; it is not a substitute for a production privacy policy.
- Both sample downloads use the original synthetic fixture. The PDF is explicitly marked as a demo fixture, not an official tax certificate.

## Verification

- `npm run build`: passed (TypeScript and Vite production build).
- `PLAYWRIGHT_CHANNEL=msedge npm run test:presentation`: 16 passed. On PowerShell, set `$env:PLAYWRIGHT_CHANNEL='msedge'` first; omit this variable where Playwright Chromium is installed.
- Landing and workspace layouts checked at 360, 768, 1280 and 1920px; no page-level horizontal overflow. The reminder table scrolls within its own keyboard-focusable container.
- Carousel: arrows, dots, keyboard, horizontal touch events, vertical gesture preservation, deep links, inactive-slide focus exclusion, autoplay pause on hover/focus/manual pause and reduced motion.
- FAQ: native keyboard operation, animated height transitions and immediate reduced-motion behavior. Multiple items may remain open, preserving the previous behavior.
- Navigation: skip link, mobile disclosure/Escape, section focus, active anchor and workspace entry.
- Motion: artwork pause, offscreen pause, reduced-motion suppression, no-JavaScript readable slides/FAQ.
- axe: zero WCAG A/AA violations across all three slides and an open FAQ at all four widths (16 scans). This automated result complements the keyboard and visual checks; it does not claim a formal accessibility certification.
- Workspace axe: zero WCAG A/AA violations on the returns view at 360 and 1280px, using synthetic API fixtures.
- PDF: both pages rendered and visually reviewed. The real document extractor returns exactly the same eight field values and page numbers for PDF and TXT.
- `git diff --check`: passed.

Lighthouse on the original commit `724eaa4` and refreshed production builds, local headless Edge; scores can vary by host load:

| Profile | Performance before → after | Accessibility before → after | Final CLS |
| --- | --- | --- | --- |
| Mobile | 99 → 100 | 96 → 100 | 0 |
| Desktop | 90 → 99 | 96 → 100 | 0 |

The final landing JavaScript is 5.70 kB (2.24 kB gzip), essentially unchanged from the original 5.33 kB (2.23 kB gzip). The landing no longer loads the medallion image/video. QA-only Lighthouse and axe packages live in the ignored `frontend/artifacts/qa-tools` directory, not the application's dependency graph.

The workspace screenshot tests use explicit synthetic API responses. The full database-backed business-flow suite was not rerun because this change does not alter routes, API behavior or calculation logic. Real mobile Safari and Android devices were not available; touch behavior was exercised in headless Edge.

## Files

Changed:

- `.gitignore` — ignore review artifacts; allow the specific synthetic PDF.
- `frontend/index.html` — page sections, previews and truthful copy.
- `frontend/src/styles/landing.css` — responsive layout and presentation.
- `frontend/src/landing.ts` — nav, FAQ, reveals and artwork control.
- `frontend/src/feature-showcase.ts` — accessible carousel controls and motion policy.
- `frontend/src/styles/theme.css` — shared workspace styling and reminder table.
- `frontend/src/features/returns/ReturnsWorkspace.tsx` — consolidated note and accessible scroll region.
- `frontend/workspace/index.html` — remove remote font loading.
- `frontend/package.json` — presentation test command only.
- `frontend/vite.config.ts` — exclude generated QA folders and locked browser profiles from the development watcher.
- `frontend/e2e/landing.spec.ts` — interaction/responsive tests for the revised design.

Added:

- `.gitattributes` — preserve the PDF as binary on Windows checkouts.
- `frontend/src/styles/tokens.css` — shared brand, typography, spacing, radii and shadows.
- `frontend/public/media/sample-form-16.pdf` — two-page synthetic fixture.
- `frontend/scripts/build-sample-pdf.py` — deterministic generator from the existing TXT.
- `frontend/playwright.presentation.config.ts` — frontend-only test setup.
- `frontend/e2e/presentation.spec.ts` — workspace layout and reminder checks.
- `docs/07-presentation-refresh.md` — this handoff.

## Local review artifacts

Generated files are intentionally excluded from Git under `frontend/artifacts/design-review/`:

- `landing-{360,768,1280,1920}.png`: full landing pages.
- `hero-{360,768,1280,1920}.png`: first-viewport captures.
- `workspace-{360,768,1280,1920}.png`: workspace with synthetic API fixtures.
- `feature-show-*-{360,1280}.png`: each carousel state.
- `sample-form-16-{1,2}.png`: PDF page renders.
- `accessibility.json`, `workspace-accessibility.json`: axe results.
- `lighthouse-{before,after}-{mobile,desktop}.json`, `lighthouse-summary.json`: measurements.
- `design-gate-findings.json`: the unedited first-round template findings.

Design direction: existing forest green and pale lime, Georgia italic display, system sans UI; product HTML rather than stock imagery. Voice: calm, specific and factual, preserving the user's headline. There are no stock assets, fabricated proof points or placeholder contact details. The design gate's sample-label, one-screen-section, visual-recognition, card-layout, copy/style and geometry rules are recorded rather than forcing this app into the skill's template. All measured text colors pass the requested AA target in the final axe scans; the gate's stricter 7:1 body-copy preference is not an AA requirement.
