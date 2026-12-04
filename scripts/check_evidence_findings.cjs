// Run against an isolated fixture app. Only synthetic local accounts/answers are used.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const base = process.env.EVIDENCE_PREVIEW_URL || 'http://127.0.0.1:8024';
const out = path.resolve('../outputs/evidence-findings');

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH });
  const errors = [], layouts = [];
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
    const page = await context.newPage();
    page.on('pageerror', error => errors.push(error.message));
    const visit = url => page.goto(url, { waitUntil: 'domcontentloaded' });
    const health = await context.request.get(base + '/health');
    assert.equal((await health.json()).provider, 'fixture', 'This check only runs against a fixture server');
    const response = await context.request.post(base + '/auth/register', {
      headers: { Origin: base }, form: {
        display_name: 'Kiểm tra giao diện', email: `evidence-${Date.now()}@example.test`,
        password: 'Local-Fixture-Only-2026!', password_confirm: 'Local-Fixture-Only-2026!', next: '/setup',
      },
    });
    assert.equal(response.status(), 200);
    let sessionResponse = await context.request.post(base + '/api/sessions', { data: {} });
    assert.equal(sessionResponse.status(), 201, await sessionResponse.text());
    let session = await sessionResponse.json();
    const sid = session.session_id, answers = [];
    const text = '# Phân tích vấn đề\n\nBài kiểm tra 🚀\nTôi phân tích dữ liệu và kiểm tra giao dịch.\n\n- Giữ dữ liệu nhất quán.\n- **kiểm tra** kết quả với `transaction`.\n\n## Cách xác minh\n\n```python\nassert total == 1\n```\n\n<script>window.__injected = true</script>\nTôi cần bổ sung cách xác minh.';
    for (let index = 0; index < session.progress.total_questions; index++) {
      const saved = await context.request.post(`${base}/api/sessions/${sid}/answers`, { data: {
        question_id: session.current_question.id, question_version: session.current_question.version,
        client_submission_id: `evidence-${index}`, text,
      } });
      assert.equal(saved.status(), 201, await saved.text());
      answers.push((await saved.json()).answer);
      const next = await context.request.post(`${base}/api/sessions/${sid}/next`, { data: { from_question_index: index } });
      assert.equal(next.status(), 200, await next.text());
      session = await next.json();
    }
    const quote = value => {
      const start = Array.from(text.slice(0, text.indexOf(value))).length;
      return { quote: value, start_offset: start, end_offset: start + Array.from(value).length };
    };
    const shared = quote('phân tích dữ liệu');
    const checks = [
      { criterion_id: 'c1', criterion_label: 'Phân tích dữ liệu', status: 'met', score: 2, max_score: 2,
        explanation: 'Đã chỉ ra dữ liệu cần phân tích.', evidence: [quote('Tôi phân tích dữ liệu'), shared, shared] },
      { criterion_id: 'c2', criterion_label: 'Kiểm chứng giao dịch', status: 'unmet', score: 0, max_score: 2,
        explanation: 'Câu trả lời đã đề cập dữ liệu và giao dịch, nhưng chưa giải thích cách xử lý khi hai yêu cầu cùng cập nhật một bản ghi. Cần nêu kết quả mong đợi, cơ chế bảo vệ dữ liệu và cách kiểm chứng phương án.', evidence: [shared, { quote: 'trích dẫn sai', start_offset: 0, end_offset: 4 }] },
      { criterion_id: 'c3', criterion_label: 'Trường hợp biên', status: 'insufficient_evidence', score: null, max_score: 2,
        explanation: 'Chưa có căn cứ để đánh giá.', unresolved_reason: 'Chưa có mô tả trường hợp biên.', evidence: [] },
      { criterion_id: 'c4', criterion_label: 'Giữ bất biến dữ liệu khi hai yêu cầu cập nhật đồng thời', status: 'unmet', score: 0, max_score: 2,
        explanation: 'Chưa giải thích điều kiện cần giữ nguyên trước và sau mỗi giao dịch.',
        evidence: [{ observation: 'Bài trả lời chưa nêu bất biến dữ liệu cần kiểm chứng.' }] },
      { criterion_id: 'c5', criterion_label: 'Kiểm tra phương án khôi phục sau khi giao dịch thất bại', status: 'unmet', score: 0, max_score: 2,
        explanation: 'Cần nêu tình huống giao dịch thất bại và trạng thái dữ liệu mong đợi sau khi khôi phục.', evidence: [quote('**kiểm tra** kết quả')] },
    ];
    const evaluation = { result: { status: 'completed', answer_text: text, question_prompt: 'Giải thích phương án xử lý giao dịch đồng thời.',
      total_score: null, maximum_score: 10, criterion_checks: checks }, feedback_items: [{
        criterion_id: 'c1', message: 'Bạn đã nêu được đối tượng cần phân tích và giữ được mạch giải thích trong câu trả lời.',
        suggestion: 'Nêu rõ giả định đầu vào, điều kiện xảy ra đồng thời và cách quan sát kết quả của từng yêu cầu.',
      }, {
        criterion_id: 'c2', message: 'Phần kiểm chứng cần mô tả cách tạo hai yêu cầu đồng thời, kết quả mong đợi và trường hợp cần khôi phục khi giao dịch thất bại.',
        suggestion: 'Bổ sung một tình huống cụ thể: hai yêu cầu cùng tác động vào một bản ghi. Giải thích cách xác minh bất biến dữ liệu sau khi cả hai yêu cầu kết thúc.',
      }] };
    await page.route('**/api/sessions/*/answers/*/evaluations/*', route => route.fulfill({ json: evaluation }));
    await page.route('**/api/sessions/*/answers/*/follow-up?*', route => route.fulfill({ json: {
      policy_summary: 'Mỗi câu tối đa một lượt làm rõ, mỗi phiên tối đa hai lượt.',
      answer_probes_used: 0, answer_probe_limit: 1, session_probes_used: 0, session_probe_limit: 2,
      existing_probes: [], can_probe: true, recommended_criterion_id: 'c2',
      choice_reason: 'Làm rõ cách kiểm chứng dữ liệu khi có cập nhật đồng thời.',
      probe_prompt: 'Hai yêu cầu cùng cập nhật một bản ghi. Bạn giữ điều kiện nào không đổi, và kiểm tra kết quả sau khi cả hai yêu cầu kết thúc như thế nào?',
    } }));
    const review = `${base}/sessions/${sid}/review?answer_id=${answers[0].answer_id}&revision=1`;
    await visit(review + '&criterion=c2#detail');
    await page.locator('#review-content').waitFor();
    assert.equal(await page.locator('#answer-source').textContent(), text);
    assert.match(await page.locator('#evidence-panel-subtitle').textContent(), /Kiểm chứng giao dịch/);
    assert.equal(await page.locator('.evidence-explanation-card').getAttribute('data-status'), 'unmet');
    assert.equal(await page.evaluate(() => window.__injected), undefined);
    assert.equal(await page.locator('#answer-source script').count(), 0);
    assert.equal(await page.locator('#detail-feedback-panel').count(), 0);
    assert.equal(await page.locator('#evidence-detail').count(), 1);
    assert.equal(await page.locator('#answer-source h3').count(), 2);
    assert.equal(await page.locator('#answer-source li').count(), 2);
    assert.equal(await page.locator('#answer-source pre code').count(), 1);
    assert.doesNotMatch(await page.locator('#answer-source').innerText(), /```|\*\*|^# /m);
    const invalidFragments = await page.locator('#answer-source mark').evaluateAll((marks, source) => marks.filter(mark => {
      const expected = Array.from(source).slice(Number(mark.dataset.sourceStart), Number(mark.dataset.sourceEnd)).join('');
      return mark.textContent !== expected;
    }).length, text);
    assert.equal(invalidFragments, 0, 'Formatted highlights must retain exact source offsets');
    const overlap = page.locator('#answer-source mark').filter({ hasText: 'phân tích dữ liệu' });
    await overlap.focus();
    await page.keyboard.press('Enter');
    assert.equal(await overlap.evaluate(el => el === document.activeElement), true);
    assert.equal(await page.locator('#criterion-selection-context button').count(), 2);
    await page.locator('#criterion-selection-context button').filter({ hasText: 'Phân tích dữ liệu' }).click();
    await page.keyboard.press('Enter');
    assert.match(await page.locator('#evidence-panel-subtitle').textContent(), /Phân tích dữ liệu/);
    assert.equal(await page.locator('.evidence-explanation-card').getAttribute('data-status'), 'met');
    assert.equal(await page.locator('#answer-source').textContent(), text);
    await page.screenshot({ path: path.join(out, 'review-highlight-desktop.png'), fullPage: true });
    await page.locator('.review-detail-card').screenshot({ path: path.join(out, 'highlight-panel.png'),
      style: '.site-header { visibility: hidden !important; }' });
    if (await page.locator('#saved-answer-disclosure').getAttribute('open') !== null) await page.locator('#saved-answer-disclosure > summary').click();
    assert.equal(await page.locator('#review-strengths > li').count(), 1);
    assert.equal(await page.locator('.review-correction-list #criteria-list .criterion-button').count(), 5);
    await page.locator('.review-findings').screenshot({ path: path.join(out, 'review-findings.png') });
    await page.locator('#criteria-list .criterion-button[data-criterion-id="c2"]').first().click();
    assert.equal(await page.locator('#criteria-list .criterion-button[aria-pressed="true"]').count(), 1);
    assert.match(await page.locator('#evidence-detail').textContent(), /Đoạn trích chưa khớp bài gốc/);
    await page.locator('#evidence-detail button').first().click();
    assert.equal(await page.locator('#tab-panel-detail').isVisible(), true);
    assert.equal(await page.locator('#tab-panel-overview').isVisible(), true);
    assert.equal(await page.locator('.review-tablist').count(), 0);
    assert.equal(await page.locator('#answer-source mark:focus').count(), 1);

    const summaryResponse = await context.request.get(`${base}/api/sessions/${sid}/summary`);
    assert.equal(summaryResponse.status(), 200);
    const summary = await summaryResponse.json();
    const finding = check => ({ ...check, answer_ref: { id: answers[0].answer_id, revision: 1 } });
    summary.report.overview.strengths = [finding(checks[0]), finding({ ...checks[0], criterion_label: 'Giả định' }),
      finding({ ...checks[0], criterion_label: 'Phương án' }), finding({ ...checks[0], criterion_label: 'Cấu trúc giải thích' })];
    summary.report.overview.gaps = [finding(checks[1])];
    summary.report.details[0].findings = checks.slice(0, 3).map(finding);
    summary.report.proposals = [];
    summary.observed_gaps = [{ ...finding(checks[1]), skill_id: 'skill.synthetic', reason: 'Cần thêm kế hoạch xác minh.' }];
    await page.route('**/api/sessions/*/summary', route => route.fulfill({ json: summary }));
    const summaryUrl = `${base}/sessions/${sid}/summary`;
    await visit(summaryUrl);
    await page.locator('#summary-content').waitFor();
    assert.equal(await page.locator('#summary-strengths > .finding-list > li').count(), 3);
    assert.equal(await page.locator('#summary-strengths details .finding-list > li').count(), 1);
    assert.equal(await page.locator('#summary-improvements .session-finding').count(), 1);
    assert.equal(await page.locator('#summary-unresolved .session-finding').count(), 1);
    assert.equal(await page.locator('#gaps-list > li').count(), 1, 'Empty proposals must not hide observed gaps');
    await page.locator('#summary-strengths summary').click();
    const sourceLink = page.locator('#summary-improvements a').first();
    assert.match(await sourceLink.getAttribute('href'), /criterion=c2/);
    assert.match(await sourceLink.getAttribute('href'), /revision=1/);

    for (const width of [320, 390, 768, 1440]) {
      await page.setViewportSize({ width, height: 1000 });
      for (const route of ['summary', 'review']) {
        await visit(route === 'summary' ? summaryUrl : review + '#detail');
        await page.locator(route === 'summary' ? '#summary-content' : '#review-content').waitFor();
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
        assert(overflow <= 1, `${route} overflows at ${width}px by ${overflow}px`);
        const type = route === 'review' ? await page.evaluate(() => ({
          answer: parseFloat(getComputedStyle(document.querySelector('#answer-source')).fontSize),
          feedback: parseFloat(getComputedStyle(document.querySelector('#evidence-detail .feedback-section p')).fontSize),
          suggestion: parseFloat(getComputedStyle(document.querySelector('.feedback-section--action p')).fontSize),
        })) : null;
        if (type) {
          assert(type.answer >= 18 && type.feedback >= 18 && type.suggestion >= 18, JSON.stringify(type));
          if (await page.locator('#saved-answer-disclosure').getAttribute('open') !== null) await page.locator('#saved-answer-disclosure > summary').click();
          const correction = page.locator('#criteria-list .criterion-button[data-criterion-id="c2"]').first();
          await correction.scrollIntoViewIfNeeded();
          await correction.focus();
          const beforeSelectionScroll = await page.evaluate(() => scrollY);
          await page.keyboard.press('Enter');
          assert.equal(await correction.getAttribute('aria-pressed'), 'true');
          if (width > 1024) {
            assert.equal(await page.evaluate(() => scrollY), beforeSelectionScroll, 'Desktop selection must preserve reading position');
            assert.equal(await correction.evaluate(el => el === document.activeElement), true);
          }
          const positions = await page.evaluate(() => {
            const bounds = selector => {
              const { x, y, width, height } = document.querySelector(selector).getBoundingClientRect();
              return { x, y, width, height };
            };
            return { list: bounds('.review-correction-list'), evidence: bounds('.review-correction-workspace .evidence-panel'),
              workspaceWidth: bounds('.review-correction-workspace').width,
              score: bounds('.review-score-card'), strengths: bounds('.review-strength-card'),
              rubricInsideCorrections: Boolean(document.querySelector('.review-correction-list #criteria-list')),
              strengthsOutside: !document.querySelector('.review-correction-workspace #review-strengths') };
          });
          assert(positions.strengthsOutside);
          const disclosureBounds = await page.locator('#saved-answer-disclosure').boundingBox();
          const correctionBounds = await page.locator('.review-correction-workspace').boundingBox();
          assert(disclosureBounds.y >= correctionBounds.y + correctionBounds.height, 'Saved answer must be below rubric/evidence');
          assert(positions.rubricInsideCorrections, 'Rubric must be in corrections beside evidence');
          if (width > 1024) {
            assert(Math.abs(positions.list.y - positions.evidence.y) <= 1, 'Correction list and evidence must align');
            assert(positions.list.x + positions.list.width < positions.evidence.x, 'Correction list must sit beside evidence');
            assert(positions.evidence.width > positions.workspaceWidth * .6, 'Evidence must use the wider column');
            assert(Math.abs(positions.score.y - positions.strengths.y) <= 1, 'Score and strengths must align');
            assert(positions.score.x + positions.score.width < positions.strengths.x, 'Score and strengths must be side by side');
          } else {
            assert(positions.evidence.y >= positions.list.y + positions.list.height, 'Mobile layout must stack');
            assert(positions.strengths.y >= positions.score.y + positions.score.height, 'Mobile score and strengths must stack');
          }
          const overviewType = await page.evaluate(() => {
            const selectors = {
              heading: '.evidence-explanation-card__eyebrow',
              explanation: '#selected-criterion-explanation',
              feedback: '#evidence-detail .feedback-section p',
              suggestion: '#evidence-detail .feedback-section--action p',
              quote: '#evidence-detail .evidence-quote p',
            };
            return Object.fromEntries(Object.entries(selectors).map(([key, selector]) => {
              const style = getComputedStyle(document.querySelector(selector));
              return [key, { size: parseFloat(style.fontSize), lineHeight: parseFloat(style.lineHeight) }];
            }));
          });
          const expected = width > 1024 ? 22 : 20;
          for (const [key, value] of Object.entries(overviewType)) {
            assert.equal(value.size, expected, `${key} at ${width}px: ${JSON.stringify(overviewType)}`);
            assert(value.lineHeight >= value.size * 1.5, `${key} line-height too tight`);
          }
          const overviewOverflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
          assert(overviewOverflow <= 1, `Overview overflows at ${width}px`);
          await page.locator('#adaptive-probe-section').waitFor();
          const probeType = await page.locator('#adaptive-probe-section').evaluate(el => ({
            width: el.getBoundingClientRect().width,
            size: parseFloat(getComputedStyle(el.querySelector('#probe-prompt')).fontSize),
            textareaSize: parseFloat(getComputedStyle(el.querySelector('textarea')).fontSize),
          }));
          assert.equal(probeType.size, expected);
          assert.equal(probeType.textareaSize, expected);
          assert(Math.abs(probeType.width - positions.workspaceWidth) <= 1, 'Probe must occupy full width');
          layouts.push({ route: 'review-overview', width, overflow: overviewOverflow, type: overviewType, positions, probeType });
          if (width === 390 || width === 1440) {
            await page.locator('.evidence-panel').screenshot({ path: path.join(out, `criterion-reading-${width}.png`),
              style: '.site-header { visibility: hidden !important; }' });
            await page.locator('.review-correction-workspace').screenshot({ path: path.join(out, `corrections-workspace-${width}.png`),
              style: '.site-header { visibility: hidden !important; }' });
            await page.locator('#adaptive-probe-section').screenshot({ path: path.join(out, `probe-reading-${width}.png`) });
            await page.locator('.review-top-grid').screenshot({ path: path.join(out, `score-strengths-${width}.png`),
              style: '.site-header { visibility: hidden !important; }' });
          }
          if (await page.locator('#saved-answer-disclosure').getAttribute('open') === null) await page.locator('#saved-answer-disclosure > summary').click();
        }
        layouts.push({ route, width, overflow, ...(type ? { type } : {}) });
        if (width === 390 || width === 1440) await page.screenshot({ path: path.join(out, `${route}-${width}.png`), fullPage: true });
      }
    }
    await page.evaluate(() => document.documentElement.dataset.theme = 'dark');
    await page.screenshot({ path: path.join(out, 'review-dark.png'), fullPage: true });
    await page.route('**/api/sessions/*/answers/*/evaluations/*', route => route.fulfill({ json: {
      ...evaluation, result: { ...evaluation.result, criterion_checks: checks.map(check => check.status === 'met'
        ? { ...check, status: 'unmet', score: 0 } : check) },
    } }));
    await page.setViewportSize({ width: 1440, height: 1000 });
    await visit(review);
    await page.locator('#review-content').waitFor();
    assert.equal(await page.locator('#review-strengths .finding-empty').count(), 1);
    await page.locator('.review-top-grid').screenshot({ path: path.join(out, 'score-strengths-empty.png'),
      style: '.site-header { visibility: hidden !important; }' });
    assert.equal(errors.length, 0, JSON.stringify(errors));
    fs.writeFileSync(path.join(out, 'checks.json'), JSON.stringify({ commitBaseline: '84479f2', fixtureOnly: true,
      exactText: true, keyboardFocusPreserved: true, overlapSelection: true, invalidQuoteWarning: true,
      criterionDeepLink: true, unresolvedSeparate: true, emptyProposalFallback: true, layouts, errors }, null, 2));
    console.log('PASS: rubric in corrections, parallel strengths, parallel correction/evidence, empty strengths, formatted answers, source offsets, keyboard focus and 12 responsive layouts.');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
