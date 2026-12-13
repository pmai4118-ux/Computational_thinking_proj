/* Focused Markdown check on the dev layout, using an isolated fixture DB. */
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {spawn}=require('node:child_process');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE_PATH||'playwright');
const root=path.resolve(__dirname,'..');
const out=path.resolve(root,'../outputs/markdown-dev-2026-12-13');
fs.mkdirSync(out,{recursive:true});
const port=26000+Math.floor(Math.random()*2000),base='http://127.0.0.1:'+port;
const server=spawn(path.join(root,'.venv/Scripts/python.exe'),['-m','uvicorn','source.main:create_app','--factory','--host','127.0.0.1','--port',String(port)],{
  cwd:root,windowsHide:true,stdio:['ignore','pipe','pipe'],env:{...process.env,EVALUATION_PROVIDER:'fixture',DATABASE_PATH:path.join(root,'.local','markdown-dev-'+Date.now()+'.sqlite3')},
});
let browser,page,logs='';const checks=[],errors=[],layouts=[];
for(const stream of [server.stdout,server.stderr])stream.on('data',d=>{logs=(logs+d).slice(-2500);});
async function json(response){assert.ok(response.ok(),response.status()+' '+await response.text());return response.json();}
async function open(track='python',locale='vi',hash=''){
  await page.goto(base+'/learning-path?language='+track+'&lang='+locale+hash);
  if(hash)await page.reload();
  await page.locator('#learning-content:visible').waitFor();
  assert.equal(await page.locator('#learning-error:visible').count(),0);
}
(async()=>{
  try{
    let ready=false;
    for(let i=0;i<240;i++){
      if(server.exitCode!==null)throw Error(logs);
      try{if((await fetch(base+'/health')).ok){ready=true;break;}}catch(_){}
      await new Promise(r=>setTimeout(r,250));
    }
    assert.ok(ready,logs);
    browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'});
    const context=await browser.newContext({viewport:{width:1440,height:1000},reducedMotion:'reduce'});
    page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));
    const password='Local-Fixture-Only-9753!';
    const registered=await context.request.post(base+'/auth/register',{headers:{Origin:base},form:{display_name:'Markdown QA',email:'markdown-qa@example.test',password,password_confirm:password,next:'/learning-path'}});
    assert.ok(registered.ok());
    await open();
    for(const track of ['python','java'])for(const locale of ['vi','en'])for(const theme of ['light','dark'])for(const width of [1440,390]){
      await page.evaluate(value=>localStorage.setItem('interviewus.theme',value),theme);
      await page.setViewportSize({width,height:1000});
      await open(track,locale);
      const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1);
      assert.equal(overflow,false);
      layouts.push({track,locale,theme,width});
    }
    checks.push('Dev learning layout loads in 16 track/locale/theme/viewport combinations');
    await page.setViewportSize({width:1440,height:1000});
    for(const locale of ['vi','en']){
      await open('python',locale,'#lesson-PY04');
      assert.ok((await page.locator('.practice-card-copy code').allTextContents()).includes('X-API-Key'));
    }
    await page.locator('.practice-card-copy code').filter({hasText:'X-API-Key'}).scrollIntoViewIfNeeded();
    await page.screenshot({path:path.join(out,'inline-code-fixed.png')});
    checks.push('Actual PY04 practice instructions render inline code in both locales');
    await open('python','vi','#lesson-PY11');
    assert.ok((await page.locator('.practice-card-copy h4 code').allTextContents()).includes('docker-compose up'));
    checks.push('Actual PY11 practice title renders the command as inline code');
    await page.keyboard.press('Escape');
    assert.ok((await context.request.post(base+'/goals',{headers:{Origin:base},form:{track:'python_backend',level:'intern',days:'3'}})).ok());
    const plan=await json(await context.request.post(base+'/api/learning-paths/plan?language=python',{data:{confirm_goal:true,hours_per_week:8,weeks:12,use_profile:false}}));
    await json(await context.request.post(base+'/api/learning-paths/link?language=python&plan_id='+plan.plan_id));
    const active=await json(await context.request.get(base+'/api/learning-paths/active?language=python'));
    const first=active.active_plan.ordered_lessons[0];first.priority=1;
    first.why_this_lesson='### Study focus\nUse **evidence** and `X-API-Key`.\n- Read [Python docs](https://docs.python.org/3/)\n- [Blocked](javascript:alert(1))\n<img src=x onerror=alert(1)>';
    await page.route('**/api/learning-paths/active?*',route=>route.fulfill({json:active}));
    await open('python','en');
    const why=page.locator('.v2-lesson-card__why').first();
    assert.equal(await why.locator('h3').count(),1);
    assert.equal(await why.locator('strong').count(),1);
    assert.equal(await why.locator('code').count(),1);
    assert.equal(await why.locator('a').count(),1);
    assert.equal(await why.locator('a').getAttribute('href'),'https://docs.python.org/3/');
    assert.equal(await why.locator('img').count(),0);
    await why.scrollIntoViewIfNeeded();
    await page.screenshot({path:path.join(out,'personalized-markdown-fixed.png')});
    checks.push('Personalized lesson reasons render structured Markdown and reject active content');
    assert.deepEqual(errors,[]);checks.forEach(x=>console.log('PASS '+x));
  }catch(error){console.error(error.stack+'\n'+logs);process.exitCode=1;}
  finally{
    fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({checks,errors,layouts},null,2));
    if(browser)await browser.close();server.kill();
  }
})();
