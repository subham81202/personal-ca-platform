import { expect, test } from "@playwright/test";

test("feature slides rotate in view and manual navigation pauses them", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto("/");
  const showcase = page.getByRole("region", { name: "Inside Personal CA" });
  await showcase.locator(".feature-stage").scrollIntoViewIfNeeded();
  const first = showcase.getByRole("button", { name: "Show Form 16 review" });
  const second = showcase.getByRole("button", { name: "Show regime comparison" });
  await expect(first).toHaveAttribute("aria-current", "true");
  await expect(second).toHaveAttribute("aria-current", "true", { timeout: 10000 });
  const next = showcase.getByRole("button", { name: "Next feature" });
  await next.press("Enter");
  await expect(showcase.getByRole("heading", { name: "Review your ITR-1 draft" })).toBeVisible();
  await expect(showcase.getByRole("button", { name: "Play slides" })).toBeVisible();
  await expect(showcase.getByRole("heading", { name: "Compare tax regimes" })).toHaveCount(0);
  await showcase.getByRole("link", { name: "Explore return drafts" }).click();
  await expect(page.locator("#prepare")).toHaveAttribute("open", "");
});

test("feature slides start paused with reduced motion and work by touch", async ({ browser }) => {
  const page = await browser.newPage({ viewport: { width: 320, height: 740 }, hasTouch: true, reducedMotion: "reduce" });
  try {
    await page.goto(new URL("/", test.info().project.use.baseURL).href);
    const showcase = page.getByRole("region", { name: "Inside Personal CA" });
    await expect(showcase.getByRole("button", { name: "Play slides" })).toBeVisible();
    await showcase.getByRole("button", { name: "Show regime comparison" }).tap();
    await expect(showcase.getByRole("heading", { name: "Compare tax regimes" })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  } finally {
    await page.close();
  }
});

test("workflow preview fades on scroll and FAQ answers fade on every open", async ({ page }) => {
  await page.setViewportSize({ width: 619, height: 581 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  const preview = page.locator("#review .specimen");
  for (let pass = 0; pass < 2; pass++) {
    await expect(preview).toHaveAttribute("data-fade", "ready");
    await preview.evaluate(el => el.scrollIntoView({ behavior: "instant", block: "center" }));
    await expect.poll(() => preview.evaluate(el => el.getAnimations().length)).toBe(1);
    expect(await preview.evaluate(el => el.getAnimations()[0]?.effect?.getTiming().duration)).toBe(1700);
    await expect(preview).toHaveCSS("opacity", "1");
    await page.evaluate(() => window.scrollTo(0, 0));
  }

  const question = page.getByText("Who is the workspace for?", { exact: true });
  const answer = page.locator(".answers details").first().locator("p");
  await question.click();
  await expect(answer).toHaveCSS("animation-name", "answer-fade");
  await expect(answer).toHaveCSS("animation-duration", "1.3s");
  await question.click();
  await expect(answer).toBeHidden();
  await question.press("Enter");
  await expect(answer).toHaveCSS("animation-name", "answer-fade");
  await expect(answer).toHaveCSS("opacity", "1");
});

test("engraving responds to the pointer, pauses offscreen and can be paused directly", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto("/");
  const engraving = page.locator(".engraving");
  const rim = page.locator(".etched-orbit");
  await expect(rim).toHaveCSS("animation-play-state", "running");
  const initialRotation = await rim.evaluate(el => getComputedStyle(el).transform);
  await expect.poll(() => rim.evaluate(el => getComputedStyle(el).transform)).not.toBe(initialRotation);
  await engraving.hover({ position: { x: 75, y: 80 } });
  await expect(engraving).toHaveClass(/lit/);
  await expect(page.locator(".foil-light")).toHaveCSS("opacity", "1");
  await expect(engraving).not.toHaveClass(/rupee-hover/);
  await engraving.hover();
  await expect(engraving).toHaveClass(/rupee-hover/);
  await expect(page.locator(".rupee-halo")).toHaveCSS("opacity", "1");
  const pause = page.getByRole("button", { name: "Pause artwork motion" });
  await pause.focus();
  await page.keyboard.press("Space");
  await expect(rim).toHaveCSS("animation-play-state", "paused");
  await expect(engraving).not.toHaveClass(/lit/);
  await page.getByRole("button", { name: "Resume artwork motion" }).click();
  await expect(rim).toHaveCSS("animation-play-state", "running");
  await page.locator("#questions").scrollIntoViewIfNeeded();
  await expect(rim).toHaveCSS("animation-play-state", "paused");
  await engraving.scrollIntoViewIfNeeded();
  await expect(rim).toHaveCSS("animation-play-state", "running");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.reload();
  await expect(rim).toHaveCSS("animation-play-state", "running");
  await expect(rim).toHaveCSS("animation-duration", "18s");
  await expect(page.locator("video")).toBeHidden();
  await pause.click();
  await expect(rim).toHaveCSS("animation-play-state", "paused");
});

test.describe("touch motion", () => {
  test.use({ hasTouch: true, viewport: { width: 390, height: 844 } });
  test("touch controls suspend motion and workflow figures stay readable", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Pause artwork motion" }).tap();
    await expect(page.locator(".etched-orbit")).toHaveCSS("animation-play-state", "paused");
    await page.getByRole("button", { name: "Resume artwork motion" }).tap();
    await page.getByRole("link", { name: "Regime comparison", exact: true }).tap();
    await expect(page.locator("#compare .specimen")).toHaveAttribute("data-step", "compare");
    await expect(page.locator("#sample-lines")).toContainText("₹1,50,000");
    await expect(page.locator("#sample-lines > div").first()).toHaveCSS("animation-name", "post-row");
    await page.emulateMedia({ reducedMotion: "reduce" });
    await expect(page.locator("#sample-lines > div").first()).toHaveCSS("animation-name", "none");
  });
});

test("landing tour, keyboard navigation and workspace entry", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await page.getByRole("link", { name: "Regime comparison", exact: true }).click();
  await expect(page.locator("#compare")).toHaveAttribute("open", "");
  await expect(page.getByRole("heading", { name: "Regime comparison" })).toBeVisible();
  await page.getByText("Approve your draft", { exact: true }).click();
  const approvalStatus = page.getByLabel("Illustrative workflow preview").locator("#sample-status");
  await expect(approvalStatus).toHaveText("Awaiting approval");
  await expect(approvalStatus).toBeVisible();
  // The workspace must be usable while its optional typefaces are still loading.
  let releaseFont!: () => void;
  const fontReady = new Promise<void>(resolve => { releaseFont = resolve; });
  await page.route("https://fonts.googleapis.com/**", async route => {
    await fontReady;
    await route.fulfill({ contentType: "text/css", body: "" });
  });
  try {
    await page.getByRole("link", { name: "Open workspace", exact: true }).click();
    await expect(page).toHaveURL(/\/workspace\/$/);
    await expect(page.getByRole("heading", { name: "Your return workspace" })).toBeVisible();
  } finally {
    releaseFont();
  }
  await page.getByRole("link", { name: "Personal CA home" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Your taxes");
});

test("responsive layouts retain the poster and actions with reduced motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const width of [1440, 1024, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    await expect(page.getByRole("link", { name: "Explore the workspace" })).toBeVisible();
    await expect.poll(() => page.locator(".art img").evaluate(el => (el as HTMLImageElement).naturalWidth)).toBe(800);
    expect(await page.locator("video").getAttribute("src")).toBeNull();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
});

test("mobile menu, accessible deep links and a downloadable Form 16 example", async ({ page, request }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const menu = page.getByRole("button", { name: "Menu" });
  await menu.click();
  await expect(menu).toHaveAttribute("aria-expanded", "true");
  await page.keyboard.press("Escape");
  await expect(menu).toBeFocused();
  await expect(menu).toHaveAttribute("aria-expanded", "false");
  await menu.click();
  await page.getByRole("link", { name: "Questions", exact: true }).click();
  await expect(page.locator("#questions")).toBeFocused();
  await expect(menu).toHaveAttribute("aria-expanded", "false");
  const example = page.getByRole("link", { name: /Download sample Form 16/ });
  const download = page.waitForEvent("download");
  await example.click();
  expect((await download).suggestedFilename()).toBe("sample-form-16.txt");
  const fixture = await request.get("/media/sample-form-16.txt");
  expect(await fixture.text()).toContain("Gross Salary: INR 15,00,000.00");
  await page.goto("/#prepare");
  await expect(page.locator("#prepare .specimen")).toContainText("Awaiting approval");
  await page.setViewportSize({ width: 1440, height: 900 });
  await expect(page.locator(".tour-grid > .specimen")).toContainText("Awaiting approval");
});
