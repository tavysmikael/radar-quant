import { expect, test } from "@playwright/test";

test("experimento importado aparece no painel e não se confunde com previsão", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "LUME-SIM" })).toBeVisible();
  await expect(
    page.getByText("Ativo fictício · dados sintéticos"),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "A estratégia não superou comprar e manter." }),
  ).toBeVisible();
  await expect(
    page.getByText("Resultado realizado na simulação · fora da amostra"),
  ).toBeVisible();
  await expect(page.getByText("Os custos eliminaram a vantagem aparente.")).toBeVisible();
  await page.getByRole("button", { name: "Modelo", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Estimativa de alta em 5 pregões" }),
  ).toBeVisible();
  await expect(page.getByText(/Não é resultado realizado/)).toBeVisible();
  await page.getByRole("button", { name: "Cotações", exact: true }).click();
  await expect(
    page.getByRole("img", { name: "Fechamento diário" }),
  ).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.locator("body").evaluate((element) => element.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await page.getByLabel("Ambiente").selectOption("local");
  await expect(
    page.getByRole("heading", { name: "Pesquisa local" }),
  ).toBeVisible();
  await expect(page.getByRole("alert")).toHaveText(
    "Este ambiente ou série não está disponível.",
  );
});
