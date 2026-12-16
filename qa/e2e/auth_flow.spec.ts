import { test, expect } from "@playwright/test";
import path from "node:path";

const FIXTURES = path.resolve(__dirname, "../fixtures");
const SCREENSHOTS = path.resolve(__dirname, "../screenshots");

test("auth flow: redirect, wrong password, register, multi-user isolation, logout + back button, expired session, and responsive views", async ({ browser }) => {
  const contextA = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const pageA = await contextA.newPage();

  const consoleErrors: string[] = [];
  const hosts = new Set<string>();
  pageA.on("console", (m) => {
    if (m.type() === "error" && !m.text().includes("status of 401") && !m.text().includes("status of 404")) {
      consoleErrors.push(m.text());
    }
  });
  pageA.on("request", (r) => {
    try {
      const u = new URL(r.url());
      if (u.hostname) hosts.add(u.hostname.toLowerCase());
    } catch {}
  });

  // 1. Opening /jobs while logged out redirects to /login
  await pageA.goto("/jobs");
  await expect(pageA).toHaveURL(/\/login$/);
  await pageA.screenshot({ path: path.join(SCREENSHOTS, "13-login-1280.png"), fullPage: true });

  // Mobile 375px login screenshot
  await pageA.setViewportSize({ width: 375, height: 812 });
  const loginOverflow = await pageA.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(loginOverflow).toBe(false);
  await pageA.screenshot({ path: path.join(SCREENSHOTS, "14-login-375.png"), fullPage: true });
  await pageA.setViewportSize({ width: 1280, height: 800 });

  // 2. Wrong password shows inline error
  await pageA.locator("#login-username").fill("nonexistent_user");
  await pageA.locator("#login-password").fill("WrongPass123!");
  await pageA.getByRole("button", { name: "Log in" }).click();
  await expect(pageA.locator(".alert-error")).toContainText("Invalid username or password.");

  // 3. Register user A
  const userA = `usera_${Date.now()}`;
  await pageA.getByRole("link", { name: "Register" }).click();
  await expect(pageA).toHaveURL(/\/register$/);
  await pageA.screenshot({ path: path.join(SCREENSHOTS, "15-register-1280.png"), fullPage: true });

  await pageA.locator("#reg-username").fill(userA);
  await pageA.locator("#reg-email").fill(`${userA}@example.com`);
  await pageA.locator("#reg-password").fill("StrongPass123!");
  await pageA.locator("#reg-password2").fill("StrongPass123!");
  await pageA.getByRole("button", { name: "Register" }).click();
  await expect(pageA).toHaveURL(/\/jobs$/);

  // 4. User A creates a job
  await pageA.getByRole("button", { name: "Find people" }).click();
  await pageA.locator("#jd-file-input").setInputFiles(path.join(FIXTURES, "jd_valid.txt"));
  await pageA.getByRole("button", { name: "Search Candidates" }).click();
  await expect(pageA).toHaveURL(/\/jobs$/);
  await expect(pageA.locator("tbody tr .status-badge").first()).toHaveText("Done", { timeout: 30000 });

  await pageA.locator("tbody tr").first().getByRole("button", { name: "Show the list" }).click();
  await expect(pageA).toHaveURL(/\/jobs\/\d+\/people$/);
  const userAJobUrl = pageA.url();

  // 5. Second user in second browser context cannot see User A's jobs or access User A's job URL
  const contextB = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const pageB = await contextB.newPage();
  const userB = `userb_${Date.now()}`;
  await pageB.goto("/register");
  await pageB.locator("#reg-username").fill(userB);
  await pageB.locator("#reg-email").fill(`${userB}@example.com`);
  await pageB.locator("#reg-password").fill("StrongPass123!");
  await pageB.locator("#reg-password2").fill("StrongPass123!");
  await pageB.getByRole("button", { name: "Register" }).click();
  await expect(pageB).toHaveURL(/\/jobs$/);
  await expect(pageB.getByText("No searches yet. Click Find people to start.")).toBeVisible();

  await pageB.goto(userAJobUrl);
  await expect(pageB.locator(".alert-error")).toContainText(/No Job matches|Failed to load/);
  await expect(pageB.locator("tbody tr")).toHaveCount(0);
  await contextB.close();

  // 6. Simulated expired session (clear sessionid cookie) redirects to /login with session expired message
  await contextA.clearCookies();
  await pageA.getByRole("button", { name: "Back to /jobs" }).click();
  await expect(pageA).toHaveURL(/\/login$/);
  await expect(pageA.locator(".alert-error")).toContainText("Your session expired. Please log in again.");

  // 7. Log back in, then log out via header menu, verify Back button does not reveal protected data
  await pageA.locator("#login-username").fill(userA);
  await pageA.locator("#login-password").fill("StrongPass123!");
  await pageA.getByRole("button", { name: "Log in" }).click();
  await expect(pageA).toHaveURL(/\/jobs$/);

  // Clean up User A's job first
  await pageA.locator("tbody tr").first().getByRole("button", { name: "Delete" }).click();
  await pageA.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
  await expect(pageA.getByText("No searches yet. Click Find people to start.")).toBeVisible();

  await pageA.locator(".user-menu-trigger").click();
  await pageA.getByRole("menuitem", { name: "Log out" }).click();
  await expect(pageA).toHaveURL(/\/login$/);

  await pageA.goBack();
  await expect(pageA).toHaveURL(/\/login$/);

  await contextA.close();
  for (const h of hosts) {
    expect(h === "localhost" || h === "127.0.0.1").toBe(true);
  }
  expect(consoleErrors).toEqual([]);
});
