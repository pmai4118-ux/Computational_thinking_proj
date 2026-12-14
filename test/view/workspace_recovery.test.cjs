"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const script = fs.readFileSync(
  path.join(__dirname, "../../source/view/static/js/workspace.js"), "utf8"
);

function browser({ api, index = 0, leaveControls = true, i18n, initialText = "", storage = new Map(), clipboard }) {
  const handlers = new Map();
  const timers = new Map();
  const elements = new Map();
  let nextTimer = 1;
  let submissionCounter = 0;
  let navigation = null;
  let activeElement = null;

  function element(selector) {
    if (!elements.has(selector)) {
      elements.set(selector, {
        selector,
        value: "", textContent: "", hidden: false, disabled: false,
        dataset: {}, readOnly: false,
        addEventListener(name, callback) { handlers.set(`${selector}:${name}`, callback); },
        focus() { this.focused = true; activeElement = this; },
        insertAdjacentElement(_position, node) { this.inserted = node; },
      });
    }
    return elements.get(selector);
  }

  element("[data-workspace]").dataset = {
    sessionId: "session-1", questionId: "question-1", questionVersion: "1",
    currentIndex: String(index), answerId: "",
  };
  element("#workspace-error").hidden = true;
  element("#workspace-error-actions").hidden = true;
  element("#continue-saved").hidden = true;
  element("#reload-session").hidden = true;
  element("#workspace-status").hidden = true;
  element("#answer-text").value = initialText;
  element("#server-save-toast").hidden = true;
  if (leaveControls) {
    const dialog = element("#workspace-leave-dialog");
    dialog.open = false;
    dialog.showModal = () => { dialog.open = true; };
    dialog.close = (returnValue) => {
      dialog.open = false;
      if (returnValue !== undefined) dialog.returnValue = returnValue;
      handlers.get("#workspace-leave-dialog:close")?.();
    };
  }

  const sessionStorage = {
    getItem: (key) => storage.get(key) ?? null,
    setItem: (key, value) => storage.set(key, value),
    removeItem: (key) => storage.delete(key),
  };
  const window = {
    __I18N__: i18n,
    InterviewApi: api,
    crypto: { randomUUID: () => `submission-${++submissionCounter}` },
    sessionStorage,
    addEventListener(name, callback) { handlers.set(`window:${name}`, callback); },
    setTimeout(callback, delay) {
      const id = nextTimer++;
      timers.set(id, { callback, delay });
      return id;
    },
    clearTimeout: (id) => timers.delete(id),
    location: { origin: "http://localhost", assign(url) { navigation = url; }, reload() { navigation = "reload"; } },
  };

  vm.runInNewContext(script, {
    window,
    document: {
      querySelector: element,
      addEventListener(name, callback) { handlers.set(`document:${name}`, callback); },
      get activeElement() { return activeElement; },
      createElement: () => ({
        addEventListener(name, callback) { this[`on${name}`] = callback; },
      }),
    },
    sessionStorage, URL, TextDecoder, navigator: { clipboard },
    Date: { now: () => 1000 }, Math, JSON, Number, String, Boolean, Error,
    encodeURIComponent,
  });

  return {
    element, handlers, timers, sessionStorage, api,
    get activeElement() { return activeElement; },
    async fireTimer(delay) {
      const match = [...timers.entries()].find(([, timer]) => timer.delay === delay);
      assert.ok(match, `expected a ${delay}ms timer`);
      timers.delete(match[0]);
      await match[1].callback();
    },
    get navigation() { return navigation; },
  };
}

const input = (page, text) => {
  page.element("#answer-text").value = text;
  page.handlers.get("#answer-text:input")();
};

const openLeave = (page) => page.handlers.get("#workspace-back:click")({ preventDefault() {} });
const submitAnswer = page => page.handlers.get("#answer-form:submit")({ preventDefault() {} });
const draftLabel = page => page.element("#draft-label").textContent;
const tick = () => new Promise(setImmediate);
const draftKey = "draft:session-1:question-1";
const submissionKey = "submission:session-1:question-1";

test("discard waits for an in-flight autosave, deletes the draft and clears local recovery", async () => {
  const events = [];
  let finish;
  const storage = new Map();
  const page = browser({ storage, api: {
    saveDraft: async () => { events.push('saving'); await new Promise(resolve => { finish = resolve; }); events.push('saved'); },
    discardSession: async () => { events.push('discarded'); },
  } });
  input(page, 'Draft to discard');
  const autosave = page.fireTimer(600);
  await tick();
  openLeave(page);
  const discard = page.handlers.get('#workspace-leave-discard:click')();
  await tick();
  assert.deepEqual(events, ['saving']);
  finish();
  await autosave; await discard;
  assert.deepEqual(events, ['saving', 'saved', 'discarded']);
  assert.equal(page.navigation, '/interview');
  assert.equal(storage.has(draftKey), false);
  assert.equal(storage.has('draft:base:session-1:question-1:v1'), false);
});

test("a failed discard stays on the interview and keeps the answer copyable", async () => {
  const page = browser({ api: { discardSession: async () => { throw new Error('Network unavailable'); } } });
  input(page, 'Keep this answer');
  openLeave(page);
  await page.handlers.get('#workspace-leave-discard:click')();
  assert.equal(page.navigation, null);
  assert.equal(page.element('#answer-text').value, 'Keep this answer');
  assert.equal(page.element('#workspace-error').textContent, 'Network unavailable');
  assert.equal(page.element('#workspace-leave-discard').disabled, false);
});

test("exit without saving closes the session even when its current answer was already submitted", async () => {
  let closes = 0;
  const page = browser({ api: { discardSession: async () => { closes++; } } });
  page.element('[data-workspace]').dataset.answerId = 'submitted-1';
  openLeave(page);
  await page.handlers.get('#workspace-leave-discard:click')();
  assert.equal(closes, 1);
  assert.equal(page.navigation, '/interview');
});

test("draft autosaves to the session API after typing", async () => {
  const saves = [];
  const page = browser({ api: { saveDraft: async (...args) => saves.push(args) } });
  input(page, "Bản nháp đã nhập");
  await page.fireTimer(600);
  assert.equal(saves.length, 1);
  assert.equal(saves[0][0], "session-1");
  assert.equal(saves[0][1].question_id, "question-1");
  assert.equal(saves[0][1].text, "Bản nháp đã nhập");
  assert.equal(page.element("#server-save-toast-text").textContent, "Đã lưu bản nháp");
  assert.equal(draftLabel(page), "Đã lưu bản nháp");
  assert.equal(page.element("#server-save-toast").hidden, false);
  await page.fireTimer(4000);
  assert.equal(page.element("#server-save-toast").hidden, true);
  assert.equal(draftLabel(page), "Đã lưu bản nháp");
  input(page, "");
  await page.fireTimer(600);
  assert.equal(saves[1][1].text, "");
  assert.equal(draftLabel(page), "Tự lưu khi nhập");
  assert.equal(page.element("#server-save-toast").hidden, true);
});

for (const fails of [false, true]) {
  test(`late autosave ${fails ? "failure" : "success"} cannot settle a newer edit even with identical text`, async () => {
    let finish;
    const page = browser({ api: { saveDraft: () => new Promise((resolve, reject) => {
      finish = fails ? () => reject(new Error("offline")) : resolve;
    }) } });
    input(page, "First");
    const pending = page.fireTimer(600);
    await tick();
    assert.equal(draftLabel(page), "Đang lưu bản nháp…");
    input(page, "Second");
    input(page, "First");
    finish();
    await pending;
    assert.equal(draftLabel(page), "Bản nháp chưa lưu xong");
    assert.equal(page.element("#server-save-toast").hidden, true);
    assert.equal(page.element("#workspace-error").hidden, true);
    let warned = false;
    page.handlers.get("window:beforeunload")({ preventDefault() { warned = true; } });
    assert.ok(warned);
  });
}

test("draft failure before submission preserves prose and code through reload and manual retry", async () => {
  const storage = new Map();
  const api = { saveDraft: async () => { throw new Error("offline"); } };
  let submissions = 0;
  api.submitAnswer = async () => { submissions++; };
  const page = browser({ api, storage, initialText: "Older server draft" });
  page.element("#answer-code").value = "return 1";
  input(page, "Newer");
  const combined = "Newer\n\n```python\nreturn 1\n```";
  await submitAnswer(page);
  assert.equal(submissions, 0);
  assert.equal(storage.get(draftKey), combined);
  assert.equal(page.element("#answer-code").readOnly, false);
  assert.equal(page.element("#submit-answer").disabled, false);
  assert.equal(page.element("#workspace-error-actions").hidden, false);
  assert.equal(page.element("#retry-save-draft-btn").hidden, false);
  assert.equal(draftLabel(page), "Chưa lưu được bản nháp");
  const other = browser({ api, storage: new Map(storage), initialText: "Different server draft" });
  assert.equal(other.element("#answer-text").value, "Different server draft");
  assert.equal(other.timers.size, 0);
  const restored = browser({ api, storage, initialText: "Older server draft" });
  assert.equal(draftLabel(restored), "Nháp trên trình duyệt");
  assert.equal(restored.element("#answer-code").value, "return 1");
  assert.equal(restored.element("#answer-text").value, "Newer");
  await restored.fireTimer(600);
  assert.equal(restored.element("#workspace-error").hidden, false);
  const saves = [];
  api.saveDraft = async (_, draft) => saves.push(draft.text);
  await restored.handlers.get("#retry-save-draft-btn:click")();
  assert.deepEqual(saves, [combined]);
  assert.equal(draftLabel(restored), "Đã lưu bản nháp");
  assert.equal(restored.element("#workspace-error").hidden, true);
  assert.equal(restored.element("#workspace-error-actions").hidden, true);
  assert.equal(restored.element("#workspace-status").hidden, true);
  assert.equal(submissions, 0);
});

