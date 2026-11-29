import { expect, test } from '@playwright/test';

test('carousel supports arrows, dots, keyboard, and deep links', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  const stage = page.locator('.feature-stage');
  await stage.focus();
  await page.keyboard.press('ArrowRight');
  await expect(page.locator('#compare')).toHaveAttribute('data-active', '');
  await expect(page.locator('#review')).toHaveAttribute('inert', '');
  await page.getByRole('button', { name: 'Next feature' }).click();
  await expect(page.locator('#prepare')).toHaveAttribute('data-active', '');
  await page.getByRole('button', { name: 'Show Form 16 review' }).click();
  await expect(page.locator('#review')).toHaveAttribute('data-active', '');
  await page.getByRole('link', { name: 'Regime comparison', exact: true }).click();
  await expect(page.locator('#compare')).toBeFocused();
  await expect(page.locator('#compare')).toHaveAttribute('data-active', '');
  await page.goto('/#prepare');
  await expect(page.locator('#prepare')).toHaveAttribute('data-active', '');
  await expect(page.locator('#prepare')).toBeFocused();
  await page.keyboard.press('ArrowRight');
  await expect(stage).toBeFocused();
  await expect(page.locator('#review')).toHaveAttribute('data-active', '');
});

test('autoplay pauses for hover, focus, explicit pause, and reduced motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.clock.install();
  await page.goto('/');
  const root = page.locator('.feature-showcase');
  await root.scrollIntoViewIfNeeded();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(100);
  await page.clock.runFor(5200);
  await expect(page.locator('#compare')).toHaveAttribute('data-active', '');
  await root.hover();
  await page.clock.runFor(7200);
  await expect(page.locator('#compare')).toHaveAttribute('data-active', '');
  await page.mouse.move(0, 0);
  await page.locator('.feature-stage').focus();
  await page.clock.runFor(7200);
  await expect(page.locator('#compare')).toHaveAttribute('data-active', '');
  await page.getByRole('button', { name: 'Pause slides' }).click();
  await page.locator('#main').focus();
  await page.mouse.move(0, 0);
  await page.clock.runFor(7200);
  await expect(page.locator('#compare')).toHaveAttribute('data-active', '');
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await expect(page.getByRole('button', { name: 'Play slides' })).toBeVisible();
  await page.clock.runFor(7200);
  await expect(page.locator('#compare')).toHaveAttribute('data-active', '');
});

test('touch swipe changes slides while vertical gestures do not', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  const stage = page.locator('.feature-stage');
  await stage.dispatchEvent('touchstart', { touches: [{ identifier: 1, clientX: 240, clientY: 100 }] });
  await stage.dispatchEvent('touchend', { changedTouches: [{ identifier: 1, clientX: 80, clientY: 105 }] });
  await expect(page.locator('#compare')).toHaveAttribute('data-active', '');
  await stage.dispatchEvent('touchstart', { touches: [{ identifier: 1, clientX: 240, clientY: 100 }] });
  await stage.dispatchEvent('touchend', { changedTouches: [{ identifier: 1, clientX: 200, clientY: 250 }] });
  await expect(page.locator('#compare')).toHaveAttribute('data-active', '');
});

test('FAQ works by keyboard and reduced motion disables all animation', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  const first = page.locator('.answers details').first();
  await first.locator('summary').focus();
  await page.keyboard.press('Enter');
  await expect(first).toHaveAttribute('open', '');
  await expect(first.locator('p')).toBeVisible();
  await page.keyboard.press('Space');
  await expect(first).not.toHaveAttribute('open', '');
  await expect(page.getByRole('button', { name: 'Resume artwork motion' })).toBeVisible();
  await expect(page.locator('.engraving video')).toBeHidden();
  await expect(page.locator('.engraving video')).not.toHaveAttribute('src');
  expect(await page.evaluate(() => document.getAnimations().filter(a => a.playState === 'running').length)).toBe(0);
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await first.locator('summary').click();
  await expect(first.locator('p')).toBeVisible();
  await first.locator('summary').click();
  await expect(first).not.toHaveAttribute('open', '');
});

