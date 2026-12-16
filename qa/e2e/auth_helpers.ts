import { expect, Page } from "@playwright/test";

export async function registerAndLogin(page: Page, prefix = "e2e") {
  const unique = `${prefix}_${Date.now()}_${Math.floor(Math.random() * 10000)}`;
  await page.goto("/register");
  await page.locator("#reg-username").fill(unique);
  await page.locator("#reg-email").fill(`${unique}@example.com`);
  await page.locator("#reg-password").fill("QaStrongPass123!");
  await page.locator("#reg-password2").fill("QaStrongPass123!");
  await page.getByRole("button", { name: "Register" }).click();
  await expect(page).toHaveURL(/\/jobs$/);
  return unique;
}