test("an expired login during an in-flight save cancels the queued submission and preserves the latest edit", async () => {
  let fail, submissions = 0;
  const page = browser({ api: {
    saveDraft: () => new Promise((_, reject) => { fail = reject; }),
    submitAnswer: async () => { submissions++; },
  } });
  input(page, "Older");
  const saving = page.fireTimer(600);
  await tick();
  input(page, "Keep the latest");
  const submitting = submitAnswer(page);
  fail(Object.assign(new Error("expired"), { status: 401 }));
  await Promise.all([saving, submitting]);
  assert.equal(submissions, 0);
  assert.equal(page.sessionStorage.getItem(draftKey), "Keep the latest");
  assert.equal(draftLabel(page), "Đang chuyển tới trang đăng nhập…");
  assert.equal(page.element("#workspace-error").hidden, true);
});

test("a late manual retry failure cannot replace a newer save or submission state", async () => {
  let failRetry, finishSubmit;
  const page = browser({ api: {
    saveDraft: async () => { throw new Error("offline"); },
    submitAnswer: () => new Promise(resolve => { finishSubmit = resolve; }),
    nextQuestion: async () => ({ progress: { answered_count: 1, total_questions: 4 } }),
  } });
  input(page, "First");
  await page.fireTimer(600);
  assert.equal(page.element("#workspace-error").hidden, false);
  page.api.saveDraft = () => new Promise((_, reject) => { failRetry = reject; });
  const pending = page.handlers.get("#retry-save-draft-btn:click")();
  await tick();
  assert.equal(draftLabel(page), "Đang lưu bản nháp…");
  input(page, "Second");
  page.api.saveDraft = async () => {};
  const submitting = submitAnswer(page);
  failRetry(new Error("offline"));
  await pending;
  await tick();
  assert.equal(page.element("#workspace-error").hidden, true);
  assert.equal(page.element("#server-save-toast").hidden, true);
  assert.equal(draftLabel(page), "Đang gửi câu trả lời…");
  finishSubmit();
  await submitting;
  assert.equal(draftLabel(page), "Đã nộp bài");
});

test('locale guard waits for the latest draft, then permits exactly the approved navigation', async () => {
  let guard, finish;
  const saved = [];
  const page = browser({
    i18n: { t: key => key, status() {}, registerGuard(fn) { guard = fn; } },
    api: { saveDraft: async (_id, body) => { saved.push(body.text); await new Promise(resolve => { finish = resolve; }); } },
  });
  input(page, 'Latest draft 🧪');
  const pending = guard('en');
  await Promise.resolve(); await Promise.resolve(); await Promise.resolve();
  assert.equal(page.element('#answer-text').readOnly, true);
  assert.equal(page.navigation, null);
  assert.deepEqual(saved, ['Latest draft 🧪']);
  finish();
  const hooks = await pending;
  hooks.commit();
  let warned = false;
  page.handlers.get('window:beforeunload')({ preventDefault() { warned = true; } });
  assert.equal(warned, false);
  assert.equal(page.element('#answer-text').value, 'Latest draft 🧪');
});

test('locale guard failed save keeps editor usable and retains unload protection', async () => {
  let guard;
  const page = browser({
    i18n: { t: key => key, status() {}, registerGuard(fn) { guard = fn; } },
    api: { saveDraft: async () => { throw new Error('offline'); } },
  });
  input(page, 'Do not lose this answer');
  await assert.rejects(guard('en'), /language.failed/);
  assert.equal(page.element('#answer-text').value, 'Do not lose this answer');
  assert.equal(page.element('#answer-text').readOnly, false);
  assert.equal(page.element('#submit-answer').disabled, false);
  assert.equal(page.navigation, null);
  let warned = false;
  page.handlers.get('window:beforeunload')({ preventDefault() { warned = true; } });
  assert.equal(warned, true);
});

test("back confirmation pauses autosave; staying preserves the draft and resumes saving", async () => {
  const saves = [];
  const page = browser({ leaveControls: true, api: { saveDraft: async (_id, draft) => saves.push(draft.text) } });
  input(page, "Nội dung cần giữ khi ở lại");
  openLeave(page);
  assert.equal(page.element("#workspace-leave-dialog").open, true);
  assert.equal([...page.timers.values()].filter(t => t.delay === 600).length, 0);
  assert.deepEqual(saves, []);
  page.handlers.get("#workspace-leave-stay:click")();
  assert.equal(page.navigation, null);
  assert.equal(page.element("#answer-text").value, "Nội dung cần giữ khi ở lại");
  assert.equal(page.element("#workspace-back").focused, true);
  await page.fireTimer(600);
  assert.deepEqual(saves, ["Nội dung cần giữ khi ở lại"]);
});

test("confirmed leave waits for the latest draft and keeps the session in history", async () => {
  const saves = [];
  let finish;
  const page = browser({ api: {
    saveDraft: async (_id, draft) => {
      saves.push(draft);
      await new Promise(resolve => { finish = resolve; });
    },
  } });
  input(page, "Nội dung mới nhất");
  openLeave(page);
  const pending = page.handlers.get("#workspace-leave-confirm:click")();
  await Promise.resolve(); await Promise.resolve(); await Promise.resolve();
  assert.equal(saves[0].text, "Nội dung mới nhất");
  assert.equal(saves[0].keep_in_history, true);
  assert.equal(page.navigation, null);
  finish();
  await pending;
  assert.equal(page.navigation, "/interview");
  let prevented = false;
  page.handlers.get("window:beforeunload")({ preventDefault() { prevented = true; } });
  assert.equal(prevented, false);
});

test("blank answer is rejected without submitting", async () => {
  let submits = 0;
  const page = browser({ api: { submitAnswer: async () => { submits += 1; } } });
  await page.handlers.get("#answer-form:submit")({ preventDefault() {} });
  assert.equal(submits, 0);
  assert.equal(page.element("#workspace-error").hidden, false);
  assert.equal(page.element("#answer-text").focused, true);
});

test("submission saves the draft, locks the answer, and advances in order", async () => {
  const calls = [];
  const page = browser({ api: {
    saveDraft: async (_id, draft) => calls.push(`draft:${draft.text}`),
    submitAnswer: async (_id, payload) => { calls.push(`answer:${payload.text}`); },
    nextQuestion: async (_id, from) => {
      calls.push(`next:${from}`);
      return { progress: { answered_count: 1, total_questions: 4 } };
    },
  } });
  input(page, "Câu trả lời đã gửi");
  await page.handlers.get("#answer-form:submit")({ preventDefault() {} });
  assert.equal(calls.join("|"), "draft:Câu trả lời đã gửi|answer:Câu trả lời đã gửi|next:0");
  assert.equal(page.navigation, "/sessions/session-1");
  assert.equal(page.element("#answer-text").readOnly, true);
  assert.equal(page.element("#submit-answer").hidden, true);
});

test("final answer opens the summary only after the session count is complete", async () => {
  const page = browser({ index: 3, api: {
    saveDraft: async () => {},
    submitAnswer: async () => {},
    nextQuestion: async () => ({ progress: { answered_count: 4, total_questions: 4 } }),
  } });
  input(page, "Câu trả lời thứ tư");
  await page.handlers.get("#answer-form:submit")({ preventDefault() {} });
  assert.equal(page.navigation, "/sessions/session-1/summary");
});

test("a rejected submission is editable and retrying the same text reuses the submission ID", async () => {
  const attempts = [];
  const en = require("../../source/view/locales/en.json");
  const page = browser({
    i18n: { t: key => en[key], registerGuard() {}, getLocale: () => "en" },
    api: {
      saveDraft: async () => {},
      submitAnswer: async (_, payload) => {
        attempts.push(payload);
        if (attempts.length === 1) throw Object.assign(new Error("Rejected"), { status: 422 });
      },
      nextQuestion: async () => ({ progress: { answered_count: 1, total_questions: 4 } }),
    },
  });
  input(page, "My answer");
  await page.fireTimer(600);
  assert.equal(draftLabel(page), "Draft saved");
  await submitAnswer(page);
  assert.equal(draftLabel(page), "Answer not submitted");
  assert.equal(page.element("#workspace-status").hidden, true);
  assert.equal(page.element("#server-save-toast").hidden, true);
  assert.equal(page.element("#answer-text").readOnly, false);
  assert.equal(page.element("#submit-answer").hidden, false);
  assert.equal(page.element("#retry-save-draft-btn").hidden, true);
  assert.equal(page.sessionStorage.getItem(draftKey), "My answer");
  const pending = JSON.parse(page.sessionStorage.getItem(submissionKey));
  await submitAnswer(page);
  assert.equal(attempts.length, 2);
  assert.equal(attempts[1].client_submission_id, pending.id);
  assert.equal(attempts[1].text, pending.text);
  assert.equal(draftLabel(page), "Answer submitted");
  assert.equal(page.sessionStorage.getItem(submissionKey), null);
  assert.equal(page.sessionStorage.getItem(draftKey), null);
  assert.equal(page.element("#workspace-error").hidden, true);
});

