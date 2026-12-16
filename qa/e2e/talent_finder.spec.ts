import { test, expect, Page } from "@playwright/test";
import path from "path";
import fs from "fs";
import { registerAndLogin } from "./auth_helpers";

const FIXTURES = path.resolve(__dirname, "../fixtures");
const SCREENSHOTS = path.resolve(__dirname, "../screenshots");
fs.mkdirSync(SCREENSHOTS, { recursive: true });

function attachErrorListeners(page: Page) {
  const consoleErrors: string[] = [];
  const failedRequests: string[] = [];

  page.on("console", (msg) => {
    if (msg.type() === "error") {
      consoleErrors.push(msg.text());
    }
  });
  page.on("pageerror", (err) => {
    consoleErrors.push(err.message);
  });
  page.on("requestfailed", (req) => {
    failedRequests.push(`${req.method()} ${req.url()} -> ${req.failure()?.errorText || "failed"}`);
  });
  page.on("response", (res) => {
    if (res.status() >= 400) {
      failedRequests.push(`${res.status()} ${res.url()}`);
    }
  });

  return { consoleErrors, failedRequests };
}

test.describe("Talent Finder E2E", () => {
  test("full recruiter workflow with .txt, validation, sorting, marking, delete, and responsive layout", async ({ page }) => {
    // 1. Log in and open /jobs and assert empty state
    await page.setViewportSize({ width: 1280, height: 800 });
    await registerAndLogin(page, "tf_main");
    const { consoleErrors, failedRequests } = attachErrorListeners(page);
    await page.goto("/jobs");
    await expect(page.getByText("No searches yet. Click Find people to start.")).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOTS, "01-jobs-empty.png"), fullPage: true });

    // Check desktop no horizontal overflow on /jobs
    const desktopOverflowJobs = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(desktopOverflowJobs).toBe(false);

    // 2. Click "Find people", confirm /jobs/new and default country India
    await page.getByRole("button", { name: "Find people" }).click();
    await expect(page).toHaveURL(/\/jobs\/new$/);
    const countrySelect = page.locator("#country-select");
    await expect(countrySelect).toHaveValue("India");

    // 3. Submit with no file -> visible validation message
    await page.getByRole("button", { name: "Search Candidates" }).click();
    await expect(page.locator(".alert-error")).toContainText("Please select a job description file");
    await page.screenshot({ path: path.join(SCREENSHOTS, "02-new-job-validation.png"), fullPage: true });

    // 4. Upload empty file, .exe, and large file -> visible client-side error
    const fileInput = page.locator("#jd-file-input");
    await fileInput.setInputFiles(path.join(FIXTURES, "jd_empty.txt"));
    await expect(page.locator(".alert-error")).toContainText("The selected file is empty");

    await fileInput.setInputFiles(path.join(FIXTURES, "jd_bad.exe"));
    await expect(page.locator(".alert-error")).toContainText("Unsupported file type");

    await fileInput.setInputFiles(path.join(FIXTURES, "jd_large.txt"));
    await expect(page.locator(".alert-error")).toContainText("exceeds the 5 MB limit");

    // 5. Upload jd_valid.txt, submit, redirect to /jobs, status -> done, 15-30 candidates
    await fileInput.setInputFiles(path.join(FIXTURES, "jd_valid.txt"));
    await expect(page.locator(".alert-error")).toHaveCount(0);
    await page.getByRole("button", { name: "Search Candidates" }).click();

    await expect(page).toHaveURL(/\/jobs$/);
    const firstRow = page.locator("tbody tr").first();
    await expect(firstRow.locator(".status-badge")).toHaveText("Done", { timeout: 30000 });

    const countText = await firstRow.locator("td").nth(3).innerText();
    const count = Number(countText.trim());
    expect(count).toBeGreaterThanOrEqual(15);
    expect(count).toBeLessThanOrEqual(30);
    await page.screenshot({ path: path.join(SCREENSHOTS, "03-jobs-list-done.png"), fullPage: true });

    // 6. Assert table columns
    const jobHeaders = await page.locator("thead th").allInnerTexts();
    for (const expectedCol of [
      "SL no",
      "Job title",
      "Number of persons found",
      "Show the list",
      "Job id",
      "Delete",
    ]) {
      expect(jobHeaders.some((h) => h.toLowerCase().includes(expectedCol.toLowerCase()))).toBe(true);
    }

    // 13a. Mobile 375px check on /jobs
    await page.setViewportSize({ width: 375, height: 812 });
    const mobileOverflowJobs = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(mobileOverflowJobs).toBe(false);
    await page.screenshot({ path: path.join(SCREENSHOTS, "04-jobs-mobile-375.png"), fullPage: true });

    // Back to desktop 1280px
    await page.setViewportSize({ width: 1280, height: 800 });

    // 7. Click "Show the list" -> /jobs/:id/people
    await firstRow.getByRole("button", { name: "Show the list" }).click();
    await expect(page).toHaveURL(/\/jobs\/\d+\/people$/);
    await expect(page.locator(".page-title")).not.toBeEmpty();
    await expect(page.locator(".country-pill")).toHaveText("India");

    const candHeaders = await page.locator("thead th").allInnerTexts();
    for (const expectedCol of ["Name", "Profile link", "Match %", "Mark", "Details"]) {
      expect(candHeaders.some((h) => h.toLowerCase().includes(expectedCol.toLowerCase()))).toBe(true);
    }

    // 7b. Click "View profile" -> open side panel, verify fields, focus trap, Escape closes
    await page.locator("tbody tr").first().getByRole("button", { name: "View profile" }).click();
    const profileDialog = page.locator("aside.profile-panel");
    await expect(profileDialog).toBeVisible();
    await expect(profileDialog.locator("#profile-panel-title")).not.toBeEmpty();
    await expect(profileDialog.getByText("Headline")).toBeVisible();
    await expect(profileDialog.getByText("Company")).toBeVisible();
    await expect(profileDialog.getByText("Location")).toBeVisible();
    await expect(profileDialog.getByText("Summary")).toBeVisible();
    await expect(profileDialog.getByText("Source")).toBeVisible();
    await expect(profileDialog.getByText("Skills")).toBeVisible();

    const panelProfileLink = profileDialog.getByRole("link", { name: /Open profile/ });
    await expect(panelProfileLink).toHaveAttribute("target", "_blank");
    const panelRel = await panelProfileLink.getAttribute("rel");
    expect(panelRel).toContain("noopener");
    expect(panelRel).toContain("noreferrer");

    await page.screenshot({ path: path.join(SCREENSHOTS, "04b-profile-panel-desktop.png"), fullPage: true });

    // Mobile 375px check for ProfilePanel
    await page.setViewportSize({ width: 375, height: 812 });
    const mobilePanelOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(mobilePanelOverflow).toBe(false);
    await page.screenshot({ path: path.join(SCREENSHOTS, "04c-profile-panel-mobile-375.png"), fullPage: true });
    await page.setViewportSize({ width: 1280, height: 800 });

    // Test Tab focus trap stays inside panel and Escape closes it
    await page.keyboard.press("Tab");
    const activeInsidePanel = await page.evaluate(() => {
      const panel = document.querySelector("aside.profile-panel");
      return Boolean(panel && panel.contains(document.activeElement));
    });
    expect(activeInsidePanel).toBe(true);

    await page.keyboard.press("Escape");
    await expect(profileDialog).toHaveCount(0);

    // Verify sorted descending by Match %
    const getScores = async () => {
      const texts = await page.locator("tbody tr .match-pill").allInnerTexts();
      return texts.map((t) => parseFloat(t.replace("%", "")));
    };
    const descScores = await getScores();
    expect(descScores.length).toBeGreaterThanOrEqual(15);
    expect(descScores).toEqual([...descScores].sort((a, b) => b - a));

    // Click Match % header and assert order flips
    await page.getByRole("button", { name: /Match %/ }).click();
    await page.waitForTimeout(300);
    const ascScores = await getScores();
    expect(ascScores).toEqual([...ascScores].sort((a, b) => a - b));
    // Flip back to descending
    await page.getByRole("button", { name: /Match %/ }).click();
    await page.waitForTimeout(300);

    // 8. Check Profile link opens in new tab with rel=noopener
    const firstProfileLink = page.locator("tbody tr .profile-link").first();
    await expect(firstProfileLink).toHaveAttribute("target", "_blank");
    const relAttr = await firstProfileLink.getAttribute("rel");
    expect(relAttr).toContain("noopener");

    // 9. Tick Mark on two candidates, reload, assert persisted, filter "Show only marked"
    const checkboxes = page.locator("tbody tr input[type='checkbox']");
    await checkboxes.nth(0).check();
    await checkboxes.nth(1).check();
    await page.waitForTimeout(400);

    await page.reload();
    await expect(page.locator("tbody tr input[type='checkbox']").nth(0)).toBeChecked();
    await expect(page.locator("tbody tr input[type='checkbox']").nth(1)).toBeChecked();

    await page.getByLabel("Show only marked").check();
    await expect(page.locator("tbody tr")).toHaveCount(2);
    await page.screenshot({ path: path.join(SCREENSHOTS, "05-people-marked-only.png"), fullPage: true });

    // 13b. Mobile 375px check on /jobs/:id/people
    await page.setViewportSize({ width: 375, height: 812 });
    const mobileOverflowPeople = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(mobileOverflowPeople).toBe(false);
    await page.setViewportSize({ width: 1280, height: 800 });

    // 10. Click Back, click Delete, cancel, then confirm delete -> empty state returns
    await page.getByRole("button", { name: "Back to /jobs" }).click();
    await expect(page).toHaveURL(/\/jobs$/);

    await page.locator("tbody tr").first().getByRole("button", { name: "Delete" }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.getByRole("button", { name: "Cancel" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(page.locator("tbody tr")).toHaveCount(1);

    await page.locator("tbody tr").first().getByRole("button", { name: "Delete" }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
    await expect(page.getByText("No searches yet. Click Find people to start.")).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOTS, "06-jobs-deleted-empty.png"), fullPage: true });

    expect(consoleErrors).toEqual([]);
    expect(failedRequests).toEqual([]);
  });

  for (const fixture of ["jd_valid.docx", "jd_valid.pdf"]) {
    test(`upload and process ${fixture} end-to-end`, async ({ page }) => {
      await page.setViewportSize({ width: 1280, height: 800 });
      await registerAndLogin(page, "tf_doc");
      const { consoleErrors, failedRequests } = attachErrorListeners(page);
      await page.goto("/jobs/new");
      await page.locator("#jd-file-input").setInputFiles(path.join(FIXTURES, fixture));
      await page.getByRole("button", { name: "Search Candidates" }).click();

      await expect(page).toHaveURL(/\/jobs$/);
      const row = page.locator("tbody tr").first();
      await expect(row.locator(".status-badge")).toHaveText("Done", { timeout: 30000 });
      const count = Number((await row.locator("td").nth(3).innerText()).trim());
      expect(count).toBeGreaterThanOrEqual(15);
      expect(count).toBeLessThanOrEqual(30);

      await page.screenshot({
        path: path.join(SCREENSHOTS, `07-upload-${fixture.replace(".", "-")}.png`),
        fullPage: true,
      });

      // Clean up
      await row.getByRole("button", { name: "Delete" }).click();
      await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
      await expect(page.getByText("No searches yet. Click Find people to start.")).toBeVisible();

      expect(consoleErrors).toEqual([]);
      expect(failedRequests).toEqual([]);
    });
  }

  test("corrupt PDF shows Failed badge and clear error message without crashing", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await registerAndLogin(page, "tf_pdf_err");
    const { consoleErrors, failedRequests } = attachErrorListeners(page);
    await page.goto("/jobs/new");
    await page.locator("#jd-file-input").setInputFiles(path.join(FIXTURES, "jd_fake_ext.pdf"));
    await page.getByRole("button", { name: "Search Candidates" }).click();

    await expect(page).toHaveURL(/\/jobs$/);
    const row = page.locator("tbody tr").first();
    await expect(row.locator(".status-badge")).toHaveText("Failed", { timeout: 30000 });
    await page.screenshot({ path: path.join(SCREENSHOTS, "08-corrupt-pdf-failed.png"), fullPage: true });

    await row.getByRole("button", { name: "Show the list" }).click();
    await expect(page).toHaveURL(/\/jobs\/\d+\/people$/);
    await expect(page.locator(".alert-error")).toContainText("Processing failed:");
    await page.screenshot({ path: path.join(SCREENSHOTS, "09-corrupt-pdf-error-detail.png"), fullPage: true });

    await page.getByRole("button", { name: "Back to /jobs" }).click();
    await page.locator("tbody tr").first().getByRole("button", { name: "Delete" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
    await expect(page.getByText("No searches yet. Click Find people to start.")).toBeVisible();

    expect(consoleErrors).toEqual([]);
    expect(failedRequests).toEqual([]);
  });
});
