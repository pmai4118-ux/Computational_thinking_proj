/* Isolated fixture app: verifies real VI/EN switching, forms and guarded drafts. */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const root = path.resolve(__dirname, '..');
const out = path.resolve(root, '../outputs/full-language');
const port = 18000 + Math.floor(Math.random() * 10000);
const base = `http://127.0.0.1:${port}`;
const db = path.join(root, '.local', `language-qa-${Date.now()}.sqlite3`);
fs.mkdirSync(path.dirname(db), { recursive: true });
fs.mkdirSync(out, { recursive: true });
const server = spawn(path.join(root, '.venv/Scripts/python.exe'), ['-m', 'uvicorn', 'source.main:create_app', '--factory', '--host', '127.0.0.1', '--port', String(port)], {
  cwd: root, windowsHide: true,
  env: { ...process.env, EVALUATION_PROVIDER: 'fixture', DATABASE_PATH: db },
  stdio: ['ignore', 'pipe', 'pipe'],
});
let logs = '';
server.on('error', error => { logs += `Server spawn failed: ${error.message}`; });
server.stdout.on('data', data => { logs = (logs + data).slice(-4000); });
server.stderr.on('data', data => { logs = (logs + data).slice(-4000); });
const checks = [], errors = [];
let browser;
async function check(name, fn) { await fn(); checks.push(name); console.log(`PASS ${name}`); }
async function ready() {
  for (let index = 0; index < 240; index++) {
    if (server.exitCode !== null) throw new Error(logs);
    try { if ((await fetch(`${base}/health`)).ok) return; } catch { /* Startup only. */ }
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  throw new Error(`Preview did not start: ${logs}`);
}
(async () => {
  try {
    await ready();
    const chrome = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
    browser = await chromium.launch({ headless: true, ...(fs.existsSync(chrome) ? { executablePath: chrome } : {}) });
    const context = await browser.newContext({ viewport: { width: 1366, height: 960 }, reducedMotion: 'reduce' });
    const page = await context.newPage();
    page.on('pageerror', error => errors.push(error.message));
    page.on('dialog', async dialog => { errors.push(`Unexpected dialog: ${dialog.type()}`); await dialog.dismiss(); });
    await check('Bank follows the system locale: 48 logical questions, no language-filter override', async () => {
      await page.goto(`${base}/question-bank?lang=vi&question_language=en`);
      assert.equal(await page.locator('.qb-card').count(), 48);
      assert.equal(await page.locator('#qb-language').count(), 0);
      assert.equal(await page.locator('.qb-card[data-language="vi"]').count(), 48);
      await page.locator('.site-header [data-lang-mode="en"]').click();
      await page.waitForFunction(() => document.documentElement.lang === 'en' && document.querySelectorAll('.qb-card[data-language="en"]').length === 48);
      await page.evaluate(() => document.fonts.ready);
      assert.equal(await page.locator('.qb-card:not([hidden])').count(), 48);
      assert.equal(await page.locator('.qb-card[data-id="prog.c02.mutable_default_arg.en.v1"] .qb-card__title').innerText(), 'Mutable default arguments');
      assert.ok(!/[đĐàáảãạăâêôơưịếệốộứự]/.test(await page.locator('main').innerText()), 'English bank still contains Vietnamese UI/content');
      const snippets = await page.locator('.qb-card__excerpt').allTextContents();
      assert.ok(snippets.every(text => !/[đĐàáảãạăâêôơưịếệốộứự]/.test(text)));
      await page.setViewportSize({ width: 390, height: 844 });
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      await page.screenshot({ path: path.join(out, 'question-bank-en-mobile.png'), fullPage: false });
      await page.setViewportSize({ width: 1366, height: 960 });
    });
    await check('Auth switches in place and preserves password and validation', async () => {
      await page.goto(`${base}/auth/register?lang=vi`);
      await page.locator('#auth-name').fill('Language QA');
      await page.locator('#auth-email').fill('qa@example.test');
      await page.locator('#auth-password').fill('Test-User!2026-Strong');
      await page.locator('#auth-password-confirm').fill('wrong-password');
      await page.locator('.auth-submit').click();
      await page.locator('[data-lang-mode="en"]').click();
      assert.equal(await page.locator('#auth-password').inputValue(), 'Test-User!2026-Strong');
      assert.equal(await page.locator('#auth-name').inputValue(), 'Language QA');
      assert.equal(await page.locator('#auth-heading').innerText(), 'Create account');
      assert.ok(!(await page.title()).includes('<span'));
      assert.equal(await page.title(), 'Create account — interviewUS');
      assert.match(await page.locator('#auth-confirm-error').innerText(), /match/i);
      await page.locator('[data-password-toggle="auth-password"]').click();
      assert.match(await page.locator('[data-password-toggle="auth-password"]').getAttribute('aria-label'), /^Hide /);
      await page.locator('[data-lang-mode="vi"]').click();
      assert.equal(await page.locator('#auth-password').inputValue(), 'Test-User!2026-Strong');
      await page.locator('#auth-password-confirm').fill('Test-User!2026-Strong');
      await page.locator('.auth-submit').click();
      await page.waitForURL(url => !url.pathname.endsWith('/register'));
    });
    await check('Session language selection is independent from UI and English blueprint works', async () => {
      await page.goto(`${base}/setup?lang=vi`);
      await page.locator('#language-select').selectOption('en');
      await page.locator('.site-header [data-lang-mode="en"]').click();
      assert.equal(await page.locator('#language-select').inputValue(), 'en');
      assert.match(await page.locator('#selected-mode-hint').innerText(), /Selected:/);
      await page.locator('.site-header [data-lang-mode="vi"]').click();
      assert.equal(await page.locator('#language-select').inputValue(), 'en');
      const created = await context.request.post(`${base}/api/sessions`, { data: { language: 'en' } });
      assert.equal(created.status(), 201);
      const session = await created.json();
      assert.equal(session.current_question.language, 'en');
      await page.goto(`${base}/sessions/${session.session_id}?lang=vi`);
      const families = JSON.parse(fs.readFileSync(path.join(root, 'data/localization/question_families.json'), 'utf8')).families;
      const family = families.find(item => item.variants.en?.id === session.current_question.id);
      const questions = (await (await context.request.get(`${base}/api/questions`)).json()).questions;
      const originalVi = questions.find(item => item.id === family.variants.vi.id);
      const shownPrompt = (await page.locator('.workspace-question__prompt').getAttribute('data-raw-markdown')) || (await page.locator('.workspace-question__prompt').innerText());
      assert.equal(shownPrompt, originalVi.prompt);
      await page.locator('.argument-box__heading-input').first().waitFor();
      assert.deepEqual(await page.locator('.argument-box__heading-input').evaluateAll(inputs => inputs.map(input => input.value)), ['Luận điểm 1', 'Luận điểm 2', 'Luận điểm 3']);
      await page.screenshot({ path: path.join(out, 'workspace-vi.png'), fullPage: false });
    });
    let submissions = 0, evaluations = 0;
    page.on('request', request => {
      if (request.method() !== 'POST') return;
      if (/\/answers$/.test(new URL(request.url()).pathname)) submissions++;
      if (/evaluate/.test(request.url())) evaluations++;
    });
    const answer = 'Draft unchanged 🧪 — giữ tiếng Việt and <script>alert(1)</script>.';
    await check('Switching workspace flushes latest input before reload without submitting or evaluating', async () => {
      if (await page.locator('#mode-plain-btn').isVisible()) await page.locator('#mode-plain-btn').click();
      await page.locator('#answer-text').fill(answer);
      await page.locator('.site-header [data-lang-mode="en"]').click();
      await page.waitForFunction(() => document.documentElement.lang === 'en');
      assert.equal(await page.locator('.site-nav__link[href="/interview"]').innerText(), 'Interview');
      if (await page.locator('#mode-plain-btn').isVisible()) await page.locator('#mode-plain-btn').click();
      assert.equal(await page.locator('#answer-text').inputValue(), answer);
      assert.equal(submissions, 0);
      assert.equal(evaluations, 0);
    });
    await check('Failed draft save blocks language navigation and retains editable answer', async () => {
      await page.route('**/api/sessions/*/draft', route => route.abort());
      await page.locator('#answer-text').fill(answer + ' offline');
      const oldUrl = page.url();
      await page.locator('.site-header [data-lang-mode="vi"]').click();
      await page.waitForFunction(() => document.querySelector('#locale-status')?.getAttribute('role') === 'alert');
      assert.equal(page.url(), oldUrl);
      assert.equal(await page.locator('html').getAttribute('lang'), 'en');
      assert.equal(await page.locator('#answer-text').inputValue(), answer + ' offline');
      assert.equal(await page.locator('#answer-text').getAttribute('readonly'), null);
      await page.unroute('**/api/sessions/*/draft');
      await page.locator('.site-header [data-lang-mode="vi"]').click();
      await page.waitForFunction(() => document.documentElement.lang === 'vi');
      assert.equal(submissions, 0);
      assert.equal(evaluations, 0);
    });
    await check('Learning plan form retains selections and Python/Java track on UI switch', async () => {
      await page.goto(`${base}/learning-path?language=java&lang=vi`);
      await page.locator('#learning-content').waitFor({ state: 'visible' });
      await page.locator('#open-learning-settings').click();
      await page.locator('#learning-hours').fill('7');
      // Call the same public handler while a modal makes header controls inert.
      await page.evaluate(() => window.__I18N__.requestLocaleChange('en'));
      assert.equal(await page.locator('#learning-hours').inputValue(), '7');
      assert.equal(new URL(page.url()).searchParams.get('language'), 'java');
      assert.equal(await page.locator('html').getAttribute('lang'), 'en');
    });
    await check('Keyboard, display settings, account and JD preserve form data across VI/EN', async () => {
      await page.goto(`${base}/jd?lang=vi`);
      const text = 'Synthetic JD: Java, SQL and testing. Giữ nguyên nội dung.';
      await page.locator('#jd-raw-text').fill(text);
      await page.locator('.site-header [data-lang-mode="en"]').focus();
      await page.keyboard.press('Enter');
      await page.waitForFunction(() => document.documentElement.lang === 'en');
      assert.equal(await page.locator('#jd-raw-text').inputValue(), text);
      await page.locator('.account-menu > summary').click();
      await page.locator('#open-app-settings').click();
      await page.locator('#app-settings-dialog [data-theme-mode="dark"]').click();
      await page.locator('#app-settings-dialog [data-lang-mode="vi"]').click();
      assert.equal(await page.locator('.site-header [data-lang-mode="vi"]').getAttribute('aria-pressed'), 'true');
      assert.equal(await page.locator('#jd-raw-text').inputValue(), text);
      assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
      await page.locator('#done-app-settings').click();
      await page.goto(`${base}/auth/account?lang=vi`);
      const name = page.locator('input[name="display_name"]').first();
      await name.fill('Unsaved profile name');
      await page.locator('.site-header [data-lang-mode="en"]').click();
      assert.equal(await name.inputValue(), 'Unsaved profile name');
      await page.setViewportSize({ width: 390, height: 844 });
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    });
    await check('Home, lesson modal and historical summary/review switch actual content', async () => {
      await page.goto(`${base}/?lang=en`);
      assert.match(await page.locator('.home-hero').innerText(), /Practice|interview/i);
      await page.goto(`${base}/learning-path?lang=vi&language=python`);
      await page.locator('#learning-content').waitFor({ state: 'visible' });
      await page.evaluate(() => window.__I18N__.requestLocaleChange('en'));
      assert.ok(!(await page.locator('#learning-content').innerText()).includes('Môi trường Python'));
      await page.locator('.lesson-trigger').first().click();
      await page.locator('#lesson-dialog').waitFor({ state: 'visible' });
      const englishLesson = await page.locator('#lesson-dialog').innerText();
      assert.ok(englishLesson.includes('Python environment') || englishLesson.includes('Install Python'));
      assert.ok(!/[đĐàáảãạăâêôơưịếệốộứự]/.test(englishLesson), 'English lesson still contains Vietnamese UI/content');
      await page.evaluate(() => window.__I18N__.requestLocaleChange('vi'));
      assert.ok((await page.locator('#lesson-dialog').innerText()).includes('Môi trường Python'));
      // Complete an English source session with synthetic answers through normal APIs.
      const created = await context.request.post(`${base}/api/sessions`, { data: { language: 'en', evaluation_timing: 'after_session' } });
      const initial = await created.json(), sid = initial.session_id;
      let current = initial;
      const answers = [];
      const text = 'Synthetic original answer 🧪. Giữ nguyên bài đã nộp. I would state assumptions, preserve invariants and verify boundary cases with independent tests.';
      for (let index = 0; index < 4; index++) {
        const question = current.current_question;
        const submitted = await context.request.post(`${base}/api/sessions/${sid}/answers`, {data: {question_id: question.id, question_version: question.version, client_submission_id: `language-history-${index}`, text}});
        assert.equal(submitted.status(), 201);
        answers.push((await submitted.json()).answer);
        const advanced = await context.request.post(`${base}/api/sessions/${sid}/next`, {data: {from_question_index:index}});
        assert.equal(advanced.status(), 200); current = await advanced.json();
      }
      let baseline;
      for (let retry = 0; retry < 80; retry++) {
        baseline = await (await context.request.get(`${base}/api/sessions/${sid}/summary`)).json();
        if (baseline.completed_question_count === 4) break;
        await new Promise(resolve => setTimeout(resolve,100));
      }
      assert.equal(baseline.completed_question_count, 4);
      const fingerprint = data => JSON.stringify(data.outcomes.map(item => [item.question_ref, item.total_score, item.maximum_score]));
      const before = fingerprint(baseline);
      await page.goto(`${base}/history?lang=vi`);
      await page.locator('.site-header [data-lang-mode="en"]').click();
      await page.waitForFunction(() => document.documentElement.lang === 'en');
      assert.ok((await page.locator('main').innerText()).includes('Session') || (await page.locator('main').innerText()).includes('session'));
      await page.goto(`${base}/sessions/${sid}/summary?lang=en`);
      await page.locator('#summary-content').waitFor({state:'visible'});
      assert.ok(!(await page.locator('#outcomes-list').innerText()).includes('Có kết quả'));
      const first = answers[0];
      await page.goto(`${base}/sessions/${sid}/review?answer_id=${first.answer_id}&revision=1&lang=vi`);
      await page.locator('#review-content').waitFor({state:'visible'});
      assert.ok((await page.locator('#review-question-prompt').innerText()).length > 20);
      await page.locator('.site-header [data-lang-mode="en"]').click();
      await page.waitForFunction(() => document.documentElement.lang === 'en');
      await page.waitForFunction(() => !/[đĐàáảãạăâêôơưịếệốộứự]/.test(document.querySelector('#review-question-prompt').textContent));
      await page.screenshot({path:path.join(out,'history-review-en.png'),fullPage:false});
      const evaluation = await (await context.request.get(`${base}/api/sessions/${sid}/answers/${first.answer_id}/evaluations/1`)).json();
      assert.equal(evaluation.result.answer_text, text);
      for (const check of evaluation.result.criterion_checks) for (const ev of check.evidence) {
        if (ev.quote) assert.equal(Array.from(text).slice(ev.start_offset,ev.end_offset).join(''),ev.quote);
      }
      const visibleProse = await page.locator('main').evaluate(main => {
        const clone = main.cloneNode(true);
        for (const node of clone.querySelectorAll('script, code, pre, textarea, input, blockquote, #answer-source, [data-answer-document], .feedback-original, .evidence-observation, .selected-excerpt')) node.remove();
        return clone.textContent;
      });
      const vietnameseLines = visibleProse.split('\n').map(line => line.trim()).filter(line => /[đĐàáảãạăâêôơưịếệốộứự]/.test(line));
      assert.deepEqual(vietnameseLines, [], 'Review contains Vietnamese interface prose in EN');
      const after = await (await context.request.get(`${base}/api/sessions/${sid}/summary`)).json();
      assert.equal(fingerprint(after), before);
      // Dashboard has a form and switches in place: its async session labels must refresh too.
      await page.goto(`${base}/dashboard?lang=vi`);
      await page.locator('.site-header [data-lang-mode="en"]').click();
      try {
      await page.waitForFunction(() => document.documentElement.lang === 'en' && !/[đĐàáảãạăâêôơưịếệốộứự]/.test(document.querySelector('[data-dash-sessions-host]').textContent));
      } catch (error) { throw new Error('Dashboard still contains Vietnamese: ' + await page.locator('[data-dash-sessions-host]').innerText()); }
      assert.equal(await page.locator('.site-nav__link[href="/interview"]').innerText(), 'Interview');
      assert.ok(!/[đĐàáảãạăâêôơưịếệốộứự]/.test(await page.locator('main').innerText()), 'English dashboard still contains Vietnamese UI/content: '+await page.locator('main').innerText());
      await page.setViewportSize({width:1366,height:960});
      await page.screenshot({path:path.join(out,'dashboard-en.png'),fullPage:false});
    });
    assert.deepEqual(errors, []);
    fs.writeFileSync(path.join(out, 'checks.json'), JSON.stringify({ checks, errors, provider: 'fixture', date: '2026-12-04' }, null, 2));
    console.log(`${checks.length} browser checks passed; evidence: ${out}`);
  } catch (error) {
    fs.writeFileSync(path.join(out, 'failure.json'), JSON.stringify({ checks, errors, message: error.message, logs }, null, 2));
    console.error(error);
    process.exitCode = 1;
  } finally {
    await browser?.close();
    server.kill();
  }
})();