test("an unconfirmed submission keeps a copyable draft, blocks duplicate actions and offers reload", async () => {
  const calls = [];
  const copied = [];
  const page = browser({ clipboard: { writeText: async text => copied.push(text) }, api: {
    saveDraft: async () => calls.push("draft"),
    submitAnswer: async () => { calls.push("submit"); throw new Error("offline"); },
  } });
  input(page, "Uncertain");
  await submitAnswer(page);
  assert.equal(draftLabel(page), "Chưa xác nhận đã nộp");
  assert.equal(page.element("#answer-text").readOnly, true);
  assert.equal(page.element("#submit-answer").hidden, true);
  assert.equal(page.element("#retry-save-draft-btn").hidden, true);
  assert.equal(page.element("#workspace-error-actions").hidden, false);
  assert.equal(page.element("#reload-session").hidden, false);
  assert.match(page.element("#workspace-error").textContent, /Tải lại trang/);
  assert.equal(page.sessionStorage.getItem(draftKey), "Uncertain");
  assert.ok(page.sessionStorage.getItem(submissionKey));
  await page.handlers.get("#copy-draft-btn:click")();
  assert.deepEqual(copied, ["Uncertain"]);
  assert.equal(page.element("#copy-draft-label").textContent, "Đã sao chép bản nháp");
  await submitAnswer(page);
  await page.handlers.get("#retry-save-draft-btn:click")();
  assert.deepEqual(calls, ["draft", "submit"]);
  page.handlers.get("#reload-session:click")();
  assert.equal(page.navigation, "reload");
});

test("a failed retry keeps English recovery controls and reports unavailable clipboard access", async () => {
  const en = require("../../source/view/locales/en.json");
  const page = browser({
    i18n: { t: key => en[key], registerGuard() {}, getLocale: () => "en" },
    api: { saveDraft: async () => { throw new Error("Offline"); } },
  });
  input(page, "Keep this draft");
  await page.fireTimer(600);
  await page.handlers.get("#retry-save-draft-btn:click")();
  assert.equal(draftLabel(page), "Draft not saved");
  assert.equal(page.element("#retry-save-draft-btn").disabled, false);
  assert.equal(page.element("#workspace-error-actions").hidden, false);
  assert.match(page.element("#workspace-error").textContent, /Retry saving the draft/);
  await page.handlers.get("#copy-draft-btn:click")();
  assert.equal(page.element("#copy-draft-label").textContent, "Select and copy your answer manually");
  assert.equal(page.element("#answer-text").value, "Keep this draft");
});

test("a failed advance after saving retries only the advance", async () => {
  let submits = 0;
  let advances = 0;
  const page = browser({ api: {
    saveDraft: async () => {},
    submitAnswer: async () => { submits += 1; },
    nextQuestion: async () => {
      if (++advances === 1) throw new Error("Kết nối bị ngắt");
      return { progress: { answered_count: 1, total_questions: 4 } };
    },
  } });
  input(page, "Câu đã lưu ở máy chủ");
  await page.handlers.get("#answer-form:submit")({ preventDefault() {} });
  assert.equal(submits, 1);
  assert.equal(page.element("#submit-answer").hidden, true);
  assert.equal(page.element("#answer-text").readOnly, true);
  assert.equal(draftLabel(page), "Đã nộp bài");
  assert.equal(page.element("#workspace-status").hidden, true);
  assert.equal(page.element("#workspace-error-actions").hidden, true);
  assert.equal(page.element("#continue-saved").hidden, false);
  await submitAnswer(page);
  await page.handlers.get("#continue-saved:click")({ preventDefault() {} });
  assert.equal(submits, 1);
  assert.equal(advances, 2);
  assert.equal(page.navigation, "/sessions/session-1");
});

test("beforeunload warns while an unsaved draft is dirty", () => {
  const page = browser({ api: {} });
  input(page, "Bản nháp chưa lưu");
  let prevented = false;
  const event = { preventDefault() { prevented = true; }, returnValue: null };
  page.handlers.get("window:beforeunload")(event);
  assert.equal(prevented, true);
  assert.equal(event.returnValue, "");
});

test("failed draft save keeps the answer visible and stays on the question", async () => {
  const page = browser({ api: { saveDraft: async () => { throw new Error("Không lưu được"); } } });
  input(page, "Bản nháp vẫn giữ trong ô");
  openLeave(page);
  await page.handlers.get("#workspace-leave-confirm:click")();
  assert.equal(page.navigation, null);
  assert.equal(page.element("#answer-text").value, "Bản nháp vẫn giữ trong ô");
  assert.match(page.element("#workspace-error").textContent, /Không lưu được/);
});

test("stale api client without saveDraft shows clear reload guidance instead of TypeError", async () => {
  const page = browser({ api: {} });
  input(page, "Nội dung cần giữ nguyên");
  await page.handlers.get("#answer-form:submit")({ preventDefault() {} });
  assert.equal(page.navigation, null);
  assert.equal(page.element("#answer-text").value, "Nội dung cần giữ nguyên");
  assert.match(page.element("#workspace-error").textContent, /Ctrl\+F5/);
});

test("coding box merges explanation and code into markdown fence and supports Tab/Enter indentation", async () => {
  const submittedPayloads = [];
  const page = browser({
    api: {
      saveDraft: async () => {},
      submitAnswer: async (_id, payload) => { submittedPayloads.push(payload); },
      nextQuestion: async () => ({ progress: { answered_count: 1, total_questions: 4 } }),
    },
  });
  const codeField = page.element("#answer-code");
  codeField.value = "def f():";
  codeField.selectionStart = 8;
  codeField.selectionEnd = 8;
  page.handlers.get("#answer-code:keydown")({ key: "Enter", shiftKey: false, preventDefault() {} });
  assert.equal(codeField.value, "def f():\n    ");

  codeField.value = "def f():\nreturn 1";
  codeField.selectionStart = 9;
  codeField.selectionEnd = 9;
  page.handlers.get("#answer-code:keydown")({ key: "Tab", shiftKey: false, preventDefault() {} });
  assert.equal(codeField.value, "def f():\n    return 1");

  input(page, "Giải thích ngắn gọn.");
  await page.handlers.get("#answer-form:submit")({ preventDefault() {} });
  assert.equal(submittedPayloads.length, 1);
  assert.equal(
    submittedPayloads[0].text,
    "Giải thích ngắn gọn.\n\n```python\ndef f():\n    return 1\n```"
  );
});

test("imported UTF-8 source joins the existing draft and rejected files preserve it", async () => {
  const drafts = [];
  const page = browser({ api: { saveDraft: async (_id, draft) => drafts.push(draft.text) } });
  const picker = page.element("#source-file");
  const code = page.element("#answer-code");
  const change = page.handlers.get("#source-file:change");
  code.value = "# existing";
  const data = new TextEncoder().encode('print("Tiếng Việt")\r\n');
  picker.files = [{ name: "solution.py", size: data.length, arrayBuffer: async () => data.buffer }];
  await change();
  assert.equal(code.value, '# existing\n\nprint("Tiếng Việt")\n');
  await page.fireTimer(600);
  assert.match(drafts[0], /print\("Tiếng Việt"\)/);

  picker.files = [{ name: "solution.py", size: 80001 }];
  await change();
  assert.match(page.element("#source-file-status").textContent, /80 KB/);
  assert.equal(code.value, '# existing\n\nprint("Tiếng Việt")\n');
});

test("code-only server draft is preserved instead of overwritten by stale sessionStorage", () => {
  const handlers = new Map();
  const elements = new Map();
  const storage = new Map([["draft:v2:session-1:question-1:v1", "Stale browser draft"]]);
  function element(selector) {
    if (!elements.has(selector)) {
      elements.set(selector, {
        value: "", textContent: "", hidden: false, disabled: false,
        dataset: {}, readOnly: false,
        addEventListener(name, callback) { handlers.set(`${selector}:${name}`, callback); },
        focus() {},
        insertAdjacentElement() {},
      });
    }
    return elements.get(selector);
  }
  element("[data-workspace]").dataset = {
    sessionId: "session-1", questionId: "question-1", questionVersion: "1",
    currentIndex: "0", answerId: "",
  };
  element("#answer-text").value = "";
  element("#answer-code").value = "def server_saved():\n    return 42";
  const sessionStorage = {
    getItem: (key) => storage.get(key) ?? null,
    setItem: (key, value) => storage.set(key, value),
    removeItem: (key) => storage.delete(key),
  };
  const window = {
    InterviewApi: { saveDraft: async () => {} },
    crypto: { randomUUID: () => "sub-code-only" },
    sessionStorage,
    addEventListener() {},
    setTimeout: () => 1,
    clearTimeout: () => {},
    location: { origin: "http://localhost", assign() {} },
  };
  vm.runInNewContext(script, {
    window,
    document: { querySelector: element, createElement: () => ({ addEventListener() {} }) },
    sessionStorage, URL, TextDecoder,
    Date: { now: () => 1000 }, Math, JSON, Number, String, Boolean, Error,
    encodeURIComponent,
  });
  assert.equal(element("#answer-code").value, "def server_saved():\n    return 42");
  assert.equal(element("#answer-text").value, "");
});

