import { expect, test } from '@playwright/test';

for (const width of [360, 768, 1280, 1920]) {
  test(`workspace presentation at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.route('**/api/v1/**', async route => {
      const tasks = [
        { id: 'one', title: 'Advance tax installment', due_date: '2026-12-15', status: 'open', verification_note: 'Verify current statutory due dates on incometax.gov.in before relying on deadlines.' },
        { id: 'two', title: 'Collect Form 16 and reconcile figures', due_date: '2027-06-15', status: 'completed', verification_note: 'Verify current statutory due dates on incometax.gov.in before relying on deadlines.' },
      ];
      await route.fulfill({ json: route.request().url().endsWith('/compliance/tasks') ? tasks : [] });
    });
    await page.goto('/workspace/');
    await expect(page.getByRole('cell', { name: 'Advance tax installment', exact: true })).toBeVisible();
    await expect(page.getByText(/Verify current statutory due dates/)).toHaveCount(1);
    await expect(page.locator('.data-table').first()).toHaveAttribute('aria-describedby', 'compliance-note');
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    if (width === 360) {
      const region = page.getByRole('region', { name: 'Compliance reminders' });
      await region.focus();
      await page.keyboard.press('ArrowRight');
      await expect.poll(() => region.evaluate(el => el.scrollLeft)).toBeGreaterThan(0);
      await region.evaluate(el => { el.scrollLeft = 0; });
    }
    await page.screenshot({ path: `artifacts/design-review/workspace-${width}.png`, fullPage: true });
  });
}
