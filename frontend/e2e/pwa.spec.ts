import { test, expect } from "@playwright/test";

test("production PWA manifest, worker and offline shell", async ({
  page,
  context,
}) => {
  await page.addInitScript(() => localStorage.setItem("medibot-ai-permission-v1", "granted"));
  await page.goto("http://127.0.0.1:4173");
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "Ask Medibot",
  );
  const manifest = await (
    await page.request.get("http://127.0.0.1:4173/manifest.webmanifest")
  ).json();
  expect(manifest.display).toBe("standalone");
  expect(manifest.icons.map((i: { sizes: string }) => i.sizes)).toEqual(
    expect.arrayContaining(["192x192", "512x512"]),
  );
  await page.evaluate(async () => {
    await Promise.race([navigator.serviceWorker.ready, new Promise((_, reject) => setTimeout(() => reject(new Error("PWA worker did not activate")), 15000))]);
  });
  await page.reload();
  await expect
    .poll(() =>
      page.evaluate(() => Boolean(navigator.serviceWorker.controller)),
    )
    .toBe(true);
  const cached = await page.evaluate(async () => {
    const names = await caches.keys();
    return (
      await Promise.all(
        names.map(async (n) =>
          (await (await caches.open(n)).keys()).map((r) => r.url),
        ),
      )
    ).flat();
  });
  expect(
    cached.some((url) => url.includes("/chat") || url.includes("/reports/")),
  ).toBe(false);
  await context.setOffline(true);
  await page.reload();
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "Ask Medibot",
  );
  await page
    .getByRole("button", { name: "What is anemia?", exact: true })
    .click();
  await expect(page.getByRole("alert")).toContainText("offline");
  await context.setOffline(false);
});