test("workspace_hints.js includes #answer-code fence when requesting live AI hint", async () => {
  const hintsScript = fs.readFileSync(
    path.join(__dirname, "../../source/view/static/js/workspace_hints.js"), "utf8"
  );
  const generatedCalls = [];
  let clickHandler = null;
  const contentEl = { hidden: true, textContent: "" };
  const buttonEl = {
    dataset: { questionId: "prog.py.1", level: "2" },
    disabled: false,
    getAttribute: (attr) => (attr === "aria-controls" ? "ws-hint-2" : null),
    setAttribute() {},
    removeAttribute() {},
    addEventListener(name, cb) { if (name === "click") clickHandler = cb; },
  };
  const byId = {
    "answer-text": { value: "" },
    "answer-code": { value: "def check_stock():\n    pass" },
    "ws-hint-2": contentEl,
  };
  const window = {
    InterviewApi: {
      generateHint: async (qid, level, draft) => {
        generatedCalls.push({ qid, level, draft });
        return { content: "Kiểm tra điều kiện tồn kho trong transaction." };
      },
      getHints: async () => [{ content: "Static fallback" }],
    },
  };
  vm.runInNewContext(hintsScript, {
    window,
    document: {
      getElementById: (id) => byId[id] || null,
      querySelector: (sel) => (sel === "[data-coding-panel]" ? { dataset: { codingLang: "python" } } : null),
      querySelectorAll: (sel) => (sel === ".js-load-hint" ? [buttonEl] : []),
    },
    Number, String, Error,
  });
  assert.ok(clickHandler);
  await clickHandler();
  assert.equal(generatedCalls.length, 1);
  assert.equal(
    generatedCalls[0].draft,
    "```python\ndef check_stock():\n    pass\n```"
  );
  assert.equal(contentEl.textContent, "Kiểm tra điều kiện tồn kho trong transaction.");
});

test("api_client.generateHint caps current_answer at 20,000 characters", async () => {
  const apiScript = fs.readFileSync(
    path.resolve(__dirname, "../../source/view/static/js/api_client.js"),
    "utf8"
  );
  let postedBody = null;
  const sandbox = {
    window: {},
    fetch: async (_url, options) => {
      postedBody = JSON.parse(options.body);
      return {
        ok: true,
        status: 200,
        json: async () => ({ content: "OK" }),
      };
    },
    encodeURIComponent,
    String,
    Number,
    Object,
    Array,
    Error,
  };
  vm.runInNewContext(apiScript, sandbox);
  await sandbox.window.InterviewApi.generateHint("prog.py.1", 1, "a".repeat(25000));
  assert.ok(postedBody);
  assert.equal(postedBody.current_answer.length, 20000);
});

test("coding box Escape releases Tab/Shift+Tab keyboard trap and re-engages on typing", () => {
  const page = browser({ api: { saveDraft: async () => {} } });
  const codeField = page.element("#answer-code");
  const answerField = page.element("#answer-text");
  codeField.value = "return wallet_id";
  codeField.selectionStart = 0;
  codeField.selectionEnd = 0;

  // Normal Tab indents by 4 spaces and prevents default focus move.
  let tabPrevented = false;
  page.handlers.get("#answer-code:keydown")({
    key: "Tab",
    shiftKey: false,
    preventDefault() { tabPrevented = true; },
  });
  assert.equal(tabPrevented, true);
  assert.equal(codeField.value, "    return wallet_id");

  // Escape releases Tab indentation so next Tab leaves #answer-code without preventDefault.
  let escPrevented = false;
  page.handlers.get("#answer-code:keydown")({
    key: "Escape",
    preventDefault() { escPrevented = true; },
  });
  assert.equal(escPrevented, true);

  let releasedTabPrevented = false;
  page.handlers.get("#answer-code:keydown")({
    key: "Tab",
    shiftKey: false,
    preventDefault() { releasedTabPrevented = true; },
  });
  assert.equal(releasedTabPrevented, false);
  assert.equal(codeField.value, "    return wallet_id");

  // Escape + Shift+Tab moves focus directly back to #answer-text.
  answerField.focused = false;
  page.handlers.get("#answer-code:keydown")({ key: "Escape", preventDefault() {} });
  let shiftTabPrevented = false;
  page.handlers.get("#answer-code:keydown")({
    key: "Tab",
    shiftKey: true,
    preventDefault() { shiftTabPrevented = true; },
  });
  assert.equal(shiftTabPrevented, true);
  assert.equal(answerField.focused, true);

  // Typing a regular character after Escape re-engages normal Tab indentation.
  page.handlers.get("#answer-code:keydown")({ key: "Escape", preventDefault() {} });
  page.handlers.get("#answer-code:keydown")({ key: "a", preventDefault() {} });
  let reengagedPrevented = false;
  page.handlers.get("#answer-code:keydown")({
    key: "Tab",
    shiftKey: false,
    preventDefault() { reengagedPrevented = true; },
  });
  assert.equal(reengagedPrevented, true);
});

test("401 on autosave preserves newer local prose+code draft across login redirect and overrides stale server draft", async () => {
  let authHook = null;
  const page1 = browser({
    api: {
      onAuthRequired(cb) { authHook = cb; },
      saveDraft: async () => {
        if (authHook) authHook({ path: "/sessions/session-1/draft", method: "PUT", loginUrl: "/auth/login?next=%2Fsessions%2Fsession-1" });
        const err = new Error("Đăng nhập để tiếp tục.");
        err.status = 401;
        throw err;
      },
    },
  });

  page1.element("#answer-code").value = "def lock_wallet(wallet_id):\n    return wallet_id";
  input(page1, "Bản nháp mới hơn khi hết hạn cookie");
  await page1.fireTimer(600);

  // Local draft + auth recovery marker saved, and beforeunload does not block login redirect.
  const savedLocal = page1.sessionStorage.getItem("draft:session-1:question-1");
  assert.match(savedLocal, /Bản nháp mới hơn khi hết hạn cookie/);
  assert.match(savedLocal, /def lock_wallet\(wallet_id\):/);
  assert.equal(page1.sessionStorage.getItem("draft:auth_recovery:session-1:question-1"), "1");
  let unloadBlocked = false;
  page1.handlers.get("window:beforeunload")({ preventDefault() { unloadBlocked = true; } });
  assert.equal(unloadBlocked, false);

  // Simulate returning to /sessions/session-1 after re-login when server still had an older draft.
  const syncedAfterLogin = [];
  const handlers2 = new Map();
  const timers2 = new Map();
  const elements2 = new Map();
  let nextTimer2 = 1;
  const el2 = (selector) => {
    if (!elements2.has(selector)) {
      elements2.set(selector, {
        value: "",
        textContent: "",
        hidden: false,
        disabled: false,
        dataset: {},
        readOnly: false,
        addEventListener(name, cb) { handlers2.set(`${selector}:${name}`, cb); },
        focus() { this.focused = true; },
      });
    }
    return elements2.get(selector);
  };
  el2("[data-workspace]").dataset = {
    sessionId: "session-1",
    questionId: "question-1",
    questionVersion: "1",
    currentIndex: "0",
    answerId: "",
  };
  el2("#answer-text").value = "Bản nháp cũ trên máy chủ";
  el2("#answer-code").value = "pass";

  const win2 = {
    InterviewApi: { saveDraft: async (_sid, body) => syncedAfterLogin.push(body.text) },
    sessionStorage: page1.sessionStorage,
    addEventListener() {},
    setTimeout(cb, delay) {
      const id = nextTimer2++;
      timers2.set(id, { cb, delay });
      return id;
    },
    clearTimeout: (id) => timers2.delete(id),
    location: { origin: "http://localhost", assign() {} },
  };
  vm.runInNewContext(script, {
    window: win2,
    document: { querySelector: el2, createElement: () => ({ addEventListener() {} }) },
    sessionStorage: page1.sessionStorage,
    URL,
    TextDecoder,
    Date,
    Math,
    JSON,
    Number,
    String,
    Boolean,
    Error,
    encodeURIComponent,
  });

  assert.equal(el2("#answer-text").value, "Bản nháp mới hơn khi hết hạn cookie");
  assert.equal(el2("#answer-code").value, "def lock_wallet(wallet_id):\n    return wallet_id");
  assert.equal(page1.sessionStorage.getItem("draft:auth_recovery:session-1:question-1"), null);

  const syncTimer = [...timers2.values()].find((t) => t.delay === 600);
  assert.ok(syncTimer, "expected sync save timer after auth recovery");
  await syncTimer.cb();
  assert.equal(syncedAfterLogin.length, 1);
  assert.match(syncedAfterLogin[0], /Bản nháp mới hơn khi hết hạn cookie/);
  assert.match(syncedAfterLogin[0], /wallet_id/);
});

test("401 on autosave keeps auth redirect status and preserves a cleared draft over the stale server draft", async () => {
  let authHook = null;
  const page1 = browser({
    initialText: "Bản nháp cũ trên máy chủ",
    api: {
      onAuthRequired(cb) { authHook = cb; },
      saveDraft: async () => {
        if (authHook) authHook({ path: "/sessions/session-1/draft", method: "PUT", loginUrl: "/auth/login?next=%2Fsessions%2Fsession-1" });
        const err = new Error("Vui lòng đăng nhập để tiếp tục.");
        err.status = 401;
        throw err;
      },
    },
  });

  // User clears the stale server draft to empty when cookie has expired.
  input(page1, "");
  await page1.fireTimer(600);
  assert.match(page1.element("#workspace-status").textContent, /Đang chuyển tới trang đăng nhập/);
  assert.equal(page1.sessionStorage.getItem("draft:session-1:question-1"), "");
  assert.equal(page1.sessionStorage.getItem("draft:auth_recovery:session-1:question-1"), "1");

  // The leave action must not flash an error or race the sign-in redirect.
  page1.element("#workspace-error").hidden = true;
  openLeave(page1);
  assert.equal(page1.element("#workspace-error").hidden, true);
  assert.equal(page1.navigation, null);

  // Returning after re-login must keep the cleared empty draft rather than resurrecting the stale server draft.
  const elements2 = new Map();
  const el2 = (selector) => {
    if (!elements2.has(selector)) {
      elements2.set(selector, {
        value: "", textContent: "", hidden: false, disabled: false,
        dataset: {}, readOnly: false,
        addEventListener() {}, focus() {},
      });
    }
    return elements2.get(selector);
  };
  el2("[data-workspace]").dataset = {
    sessionId: "session-1", questionId: "question-1", questionVersion: "1",
    currentIndex: "0", answerId: "",
  };
  el2("#answer-text").value = "Bản nháp cũ trên máy chủ";
  el2("#answer-code").value = "";

  vm.runInNewContext(script, {
    window: {
      InterviewApi: { saveDraft: async () => {} },
      sessionStorage: page1.sessionStorage,
      addEventListener() {},
      setTimeout: () => 1,
      clearTimeout() {},
      location: { origin: "http://localhost", assign() {} },
    },
    document: { querySelector: el2, createElement: () => ({ addEventListener() {} }) },
    sessionStorage: page1.sessionStorage,
    URL, TextDecoder, Date, Math, JSON, Number, String, Boolean, Error, encodeURIComponent,
  });

  assert.equal(el2("#answer-text").value, "");
});

