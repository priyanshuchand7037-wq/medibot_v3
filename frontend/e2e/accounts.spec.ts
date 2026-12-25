import {test,expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

test('verified sign-in, history opt-in, restore, deletion and user separation',async({page},info)=>{
  let user:any=null,hasHistory=true;
  const cid='00000000-0000-4000-8000-000000000001';
  await page.route('**/auth/session',r=>r.fulfill({json:{available:true,user,csrf:user?'SYNTHETIC_CSRF':null}}));
  await page.route('**/auth/login',r=>{const body=r.request().postDataJSON();user={id:body.email,email:body.email,name:body.email.startsWith('alice')?'Alice Fixture':'Bob Fixture',email_verified:true,history_enabled:false};return r.fulfill({json:{user,csrf:'SYNTHETIC_CSRF'}});});
  await page.route('**/auth/preferences',r=>{expect(r.request().headers()['x-csrf-token']).toBe('SYNTHETIC_CSRF');user.history_enabled=r.request().postDataJSON().history_enabled;return r.fulfill({json:{user}});});
  await page.route('**/auth/logout',r=>{user=null;return r.fulfill({json:{message:'Signed out'}});});
  await page.route('**/history?*',r=>r.fulfill({json:{conversations:user?.email==='alice@example.org'&&hasHistory?[{id:cid,title:'ALICE PRIVATE SYNTHETIC CHAT',updated_at:'2026-12-20T12:00:00Z'}]:[]}}));
  await page.route('**/history/'+cid,r=>r.fulfill({json:{id:cid,messages:[{role:'user',content:'ALICE PRIVATE SYNTHETIC CHAT',language:'en'},{role:'assistant',content:'Synthetic saved answer',language:'en',result:{answer:'Synthetic saved answer',mode:'SYNTHETIC SAVED FIXTURE',sources:[]}}]}}));
  await page.route('**/history/'+cid+'/delete',r=>{hasHistory=false;return r.fulfill({json:{message:'Deleted'}});});
  await page.goto('/');
  await page.getByRole('button',{name:'Sign in or create account'}).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.screenshot({path:info.outputPath('signin.png')});
  const signin=async(email:string)=>{await page.getByLabel('Email address',{exact:true}).fill(email);await page.getByLabel('Password',{exact:true}).fill('SYNTHETIC password 123!');await page.getByRole('button',{name:'Sign in',exact:true}).click();await expect(page.getByRole('heading',{name:'Your account'})).toBeVisible();};
  await signin('alice@example.org');
  await page.getByRole('checkbox',{name:/Save my chat history/}).check();
  await page.getByRole('button',{name:'View saved conversations'}).click();
  await expect(page.getByRole('button',{name:/ALICE PRIVATE SYNTHETIC CHAT/}).first()).toBeVisible();
  expect((await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze()).violations).toEqual([]);
  await page.screenshot({path:info.outputPath('history.png')});
  await page.locator('.history-open').click();
  await expect(page.locator('.chat-workspace')).toContainText('Synthetic saved answer');
  await page.getByRole('button',{name:'Open saved history'}).click();
  await page.getByRole('button',{name:'Delete conversation ALICE PRIVATE SYNTHETIC CHAT'}).click();
  await page.getByRole('button',{name:'Delete',exact:true}).click();
  await expect(page.getByRole('heading',{name:'No saved conversations yet'})).toBeVisible();
  await page.getByRole('button',{name:'Account settings',exact:true}).click();
  await page.getByRole('button',{name:'Sign out',exact:true}).click();
  await expect(page.locator('.chat-workspace')).not.toContainText('ALICE PRIVATE');
  await page.getByRole('button',{name:'Sign in or create account'}).click();await signin('bob@example.org');
  await page.getByRole('button',{name:'View saved conversations'}).click();
  await expect(page.getByRole('heading',{name:'No saved conversations yet'})).toBeVisible();
  await expect(page.getByRole('dialog')).not.toContainText('ALICE PRIVATE');
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
});

test('registration validation and email verification do not sign users in prematurely',async({page})=>{
  let registrations=0;
  await page.route('**/auth/session',r=>r.fulfill({json:{available:true,user:null,csrf:null}}));
  await page.route('**/auth/register',r=>{registrations++;return r.fulfill({json:{message:'SYNTHETIC: check email and verify before sign-in.'}});});
  await page.route('**/auth/login',r=>r.fulfill({status:403,json:{detail:'Verify your email first.'}}));
  await page.goto('/');await page.getByRole('button',{name:'Sign in or create account'}).click();
  await page.getByRole('button',{name:'Create an account',exact:true}).click();
  await page.getByLabel('Display name',{exact:true}).fill('Synthetic member');await page.getByLabel('Email address',{exact:true}).fill('fixture@example.org');
  await page.getByLabel('Password',{exact:true}).fill('SYNTHETIC password 123!');await page.getByLabel('Confirm password',{exact:true}).fill('Different password 123!');
  await page.getByRole('button',{name:'Create account',exact:true}).click();await expect(page.getByRole('alert')).toContainText('do not match');expect(registrations).toBe(0);
  await page.getByLabel('Confirm password',{exact:true}).fill('SYNTHETIC password 123!');await page.getByRole('button',{name:'Create account',exact:true}).click();
  await expect(page.getByRole('status')).toContainText('check email');expect(registrations).toBe(1);
  await page.getByLabel('Password',{exact:true}).fill('SYNTHETIC password 123!');await page.getByRole('button',{name:'Sign in',exact:true}).click();
  await expect(page.getByRole('alert')).toContainText('Verify your email');await expect(page.getByRole('button',{name:'Open saved history'})).toHaveCount(0);
});

test('password reset consumes the email code and removes it from the address',async({page})=>{
  await page.route('**/auth/session',r=>r.fulfill({json:{available:true,user:null,csrf:null}}));
  await page.route('**/auth/reset-password',r=>{expect(r.request().postDataJSON().code).toBe('SYNTHETIC_VALID_RESET_CODE');return r.fulfill({json:{message:'SYNTHETIC password changed. Sign in again.'}});});
  await page.goto('/auth/action?mode=resetPassword&oobCode=SYNTHETIC_VALID_RESET_CODE');
  await expect(page).not.toHaveURL(/oobCode/);
  await page.getByLabel('New password',{exact:true}).fill('New synthetic password 123!');await page.getByLabel('Confirm password',{exact:true}).fill('New synthetic password 123!');
  await page.getByRole('button',{name:'Set new password'}).click();await expect(page.getByRole('status')).toContainText('password changed');
  await expect(page.getByLabel('Password',{exact:true})).toHaveValue('');
});

test('unconfigured accounts show a truthful guest state',async({page})=>{
  await page.route('**/auth/session',r=>r.fulfill({json:{available:false,user:null,csrf:null}}));
  await page.goto('/');await page.getByRole('button',{name:'Sign in or create account'}).click();
  await expect(page.getByRole('heading',{name:"Accounts aren't connected yet"})).toBeVisible();
  await expect(page.getByLabel('Password',{exact:true})).toHaveCount(0);
  await page.getByRole('button',{name:'Continue as guest'}).click();await expect(page.getByRole('dialog')).not.toBeVisible();
});
