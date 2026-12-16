import { test, expect, Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import path from "node:path";
import fs from "node:fs";
import { registerAndLogin } from "./auth_helpers";

const FIXTURES = path.resolve(__dirname, "../fixtures");
const UI_SCREENSHOTS = path.resolve(__dirname, "../ui/screenshots");
fs.mkdirSync(UI_SCREENSHOTS, { recursive: true });

const VIEWPORTS = [
  { name: "1280", width: 1280, height: 800 },
  { name: "768", width: 768, height: 900 },
  { name: "375", width: 375, height: 812 },
];

async function setTheme(page: Page, theme: "light" | "dark") {
  await page.evaluate((t) => {
    document.documentElement.setAttribute("data-theme", t);
  }, theme);
  await page.waitForTimeout(100);
}

async function checkA11yAndCapture(
  page: Page,
  screenName: string,
  theme: "light" | "dark",
  runAxe = true
) {
  await setTheme(page, theme);

  if (runAxe) {
    const results = await new AxeBuilder({ page }).analyze();
    const severe = results.violations.filter(
      (v) => v.impact === "serious" || v.impact === "critical"
    );
    expect(
      severe,
      `Axe serious/critical violations on ${screenName} (${theme}): ${JSON.stringify(
        severe.map((s) => ({ id: s.id, impact: s.impact, nodes: s.nodes.length })),
        null,
        2
      )}`
    ).toEqual([]);
  }

  for (const vp of VIEWPORTS) {
    await page.setViewportSize({ width: vp.width, height: vp.height });
    await page.waitForTimeout(80);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(overflow, `Horizontal overflow on ${screenName} (${theme} @ ${vp.name}px)`).toBe(
      false
    );
    await page.screenshot({
      path: path.join(UI_SCREENSHOTS, `${screenName}__${theme}__${vp.name}.png`),
      fullPage: true,
    });
  }

  await page.setViewportSize({ width: 1280, height: 800 });
}

test.describe("UI Visual & Accessibility Verification", () => {
  test("all screens pass axe-core, responsive overflow, and host checks in light and dark mode", async ({
    page,
  }) => {
    const hosts = new Set<string>();
    const consoleErrors: string[] = [];
    const unexpectedResponses: string[] = [];

    page.on("request", (req) => {
      try {
        const u = new URL(req.url());
        if (u.hostname) hosts.add(u.hostname.toLowerCase());
      } catch {}
    });
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => consoleErrors.push(err.message));
    page.on("response", (res) => {
      // /api/auth/me/ returns 401 when logged out on initial load
      if (res.status() >= 400 && !res.url().includes("/api/auth/me/")) {
        unexpectedResponses.push(`${res.status()} ${res.url()}`);
      }
    });

    // 1. Logged out: Login & Register
    await page.goto("/login");
    await expect(page.getByRole("button", { name: "Log in" })).toBeVisible();
    await checkA11yAndCapture(page, "01-login", "light");
    await checkA11yAndCapture(page, "01-login", "dark");

    await page.goto("/register");
    await expect(page.getByRole("button", { name: "Register" })).toBeVisible();
    await checkA11yAndCapture(page, "02-register", "light");
    await checkA11yAndCapture(page, "02-register", "dark");

    // 2. Log in and capture empty /jobs
    await registerAndLogin(page, "ui_audit");
    consoleErrors.length = 0;
    unexpectedResponses.length = 0;

    await page.goto("/jobs");
    await expect(page.getByText("No searches yet. Click Find people to start.")).toBeVisible();
    await checkA11yAndCapture(page, "03-jobs-empty", "light");
    await checkA11yAndCapture(page, "03-jobs-empty", "dark");

    // 3. New search with error and with valid file selected
    await page.goto("/jobs/new");
    await page.getByRole("button", { name: "Search Candidates" }).click();
    await expect(page.locator(".alert-error")).toBeVisible();
    await checkA11yAndCapture(page, "04-new-job-error", "light");
    await checkA11yAndCapture(page, "04-new-job-error", "dark");

    await page.locator("#jd-file-input").setInputFiles(path.join(FIXTURES, "jd_valid.txt"));
    await expect(page.locator(".dropzone-file-name")).toHaveText("jd_valid.txt");
    await checkA11yAndCapture(page, "05-new-job-selected", "light");
    await checkA11yAndCapture(page, "05-new-job-selected", "dark");

    // Submit real job so we have a real /jobs/:id/people
    await page.getByRole("button", { name: "Search Candidates" }).click();
    await expect(page).toHaveURL(/\/jobs$/, { timeout: 25000 });
    await expect(page.locator("tbody tr").first().locator(".status-badge")).toHaveText("Done", {
      timeout: 30000,
    });

    // 4. Jobs list with 3 jobs in different statuses (pending, processing, done)
    await page.route("**/api/jobs/", async (route) => {
      if (route.request().method() === "GET") {
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify([
            {
              id: 101,
              title: "Senior Python Developer",
              country: "India",
              status: "done",
              candidate_count: 18,
              created_at: new Date().toISOString(),
            },
            {
              id: 102,
              title: "Staff Frontend Engineer",
              country: "United States",
              status: "processing",
              candidate_count: 0,
              created_at: new Date(Date.now() - 3600 * 1000).toISOString(),
            },
            {
              id: 103,
              title: "Data Platform Architect",
              country: "Germany",
              status: "pending",
              candidate_count: 0,
              created_at: new Date(Date.now() - 86400 * 1000).toISOString(),
            },
          ]),
        });
      } else {
        await route.continue();
      }
    });
    await page.reload();
    await expect(page.locator("tbody tr")).toHaveCount(3);
    await checkA11yAndCapture(page, "06-jobs-multi-status", "light");
    await checkA11yAndCapture(page, "06-jobs-multi-status", "dark");
    await page.unroute("**/api/jobs/");

    // Reload real jobs and open Results
    await page.reload();
    await page.locator("tbody tr").first().getByRole("button", { name: "Show the list" }).click();
    await expect(page).toHaveURL(/\/jobs\/\d+\/people$/);
    await expect(page.locator("tbody tr").first()).toBeVisible();

    // 5. Results without marked people & Find on LinkedIn panel
    await checkA11yAndCapture(page, "07-results-unmarked", "light");
    await checkA11yAndCapture(page, "07-results-unmarked", "dark");

    // 6. Mark two candidates and capture Results with marked people
    const checkboxes = page.locator("tbody tr input[type='checkbox']");
    await checkboxes.nth(0).check();
    await checkboxes.nth(1).check();
    await page.waitForTimeout(300);
    await checkA11yAndCapture(page, "08-results-marked", "light");
    await checkA11yAndCapture(page, "08-results-marked", "dark");

    // 7. Profile side panel
    await page.locator("tbody tr").first().getByRole("button", { name: "View profile" }).click();
    await expect(page.locator("aside.profile-panel")).toBeVisible();
    await checkA11yAndCapture(page, "09-profile-panel", "light");
    await checkA11yAndCapture(page, "09-profile-panel", "dark");
    await page.keyboard.press("Escape");

    // 8. Add profile & Paste several forms
    await page.getByRole("button", { name: "Add profile" }).click();
    await expect(page.locator("#manual-url")).toBeVisible();
    await checkA11yAndCapture(page, "10-add-profile", "light");
    await checkA11yAndCapture(page, "10-add-profile", "dark");

    await page.getByRole("button", { name: "Paste several" }).click();
    await expect(page.locator("#bulk-lines-input")).toBeVisible();
    await checkA11yAndCapture(page, "11-paste-several", "light");
    await checkA11yAndCapture(page, "11-paste-several", "dark");

    // 9. 404 page
    await page.goto("/non-existent-route");
    await expect(page.getByText("404 — Page not found")).toBeVisible();
    await checkA11yAndCapture(page, "12-not-found", "light");
    await checkA11yAndCapture(page, "12-not-found", "dark");

    // Clean up created job
    await page.goto("/jobs");
    await page.locator("tbody tr").first().getByRole("button", { name: "Delete" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
    await expect(page.getByText("No searches yet. Click Find people to start.")).toBeVisible();

    expect(consoleErrors).toEqual([]);
    expect(unexpectedResponses).toEqual([]);
    for (const h of hosts) {
      expect(["localhost", "127.0.0.1"]).toContain(h);
    }
  });
});