test("2-step Ctrl+Enter from #answer-text submits on 2nd press when focus moves to confirm button and Escape restores focus", async () => {
  const submitted = [];
  const page = browser({
    api: {
      saveDraft: async () => {},
      submitAnswer: async (_id, payload) => { submitted.push(payload.text); },
      nextQuestion: async () => ({ progress: { answered_count: 1, total_questions: 4 } }),
    },
  });

  input(page, "Giải thích đầy đủ transaction và cô lập dữ liệu.");
  assert.equal(page.element("#ctrl-enter-confirm").hidden, true);

  // 1st Ctrl+Enter in #answer-text opens confirm dialog and focuses #ctrl-enter-submit without submitting yet.
  let firstPrevented = false;
  page.handlers.get("#answer-text:keydown")({
    key: "Enter",
    ctrlKey: true,
    preventDefault() { firstPrevented = true; },
  });
  assert.equal(firstPrevented, true);
  assert.equal(page.element("#ctrl-enter-confirm").hidden, false);
  assert.equal(page.activeElement, page.element("#ctrl-enter-submit"));
  assert.equal(submitted.length, 0);

  // Pressing Escape while focus is on #ctrl-enter-submit hides confirm box and restores focus to #answer-text.
  let escPrevented = false;
  page.handlers.get("#ctrl-enter-submit:keydown")({
    key: "Escape",
    preventDefault() { escPrevented = true; },
  });
  assert.equal(escPrevented, true);
  assert.equal(page.element("#ctrl-enter-confirm").hidden, true);
  assert.equal(page.activeElement, page.element("#answer-text"));

  // Re-open with 1st Ctrl+Enter, then press 2nd Ctrl+Enter on #ctrl-enter-submit (or document) -> submits immediately!
  page.handlers.get("#answer-text:keydown")({
    key: "Enter",
    ctrlKey: true,
    preventDefault() {},
  });
  assert.equal(page.element("#ctrl-enter-confirm").hidden, false);
  assert.equal(page.activeElement, page.element("#ctrl-enter-submit"));

  let secondPrevented = false;
  page.handlers.get("document:keydown")({
    key: "Enter",
    ctrlKey: true,
    preventDefault() { secondPrevented = true; },
  });
  await new Promise((resolve) => setImmediate(resolve));

  assert.equal(secondPrevented, true);
  assert.equal(page.element("#ctrl-enter-confirm").hidden, true);
  assert.equal(submitted.length, 1);
  assert.equal(submitted[0], "Giải thích đầy đủ transaction và cô lập dữ liệu.");
  assert.equal(page.navigation, "/sessions/session-1");
});

test("2-step Ctrl+Enter from #answer-code does not insert newline, restores focus to #answer-code on Escape, and submits on 2nd press", async () => {
  const submitted = [];
  const page = browser({
    api: {
      saveDraft: async () => {},
      submitAnswer: async (_id, payload) => { submitted.push(payload.text); },
      nextQuestion: async () => ({ progress: { answered_count: 1, total_questions: 4 } }),
    },
  });

  const codeField = page.element("#answer-code");
  codeField.value = "def transfer(a, b):";
  codeField.selectionStart = codeField.value.length;
  codeField.selectionEnd = codeField.value.length;
  codeField.focus();

  // 1st Ctrl+Enter in #answer-code must NOT trigger Enter newline/auto-indent!
  let firstPrevented = false;
  page.handlers.get("#answer-code:keydown")({
    key: "Enter",
    ctrlKey: true,
    preventDefault() { firstPrevented = true; },
  });
  assert.equal(firstPrevented, true);
  assert.equal(codeField.value, "def transfer(a, b):");
  assert.equal(page.element("#ctrl-enter-confirm").hidden, false);
  assert.equal(page.activeElement, page.element("#ctrl-enter-submit"));
  assert.equal(submitted.length, 0);

  // Escape from confirm box restores focus to #answer-code (lastEditorFocus) and keeps Tab indentation active.
  page.handlers.get("#ctrl-enter-confirm:keydown")({
    key: "Escape",
    preventDefault() {},
  });
  assert.equal(page.element("#ctrl-enter-confirm").hidden, true);
  assert.equal(page.activeElement, codeField);

  let tabPrevented = false;
  page.handlers.get("#answer-code:keydown")({
    key: "Tab",
    shiftKey: false,
    preventDefault() { tabPrevented = true; },
  });
  assert.equal(tabPrevented, true);

  // 1st Meta+Enter in #answer-code + 2nd Meta+Enter on #ctrl-enter-submit submits fenced code immediately!
  codeField.value = "def transfer(a, b):\n    return a, b";
  page.handlers.get("#answer-code:keydown")({
    key: "Enter",
    metaKey: true,
    preventDefault() {},
  });
  assert.equal(page.element("#ctrl-enter-confirm").hidden, false);

  page.handlers.get("#ctrl-enter-submit:keydown")({
    key: "Enter",
    metaKey: true,
    preventDefault() {},
  });
  await new Promise((resolve) => setImmediate(resolve));

  assert.equal(submitted.length, 1);
  assert.equal(submitted[0], "```python\ndef transfer(a, b):\n    return a, b\n```");
  assert.equal(page.navigation, "/sessions/session-1");
});

