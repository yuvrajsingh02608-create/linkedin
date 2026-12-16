import { test, expect } from "@playwright/test";
import fs from "fs";
import path from "path";
import { registerAndLogin } from "./auth_helpers";

const FIXTURES = path.resolve(__dirname, "../fixtures");
const AUDIT_FILE = path.resolve(__dirname, "../network_audit.txt");

test("record all browser request hostnames during full user journey", async ({ page }) => {
  const hostnames = new Set<string>();

  page.on("request", (req) => {
    try {
      const u = new URL(req.url());
      if (u.hostname) {
        hostnames.add(`browser:${u.hostname.toLowerCase()}`);
      }
    } catch {
      // ignore non-URL schemes
    }
  });

  await registerAndLogin(page, "net_audit");
  await page.goto("/jobs");
  await page.getByRole("button", { name: "Find people" }).click();
  await page.locator("#jd-file-input").setInputFiles(path.join(FIXTURES, "jd_valid.txt"));
  await page.getByRole("button", { name: "Search Candidates" }).click();

  await expect(page).toHaveURL(/\/jobs$/);
  const row = page.locator("tbody tr").first();
  await expect(row.locator(".status-badge")).toHaveText("Done", { timeout: 30000 });

  await row.getByRole("button", { name: "Show the list" }).click();
  await expect(page).toHaveURL(/\/jobs\/\d+\/people$/);
  await page.locator("tbody tr input[type='checkbox']").first().check();
  await page.waitForTimeout(300);

  await page.getByRole("button", { name: "Back to /jobs" }).click();
  await page.locator("tbody tr").first().getByRole("button", { name: "Delete" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByText("No searches yet. Click Find people to start.")).toBeVisible();

  const sorted = [...hostnames].sort();
  fs.appendFileSync(
    AUDIT_FILE,
    "\n# Browser Request Hostnames (Full Playwright User Journey)\n" + sorted.join("\n") + "\n",
    "utf-8"
  );

  for (const entry of sorted) {
    expect(entry).not.toContain("linkedin");
    expect(entry).not.toContain("licdn");
  }
});
