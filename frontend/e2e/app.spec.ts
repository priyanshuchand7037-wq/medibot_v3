import { test, expect } from "@playwright/test";
import path from "node:path";
import AxeBuilder from "@axe-core/playwright";

test("care outage offers a prominent usable Maps fallback", async ({ page }) => {
  await page.route("**/care/nearby?*", r => r.fulfill({
    status: 503, contentType: "application/json",
    body: JSON.stringify({ detail: "The hospital-listing service is temporarily unavailable after retrying. Your location was accepted. Open Google Maps below to search nearby care." })
  }));
  await page.goto("/");
  await page.getByRole("navigation", { name: "Main tabs" }).getByRole("button", { name: "Find Care" }).click();
  await page.getByLabel("What do you need help with?").fill("Headache");
  await page.getByLabel("Coordinates").fill("28.6139, 77.2090");
  await page.getByRole("button", { name: "Search nearby care" }).click();
  await expect(page.getByRole("alert")).toContainText("Your location was accepted");
  const fallback = page.getByRole("link", { name: /Open nearby .* in Google Maps/ });
  await expect(fallback).toHaveClass(/primary/);
  await expect(fallback).toHaveAttribute("href", /28\.6139/);
  await expect(page.locator(".hospital-card")).toHaveCount(0);
});
test("chat-first tabs, greeting, report correction and photo", async ({
  page,
}, info) => {
  await page.addInitScript(() => localStorage.setItem("medibot-ai-permission-v1", "granted"));
  page.on("dialog", d => d.accept());
  // Exercise the deterministic comparison without sending fixtures to live AI.
  await page.route("**/reports/explain", async r => {
    const body=r.request().postDataJSON();
    expect(body.consent).toBe(true);
    const response=await r.fetch({postData:JSON.stringify({...body,consent:false,book_consent:false})});
    await r.fulfill({response});
  });
  // Exercise the unavailable-photo state regardless of a developer's live key.
  await page.route("**/health", async r => {
    const response = await r.fetch();
    const json = await response.json();
    await r.fulfill({json:{...json,vision_ai:false}});
  });
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Ask Medibot", exact: true }),
  ).toBeVisible();
  await expect(page.locator(".primary-tabs button")).toHaveCount(4);
  await page
    .getByRole("textbox", { name: "Your health question" })
    .fill("hello");
  await page.getByRole("button", { name: "Send question" }).click();
  await expect(page.locator(".answer-text").last()).toContainText("Hello!");
  await page.screenshot({
    path: info.outputPath("chat-redesign.png"),
    fullPage: true,
  });
  await page
    .getByRole("navigation", { name: "Main tabs" })
    .getByRole("button", { name: "Report Explanation" })
    .click();
  await page
    .locator("#upload")
    .setInputFiles(
      path.resolve("../backend/tests/fixtures/synthetic-report.pdf"),
    );
  await page.getByRole("button", { name: "Extract printed values" }).click();
  await expect(page.getByLabel("value 1", { exact: true })).toHaveValue("10.2");
  await page.getByLabel("value 1", { exact: true }).fill("13.2");
  await page
    .getByRole("checkbox", { name: "I checked the test names" })
    .check();
  await page.getByRole("button", { name: "Explain reviewed values" }).click();
  await expect(page.locator(".result-card").first()).toContainText(
    "Within printed range",
  );
  await page.screenshot({
    path: info.outputPath("report-redesign.png"),
    fullPage: true,
  });
  await page
    .getByRole("navigation", { name: "Main tabs" })
    .getByRole("button", { name: "Photo Analysis" })
    .click();
  await expect(
    page.getByText("Photo analysis is currently unavailable"),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});