test("question_bank.js filters by multiple difficulties, handles '/' and restores focus on Escape", () => {
  const qbScript = fs.readFileSync(
    path.join(__dirname, "../../source/view/static/js/question_bank.js"), "utf8"
  );
  let nowMs = 1000;
  let activeElement = null;
  const docHandlers = new Map();
  const makeNode = (tagName = "DIV", id = "") => {
    const listeners = new Map();
    return {
      id,
      tagName,
      hidden: false,
      disabled: false,
      value: "",
      textContent: "",
      isConnected: true,
      dataset: {},
      style: {},
      options: [],
      classList: {
        add() {},
        remove() {},
        toggle() {},
      },
      setAttribute() {},
      removeAttribute() {},
      addEventListener(name, cb) { listeners.set(name, cb); },
      emit(name, ev = {}) { listeners.get(name)?.(ev); },
      focus() { activeElement = this; this.focused = true; },
      querySelector() { return null; },
      querySelectorAll() { return []; },
      replaceChildren() {},
    };
  };

  const searchInput = makeNode("INPUT", "qb-search-input");
  const drawer = makeNode("ASIDE", "qb-modal");
  drawer.hidden = true;
  const closeBtn = makeNode("BUTTON", "qb-modal-close");
  const openerBtn = makeNode("BUTTON", "opener-1");
  openerBtn.dataset = { questionId: "prog.c02.mutable_default_arg.v1" };
  const card = makeNode("ARTICLE", "");
  card.dataset = {
    id: "prog.c02.mutable_default_arg.v1",
    category: "programming_knowledge",
    difficulty: "foundational",
    language: "vi",
  };
  card.querySelector = (sel) => (sel === ".js-qb-detail" ? openerBtn : null);

  drawer.showModal = () => { drawer.open = true; };
  drawer.close = () => { drawer.open = false; };
  const difficulty = makeNode("DETAILS", "qb-difficulty");
  const trigger = makeNode("SUMMARY", "qb-difficulty-trigger");
  trigger.getClientRects = () => [{}];
  const difficultyValue = makeNode("SPAN", "qb-difficulty-value");
  const levels = ["foundational", "applied"].map(level => {
    const node = makeNode("INPUT");
    node.value = level;
    return node;
  });

  const grid = makeNode("DIV", "qb-grid");
  grid.dataset = { accountAuthenticated: "true" };
  grid.querySelectorAll = (sel) => (sel === ".qb-card" ? [card] : []);

  const byId = {
    "qb-grid": grid,
    "qb-page": makeNode("SECTION", "qb-page"),
    "qb-workspace": makeNode("DIV", "qb-workspace"),
    "qb-filter-scroll": makeNode("DIV", "qb-filter-scroll"),
    "qb-search-input": searchInput,
    "qb-search-clear": makeNode("BUTTON", "qb-search-clear"),
    "qb-difficulty": difficulty,
    "qb-difficulty-trigger": trigger,
    "qb-difficulty-value": difficultyValue,
    "qb-modal": drawer,
    "qb-drawer-meta": makeNode("DIV", "qb-drawer-meta"),
    "qb-drawer-tabs-slot": makeNode("DIV", "qb-drawer-tabs-slot"),
    "qb-drawer-backdrop": makeNode("DIV", "qb-drawer-backdrop"),
    "qb-modal-details": makeNode("DIV", "qb-modal-details"),
    "qb-modal-practice-btn": makeNode("BUTTON", "qb-modal-practice-btn"),
    "qb-modal-close": closeBtn,
    "qb-count-display": makeNode("P", "qb-count-display"),
    "qb-results-heading": makeNode("H2", "qb-results-heading"),
    "qb-empty": makeNode("DIV", "qb-empty"),
    "qb-empty-level": makeNode("DIV", "qb-empty-level"),
    "qb-reset-level": makeNode("BUTTON", "qb-reset-level"),
    "qb-reset-filters": makeNode("BUTTON", "qb-reset-filters"),
    "qb-page-error": makeNode("P", "qb-page-error"),
  };

  const sandbox = {
    window: {
      matchMedia: () => ({ matches: false, addEventListener() {} }),
      InterviewApi: { getQuestion: () => new Promise(() => {}) },
      addEventListener() {},
    },
    document: {
      documentElement: { lang: "vi" },
      get activeElement() { return activeElement; },
      getElementById: (id) => byId[id] || null,
      querySelectorAll: (sel) => {
        if (sel === ".qb-chip") return [];
        if (sel === ".qb-difficulty-checkbox") return levels;
        if (sel === ".js-qb-detail") return [openerBtn];
        return [];
      },
      addEventListener(name, cb) { docHandlers.set(name, cb); },
      createElement: (tag) => makeNode(tag.toUpperCase()),
      createTextNode: (t) => ({ textContent: t }),
      createDocumentFragment: () => ({ append() {} }),
    },
    location: { href: "http://localhost/question-bank", search: "", pathname: "/question-bank", hash: "" },
    history: { replaceState() {} },
    URL,
    URLSearchParams,
    AbortController,
    Date: { now: () => nowMs },
    String,
    Number,
    Map,
  };

  vm.runInNewContext(qbScript, sandbox);

  assert.equal(difficultyValue.textContent, "");
  difficulty.open = true;
  searchInput.value = "mutable";
  levels[1].checked = true;
  levels[1].emit("change");
  assert.equal(difficultyValue.textContent, "Vận dụng");
  assert.equal(card.hidden, true);
  assert.equal(byId["qb-empty-level"].hidden, false);
  assert.equal(byId["qb-empty"].hidden, true);
  assert.equal(difficulty.open, true);
  docHandlers.get("keydown")({ key: "Escape", preventDefault() {}, stopPropagation() {} });
  assert.equal(difficulty.open, false);
  assert.equal(activeElement, trigger);
  assert.equal(levels[1].checked, true);
  byId["qb-reset-level"].emit("click");
  assert.equal(searchInput.value, "mutable");
  assert.equal(difficultyValue.textContent, "");
  assert.equal(byId["qb-empty-level"].hidden, true);
  assert.equal(activeElement, trigger);
  levels[0].checked = true;
  levels[0].emit("change");
  assert.equal(difficultyValue.textContent, "Nền tảng");
  assert.equal(card.hidden, false);
  levels[1].checked = true;
  levels[1].emit("change");
  assert.equal(difficultyValue.textContent, "Nền tảng, Vận dụng");
  assert.equal(card.hidden, false);
  byId["qb-reset-filters"].emit("click");
  assert.equal(difficultyValue.textContent, "");

  // Press '/' outside editable -> focuses #qb-search-input and strips stray '/' within 60ms.
  activeElement = openerBtn;
  let slashPrevented = false;
  docHandlers.get("keydown")({
    key: "/",
    ctrlKey: false,
    metaKey: false,
    altKey: false,
    preventDefault() { slashPrevented = true; },
  });
  assert.equal(slashPrevented, true);
  assert.equal(activeElement, searchInput);

  nowMs += 25;
  searchInput.value = "/";
  searchInput.emit("input", { data: "/" });
  assert.equal(searchInput.value, "");

  // Open drawer via openerBtn -> focus moves inside drawer -> Escape closes drawer and restores focus to openerBtn!
  openerBtn.emit("click", { stopPropagation() {} });
  assert.equal(drawer.hidden, false);
  assert.equal(activeElement, closeBtn);

  const innerInput = makeNode("INPUT", "drawer-inner-focus");
  activeElement = innerInput;
  let escPrevented = false;
  docHandlers.get("keydown")({
    key: "Escape",
    preventDefault() { escPrevented = true; },
    stopPropagation() {},
  });
  assert.equal(escPrevented, true);
  assert.equal(drawer.hidden, true);
  assert.equal(activeElement, openerBtn);
});

test("question_bank.js answer history renders expired, in-progress, and result links accurately", async () => {
  const qbScript = fs.readFileSync(
    path.join(__dirname, "../../source/view/static/js/question_bank.js"), "utf8"
  );
  const makeNode = (tagName = "DIV", id = "") => {
    const listeners = new Map();
    const attrs = new Map();
    const node = {
      id,
      tagName,
      hidden: false,
      disabled: false,
      value: "",
      textContent: "",
      isConnected: true,
      dataset: {},
      style: {},
      options: [],
      children: [],
      classList: { add() {}, remove() {}, toggle() {} },
      setAttribute(k, v) { attrs.set(k, String(v)); },
      getAttribute(k) { return attrs.get(k) ?? null; },
      removeAttribute(k) { attrs.delete(k); },
      addEventListener(name, cb) { listeners.set(name, cb); },
      emit(name, ev = {}) { listeners.get(name)?.(ev); },
      focus() {},
      append(...items) { this.children.push(...items); },
      replaceChildren(...items) { this.children = [...items]; },
      remove() {},
      querySelector(sel) {
        if (sel === ".js-qb-detail") return openerBtn;
        return null;
      },
      querySelectorAll(sel) {
        if (sel === "a") {
          const found = [];
          const walk = (n) => {
            if (!n || typeof n !== "object") return;
            if (n.tagName === "A") found.push(n);
            (n.children || []).forEach(walk);
          };
          walk(this);
          return found;
        }
        return [];
      },
    };
    return node;
  };

  const openerBtn = makeNode("BUTTON", "opener-1");
  openerBtn.dataset = { questionId: "prog.c02.mutable_default_arg.v1" };
  const card = makeNode("ARTICLE", "");
  card.dataset = {
    id: "prog.c02.mutable_default_arg.v1",
    category: "programming_knowledge",
    difficulty: "foundational",
    language: "vi",
  };
  const drawer = makeNode("ASIDE", "qb-modal");
  drawer.hidden = true;
  drawer.showModal = () => { drawer.open = true; };
  drawer.close = () => { drawer.open = false; };
  const drawerTabsSlot = makeNode("DIV", "qb-drawer-tabs-slot");
  const modalDetails = makeNode("DIV", "qb-modal-details");
  const grid = makeNode("DIV", "qb-grid");
  grid.dataset = { accountAuthenticated: "true" };
  grid.querySelectorAll = (sel) => (sel === ".qb-card" ? [card] : []);

  const byId = {
    "qb-grid": grid,
    "qb-page": makeNode("SECTION", "qb-page"),
    "qb-workspace": makeNode("DIV", "qb-workspace"),
    "qb-filter-scroll": makeNode("DIV", "qb-filter-scroll"),
    "qb-search-input": makeNode("INPUT", "qb-search-input"),
    "qb-search-clear": makeNode("BUTTON", "qb-search-clear"),
    "qb-difficulty": makeNode("DETAILS", "qb-difficulty"),
    "qb-difficulty-trigger": makeNode("SUMMARY", "qb-difficulty-trigger"),
    "qb-difficulty-value": makeNode("SPAN", "qb-difficulty-value"),
    "qb-modal": drawer,
    "qb-drawer-meta": makeNode("DIV", "qb-drawer-meta"),
    "qb-drawer-tabs-slot": drawerTabsSlot,
    "qb-drawer-backdrop": makeNode("DIV", "qb-drawer-backdrop"),
    "qb-modal-details": modalDetails,
    "qb-modal-practice-btn": makeNode("BUTTON", "qb-modal-practice-btn"),
    "qb-modal-close": makeNode("BUTTON", "qb-modal-close"),
    "qb-count-display": makeNode("P", "qb-count-display"),
    "qb-results-heading": makeNode("H2", "qb-results-heading"),
    "qb-empty": makeNode("DIV", "qb-empty"),
    "qb-empty-level": makeNode("DIV", "qb-empty-level"),
    "qb-reset-level": makeNode("BUTTON", "qb-reset-level"),
    "qb-reset-filters": makeNode("BUTTON", "qb-reset-filters"),
    "qb-page-error": makeNode("P", "qb-page-error"),
  };

  const sandbox = {
    window: {
      matchMedia: () => ({ matches: false, addEventListener() {} }),
      InterviewApi: {
        getQuestion: async () => ({
          id: "prog.c02.mutable_default_arg.v1",
          category: "programming_knowledge",
          difficulty: "foundational",
          prompt: "Demo prompt",
        }),
        getQuestionAttempts: async () => ({
          total: 3,
          offset: 0,
          attempts: [
            {
              session_id: "s-done",
              answer_id: "a-1",
              answer_revision: 1,
              text: "Completed answer",
              submitted_at: "2026-12-14T10:00:00Z",
              session_state: "completed",
              can_open_results: true,
            },
            {
              session_id: "s-exp",
              answer_id: "a-2",
              answer_revision: 1,
              text: "Expired answer",
              submitted_at: "2026-12-14T09:00:00Z",
              session_state: "expired",
              can_open_results: false,
            },
            {
              session_id: "s-prog",
              answer_id: "a-3",
              answer_revision: 1,
              text: "In-progress answer",
              submitted_at: "2026-12-14T08:00:00Z",
              session_state: "in_progress",
              can_open_results: false,
            },
          ],
        }),
      },
      addEventListener() {},
    },
    document: {
      documentElement: { lang: "vi" },
      activeElement: null,
      getElementById: (id) => byId[id] || null,
      querySelectorAll: (sel) => (sel === ".js-qb-detail" ? [openerBtn] : []),
      addEventListener() {},
      createElement: (tag) => makeNode(tag.toUpperCase()),
      createElementNS: (_ns, tag) => makeNode(tag.toUpperCase()),
      createTextNode: (t) => ({ textContent: t }),
      createDocumentFragment: () => ({ append() {} }),
    },
    location: { href: "http://localhost/question-bank", search: "", pathname: "/question-bank", hash: "" },
    history: { replaceState() {} },
    URL,
    URLSearchParams,
    AbortController,
    Intl,
    Date,
    String,
    Number,
    Map,
  };

  vm.runInNewContext(qbScript, sandbox);
  openerBtn.emit("click", { stopPropagation() {} });
  await new Promise((resolve) => setImmediate(resolve));

  const tab2 = drawerTabsSlot.children[0].children[2];
  tab2.emit("click");
  await new Promise((resolve) => setImmediate(resolve));

  const historyPanel = modalDetails.children[2];
  const links = historyPanel.querySelectorAll("a");
  assert.equal(links.length, 3);
  assert.equal(links[0].textContent, "Xem bài và kết quả →");
  assert.equal(links[0].href, "/sessions/s-done/answers/a-1/result?revision=1");
  assert.equal(links[1].textContent, "Xem phiên đã hết hạn →");
  assert.equal(links[1].href, "/sessions/s-exp");
  assert.equal(links[2].textContent, "Tiếp tục phiên →");
  assert.equal(links[2].href, "/sessions/s-prog");
});

