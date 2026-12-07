import { expect, test } from "@playwright/test";

test("la page d'accueil répond et affiche CODA", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle(/CODA/);
  await expect(page.getByRole("heading", { level: 1, name: "CODA" })).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("lang", "fr");
});