test("care suggestions, real-data-shaped cards and directions", async ({
  page,
}, info) => {
  await page.route("**/care/nearby?*", (r) =>
    r.fulfill({
      contentType: "application/json",
      body: JSON.stringify({
        places: [
          {
            id: "synthetic",
            name: "SYNTHETIC CLINIC FIXTURE",
            address: "Synthetic test address",
            distance_km: 1.2,
            lat: 12.9,
            lon: 77.6,
            kind: "clinic",
            phone: "Not listed",
            hours: "Not listed",
            speciality: "Not verified",
          },
        ],
      }),
    }),
  );
  await page.goto("/");
  await page
    .getByRole("navigation", { name: "Main tabs" })
    .getByRole("button", { name: "Find Care" })
    .click();
  await page.getByLabel("What do you need help with?").fill("Head");
  await page.getByRole("button", { name: "Headache", exact: true }).click();
  await page.getByLabel("Coordinates").fill("12.9,77.6");
  await page.getByRole("button", { name: "Search nearby care" }).click();
  await page.locator(".place-card-body").click();
  await expect(page.locator(".facility-detail")).toContainText("Rating");
  await expect(
    page.getByRole("link", { name: "Directions to this location" }),
  ).toHaveAttribute("href", /destination=12.9,77.6/);
  await page.screenshot({
    path: info.outputPath("care-redesign.png"),
    fullPage: true,
  });
  expect(
    (
      await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
        .analyze()
    ).violations,
  ).toEqual([]);
});
test("detailed AI stays enabled across reloads and all AI tabs", async ({page}, info) => {
  let prompts=0;
  page.on("dialog", async d => { prompts++; await d.accept(); });
  await page.route("**/health",async r=>{
    const response=await r.fetch();const json=await response.json();
    await r.fulfill({json:{...json,chat_ai:true,vision_ai:true}});
  });
  await page.route("**/chat",r=>{
    const body=r.request().postDataJSON();
    expect(body.consent).toBe(true);expect(body.book_consent).toBe(true);expect(body.detail).toBe("detailed");
    return r.fulfill({json:{answer:"### Synthetic heading\n\n- First point.\n- Second point.\n\n*Sources: 139, 5955, 4239*",mode:"SYNTHETIC FIXTURE",sources:[]}});
  });
  await page.route("**/reports/explain",r=>{
    const body=r.request().postDataJSON();expect(body.consent).toBe(true);expect(body.book_consent).toBe(true);
    return r.fulfill({json:{rows:[],notice:"SYNTHETIC REPORT FIXTURE",overview:{answer:"### Synthetic report explanation",mode:"SYNTHETIC FIXTURE",sources:[]}}});
  });
  await page.route("**/skin",r=>{
    const data=r.request().postData()||"";
    expect(data).toContain('name="consent"\r\n\r\ntrue');expect(data).toContain('name="book_consent"\r\n\r\ntrue');
    return r.fulfill({json:{answer:"### Synthetic photo explanation",mode:"SYNTHETIC FIXTURE",sources:[]}});
  });
  await page.goto("/");
  const send=async(approve=false)=>{
    await page.getByRole("textbox",{name:"Your health question"}).fill("What is anemia?");
    await page.getByRole("button",{name:"Send question"}).click();
    if(approve) await page.getByRole('button',{name:'Agree & send',exact:true}).click();
    await expect(page.locator(".answer-body h3").last()).toContainText("Synthetic heading");
  };
  await expect(page.getByRole('region',{name:'AI sharing permission'})).toHaveCount(0);
  await send(true);
  expect(prompts).toBe(0);
  await expect(page.locator(".answer-body li")).toHaveCount(2);
  await expect(page.locator(".answer-body")).not.toContainText("Sources: 139");
  await expect(page.getByLabel("Answer detail")).toHaveCount(0);
  await expect(page.getByRole("button",{name:"More detail",exact:true})).toHaveCount(0);
  await expect(page.locator(".private-reference-badge")).toHaveCount(0);
  await page.reload();
  await send();
  expect(prompts).toBe(0);
  await page.screenshot({path:info.outputPath("detailed-chat.png"),fullPage:true});
  await page.getByRole("navigation",{name:"Main tabs"}).getByRole("button",{name:"Report Explanation"}).click();
  await page.locator("#upload").setInputFiles(path.resolve("../backend/tests/fixtures/synthetic-report.pdf"));
  await page.getByRole("button",{name:"Extract printed values"}).click();
  await expect(page.getByLabel("value 1",{exact:true})).toHaveValue("10.2");
  await page.getByRole("checkbox",{name:"I checked the test names"}).check();
  await page.getByRole("button",{name:"Explain reviewed values"}).click();
  await expect(page.getByRole("heading",{name:"Synthetic report explanation"})).toBeVisible();
  await page.getByRole("navigation",{name:"Main tabs"}).getByRole("button",{name:"Photo Analysis"}).click();
  await page.locator("#upload").setInputFiles(path.resolve("../backend/tests/fixtures/synthetic-image.png"));
  await page.getByLabel("What have you noticed?").fill("Synthetic photo test, no personal symptoms.");
  await page.getByRole("button",{name:"Explain photo with AI"}).click();
  await expect(page.getByRole("heading",{name:"Synthetic photo explanation"})).toBeVisible();
  expect(prompts).toBe(0);
  await page.getByRole("button",{name:"Privacy & AI settings",exact:true}).click();
  await page.getByRole("button",{name:"Forget AI permission"}).click();
  expect(await page.evaluate(()=>localStorage.getItem("medibot-ai-permission-v1"))).toBeNull();
});

test("typing a question sends nothing until the AI action is submitted",async({page})=>{
  let sent=false;
  await page.route("**/chat",r=>{sent=true;return r.abort();});
  page.on("dialog",d=>d.dismiss());
  await page.goto("/");
  await page.getByRole("textbox",{name:"Your health question"}).fill("What is anemia?");
  await expect(page.getByRole('region',{name:'AI sharing permission'})).toHaveCount(0);
  await expect(page.getByRole("textbox",{name:"Your health question"})).toHaveValue("What is anemia?");
  expect(sent).toBe(false);
});

test('first AI submission waits for permission and supports cancellation',async({page})=>{
  let sent=0;
  await page.route('**/chat',r=>{sent++;return r.fulfill({json:{answer:'Synthetic answer',mode:'SYNTHETIC FIXTURE',sources:[]}});});
  await page.goto('/');
  await page.getByRole('textbox',{name:'Your health question'}).fill('Synthetic question');
  await page.getByRole('button',{name:'Send question'}).click();
  await expect(page.getByRole('region',{name:'AI sharing permission'})).toBeVisible();
  expect(sent).toBe(0);
  await page.getByRole('button',{name:'Cancel',exact:true}).click();
  await expect(page.getByRole('region',{name:'AI sharing permission'})).toHaveCount(0);
  expect(sent).toBe(0);
  await expect(page.getByRole('textbox',{name:'Your health question'})).toHaveValue('Synthetic question');
  await page.getByRole('button',{name:'Send question'}).click();
  await page.getByRole('button',{name:'Agree & send',exact:true}).click();
  await expect(page.locator('.answer-body')).toContainText('Synthetic answer');
  expect(sent).toBe(1);
  expect(await page.evaluate(()=>localStorage.getItem('medibot-ai-permission-v1'))).toBe('granted');
});