function dashboardBrowser() {
  const dashScript = fs.readFileSync(
    path.join(__dirname, "../../source/view/static/js/dashboard.js"), "utf8"
  );
  let activeElement = null;
  const docHandlers = new Map();
  const windowHandlers = new Map();
  const requests = [];
  const makeNode = (tagName = "DIV", className = "") => {
    const listeners = new Map();
    const attrs = new Map();
    const node = {
      tagName,
      className,
      hidden: false,
      disabled: false,
      value: "",
      textContent: "",
      dataset: {},
      style: { setProperty() {} },
      children: [],
      classList: {
        add(...cls) { node.className = Array.from(new Set([...node.className.split(/\s+/).filter(Boolean), ...cls])).join(" "); },
        remove(...cls) { node.className = node.className.split(/\s+/).filter((c) => c && !cls.includes(c)).join(" "); },
        toggle(c, force) {
          const has = node.className.split(/\s+/).includes(c);
          const next = force === undefined ? !has : Boolean(force);
          if (next) node.classList.add(c); else node.classList.remove(c);
        },
      },
      setAttribute(k, v) { attrs.set(k, String(v)); },
      getAttribute(k) { return attrs.get(k) ?? null; },
      removeAttribute(k) { attrs.delete(k); },
      addEventListener(name, cb) { listeners.set(name, cb); },
      emit(name, ev = {}) { listeners.get(name)?.(ev); },
      focus() { activeElement = node; },
      contains(other) {
        return other === node || node.children.some((child) => child === other || child.contains?.(other));
      },
      closest(sel) { return sel === ".dash-hm-stage" ? hmStage : null; },
      getBoundingClientRect() { return { left: 20, top: 20, bottom: 32, width: 12, height: 12 }; },
      append(...kids) {
        for (const k of kids) {
          if (k && Array.isArray(k.children) && k.isFrag) {
            node.children.push(...k.children);
          } else if (k) {
            node.children.push(k);
          }
        }
      },
      replaceChildren(...kids) {
        node.children = [];
        node.append(...kids);
      },
    };
    return node;
  };

  const qSolved = makeNode("STRONG");
  const qTotal = makeNode("SPAN");
  const ring = makeNode("BUTTON");
  const diffList = makeNode("DIV");
  const hmGrid = makeNode("DIV");
  const hmCount = makeNode("STRONG");
  const hmScroll = makeNode("DIV");
  Object.assign(hmScroll, { scrollWidth: 1200, clientWidth: 600, scrollLeft: 0 });
  const rangeSelect = makeNode("SELECT");
  const activityHost = makeNode("DIV");
  const recentCalendar = makeNode("DIV");
  const recentTotal = makeNode("STRONG");
  const clearDate = makeNode("BUTTON");
  const hmStage = makeNode("DIV", "dash-hm-stage");
  hmStage.getBoundingClientRect = () => ({ left: 0, top: 0, width: 600, height: 140 });
  const hmTooltip = makeNode("DIV", "dash-hm-tooltip");
  hmTooltip.hidden = true;
  const hmInfoBtn = makeNode("BUTTON", "dash-hm-info-btn");
  hmInfoBtn.setAttribute("aria-expanded", "false");
  const hmInfoPanel = makeNode("DIV", "dash-hm-info-popover");
  hmInfoPanel.hidden = true;
  const hmInfoWrap = makeNode("SPAN", "dash-hm-info-wrap");
  hmInfoWrap.children = [hmInfoBtn, hmInfoPanel];

  const initialPayload = {
    generated_at: "2026-12-05T08:00:00Z",
    resume_session_id: null,
    has_pending_evaluations: false,
    history_total: 0,
    recent_sessions: [],
    activity_events: [{
      date: "2026-12-05",
      event_type: "answers_submitted",
      session_kind: "standard",
      answers_count: 1,
      session_id: "session.1",
      state: "completed",
      kind_label: "Phiên luyện phỏng vấn",
      title: "Phiên luyện phỏng vấn #1",
      track_label: "Python Backend",
      action_url: "/sessions/session.1/summary",
    }],
    kpis: {
      answered_questions_total: 2,
      unique_questions_solved: 2,
      question_bank_total: 96,
      question_family_total: 48,
      unique_families_solved: 1,
      unique_families_attempting: 2,
      attempting_questions_count: 3,
      decidable_evaluations_count: 0,
      unresolved_evaluations_count: 0,
      pending_evaluations_count: 0,
      rubric_average_percent: null,
      current_streak_days: 1,
      longest_streak_days: 1,
      difficulty_breakdown: [
        { difficulty: "foundational", solved: 2, total: 24, family_solved: 1, family_total: 12 },
        { difficulty: "applied", solved: 0, total: 72, family_solved: 0, family_total: 36 },
        { difficulty: "intermediate", solved: 0, total: 0, family_solved: 0, family_total: 0 },
        { difficulty: "advanced", solved: 0, total: 0, family_solved: 0, family_total: 0 },
      ],
    },
    heatmap: {
      year: 2026,
      available_years: [2025, 2024],
      selected_year: null,
      total_activities_52w: 1,
      total_activities_90d: 1,
      total_active_days_52w: 1,
      total_active_days_90d: 1,
      days: [
        {
          date: "2026-12-05",
          weekday_index: 5,
          count: 1,
          answers_count: 1,
          sessions_count: 0,
          level: 1,
          is_today: true,
          is_future: false,
        },
      ],
    },
  };

  const selectors = {
    "[data-dash-q-solved]": qSolved,
    "[data-dash-q-total]": qTotal,
    "[data-dash-ring-trigger]": ring,
    "[data-dash-diff-list]": diffList,
    "[data-dash-heatmap-grid]": hmGrid,
    "[data-dash-heatmap-scroll]": hmScroll,
    "[data-dash-hm-count]": hmCount,
    "[data-dash-range-select]": rangeSelect,
    "[data-dash-activity-host]": activityHost,
    "[data-dash-hm4w-grid]": recentCalendar,
    "[data-dash-hm4w-total]": recentTotal,
    "[data-dash-activity-clear]": clearDate,
    "[data-dash-hm-tooltip]": hmTooltip,
    "[data-dash-hm-info-btn]": hmInfoBtn,
    "[data-dash-hm-info-panel]": hmInfoPanel,
    "[data-dash-hm-info-wrap]": hmInfoWrap,
  };

  const heatmapCells = () => hmGrid.children
    .flatMap((month) => month.children[0].children)
    .filter((node) => node.className.split(" ").includes("dash-cell") && !node.disabled);
  const root = {
    querySelector: (sel) => selectors[sel] || null,
    querySelectorAll: (sel) => sel === ".dash-cell:not(:disabled)" ? heatmapCells()
      : sel === ".dash-hm4w__cell:not(:disabled)" ? recentCalendar.children.filter((n) => n.tagName === "BUTTON" && !n.disabled) : [],
  };

  const sandbox = {
    window: {
      InterviewApi: {
        getDashboard: (year) => new Promise((resolve, reject) => requests.push({ year, resolve, reject })),
      },
      setTimeout: () => 1,
      clearTimeout() {},
      addEventListener(name, cb) { windowHandlers.set(name, cb); },
    },
    document: {
      hidden: false,
      documentElement: { lang: "vi" },
      get activeElement() { return activeElement; },
      getElementById: (id) => (id === "dashboard-initial-data" ? { textContent: JSON.stringify(initialPayload) } : null),
      querySelector: (sel) => (sel === "[data-dashboard-root]" ? root : null),
      addEventListener(name, cb) { docHandlers.set(name, cb); },
      createElement: (tag) => makeNode(tag.toUpperCase()),
      createTextNode: (t) => ({ textContent: t }),
      createDocumentFragment: () => {
        const f = makeNode("FRAG");
        f.isFrag = true;
        return f;
      },
    },
    JSON,
    Date,
    Math,
    Number,
    String,
    Boolean,
    Array,
    Object,
    Map,
    Promise,
    encodeURIComponent,
  };

  vm.runInNewContext(dashScript, sandbox);
  return {
    qSolved, qTotal, ring, diffList, hmTooltip, hmInfoBtn, hmInfoPanel, heatmapCells,
    initialPayload, hmCount, hmScroll, rangeSelect, activityHost, requests, docHandlers,
    recentCalendar, recentTotal, clearDate,
    get activeElement() { return activeElement; },
    refresh: () => windowHandlers.get("focus")(),
    selectYear(year) {
      rangeSelect.value = String(year);
      rangeSelect.emit("change");
    },
  };
}

