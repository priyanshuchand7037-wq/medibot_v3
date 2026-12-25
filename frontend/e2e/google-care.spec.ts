import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("Google dental cards, attribution and directions use returned data", async ({page},info) => {
  await page.route("**/care/photo?token=synthetic",r=>r.fulfill({contentType:"image/svg+xml",body:'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="400" viewBox="0 0 800 400"><rect width="800" height="400" fill="#dce8f2"/><rect x="180" y="80" width="440" height="320" rx="14" fill="#fbfcff"/><path d="M390 110h20v24h24v20h-24v24h-20v-24h-24v-20h24z" fill="#7866b7"/><path d="M220 210h60v60h-60zm100 0h60v60h-60zm100 0h60v60h-60zm100 0h60v60h-60z" fill="#a7bcd3"/><rect x="365" y="310" width="70" height="90" fill="#6c81a2"/><text x="400" y="35" font-family="sans-serif" font-size="20" text-anchor="middle" fill="#304763">SYNTHETIC PHOTO FIXTURE</text></svg>'}));
  await page.route("**/care/config",r=>r.fulfill({json:{provider:"google"}}));
  await page.route("**/care/nearby?*",r=>{
    const url=new URL(r.request().url());
    expect(url.searchParams.get("category")).toBe("dental");
    expect(url.searchParams.has("problem")).toBe(false);
    return r.fulfill({json:{provider:"google",places:[{
      id:"fixture-place-id",name:"SYNTHETIC DENTAL FIXTURE",address:"Synthetic test address",lat:12.901,lon:77.601,
      kind:"Dentist",distance_km:0.16,rating:4.7,rating_count:12,phone:"Not listed",
      hours:"Monday: 9 am – 5 pm",speciality:"Confirm directly",business_status:"Operational",
      maps_url:"https://maps.google.com/?cid=123",
      photo_path:"/care/photo?token=synthetic",photo_authors:[{displayName:"Synthetic Photographer",uri:"https://example.org/photographer"}],
      attributions:[{provider:"SYNTHETIC ATTRIBUTION",providerUri:"https://example.org"}]
    }]}});
  });
  await page.goto("/");
  await page.getByRole("navigation",{name:"Main tabs"}).getByRole("button",{name:"Find Care"}).click();
  await expect(page.getByText("Search shares your coordinates",{exact:false})).toHaveCount(0);
  await page.getByLabel("What do you need help with?").fill("Dental pain");
  await page.getByLabel("Coordinates").fill("12.9,77.6");
  await page.getByRole("button",{name:"Search nearby care"}).click();
  await expect(page.getByRole("img",{name:"Google Maps",exact:true})).toBeVisible();
  await expect(page.locator(".hospital-card")).toContainText("4.7");
  await expect(page.getByRole("img",{name:/photo from Google Maps/})).toBeVisible();
  await expect(page.getByRole("link",{name:"Synthetic Photographer"})).toBeVisible();
  await expect(page.getByRole("link",{name:"Search Google Maps instead"})).toHaveAttribute("href",/dentist/);
  await page.locator(".place-card-body").click();
  const dialog = page.getByRole("dialog",{name:"SYNTHETIC DENTAL FIXTURE",exact:true});
  await expect(dialog).toBeVisible();
  await expect(page.getByRole("button",{name:"Close place details"})).toBeFocused();
  await expect(page.locator(".facility-detail")).toContainText("Monday: 9 am");
  await expect(page.getByRole("link",{name:"Directions to this location"})).toHaveAttribute("href",/destination_place_id=fixture-place-id/);
  await expect(dialog.getByRole("link",{name:"SYNTHETIC ATTRIBUTION"})).toBeVisible();
  expect((await new AxeBuilder({page}).withTags(["wcag2a","wcag2aa","wcag21aa"]).analyze()).violations).toEqual([]);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.screenshot({path:info.outputPath("care-dialog.png")});
  await page.keyboard.press("Escape");
  await expect(dialog).not.toBeVisible();
  await expect(page.locator(".place-card-body")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(dialog).toBeVisible();
  await page.getByRole("button",{name:"Close place details"}).click();
  await expect(dialog).not.toBeVisible();
  await page.getByRole("button",{name:"View SYNTHETIC DENTAL FIXTURE details",exact:true}).click();
  await expect(dialog).toBeVisible();
  await page.mouse.click(2,2);
  await expect(dialog).not.toBeVisible();
});

test("unavailable Google photo keeps a labelled fallback", async ({page})=>{
  await page.route("**/care/config",r=>r.fulfill({json:{provider:"google"}}));
  await page.route("**/care/nearby?*",r=>r.fulfill({json:{places:[{id:"fixture",name:"SYNTHETIC missing photo",kind:"Clinic",address:"Fixture address",distance_km:1,lat:12,lon:77,phone:"Not listed",hours:"Not listed",speciality:"Not verified",photo_path:"/care/photo?token=failed"}]}}));
  await page.route("**/care/photo?token=failed",r=>r.fulfill({status:503,body:"Photo unavailable"}));
  await page.goto("/");
  await page.getByRole("navigation",{name:"Main tabs"}).getByRole("button",{name:"Find Care"}).click();
  await page.getByLabel("What do you need help with?").fill("Headache");
  await page.getByLabel("Coordinates").fill("12,77");
  await page.getByRole("button",{name:"Search nearby care"}).click();
  await expect(page.getByText("No photo available")).toBeVisible();
  await page.locator(".place-card-body").click();
  await expect(page.getByRole("link",{name:"Directions to this location"})).toBeVisible();
});
