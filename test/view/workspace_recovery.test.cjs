"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const script = fs.readFileSync(
  path.join(__dirname, "../../source/view/static/js/workspace.js"), "utf8"
);

function browser({ api, index = 0, leaveControls = false, i18n }) {
  const handlers = new Map();
  const timers = new Map();
  const elements = new Map();
  const storage = new Map();
  let nextTimer = 1;
  let navigation = null;

  function element(selector) {
    if (!elements.has(selector)) {
      elements.set(selector, {
        value: "", textContent: "", hidden: false, disabled: false,
        dataset: {}, readOnly: false,
        addEventListener(name, callback) { handlers.set(`${selector}:${name}`, callback); },
        focus() { this.focused = true; },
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
  element("#workspace-status").hidden = true;
  if (leaveControls) {
    const dialog = element("#workspace-leave-dialog");
    dialog.open = false;
    dialog.showModal = () => { dialog.open = true; };
    dialog.close = () => { dialog.open = false; handlers.get("#workspace-leave-dialog:close")?.(); };
  }

  const sessionStorage = {
    getItem: (key) => storage.get(key) ?? null,
    setItem: (key, value) => storage.set(key, value),
    removeItem: (key) => storage.delete(key),
  };
  const window = {
    __I18N__: i18n,
    InterviewApi: api,
    crypto: { randomUUID: () => "submission-1" },
    sessionStorage,
    addEventListener(name, callback) { handlers.set(`window:${name}`, callback); },
    setTimeout(callback, delay) {
      const id = nextTimer++;
      timers.set(id, { callback, delay });
      return id;
    },
    clearTimeout: (id) => timers.delete(id),
    location: { origin: "http://localhost", assign(url) { navigation = url; } },
  };

  vm.runInNewContext(script, {
    window,
    document: {
      querySelector: element,
      createElement: () => ({
        addEventListener(name, callback) { this[`on${name}`] = callback; },
      }),
    },
    sessionStorage, URL, TextDecoder,
    Date: { now: () => 1000 }, Math, JSON, Number, String, Boolean, Error,
    encodeURIComponent,
  });

  return {
    element, handlers, timers, sessionStorage,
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

test("draft autosaves to the session API after typing", async () => {
  const saves = [];
  const page = browser({ api: { saveDraft: async (...args) => saves.push(args) } });
  input(page, "Bản nháp đã nhập");
  await page.fireTimer(600);
  assert.equal(saves.length, 1);
  assert.equal(saves[0][0], "session-1");
  assert.equal(saves[0][1].question_id, "question-1");
  assert.equal(saves[0][1].text, "Bản nháp đã nhập");
  assert.equal(page.element("#draft-label").textContent, "Đã lưu bản nháp");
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
  page.handlers.get("#workspace-back:click")();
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

test("confirmed back does not save again, discards only the current browser draft and avoids a second prompt", () => {
  let saves = 0;
  const page = browser({ leaveControls: true, api: { saveDraft: async () => { saves++; } } });
  page.sessionStorage.setItem("draft:another-session:question", "Keep another draft");
  input(page, "Thay đổi chưa lưu");
  page.sessionStorage.setItem("draft:v2:session-1:question-1:v1", "Current outline");
  page.handlers.get("#workspace-back:click")();
  page.handlers.get("#workspace-leave-confirm:click")();
  assert.equal(page.navigation, "/interview");
  assert.equal(saves, 0);
  assert.equal([...page.timers.values()].filter(t => t.delay === 600).length, 0);
  assert.equal(page.sessionStorage.getItem("draft:session-1:question-1"), null);
  assert.equal(page.sessionStorage.getItem("draft:v2:session-1:question-1:v1"), null);
  assert.equal(page.sessionStorage.getItem("draft:another-session:question"), "Keep another draft");
  let prevented = false;
  page.handlers.get("window:beforeunload")({ preventDefault() { prevented = true; } });
  assert.equal(prevented, false);
});

test("save and exit waits for the latest draft before leaving", async () => {
  const saves = [];
  const page = browser({ api: { saveDraft: async (_id, draft) => saves.push(draft.text) } });
  input(page, "Nội dung mới nhất");
  await page.handlers.get("#save-exit:click")({ preventDefault() {} });
  assert.deepEqual(saves, ["Nội dung mới nhất"]);
  assert.equal(page.navigation, "/");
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

test("a failed advance after saving prevents a duplicate submission", async () => {
  let submits = 0;
  const page = browser({ api: {
    saveDraft: async () => {},
    submitAnswer: async () => { submits += 1; },
    nextQuestion: async () => { throw new Error("Kết nối bị ngắt"); },
  } });
  input(page, "Câu đã lưu ở máy chủ");
  await page.handlers.get("#answer-form:submit")({ preventDefault() {} });
  assert.equal(submits, 1);
  assert.equal(page.element("#submit-answer").hidden, true);
  assert.equal(page.element("#answer-text").readOnly, true);
  assert.match(page.element("#workspace-status").textContent, /Tải lại trang/);
  assert.ok(page.element("#workspace-status").inserted);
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
  await page.handlers.get("#save-exit:click")({ preventDefault() {} });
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
  assert.match(page.element("#draft-label").textContent, /Ctrl\+F5/);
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
