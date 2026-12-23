// The site's main flow: find a recipe from the home page and read it. Each page visited is checked for
// accessibility violations. `--grep @critical` runs only these.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

async function expectAccessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations).toEqual([]);
}

test("search finds a recipe and its page shows how to cook it", { tag: "@critical" }, async ({ page }) => {
  await page.goto("/");
  await expectAccessible(page);

  await page.getByPlaceholder("Search recipes…").fill("bhuna keema");
  await expect(page.getByText(/^\d+ recipes? found$/)).toBeVisible(); // the count grows with the collection
  await page.getByRole("heading", { level: 2, name: "Bhuna Keema" }).click();

  await expect(page).toHaveURL(/\/recipe\/bhuna-keema$/);
  await expect(page.getByRole("heading", { level: 1, name: "Bhuna Keema" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Ingredients" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Instructions" })).toBeVisible();
  await expectAccessible(page);
});

test("a category lists only its recipes", { tag: "@critical" }, async ({ page }) => {
  await page.goto("/");
  const all = await page.locator("article").count();
  await page.getByRole("link", { name: "Vegetarian", exact: true }).click();

  await expect(page).toHaveURL(/\/category\/Vegetarian$/);
  const cards = page.locator("article");
  await expect(page.getByRole("heading", { level: 2, name: "Vegetarian", exact: true })).toBeVisible();
  const shown = await cards.count();
  expect(shown).toBeGreaterThan(0);
  expect(shown).toBeLessThan(all);
  await expectAccessible(page);
});
