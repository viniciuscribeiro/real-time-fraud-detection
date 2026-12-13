import { expect, test } from "./fixtures";

test("real event pipeline completes and model evaluation renders measured metrics", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByText("Live", { exact: true })).toBeVisible();
  await page
    .getByRole("spinbutton", { name: "Eventos", exact: true })
    .fill("5");
  await page
    .getByRole("spinbutton", { name: "Seed de teste", exact: true })
    .fill("2026");
  await page.getByRole("button", { name: "Iniciar simulação" }).click();
  await expect(page.getByRole("status")).toContainText(
    "5/5 eventos finalizados",
    { timeout: 30_000 },
  );
  await expect(page.getByRole("status")).toContainText(
    "5 sucessos · 0 falhas · completed",
  );
  await expect(page.getByRole("row").nth(1)).toBeVisible();
  const evaluated = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/evaluate") &&
      response.request().method() === "POST",
  );
  await page.getByRole("button", { name: /Avaliar 1.000 amostras/ }).click();
  const response = await evaluated;
  expect(response.status()).toBe(200);
  const metrics = await response.json();
  expect(metrics.samples).toBe(1000);
  expect(
    metrics.confusion.tp +
      metrics.confusion.fp +
      metrics.confusion.fn +
      metrics.confusion.tn,
  ).toBe(1000);
  await expect(
    page.getByText(`${(metrics.precision * 100).toFixed(2)}%`, { exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
});
