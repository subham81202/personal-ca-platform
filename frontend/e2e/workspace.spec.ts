import { expect, test } from "@playwright/test";

test("confirmed salary document flows through comparison, review, approval and repeat export", async ({ page }) => {
  await page.goto("/workspace/");
  await page.getByRole("button", { name: /Review documents/ }).click();
  await page.getByLabel("Upload document").setInputFiles({
    name: "qa-salary.txt", mimeType: "text/plain",
    buffer: Buffer.from("Form 16\nTax Year: 2026-27\nGross Salary: INR 1700000.00\nTotal TDS: INR 30000.00"),
  });
  await page.getByLabel("gross_salary").fill("1800000.00");
  await page.getByRole("button", { name: /Confirm All Fields/ }).click();
  await expect(page.getByRole("cell", { name: "confirmed", exact: true })).toBeVisible();
  await page.getByRole("navigation").getByRole("button", { name: "Tax calculator" }).click();
  await page.getByLabel("Income source").selectOption({ label: "qa-salary.txt" });
  await page.getByRole("button", { name: /Calculate & Compare/ }).click();
  await expect(page.getByText(/Rule Pack .*test-only/)).toBeVisible();
  await page.getByRole("button", { name: "Create new regime draft" }).click();
  await page.getByRole("button", { name: "Review draft" }).click();
  const payload = JSON.parse(await page.locator("pre").innerText());
  expect(payload.part_b_gross_total_income.gross_salary).toBe("1800000.00");
  expect(payload.part_d_tax_computation.net_tax_payable).toBe("120800.00");
  const approve = page.getByRole("button", { name: "Approve draft" });
  await expect(approve).toBeDisabled();
  await page.getByLabel("I reviewed these figures.").check();
  await expect(approve).toBeDisabled();
  await page.getByLabel(/I approve draft export only/).check();
  await approve.click();
  const exportButton = page.getByRole("button", { name: "Export draft" });
  await exportButton.click();
  await expect(page.getByRole("heading", { name: /Exported Draft JSON/ })).toBeVisible();
  const exported = JSON.parse(await page.locator("pre").innerText());
  expect(exported.itr1_draft_payload).toEqual(payload);
  expect(exported.live_filing_status).toBe("DISABLED_IN_V1");
  await page.reload();
  await exportButton.click();
  await expect(page.locator("pre")).toContainText(exported.draft_id);
  await page.getByRole("button", { name: "Mark Complete" }).first().click();
  await expect(page.getByRole("cell", { name: "completed", exact: true }).first()).toBeVisible();
});

test("bank CSV import, category, search and reconciliation", async ({ page }) => {
  await page.goto("/workspace/");
  await page.getByRole("navigation").getByRole("button", { name: "Cash flow" }).click();
  await page.getByLabel("Import bank statement").setInputFiles({
    name: "qa-bank.csv", mimeType: "text/csv",
    buffer: Buffer.from("date,amount,description,source_ref\n2026-06-01,1200.00,QA credit,QA001\n2026-06-02,-50.00,QA debit,QA002"),
  });
  await expect(page.getByText(/2 imported, 0 duplicates skipped/)).toBeVisible();
  await expect(page.getByRole("region", { name: "Cash flow summary" })).toContainText("1,150.00");
  await page.getByLabel("Category for QA credit").selectOption({ label: "Salary Credit" });
  await expect(page.getByRole("row").filter({ hasText: "QA credit" })).toContainText("reviewed");
  await page.getByLabel("Search transactions").fill("QA001");
  await page.getByRole("button", { name: "Filter", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Transactions (1)" })).toBeVisible();
  await page.getByRole("button", { name: /Run TY.*Reconciliation/ }).click();
  await expect(page.getByText(/1 matched, 1 uncategorized/)).toBeVisible();

  const rows = Array.from({ length: 51 }, (_, i) => `2026-06-03,1.00,Page test,PG${i}`);
  await page.getByLabel("Search transactions").fill("Page test");
  await page.getByLabel("Import bank statement").setInputFiles({
    name: "qa-pages.csv", mimeType: "text/csv",
    buffer: Buffer.from(["date,amount,description,source_ref", ...rows, "bad-date,1,Bad row,X"].join("\n")),
  });
  await expect(page.getByRole("heading", { name: "Transactions (51)" })).toBeVisible();
  await page.getByText("Import row errors", { exact: true }).click();
  await expect(page.getByText(/Row 53, date:/)).toBeVisible();
  await page.getByRole("button", { name: "Next page" }).click();
  await expect(page.getByText("51–51 of 51")).toBeVisible();
  await page.getByRole("button", { name: "Previous page" }).click();
  await expect(page.getByText("1–50 of 51")).toBeVisible();
});

test("mobile navigation, API outage recovery, assistant and invalid input", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const deadlineUrl = "**/api/v1/compliance/tasks";
  await page.route(deadlineUrl, route => route.abort());
  await page.goto("/workspace/");
  await expect(page.getByRole("status")).toContainText("Couldn’t load deadlines and drafts.");
  await page.unroute(deadlineUrl);
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(page.getByRole("button", { name: "Mark Complete" }).first()).toBeVisible();
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("navigation").getByRole("button", { name: "Tax assistant" }).click();
  await page.getByRole("button", { name: /Who is eligible/ }).click();
  await expect(page.getByText("Validated Official Citations", { exact: true })).toBeVisible();
  await page.getByLabel("Tax question").fill("Can I report cryptocurrency gains?");
  await page.getByRole("button", { name: "Ask Assistant" }).click();
  await expect(page.getByText(/CA Escalation Recommended/)).toBeVisible();
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("navigation").getByRole("button", { name: "Tax calculator" }).click();
  await page.getByLabel("Gross Salary").fill("-1");
  await page.getByRole("button", { name: /Calculate & Compare/ }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(page.getByRole("button", { name: /Create new regime draft/ })).toHaveCount(0);
  await page.getByLabel("Gross Salary").fill("1500000");
  await page.getByRole("button", { name: /Calculate & Compare/ }).click();
  await expect(page.getByRole("button", { name: /Create old regime draft/ })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

