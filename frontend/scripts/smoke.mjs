import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import {randomUUID} from 'node:crypto';
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || undefined,
  args:['--no-sandbox'],
});
try {
  const page=await browser.newPage({viewport:{width:390,height:844}});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(process.env.FRONTEND_URL || 'http://127.0.0.1:5173');
  await page.getByRole('button',{name:'Create account'}).click();
  const email='smoke-'+randomUUID()+'@example.com';
  await page.getByLabel('Full name').fill('Synthetic User');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill('Synthetic-safe-password-2026');
  await page.getByRole('button',{name:'Create account'}).click();
  await page.getByRole('heading',{name:'Synthetic User'}).waitFor();
  if(process.env.SMOKE_CV_PATH){
    await page.locator('input[type=file]').setInputFiles(process.env.SMOKE_CV_PATH);
    await page.getByRole('button',{name:'Upload CV',exact:true}).click();
    await page.getByRole('button',{name:'Analyze',exact:true}).click();
    await page.getByRole('button',{name:'Save & confirm profile'}).waitFor({timeout:120000});
    for(const skill of await page.locator('.skill select').all())await skill.selectOption('confirmed');
    await page.getByRole('button',{name:'Save & confirm profile'}).click();
    await page.getByText('Reviewed profile ready').waitFor();
  }
  await page.getByRole('button',{name:'Discover jobs'}).click();
  await page.getByRole('checkbox',{name:'North Israel only'}).check();
  await page.getByRole('button',{name:'Search',exact:true}).click();
  if(process.env.SMOKE_CV_PATH){
    await page.getByRole('button',{name:'Rank for my profile'}).click();
    await page.getByRole('heading',{name:'Synthetic Python Developer'}).waitFor();
    await page.getByRole('button',{name:'Learning plan',exact:true}).first().click();
    await page.getByText('Full Stack Open',{exact:true}).waitFor();
  }
  await page.getByRole('button',{name:'Career assistant'}).click();
  await page.getByRole('textbox',{name:'Ask a question in Hebrew or English'}).fill('Find jobs in Northern Israel');
  await page.getByRole('button',{name:'Send',exact:true}).click();
  await page.getByText('Here are jobs in the catalog.',{exact:false}).waitFor();
  await page.getByRole('button',{name:'עברית'}).click();
  assert.equal(await page.locator('html').getAttribute('dir'),'rtl');
  await page.getByRole('button',{name:'התנתקות'}).click();
  await page.getByRole('heading',{name:'התחברות'}).waitFor();
  assert.equal(await page.evaluate(()=>localStorage.length),0);
  assert.deepEqual(errors,[]);
  console.log('Browser smoke passed: register, login, job filters, chat, Hebrew RTL, logout, no local storage'+(process.env.SMOKE_CV_PATH?', CV upload, worker analysis, profile review, matching, courses':''));
} finally {
  await browser.close();
}
