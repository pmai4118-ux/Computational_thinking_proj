// Whole-app visual/interaction review on a dedicated local fixture server.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const base = process.env.APP_UI_URL || 'http://127.0.0.1:8025';
const phase = process.env.APP_UI_PHASE || 'after';
const out = path.resolve('../outputs/app-ui', phase);

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH });
  const errors = [], checks = [], interactions = [];
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
    const health = await context.request.get(base + '/health');
    assert.equal((await health.json()).provider, 'fixture');
    const page = await context.newPage();
    page.on('pageerror', error => errors.push(error.message));
    const visit = async (name, url, width, theme = 'light') => {
      await page.setViewportSize({ width, height: 1000 });
      const response = await page.goto(base + url, { waitUntil: 'domcontentloaded' });
      if (response) assert.equal(response.status(), 200, `${name}: ${response.status()}`);
      await page.evaluate(value => { localStorage.setItem('theme', value); document.documentElement.dataset.theme = value; }, theme);
      const host = page.locator('#main-content');
      await host.waitFor();
      if (url === '/learning-path') await page.locator('.lesson-trigger').first().waitFor({ state: 'attached', timeout: 20000 });
      const pending = page.locator('#learning-activity:visible, #summary-status:visible, #review-status:visible, #exercise-status:visible');
      if (await pending.count()) await pending.first().waitFor({ state: 'hidden', timeout: 15000 }).catch(() => {});
      await page.evaluate(() => Promise.race([document.fonts.ready, new Promise(resolve => setTimeout(resolve, 2500))]));
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      const metrics = await page.evaluate(() => {
        const visible = el => el.getClientRects().length > 0;
        const main = document.querySelector('#main-content');
        const paragraphs = [...main.querySelectorAll('p')].filter(visible);
        const textSizes = paragraphs.map(el => parseFloat(getComputedStyle(el).fontSize));
        const mainBounds = main.getBoundingClientRect();
        const nav = document.querySelector('#app-navigation');
        const navBounds = nav?.getBoundingClientRect();
        const active = nav?.querySelector('[aria-current="page"]');
        const activeBounds = active?.getBoundingClientRect();
        return { overflow: document.documentElement.scrollWidth - innerWidth, title: main.querySelector('h1')?.textContent.trim(),
          bodySize: getComputedStyle(document.body).fontSize, smallParagraphs: textSizes.filter(size => size < 16).length,
          minParagraph: Math.min(...textSizes, 99), contentRatio: mainBounds.width / innerWidth,
          contentLeft: mainBounds.left, sidebarCount: document.querySelectorAll('#app-sidebar, #app-sidebar-toggle').length,
          navigationVisible: nav ? getComputedStyle(nav).display !== 'none' : null,
          activeTabVisible: active ? activeBounds.left >= navBounds.left - 1 && activeBounds.right <= navBounds.right + 1 : null };
      });
      checks.push({ name, width, theme, ...metrics });
      assert.equal(metrics.smallParagraphs, 0, `${name} at ${width}px has text below 16px`);
      assert(Math.abs(metrics.contentRatio - .9) < .005, `${name}: content must occupy 90% of viewport: ${JSON.stringify(metrics)}`);
      assert(Math.abs(metrics.contentLeft - width * .05) < 1, `${name}: content must be centered`);
      assert.equal(metrics.sidebarCount, 0, `${name}: global sidebar must be removed`);
      assert.notEqual(metrics.navigationVisible, false, `${name}: top navigation must remain visible`);
      assert.notEqual(metrics.activeTabVisible, false, `${name}: selected tab must be visible`);
      if ([390, 1440].includes(width)) await page.screenshot({ path: path.join(out, `${name}-${width}-${theme}.png`), fullPage: true });
    };
    const checkDialog = async selector => {
      const dialog = page.locator(selector);
      await dialog.waitFor();
      const bounds = await dialog.evaluate(el => {
        const rect = el.getBoundingClientRect();
        return { left: rect.left, right: rect.right, top: rect.top, bottom: rect.bottom,
          width: innerWidth, height: innerHeight, opacity: Number(getComputedStyle(el).opacity) };
      });
      assert(bounds.left >= -1 && bounds.right <= bounds.width + 1 && bounds.top >= -1 && bounds.bottom <= bounds.height + 1, JSON.stringify(bounds));
      assert(bounds.opacity >= .99, 'Reader must remain opaque with reduced motion');
    };
    for (const [name, url] of [['home-public', '/'], ['login', '/auth/login'], ['register', '/auth/register'], ['question-bank-public', '/question-bank']]) {
      for (const width of [320, 390, 1440]) await visit(name, url, width);
    }
    const registered = await context.request.post(base + '/auth/register', { headers: { Origin: base }, form: {
      display_name: 'Kiểm tra toàn app', email: `ui-${Date.now()}@example.test`,
      password: 'Local-Fixture-Only-2026!', password_confirm: 'Local-Fixture-Only-2026!', next: '/setup',
    } });
    assert.equal(registered.status(), 200);
    await visit('dashboard-empty', '/dashboard', 1440);
    await visit('profile-empty', '/profile', 390);
    const createSession = async () => {
      const response = await context.request.post(base + '/api/sessions', { data: {} });
      assert.equal(response.status(), 201, await response.text());
      return response.json();
    };
    const pendingSession = await createSession();
    let session = await createSession();
    const sid = session.session_id, answers = [];
    for (let index = 0; index < session.progress.total_questions; index++) {
      const response = await context.request.post(`${base}/api/sessions/${sid}/answers`, { data: {
        question_id: session.current_question.id, question_version: session.current_question.version,
        client_submission_id: `app-ui-${index}`, text: 'Tôi xác định giả định, phân tích phương án và nêu cách kiểm tra kết quả.\nCần kiểm chứng tính nhất quán khi nhiều yêu cầu đến đồng thời. 🚀',
      } });
      assert.equal(response.status(), 201, await response.text());
      answers.push((await response.json()).answer);
      const next = await context.request.post(`${base}/api/sessions/${sid}/next`, { data: { from_question_index: index } });
      assert.equal(next.status(), 200, await next.text());
      session = await next.json();
    }
    let summary;
    for (let i = 0; i < 40; i++) {
      summary = await (await context.request.get(`${base}/api/sessions/${sid}/summary`)).json();
      if (summary.completed_question_count === 4) break;
      await new Promise(resolve => setTimeout(resolve, 200));
    }
    assert.equal(summary.completed_question_count, 4);
    const caseOutcome = summary.outcomes.find(item => item.category === 'technical_case');
    const replay = await context.request.post(`${base}/sessions/${sid}/answers/${caseOutcome.answer_ref.id}/replay/start?revision=${caseOutcome.answer_ref.revision}`);
    assert.equal(replay.status(), 200, await replay.text());
    const replayUrl = new URL(replay.url()).pathname;
    const jd = await context.request.post(base + '/jd', { form: {
      raw_text: 'Backend Intern. Yêu cầu Python, SQL, PostgreSQL, REST API, transaction và Git. Giải thích cách xử lý giao dịch đồng thời và thiết kế kiểm thử.',
      title: 'Backend Intern — dữ liệu minh họa', company: 'Nhóm thử nghiệm',
    } });
    assert.equal(jd.status(), 200, await jd.text());
    const routes = [['home', '/'], ['dashboard', '/dashboard'], ['question-bank', '/question-bank'], ['interview', '/interview'],
      ['setup', '/setup'], ['workspace', `/sessions/${pendingSession.session_id}`], ['summary', `/sessions/${sid}/summary`],
      ['review', `/sessions/${sid}/review?answer_id=${answers[0].answer_id}&revision=1#detail`],
      ['result-html', `/sessions/${sid}/answers/${answers[0].answer_id}/result?revision=1`],
      ['exercises', `/sessions/${sid}/exercises`], ['history', '/history'], ['profile', '/profile'],
      ['learning', '/learning-path'], ['replays', '/replays'], ['replay-run', replayUrl],
      ['jd', '/jd'], ['jd-result', new URL(jd.url()).pathname], ['account', '/auth/account'], ['notifications', '/notifications']];
    for (const [name, url] of routes) {
      for (const width of [390, 768, 1440]) await visit(name, url, width);
    }
    if (phase === 'after') {
      for (const [name, url] of routes) await visit(name, url, 320);
      for (const name of ['dashboard', 'workspace', 'learning', 'summary', 'profile', 'replay-run', 'account']) {
        const route = routes.find(([key]) => key === name);
        await visit(name, route[1], 1440, 'dark');
      }
      await visit('workspace-form', `/sessions/${pendingSession.session_id}`, 390);
      await page.click('#mode-plain-btn');
      await page.locator('#answer-prose').fill('Nháp cần được giữ nguyên sau khi nâng cấp UI. 🚀');
      await page.reload({ waitUntil: 'domcontentloaded' });
      await page.waitForFunction(() => document.querySelector('#answer-text')?.value.includes('Nháp cần được giữ nguyên'));
      interactions.push('workspace draft restored');
      await visit('question-bank-dialog', '/question-bank', 390);
      await page.locator('.qb-card button').first().click();
      await page.locator('dialog[open]').waitFor();
      await checkDialog('dialog[open]');
      await page.screenshot({ path: path.join(out, 'question-reader-mobile.png'), animations: 'disabled' });
      await page.keyboard.press('Escape');
      assert.equal(await page.locator('dialog[open]').count(), 0);
      interactions.push('question reader and Escape');
      await visit('learning-reader', '/learning-path', 390);
      await page.locator('.lesson-trigger').first().waitFor();
      await page.locator('.lesson-trigger').first().click();
      await page.locator('#lesson-dialog[open]').waitFor();
      await checkDialog('#lesson-dialog[open]');
      await page.screenshot({ path: path.join(out, 'lesson-reader-mobile.png'), animations: 'disabled' });
      await page.keyboard.press('Escape');
      await page.click('#open-learning-settings');
      await page.locator('#learning-settings[open]').waitFor();
      await checkDialog('#learning-settings[open]');
      await page.screenshot({ path: path.join(out, 'learning-settings-mobile.png'), animations: 'disabled' });
      await page.keyboard.press('Escape');
      interactions.push('lesson reader and learning settings');
      const settings = page.locator('#open-app-settings');
      const accountToggle = page.locator('.account-menu > summary');
      await accountToggle.click();
      await settings.scrollIntoViewIfNeeded();
      await settings.focus();
      await page.keyboard.press('Enter');
      await checkDialog('#app-settings-dialog[open]');
      await page.keyboard.press('Escape');
      await page.waitForFunction(() => document.activeElement === document.querySelector('.account-menu > summary'));
      assert.equal(await accountToggle.evaluate(el => el === document.activeElement), true);
      await accountToggle.click();
      const historyTab = page.locator('.account-menu a[href="/history"]');
      await historyTab.focus();
      await page.keyboard.press('Enter');
      await page.waitForURL('**/history');
      assert.equal(await page.locator('.account-menu a[aria-current="page"]').getAttribute('href'), '/history');
      interactions.push('scrollable top navigation, keyboard navigation, settings dialog and focus restoration');
      assert.equal(errors.length, 0, JSON.stringify(errors));
    }
    fs.writeFileSync(path.join(out, 'checks.json'), JSON.stringify({ phase, baseline: '84479f2', fixtureOnly: true, checks, interactions, errors }, null, 2));
    console.log(JSON.stringify({ phase, pages: routes.length + 4, viewports: checks.length, overflows: checks.filter(item => item.overflow > 1), interactions, errors }));
    if (phase === 'after') assert.equal(checks.filter(item => item.overflow > 1).length, 0, 'All app viewports must fit');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
