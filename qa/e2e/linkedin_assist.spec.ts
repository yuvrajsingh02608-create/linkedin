import { test, expect } from "@playwright/test";
import path from "node:path";
import { registerAndLogin } from "./auth_helpers";

const FIXTURES = path.resolve(__dirname, "../fixtures");
const SCREENSHOTS = path.resolve(__dirname, "../screenshots");

test("LinkedIn assist: search links, editable query, add single, bulk paste, mark, reload, delete, and no external requests", async ({ page }) => {
  const hosts = new Set<string>();
  const consoleErrors: string[] = [];
  const failedRequests: string[] = [];

  page.on("request", (req) => {
    try {
      const u = new URL(req.url());
      if (u.hostname) hosts.add(u.hostname.toLowerCase());
    } catch {}
  });
  page.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text()); });
  page.on("pageerror", (e) => consoleErrors.push(e.message));
  page.on("response", (r) => { if (r.status() >= 400) failedRequests.push(`${r.status()} ${r.url()}`); });

  await page.setViewportSize({ width: 1280, height: 800 });
  await registerAndLogin(page, "li_assist");
  consoleErrors.length = 0;
  failedRequests.length = 0;
  await page.goto("/jobs/new");
  await page.locator("#jd-file-input").setInputFiles(path.join(FIXTURES, "jd_valid.txt"));
  await page.getByRole("button", { name: "Search Candidates" }).click();

  await expect(page).toHaveURL(/\/jobs$/);
  const row = page.locator("tbody tr").first();
  await expect(row.locator(".status-badge")).toHaveText("Done", { timeout: 30000 });
  await row.getByRole("button", { name: "Show the list" }).click();
  await expect(page).toHaveURL(/\/jobs\/\d+\/people$/);

  // 1. Verify Find on LinkedIn panel links & attributes (assert href, do NOT follow)
  const assistPanel = page.locator("section.assist-panel");
  await expect(assistPanel).toBeVisible();
  const liLink = assistPanel.getByRole("link", { name: /Open LinkedIn search/ });
  const googleLink = assistPanel.getByRole("link", { name: /Open Google search/ });
  await expect(liLink).toHaveAttribute("target", "_blank");
  await expect(liLink).toHaveAttribute("rel", /noopener/);
  await expect(googleLink).toHaveAttribute("target", "_blank");
  await expect(googleLink).toHaveAttribute("rel", /noopener/);

  const initialLiHref = await liLink.getAttribute("href");
  expect(initialLiHref).toContain("https://www.linkedin.com/search/results/people/?keywords=");

  // Edit query and verify href updates live
  await page.locator("#linkedin-query-input").fill("Python AND FastAPI AND India");
  const updatedLiHref = await liLink.getAttribute("href");
  const updatedGoogleHref = await googleLink.getAttribute("href");
  expect(updatedLiHref).toContain("FastAPI");
  expect(updatedGoogleHref).toContain("site%3Alinkedin.com%2Fin");
  expect(updatedGoogleHref).toContain("FastAPI");

  // 2. Add one person by link
  await page.getByRole("button", { name: "Add profile" }).click();
  await page.locator("#manual-url").fill("https://www.linkedin.com/in/manual-dev/?trk=xyz");
  await page.locator("#manual-name").fill("Manual Dev");
  await page.locator("#manual-headline").fill("Senior Python Developer");
  await page.locator("#manual-skills").fill("Python, Django");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.locator("tbody tr", { hasText: "Manual Dev" })).toBeVisible();

  // 3. Add several via Paste several (preview + save)
  await page.getByRole("button", { name: "Add profile" }).click();
  await page.getByRole("button", { name: "Paste several" }).click();
  await page.locator("#bulk-lines-input").fill(
    "Bulk One | https://www.linkedin.com/in/bulk-one | Python Engineer | Python, AWS\n" +
    "Bulk Two | https://www.linkedin.com/in/bulk-two | Django Dev | Django, Docker"
  );
  await page.getByRole("button", { name: "Preview" }).click();
  await expect(page.locator(".bulk-preview-row")).toHaveCount(2);
  await page.getByRole("button", { name: "Save all" }).click();
  await expect(page.locator("tbody tr", { hasText: "Bulk One" })).toBeVisible();

  // 4. Mark Manual Dev, reload, confirm persisted
  const manualRow = page.locator("tbody tr", { hasText: "Manual Dev" });
  await manualRow.locator("input[type='checkbox']").check();
  await page.waitForTimeout(300);
  await page.reload();
  await expect(page.locator("tbody tr", { hasText: "Manual Dev" }).locator("input[type='checkbox']")).toBeChecked();

  // Screenshots at 1280px and 375px
  await page.screenshot({ path: path.join(SCREENSHOTS, "11-linkedin-assist-1280.png"), fullPage: true });
  await page.setViewportSize({ width: 375, height: 812 });
  const mobileOverflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(mobileOverflow).toBe(false);
  await page.screenshot({ path: path.join(SCREENSHOTS, "12-linkedin-assist-375.png"), fullPage: true });
  await page.setViewportSize({ width: 1280, height: 800 });

  // 5. Delete manual person, then delete job
  await page.locator("tbody tr", { hasText: "Manual Dev" }).getByRole("button", { name: "Delete" }).click();
  await expect(page.locator("tbody tr", { hasText: "Manual Dev" })).toHaveCount(0);

  await page.getByRole("button", { name: "Back to /jobs" }).click();
  await page.locator("tbody tr").first().getByRole("button", { name: "Delete" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByText("No searches yet. Click Find people to start.")).toBeVisible();

  expect(consoleErrors).toEqual([]);
  expect(failedRequests).toEqual([]);
  for (const h of hosts) {
    expect(h).not.toContain("linkedin");
    expect(h).not.toContain("google");
  }
});