test("dashboard renders progress accessibly and Escape dismisses heatmap overlays", () => {
  const dashboard = dashboardBrowser();
  const { qSolved, qTotal, ring, diffList, hmTooltip, hmInfoBtn, hmInfoPanel, heatmapCells, docHandlers } = dashboard;

  assert.equal(qSolved.textContent, "1");
  assert.equal(qTotal.textContent, "48");
  assert.equal(ring.getAttribute("aria-label"), "1 / 48 Đã giải");
  assert.equal(diffList.children.length, 4);
  assert.equal(diffList.children[2].children[1].textContent, "Chưa mở");
  assert.equal(diffList.children[3].children[1].textContent, "Chưa mở");

  // 2. Open info popover AND focus/inspect a heatmap cell so both popover and tooltip are visible.
  hmInfoBtn.focus();
  hmInfoBtn.emit("click");
  assert.equal(hmInfoPanel.hidden, false);
  assert.equal(hmInfoBtn.getAttribute("aria-expanded"), "true");

  assert.equal(heatmapCells().length, 1);
  const [todayCell] = heatmapCells();
  todayCell.focus();
  todayCell.emit("focus");
  todayCell.emit("click");
  assert.equal(hmTooltip.hidden, false);
  assert.equal(todayCell.getAttribute("aria-pressed"), "true");
  assert.equal(dashboard.activeElement, todayCell);

  // 3. Pressing Escape while focus remains on .dash-cell hides BOTH #dash-hm-info-panel and [data-dash-hm-tooltip]!
  let escPrevented = false;
  docHandlers.get("keydown")({
    key: "Escape",
    preventDefault() { escPrevented = true; },
  });
  assert.equal(escPrevented, true);
  assert.equal(hmInfoPanel.hidden, true);
  assert.equal(hmInfoBtn.getAttribute("aria-expanded"), "false");
  assert.equal(hmTooltip.hidden, true);
  assert.equal(todayCell.getAttribute("aria-pressed"), "false");
  assert.equal(dashboard.activeElement, todayCell);
});

test("dashboard honors the latest year after a pending poll and restores the prior year on failure", async () => {
  const dashboard = dashboardBrowser();
  const { initialPayload, requests, hmCount, rangeSelect } = dashboard;
  dashboard.refresh();
  dashboard.selectYear(2025);
  dashboard.selectYear(2024);
  assert.equal(requests.length, 1);
  assert.equal(requests[0].year, null);

  requests[0].resolve({ ...initialPayload, heatmap: { ...initialPayload.heatmap, total_active_days_52w: 99 } });
  await new Promise(setImmediate);
  assert.equal(hmCount.textContent, "1");
  assert.equal(rangeSelect.value, "2024");
  assert.equal(requests[1].year, 2024);

  requests[1].resolve({
    ...initialPayload,
    heatmap: { ...initialPayload.heatmap, selected_year: 2024, total_active_days_52w: 3, days: [] },
  });
  await new Promise(setImmediate);
  assert.equal(hmCount.textContent, "3");

  dashboard.selectYear(2025);
  assert.equal(requests[2].year, 2025);
  requests[2].reject(new Error("offline"));
  await new Promise(setImmediate);
  assert.equal(rangeSelect.value, "2024");
  assert.equal(hmCount.textContent, "3");
});

test("dashboard refresh keeps calendar focus, scroll, selected day and submission links", async () => {
  const dashboard = dashboardBrowser();
  const { initialPayload, requests, heatmapCells, hmScroll, activityHost } = dashboard;
  const activity = () => activityHost.children[0];
  assert.equal(activity().href, "/sessions/session.1/summary");
  assert.equal(activity().children[1].children[1].textContent, "05/12/2026 · 1 câu đã nộp");
  const [cell] = heatmapCells();
  cell.focus();
  hmScroll.scrollLeft = 300;
  cell.emit("click");
  assert.equal(cell.getAttribute("aria-pressed"), "true");

  dashboard.refresh();
  requests[0].resolve({ ...initialPayload, generated_at: "2026-12-05T08:00:30Z" });
  await new Promise(setImmediate);
  assert.equal(heatmapCells()[0], cell);
  assert.equal(dashboard.activeElement, cell);
  assert.equal(hmScroll.scrollLeft, 300);
  assert.equal(cell.getAttribute("aria-pressed"), "true");

  dashboard.refresh();
  requests[1].resolve({
    ...initialPayload,
    heatmap: {
      ...initialPayload.heatmap,
      total_activities_52w: 2,
      days: [{ ...initialPayload.heatmap.days[0], count: 2, answers_count: 2 }],
    },
    activity_events: [{ ...initialPayload.activity_events[0], answers_count: 2 }],
  });
  await new Promise(setImmediate);
  assert.equal(dashboard.activeElement, heatmapCells()[0]);
  assert.equal(hmScroll.scrollLeft, 300);
  assert.equal(heatmapCells()[0].getAttribute("aria-pressed"), "true");
  assert.equal(activity().children[1].children[1].textContent, "05/12/2026 · 2 câu đã nộp");
});

test("refresh leaves keyboard focus in the four-week calendar, outside the annual dialog", async () => {
  const d = dashboardBrowser();
  const { initialPayload, recentCalendar, requests } = d;
  recentCalendar.children[7].focus();
  d.refresh();
  requests[0].resolve({
    ...initialPayload,
    heatmap: {
      ...initialPayload.heatmap,
      days: [{ ...initialPayload.heatmap.days[0], count: 2, answers_count: 2 }],
    },
  });
  await new Promise(setImmediate);
  assert.equal(d.activeElement, recentCalendar.children[7]);
});

test("clearing a past date restores recent activity and keeps the four-week window current", async () => {
  const d = dashboardBrowser();
  const { initialPayload, requests, clearDate, recentCalendar, activityHost } = d;
  d.selectYear(2025);
  const date = "2025-08-07";
  requests[0].resolve({
    ...initialPayload,
    heatmap: {
      ...initialPayload.heatmap,
      selected_year: 2025,
      days: [{ ...initialPayload.heatmap.days[0], date, is_today: false }],
    },
    activity_events: [{ ...initialPayload.activity_events[0], date, action_url: "/sessions/old/summary" }],
  });
  await new Promise(setImmediate);
  d.heatmapCells()[0].emit("click");
  assert.equal(activityHost.children[0].href, "/sessions/old/summary");
  assert.equal(recentCalendar.children[7].dataset.date, "2026-12-05");
  clearDate.emit("click");
  assert.equal(requests[1].year, null);
  requests[1].resolve(initialPayload);
  await new Promise(setImmediate);
  assert.equal(activityHost.children[0].href, "/sessions/session.1/summary");
  assert.equal(d.rangeSelect.value, "");
});

test("four-week calendar filters to one date, omits session opens, and supports arrow keys", async () => {
  const d = dashboardBrowser();
  const { initialPayload, recentCalendar, recentTotal, clearDate, requests, activityHost } = d;
  const day = initialPayload.heatmap.days[0];
  const event = initialPayload.activity_events[0];
  d.refresh();
  requests[0].resolve({
    ...initialPayload,
    heatmap: {
      ...initialPayload.heatmap,
      days: [
        { ...day, date: "2026-12-03", weekday_index: 3, is_today: false },
        { ...day, date: "2026-12-04", weekday_index: 4, is_today: false, answers_count: 0, sessions_count: 1 },
        day,
        { ...day, date: "2026-12-06", weekday_index: 6, is_today: false, is_future: true, answers_count: 0 },
      ],
    },
    activity_events: [
      event,
      { ...event, date: "2026-12-04", event_type: "session_started", answers_count: 0 },
      { ...event, date: "2026-12-03", session_id: "session.2", action_url: "/sessions/session.2/summary" },
    ],
  });
  await new Promise(setImmediate);
  const [twoDaysAgo, yesterday, today, future] = recentCalendar.children.slice(7);
  assert.equal(recentTotal.textContent, "2 ngày luyện");
  assert.equal(future.disabled, true);
  assert.equal(today.tabIndex, 0);
  assert.equal(activityHost.children.length, 2);
  today.emit("keydown", { key: "ArrowLeft", preventDefault() {} });
  assert.equal(d.activeElement, yesterday);
  yesterday.emit("click");
  assert.match(activityHost.children[0].textContent, /Chưa nộp/);
  twoDaysAgo.emit("click");
  assert.equal(activityHost.children.length, 1);
  assert.equal(activityHost.children[0].href, "/sessions/session.2/summary");
  clearDate.emit("click");
  assert.equal(activityHost.children.length, 2);
});
