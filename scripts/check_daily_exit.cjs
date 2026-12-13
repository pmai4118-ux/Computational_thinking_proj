/* Focused Markdown check on the dev layout, using an isolated fixture DB. */
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {spawn}=require('node:child_process');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE_PATH||'playwright');
const root=path.resolve(__dirname,'..');
const out=path.resolve(root,'../outputs/daily-exit-2026-12-13');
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
    const goal = {headers:{Origin:base},form:{track:'python_backend',level:'intern',days:'3'}};
    await context.request.post(base+'/goals',goal);
    async function plan(hours,days,weeks=12){
      await context.request.post(base+'/goals',{headers:{Origin:base},form:{...goal.form,days:String(days)}});
      const made=await json(await context.request.post(base+'/api/learning-paths/plan?language=python',{data:{confirm_goal:true,hours_per_week:hours,weeks,use_profile:false}}));
      await json(await context.request.post(base+'/api/learning-paths/link?language=python&plan_id='+made.plan_id));
      return (await json(await context.request.get(base+'/api/learning-paths/active?language=python'))).active_plan;
    }
    const wide=await plan(8,3);
    const small=await plan(1,7);
    assert.deepEqual(small.weekly_tasks.map(t=>t.item_key),wide.weekly_tasks.map(t=>t.item_key));
    assert.equal(new Set(small.weekly_tasks.map(t=>t.item_key)).size,small.weekly_tasks.length);
    assert.ok(small.weekly_tasks.length>small.daily_tasks.length);
    for(const built of [wide,small]){
      const occupied=[...new Set(built.weekly_tasks.map(t=>t.week))].sort((a,b)=>a-b);
      assert.deepEqual(occupied,Array.from({length:occupied.length},(_,i)=>i+1));
    }
    const four=await plan(8,3,4);
    assert.equal(four.configured_weeks,4);
    assert.deepEqual([...new Set(four.weekly_tasks.map(t=>t.week))].filter(w=>w<=4).sort((a,b)=>a-b),[1,2,3,4]);
    await open();
    assert.equal(await page.locator('[data-calendar-week]').count(),4);
    const shortened=await plan(8,3,8);
    assert.equal(shortened.configured_weeks,8);
    assert.notDeepEqual(four.weekly_tasks.map(t=>[t.item_key,t.week,t.day]),shortened.weekly_tasks.map(t=>[t.item_key,t.week,t.day]));
    await open();
    const scheduled=Array.from({length:8},(_,i)=>i+1);
    assert.deepEqual([...new Set(shortened.weekly_tasks.map(t=>t.week))].filter(w=>w<=8).sort((a,b)=>a-b),scheduled);
    assert.equal(await page.locator('[data-calendar-week]').count(),scheduled.length);
    assert.match(await page.locator('#calendar-work-summary').innerText(),/Kế hoạch 8 tuần/);
    assert.equal(await page.locator('[data-calendar-week="8"]').count(),scheduled.includes(8)?1:0);
    assert.match(await page.locator('[data-calendar-week="1"] span').innerText(),/\d{2}\/\d{2}.*\d{2}\/\d{2}/);
    const dates=await page.locator('[data-calendar-week="1"] span').innerText();
    await page.reload();
    await page.locator('[data-calendar-week="8"]').waitFor();
    assert.equal(await page.locator('[data-calendar-week="1"] span').innerText(),dates);
    await page.locator('[data-calendar-week="'+scheduled.at(-1)+'"]').click();
    assert.equal(await page.locator('#week-view-next').isDisabled(),true);
    if(scheduled.length>1){
      await page.locator('#week-view-prev').click();
      assert.match(await page.locator('#today-dialog-title').innerText(),new RegExp(String(scheduled.at(-2))));
      await page.locator('#week-view-next').click();
    }
    await page.screenshot({path:path.join(out,'configured-eight-weeks.png')});
    await page.keyboard.press('Escape');
    await plan(1,7);
    checks.push('Study calendar assigns logical tasks instead of enforcing time estimates');
    await open();
    assert.match(await page.locator('.v2-today-browse-link').innerText(),/Duyệt bài học/);
    assert.equal(await page.locator('.v2-today-browse-link').getAttribute('href'),'#path-canvas-section');
    await page.locator('#start-next-daily-btn').click();
    await page.locator('#today-schedule-dialog[open]').waitFor();
    assert.equal(await page.locator('#today-panel-tasks').isVisible(),true);
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('#open-today-schedule').count(),0);
    assert.equal(await page.locator('.study-context a[href*="dash-streak"]').count(),0);
    assert.ok(await page.locator('.study-week-tag').count()>0);
    await page.locator('[data-calendar-week="2"]').click();
    assert.match(await page.locator('#today-dialog-title').innerText(),/2/);
    const weekRows=small.weekly_tasks.filter(t=>t.week===2);
    const days=[...new Set(weekRows.map(t=>t.day))].sort((a,b)=>a-b);
    assert.equal(await page.locator('.study-session-select').count(),days.length);
    assert.equal(await page.locator('.study-session-column').count(),1);
    assert.equal(await page.locator('#today-panel-week').evaluate(el=>getComputedStyle(el).gridTemplateColumns.split(' ').length),2);
    for(const day of days){
      await page.locator('[data-session-day="'+day+'"]').click();
      assert.equal(await page.locator('[data-session-day="'+day+'"]').getAttribute('aria-pressed'),'true');
      assert.equal(await page.locator('.study-session-open').count(),weekRows.filter(t=>t.day===day).length);
      assert.match(await page.locator('#study-session-detail-title').innerText(),new RegExp(String(day)));
    }
    const desktopDialog=await page.locator('#today-schedule-dialog').boundingBox();
    assert.ok(desktopDialog.width>1000);
    const compactCard=await page.locator('.study-session-task').first().boundingBox();
    assert.ok(compactCard.height<105,'Desktop task card should remain compact');
    const cardTitle=await page.locator('.study-session-task .v2-today-week-card__title').first().boundingBox();
    const cardAction=await page.locator('.study-task-footer').first().boundingBox();
    assert.ok(cardAction.x>cardTitle.x+cardTitle.width,'Action sits beside the title on desktop');
    await page.screenshot({path:path.join(out,'weekly-tasks.png')});
    await page.locator('.study-session-open').first().click();
    await page.locator('#lesson-dialog[open]').waitFor();
    await page.keyboard.press('Escape');
    const magic=small.weekly_tasks.find(t=>t.title.includes('__enter__') && t.week<=small.configured_weeks);
    assert.ok(magic);
    while(!(await page.locator('[data-calendar-week="'+magic.week+'"]').count())) await page.locator('#calendar-next').click();
    await page.locator('[data-calendar-week="'+magic.week+'"]').click();
    await page.locator('[data-session-day="'+magic.day+'"]').click();
    assert.ok((await page.locator('.study-session-task code').allTextContents()).includes('__enter__'));
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.locator('#today-panel-week').evaluate(el=>getComputedStyle(el).gridTemplateColumns.split(' ').length),1);
    await page.screenshot({path:path.join(out,'weekly-columns-mobile.png')});
    await page.setViewportSize({width:1440,height:1000});

    await page.keyboard.press('Escape');
    checks.push('Weekly two-pane view includes all configured weeks and date ranges; separate today and browse actions');
    const state=await json(await context.request.get(base+'/api/dashboard'));
    assert.equal(state.goal.weekly_days,7);
    assert.equal(state.goal.pending_days,null);
    checks.push('Updated weekly frequency applies immediately');
    const beforeDay=(await json(await context.request.get(base+'/api/learning-paths/active?language=python'))).active_plan;
    const todayKeys=beforeDay.daily_tasks.map(t=>t.item_key);
    const todaysLessons=new Set(beforeDay.daily_tasks.map(t=>t.lesson_id));
    const futureTask=[...beforeDay.weekly_tasks].reverse().find(t=>!todaysLessons.has(t.lesson_id));
    assert.ok(futureTask);
    await open('python','vi','#lesson-'+futureTask.lesson_id);
    await page.locator('#lesson-dialog[open]').waitFor();
    await page.locator('#lesson-complete').check();
    await page.locator('#study-celebration:popover-open').waitFor();
    assert.match(await page.locator('#study-celebration-title').innerText(),/hoàn thành bài học/);
    await page.screenshot({path:path.join(out,'lesson-celebration.png')});
    const afterFuture=(await json(await context.request.get(base+'/api/learning-paths/active?language=python'))).active_plan;
    assert.deepEqual(afterFuture.daily_tasks.map(t=>t.item_key),todayKeys);
    assert.ok(afterFuture.weekly_tasks.filter(t=>t.lesson_id===futureTask.lesson_id).every(t=>t.completed));
    await page.locator('#study-celebration-close').click();
    await page.keyboard.press('Escape');
    await page.locator('[data-calendar-week="'+futureTask.week+'"]').click();
    await page.locator('[data-session-day="'+futureTask.day+'"]').click();
    assert.ok(await page.locator('.study-session-task.is-done').count()>0);
    assert.doesNotMatch(await page.locator('#today-panel-week').innerText(),/~\d+|phút/);
    await page.screenshot({path:path.join(out,'future-lesson-completed.png')});
    await page.keyboard.press('Escape');
    await json(await context.request.put(base+'/api/learning-paths/progress',{data:{language:'python',item_key:'lesson:'+futureTask.lesson_id,completed:false}}));
    const nextUrl=base+'/api/learning-paths/next-study-day?language=python&plan_id='+beforeDay.plan_id+'&day_index='+beforeDay.study_day_index;
    assert.equal((await context.request.post(nextUrl)).status(),409);
    for(const task of beforeDay.daily_tasks){
      assert.notEqual(task.kind,'practice_question');
      await json(await context.request.put(base+'/api/learning-paths/progress',{data:{language:'python',item_key:task.item_key,completed:true}}));
    }
    await page.emulateMedia({reducedMotion:'reduce'});
    await open();
    await page.locator('#study-celebration:popover-open').waitFor();
    assert.match(await page.locator('#study-celebration-title').innerText(),/nhiệm vụ học tập hôm nay/);
    assert.equal(await page.locator('.learning-fireworks').count(),0);
    await page.locator('#start-next-daily-btn').click();
    await page.locator('#study-next-day').waitFor({state:'visible'});
    await page.screenshot({path:path.join(out,'daily-completion-next.png')});
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    await page.screenshot({path:path.join(out,'daily-completion-mobile.png')});
    await page.setViewportSize({width:1440,height:1000});
    await page.locator('#study-next-day').click();
    await page.locator('#study-next-day').waitFor({state:'hidden'});
    const advanced=(await json(await context.request.get(base+'/api/learning-paths/active?language=python'))).active_plan;
    assert.ok(advanced.study_day_index>beforeDay.study_day_index);
    assert.equal((await context.request.post(nextUrl)).status(),409);
    await open();
    const persistedDay=(await json(await context.request.get(base+'/api/learning-paths/active?language=python'))).active_plan;
    assert.equal(persistedDay.study_day_index,advanced.study_day_index);
    assert.equal(await page.locator('#study-celebration:popover-open').count(),0);
    await page.emulateMedia({reducedMotion:'no-preference'});
    checks.push('Future completion stays in its assigned slot; saved celebrations and explicit next-day advance persist');
    const beforeFinish=(await json(await context.request.get(base+'/api/learning-paths/active?language=python'))).active_plan;
    for(const id of new Set(beforeFinish.weekly_tasks.map(t=>t.lesson_id))){
      await json(await context.request.put(base+'/api/learning-paths/progress',{data:{language:'python',item_key:'lesson:'+id,completed:true}}));
    }
    const finished=(await json(await context.request.get(base+'/api/learning-paths/active?language=python'))).active_plan;
    assert.equal(finished.plan_completed,true);
    assert.equal(finished.weekly_tasks.length,beforeFinish.weekly_tasks.length);
    assert.equal(finished.next_study_day,null);
    await open();
    if(await page.locator('#study-celebration:popover-open').count()) await page.locator('#study-celebration-close').click();
    assert.match(await page.locator('#today-checklist-heading').innerText(),/Đã hoàn thành/);
    assert.equal(await page.locator('#today-done-counter').isVisible(),true);
    assert.equal(await page.locator('[data-calendar-week="1"]').getAttribute('data-study-status'),'completed');
    await page.screenshot({path:path.join(out,'completed-plan-visible.png')});
    await page.locator('[data-calendar-week="1"]').click();
    assert.ok(await page.locator('.study-session-task.is-done').count()>0);
    assert.match(await page.locator('#week-view-summary').innerText(),/Đã hoàn thành/);
    await page.locator('#today-schedule-dialog').evaluate(el=>Promise.all(el.getAnimations().map(animation=>animation.finished)));
    await page.screenshot({path:path.join(out,'completed-week-visible.png')});
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    await page.screenshot({path:path.join(out,'completed-week-mobile.png')});
    await page.setViewportSize({width:1440,height:1000});
    await page.keyboard.press('Escape');
    await page.reload();
    await page.locator('[data-calendar-week="1"][data-study-status="completed"]').waitFor();
    checks.push('Completed plans, weeks, sessions and tasks remain visible after reload; occupied weeks are consecutive');

    const session=await json(await context.request.post(base+'/api/sessions',{data:{language:'en'}}));
    const url=base+'/api/sessions/'+session.session_id;
    const payload={question_id:session.current_question.id,question_version:session.current_question.version,text:'Temporary **draft**'};
    await json(await context.request.put(url+'/draft',{data:payload}));
    await page.goto(base+'/sessions/'+session.session_id+'?lang=vi');
    await page.locator('#workspace-back').click();
    await page.locator('#workspace-leave-discard').click();
    await page.waitForURL(base+'/');
    await page.goto(base+'/history');
    assert.equal(await page.locator('a[href*="'+session.session_id+'"]').count(),0);
    checks.push('Discard exit does not add an unsaved interview to history');
    await page.goto(base+'/sessions/'+session.session_id+'?lang=vi');
    await page.locator('#workspace-back').click();
    await page.locator('#workspace-leave-confirm').click();
    await page.waitForURL(base+'/');
    await page.goto(base+'/history');
    assert.ok(await page.locator('a[href*="'+session.session_id+'"]').count()>0);
    checks.push('Save and exit explicitly preserves the session in history');
    await open();
    assert.match(await page.locator('#start-next-daily-label').innerText(),/Lộ trình hôm nay/);
    await page.locator('#start-next-daily-btn').click();
    await page.locator('#today-schedule-dialog[open]').waitFor();
    assert.equal(await page.locator('#today-panel-tasks').isVisible(),true);
    await page.keyboard.press('Escape');
    await page.locator('.v2-today-browse-link').click();
    assert.equal(await page.locator('#today-schedule-dialog').isVisible(),false);
    assert.equal(new URL(page.url()).hash,'#path-canvas-section');
    const practice=await json(await context.request.post(base+'/api/questions/case.c03.inventory_race.v1/practice'));
    const attempt=await json(await context.request.get(base+'/api/sessions/'+practice.session_id));
    const cq=attempt.current_question;
    await json(await context.request.post(base+'/api/sessions/'+practice.session_id+'/answers',{data:{question_id:cq.id,question_version:cq.version,client_submission_id:'qa-status-answer',text:'Use an atomic update in a transaction, check affected rows and enforce stock nonnegative. **Submitted example**.'}}));
    await json(await context.request.post(base+'/api/sessions/'+practice.session_id+'/next',{data:{from_question_index:0}}));
    await page.goto(base+'/question-bank?lang=vi');
    await page.locator('.qb-card').first().waitFor();
    assert.ok(await page.locator('.practice-state').count()>0);
    const allCount=await page.locator('.qb-card:visible').count();
    const doneCount=await page.locator('.qb-card[data-practiced="true"]').count();
    assert.ok(doneCount>0 && doneCount<allCount);
    await page.locator('[data-completion="done"]').click();
    assert.equal(await page.locator('.qb-card:visible').count(),doneCount);
    assert.equal(await page.locator('.qb-card[data-practiced="false"]:visible').count(),0);
    assert.equal(new URL(page.url()).searchParams.get('completion'),'done');
    await page.reload();
    await page.locator('[data-completion="done"][aria-pressed="true"]').waitFor();
    assert.equal(await page.locator('.qb-card:visible').count(),doneCount);
    await page.locator('[data-completion="not_done"]').click();
    assert.equal(await page.locator('.qb-card:visible').count(),allCount-doneCount);
    assert.equal(await page.locator('.qb-card[data-practiced="true"]:visible').count(),0);
    await page.locator('[data-completion="all"]').click();
    assert.equal(await page.locator('.qb-card:visible').count(),allCount);
    const filterBox=await page.locator('.qb-completion-filter').boundingBox();
    const barBox=await page.locator('.qb-results-bar').boundingBox();
    assert.ok(Math.abs(filterBox.x+filterBox.width-barBox.x-barBox.width)<2);
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    await page.screenshot({path:path.join(out,'question-bank-filter-mobile.png')});
    await page.setViewportSize({width:1440,height:1000});
    await page.screenshot({path:path.join(out,'question-bank-cards.png')});
    await page.locator('[data-open-question]').first().click();
    await page.locator('#qb-modal').waitFor({state:'visible'});
    await page.goto(base+'/replays?lang=vi');
    await page.locator('.replay-case-card').first().waitFor();
    await page.screenshot({path:path.join(out,'replay-cards.png')});
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    await page.screenshot({path:path.join(out,'replay-cards-mobile.png')});
    assert.deepEqual(errors,[]);checks.forEach(x=>console.log('PASS '+x));
  }catch(error){console.error(error.stack+'\n'+logs);process.exitCode=1;}
  finally{
    fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({checks,errors,layouts},null,2));
    if(browser)await browser.close();server.kill();
  }
})();
