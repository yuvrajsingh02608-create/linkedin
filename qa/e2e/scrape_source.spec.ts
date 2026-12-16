import { test, expect } from "@playwright/test";
import path from "node:path";
import { registerAndLogin } from "./auth_helpers";

const FIXTURES = path.resolve(__dirname, "../fixtures");
const SCREENSHOTS = path.resolve(__dirname, "../screenshots");

test("scrape source end-to-end with local fixture HTTP server and Source details UI", async ({ page }) => {
  test.skip(process.env.RUN_SCRAPE_E2E !== "1", "Runs in scrape-mode stage of qa/run_all.sh");

  await page.setViewportSize({ width: 1280, height: 800 });
  await registerAndLogin(page, "scrape_e2e");
  await page.goto("/jobs/new");
  await page.locator("#jd-file-input").setInputFiles(path.join(FIXTURES, "jd_valid.txt"));
  await page.getByRole("button", { name: "Search Candidates" }).click();

  await expect(page).toHaveURL(/\/jobs$/);
  const row = page.locator("tbody tr").first();
  await expect(row.locator(".status-badge")).toHaveText("Done", { timeout: 30000 });
  await row.getByRole("button", { name: "Show the list" }).click();

  await expect(page).toHaveURL(/\/jobs\/\d+\/people$/);
  await expect(page.locator("tbody tr")).toContainText(["Ananya Verma"]);

  const sourceDetails = page.locator("details.source-details");
  await expect(sourceDetails).toBeVisible();
  await sourceDetails.locator("summary").click();
  await expect(sourceDetails).toContainText("LocalFixtureDir");
  await expect(sourceDetails).toContainText("Found: 1");
  await page.screenshot({ path: path.join(SCREENSHOTS, "10-scrape-source-details.png"), fullPage: true });

  await page.getByRole("button", { name: "Back to /jobs" }).click();
  await page.locator("tbody tr").first().getByRole("button", { name: "Delete" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByText("No searches yet. Click Find people to start.")).toBeVisible();
});