test('artwork can be paused and stops offscreen', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.goto('/');
  await expect(page.locator('.engraving img')).toBeVisible();
  await expect.poll(() => page.locator('.engraving img').evaluate(el => (el as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
  await page.locator('.engraving').hover();
  await expect(page.locator('.engraving')).toHaveClass(/rupee-hover/);
  await page.getByRole('button', { name: 'Pause artwork motion' }).click();
  await expect(page.locator('.etched-orbit')).toHaveCSS('animation-play-state', 'paused');
  await page.getByRole('button', { name: 'Resume artwork motion' }).click();
  await expect(page.locator('.etched-orbit')).toHaveCSS('animation-play-state', 'running');
  await page.locator('#questions').scrollIntoViewIfNeeded();
  await expect(page.locator('.etched-orbit')).toHaveCSS('animation-play-state', 'paused');
});

test('page motion opt-in restores artwork and text fades, persists, and can be paused', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('data-motion', 'reduced');
  await expect(page.locator('.engraving video')).not.toHaveAttribute('src');
  await expect(page.locator('.page-motion-status')).toHaveText('System motion preference: reduced');
  await page.getByRole('button', { name: 'Enable animations', exact: true }).click();
  await expect(page.locator('html')).toHaveAttribute('data-motion', 'full');
  await expect(page.locator('.hero-copy h1')).toHaveCSS('animation-name', 'hero-enter');
  await expect(page.locator('.etched-orbit')).toHaveCSS('animation-play-state', 'running');
  await expect.poll(() => page.locator('.engraving video').evaluate(el => (el as HTMLVideoElement).currentTime)).toBeGreaterThan(0);
  const firstTransform = await page.locator('.etched-orbit').evaluate(el => getComputedStyle(el).transform);
  await expect.poll(() => page.locator('.etched-orbit').evaluate(el => getComputedStyle(el).transform)).not.toBe(firstTransform);
  // Capture scroll-reveal keyframes at creation, rather than racing their short duration.
  await page.evaluate(() => {
    const animate = Element.prototype.animate;
    Element.prototype.animate = function (keyframes, options) {
      if (this.matches('[data-reveal]')) this.setAttribute('data-tested-keyframes', JSON.stringify(keyframes));
      return animate.call(this, keyframes, options);
    };
  });
  const reveal = page.locator('[data-reveal]').filter({ has: page.getByRole('heading', { name: 'Inside Personal CA' }) });
  await reveal.scrollIntoViewIfNeeded();
  await expect(reveal).toHaveAttribute('data-tested-keyframes', /"opacity":0/);
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-motion', 'full');
  await page.getByRole('button', { name: 'Pause animations', exact: true }).click();
  await expect(page.locator('html')).toHaveAttribute('data-motion', 'reduced');
  expect(await page.evaluate(() => document.getAnimations().filter(a => a.playState === 'running').length)).toBe(0);
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-motion', 'reduced');
});

test('Play slides overrides reduced motion and starts autoplay with its control focused', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.clock.install();
  await page.goto('/');
  await page.getByRole('button', { name: 'Play slides' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-motion', 'full');
  await expect(page.getByRole('button', { name: 'Pause slides' })).toBeFocused();
  await page.clock.runFor(5200);
  await expect(page.locator('#compare')).toHaveAttribute('data-active', '');
  await page.clock.runFor(5200);
  await expect(page.locator('#prepare')).toHaveAttribute('data-active', '');
  await page.getByRole('button', { name: 'Pause slides' }).click();
  await page.clock.runFor(5200);
  await expect(page.locator('#prepare')).toHaveAttribute('data-active', '');
});

test('artwork play control can opt in directly from reduced motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  await page.getByRole('button', { name: 'Resume artwork motion' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-motion', 'full');
  await expect(page.locator('.etched-orbit')).toHaveCSS('animation-play-state', 'running');
  await expect.poll(() => page.locator('.engraving video').evaluate(el => (el as HTMLVideoElement).currentTime)).toBeGreaterThan(0);
});

test('mobile navigation, active anchors, skip link, and workspace entry', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused();
  const menu = page.getByRole('button', { name: 'Menu', exact: true });
  await menu.click();
  await page.keyboard.press('Escape');
  await expect(menu).toBeFocused();
  await expect(menu).toHaveAttribute('aria-expanded', 'false');
  await menu.click();
  const questions = page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Questions' });
  await questions.click();
  await expect(page.locator('#questions')).toBeFocused();
  await expect(menu).toHaveAttribute('aria-expanded', 'false');
  await expect(page.locator('#landing-nav a[href="#questions"]')).toHaveAttribute('aria-current', 'location');
  await expect(page.locator('.mast')).toHaveAttribute('data-scrolled', '');
  await page.getByRole('link', { name: 'Open workspace', exact: true }).click();
  await expect(page).toHaveURL(/\/workspace\/$/);
  await expect(page.getByRole('heading', { name: 'Your return workspace' })).toBeVisible();
});

test('sample files download and footer contact is correct', async ({ page, request }) => {
  await page.goto('/');
  for (const format of ['TXT', 'PDF']) {
    const downloaded = page.waitForEvent('download');
    await page.getByRole('link', { name: `Download ${format}` }).click();
    expect((await downloaded).suggestedFilename()).toBe(`sample-form-16.${format.toLowerCase()}`);
    const response = await request.get(`/media/sample-form-16.${format.toLowerCase()}`);
    expect(response.ok()).toBeTruthy();
    if (format === 'PDF') expect((await response.body()).subarray(0, 5).toString()).toBe('%PDF-');
    else expect(await response.text()).toContain('Gross Salary: INR 15,00,000.00');
  }
  await expect(page.getByRole('link', { name: 'Contact', exact: true })).toHaveAttribute('href', 'mailto:s6260887@gmail.com');
});

for (const width of [360, 768, 1280, 1920]) {
  test(`layout has no overflow and captures screenshots at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: width < 800 ? 900 : 1000 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.goto('/');
    for (const name of ['Show Form 16 review', 'Show regime comparison', 'Show return drafts']) {
      await page.getByRole('button', { name }).click();
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
      const overflow = await page.locator('.feature-slide[data-active] *').evaluateAll(elements => elements.filter(el => {
        const r = el.getBoundingClientRect();
        return r.width > 0 && (r.left < -1 || r.right > innerWidth + 1);
      }).map(el => el.className));
      expect(overflow).toEqual([]);
      if (width === 360 || width === 1280) {
        await page.locator('.feature-stage').screenshot({ path: `artifacts/design-review/feature-${name.replaceAll(' ', '-').toLowerCase()}-${width}.png` });
      }
    }
    await page.getByRole('button', { name: 'Show Form 16 review' }).click();
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: `artifacts/design-review/landing-${width}.png`, fullPage: true });
    await page.screenshot({ path: `artifacts/design-review/hero-${width}.png` });
  });
}


test('landing content and FAQ remain usable without JavaScript', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 360, height: 800 } });
  const page = await context.newPage();
  try {
    await page.goto(new URL('/', test.info().project.use.baseURL).href);
    await expect(page.locator('.feature-slide:visible')).toHaveCount(3);
    await page.locator('.answers summary').first().click();
    await expect(page.locator('.answers details').first()).toHaveAttribute('open', '');
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(360);
  } finally { await context.close(); }
});
