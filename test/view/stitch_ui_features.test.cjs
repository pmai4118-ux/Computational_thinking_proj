"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const hubScript = fs.readFileSync(
  path.join(__dirname, "../../source/view/static/js/interview_hub.js"),
  "utf8"
);
const warmupScript = fs.readFileSync(
  path.join(__dirname, "../../source/view/static/js/interview_warmup.js"),
  "utf8"
);
const workspaceScript = fs.readFileSync(
  path.join(__dirname, "../../source/view/static/js/workspace.js"),
  "utf8"
);
const evidenceScript = fs.readFileSync(
  path.join(__dirname, "../../source/view/static/js/evidence.js"),
  "utf8"
);

class FakeClassList {
  constructor(node) {
    this.node = node;
    this.set = new Set();
  }
  add(...names) {
    for (const n of names) this.set.add(n);
    this.node.className = Array.from(this.set).join(" ");
  }
  remove(...names) {
    for (const n of names) this.set.delete(n);
    this.node.className = Array.from(this.set).join(" ");
  }
  toggle(name, force) {
    if (force === undefined) {
      if (this.set.has(name)) this.set.delete(name);
      else this.set.add(name);
    } else if (force) {
      this.set.add(name);
    } else {
      this.set.delete(name);
    }
    this.node.className = Array.from(this.set).join(" ");
    return this.set.has(name);
  }
  contains(name) {
    return this.set.has(name);
  }
}

class DomNode {
  constructor(tag = "div") {
    this.tagName = tag.toUpperCase();
    this._className = "";
    this.classList = new FakeClassList(this);
    this.textContent = "";
    this.value = "";
    this.hidden = false;
    this.disabled = false;
    this.readOnly = false;
    this.focused = false;
    this.dataset = {};
    this.style = {};
    this.attributes = new Map();
    this.children = [];
    this.listeners = new Map();
  }
  get className() {
    return this._className;
  }
  set className(val) {
    this._className = String(val || "");
    this.classList.set = new Set(this._className.split(/\s+/).filter(Boolean));
  }
  append(...items) {
    this.children.push(...items);
  }
  replaceChildren(...items) {
    this.children = [...items];
  }
  setAttribute(name, value) {
    this.attributes.set(name, String(value));
  }
  getAttribute(name) {
    return this.attributes.get(name) ?? null;
  }
  addEventListener(name, callback) {
    const list = this.listeners.get(name) || [];
    list.push(callback);
    this.listeners.set(name, list);
  }
  dispatch(name, event = {}) {
    for (const cb of this.listeners.get(name) || []) {
      cb({ preventDefault() {}, ...event });
    }
  }
  click() {
    this.dispatch("click");
  }
  focus() {
    this.focused = true;
  }
  scrollIntoView() {}
  _matches(selector) {
    if (selector.startsWith(".")) {
      return this.classList.contains(selector.slice(1));
    }
    if (selector.startsWith("[") && selector.endsWith("]")) {
      return this.attributes.has(selector.slice(1, -1));
    }
    return this.tagName.toLowerCase() === selector.toLowerCase();
  }
  querySelectorAll(selector) {
    const out = [];
    const walk = (n) => {
      for (const c of n.children || []) {
        if (c instanceof DomNode) {
          if (c._matches(selector)) out.push(c);
          walk(c);
        }
      }
    };
    walk(this);
    return out;
  }
  querySelector(selector) {
    return this.querySelectorAll(selector)[0] || null;
  }
}

function textFromTree(node) {
  if (!node) return "";
  if (typeof node.textContent === "string" && (!node.children || node.children.length === 0)) {
    return node.textContent;
  }
  if (Array.isArray(node.children) && node.children.length > 0) {
    return node.children.map(textFromTree).join("");
  }
  return node.textContent || "";
}

const flush = () => new Promise((resolve) => setImmediate(resolve));

function elementLookup() {
  const elements = new Map();
  return selector => {
    if (!elements.has(selector)) elements.set(selector, new DomNode());
    return elements.get(selector);
  };
}

function warmupPage(api) {
  const el = elementLookup();
  const root = el("[data-warmup]");
  const cards = ["first", "second"].map(id => {
    const card = new DomNode("a");
    card.dataset.question = id;
    card.querySelector = elementLookup();
    card.querySelector("strong").textContent = id;
    return card;
  });
  const topics = cards.map(() => {
    const topic = new DomNode("button");
    topic.querySelector = elementLookup();
    return topic;
  });
  root.querySelector = el;
  root.querySelectorAll = selector => selector === "[data-question]" ? cards : topics;
  el("[data-toggle-hint]").append(new DomNode("span"));
  const window = {
    InterviewApi: api,
    __I18N__: { t: key => key },
    InterviewMarkdown: { formatRichText(node, value) { node.textContent = value; } },
  };
  const document = { querySelector: el, createElement: tag => new DomNode(tag) };
  vm.runInNewContext(warmupScript, { window, document, AbortController, clearTimeout, setTimeout });
  return { el, root, cards, topics };
}

test("Warm-up: keep code, drafts and requested hints with the right question", async () => {
  const hints = [];
  const { el, root, cards, topics } = warmupPage({
    async getQuestion(id, { preview }) {
      assert.equal(preview, true);
      return { version: 3, prompt: id, code: id === "first" ? "events = []" : null };
    },
    async getHints(...args) {
      hints.push(args);
      return [{ content: "Try two calls" }];
    },
  });
  cards[0].click();
  await flush();
  assert.equal(el(".warmup-code code").textContent, "events = []");
  assert.equal(hints.length, 0);
  el("#warmup-draft").value = "My draft";
  el("#warmup-draft").dispatch("input");
  el("[data-toggle-hint]").click();
  await flush();
  assert.deepEqual(hints, [["first", 1, null, 3]]);
  topics[1].click();
  await flush();
  assert.equal(el("#warmup-draft").value, "");
  assert.equal(el(".warmup-code").hidden, true);
  assert.equal(el("#warmup-hint").hidden, true);
  root.dispatch("keydown", { key: "Escape" });
  assert.equal(cards[1].focused, true);
  cards[0].click();
  await flush();
  assert.equal(el("#warmup-draft").value, "My draft");
  assert.equal(el("#warmup-hint").textContent, "Try two calls");
  assert.equal(hints.length, 1);
});

test("Warm-up: retry the selected question and ignore a late response after switching", async () => {
  let finishFirst;
  let signal;
  let attempts = 0;
  const { el, cards, topics } = warmupPage({
    async getQuestion(id, options) {
      if (id === "first") {
        signal = options.signal;
        return new Promise(resolve => { finishFirst = resolve; });
      }
      if (++attempts === 1) throw new Error("offline");
      return { prompt: "Current question" };
    },
  });
  cards[0].click();
  topics[1].click();
  await flush();
  assert.equal(signal.aborted, true);
  assert.equal(el("[data-retry]").hidden, false);
  el("[data-retry]").click();
  await flush();
  finishFirst({ prompt: "Previous question" });
  await flush();
  assert.equal(el("[data-retry]").hidden, true);
  assert.equal(el("[data-prompt]").textContent, "Current question");
});

function setupPage({ diagnostic = false, jdId = null } = {}) {
  const el = elementLookup();
  const form = el("#setup-form");
  const values = {
    role: "backend_developer",
    level: "fresher",
    track: "python_backend",
    language: "vi",
    session_kind: diagnostic ? "diagnostic" : "standard",
    evaluation_timing: "after_session",
  };
  if (jdId) values.jd_analysis_id = jdId;
  form.elements = Object.fromEntries(Object.entries(values).map(([key, value]) => [key, { value }]));
  const order = diagnostic || jdId ? [1, 3, 4, 2, 5, 6, 7] : [1, 2, 3, 4, 5, 6, 7];
  const slots = order.map(category => {
    const slot = new DomNode("button");
    slot.dataset.previewKey = "setup.cat" + category;
    return slot;
  });
  form.querySelectorAll = () => slots;
  el("#view-ticket").lastElementChild = new DomNode();
  el("#ticket").getBoundingClientRect = () => ({ top: 800 });
  el("#start-session-btn").querySelector = () => el("[data-cta-label]");
  el("[data-cta-label]").dataset.i18n = diagnostic ? "setup.check" : "setup.go";
  const attempts = [];
  let navigatedTo;
  const window = {
    __I18N__: { t: key => key, registerGuard() {} },
    addEventListener() {},
    InterviewApi: {
      async createSession(payload) {
        attempts.push(payload);
        return { session_id: "session.hub.1" };
      },
    },
    location: { assign: url => { navigatedTo = url; } },
  };
  const document = { querySelector: el, documentElement: { lang: 'vi' }, addEventListener() {} };
  function FormData(node) {
    const entries = Object.entries(node.elements).map(([key, input]) => [key, input.value]);
    entries.getAll = name => entries.filter(([key]) => key === name).map(([, value]) => value);
    return entries;
  }
  vm.runInNewContext(hubScript, { window, document, encodeURIComponent, FormData });
  return { form, el, slots, window, attempts, destination: () => navigatedTo };
}

test("Hub: selected settings drive the ticket and the API creates only one session", async () => {
  const { form, el, slots, attempts, destination } = setupPage();
  assert.equal(el("#summary-count-text").textContent, "7");
  slots[6].click();
  assert.equal(el("#preview-caption strong").textContent, "7. setup.cat7");
  form.elements.level.value = "intern";
  form.elements.track.value = "java_backend";
  form.elements.evaluation_timing.value = "per_question";
  form.elements.language.value = "en";
  form.dispatch("change");
  assert.equal(el("#slot-preview-7").hidden, true);
  assert.equal(slots[5].getAttribute("aria-pressed"), "true");
  assert.equal(el("#preview-caption strong").textContent, "6. setup.cat6");
  assert.equal(el("#summary-mode-text").textContent, "setup.guided");
  assert.equal(el("#summary-count-text").textContent, "6");
  assert.equal(el("#summary-language").textContent, "setup.summary_lang_en");
  form.dispatch("submit");
  form.dispatch("submit");
  await flush();
  assert.deepEqual(JSON.parse(JSON.stringify(attempts)), [{
    role: "backend_developer", level: "intern", track: "java_backend", language: "en",
    evaluation_timing: "per_question", session_kind: "standard",
  }]);
  assert.equal(destination(), "/sessions/session.hub.1");
});

test("Hub: JD and diagnostic counts remain consistent with the server", async () => {
  const jd = setupPage({ jdId: "jd.1" });
  jd.form.elements.level.value = "intern";
  jd.form.dispatch("change");
  assert.equal(jd.el("#summary-count-text").textContent, "7");
  jd.form.dispatch("submit");
  await flush();
  assert.equal(jd.attempts[0].jd_analysis_id, "jd.1");
  const diag = setupPage({ diagnostic: true });
  assert.equal(diag.el("#summary-count-text").textContent, "6");
  diag.slots[1].click();
  assert.equal(diag.el("#preview-caption strong").textContent, "2. setup.cat3");
  assert.equal(diag.el("#preview-caption p").textContent, "setup.cat3_help");
  diag.form.dispatch("submit");
  await flush();
  assert.equal(diag.attempts[0].target_question_count, 6);
});

test("Hub: an API error keeps settings and permits retry", async () => {
  const { form, el, window, destination } = setupPage({ diagnostic: true });
  const create = window.InterviewApi.createSession;
  window.InterviewApi.createSession = () => Promise.reject(new Error("Retry later"));
  form.elements.track.value = "java_backend";
  form.dispatch("submit");
  await flush();
  assert.equal(el("#setup-api-error").hidden, false);
  assert.match(el("#setup-api-error").textContent, /Retry later/);
  assert.equal(el("#start-session-btn").disabled, false);
  assert.equal(el("[data-cta-label]").textContent, "setup.check");
  assert.equal(form.elements.track.value, "java_backend");
  window.InterviewApi.createSession = create;
  form.dispatch("submit");
  await flush();
  assert.equal(destination(), "/sessions/session.hub.1");
});

test("Workspace: single-sheet outline insertion and Ctrl+Enter inline confirm serialize cleanly into canonical answer-text", async () => {
  const elements = new Map();
  const el = (selector) => {
    if (!elements.has(selector)) {
      const node = new DomNode();
      elements.set(selector, node);
    }
    return elements.get(selector);
  };
  el("[data-workspace]").dataset = {
    sessionId: "sess-outline",
    questionId: "q-outline",
    questionVersion: "1",
    answerId: "",
    answerRevision: "",
    evaluationTiming: "after_session",
  };
  el("#ctrl-enter-confirm").hidden = true;
  const storage = new Map();
  let submittedBody = null;

  const window = {
    InterviewApi: {
      saveDraft: async () => ({ text: "" }),
      submitAnswer: async (_sid, body) => {
        submittedBody = body;
        return { answer: { answer_id: "ans-1", revision: 1 } };
      },
      nextQuestion: async () => ({ progress: { answered_count: 1, total_questions: 6 } }),
    },
    crypto: { randomUUID: () => "sub-outline-1" },
    sessionStorage: {
      getItem: (k) => storage.get(k) ?? null,
      setItem: (k, v) => storage.set(k, v),
      removeItem: (k) => storage.delete(k),
    },
    setInterval: () => 1,
    clearInterval: () => {},
    location: { origin: "http://localhost", assign() {} },
  };
  const document = {
    querySelector: el,
    querySelectorAll: () => [],
    createElement: (tag) => new DomNode(tag),
    addEventListener() {},
  };

  vm.runInNewContext(workspaceScript, {
    window, document, URL, Date, Math, JSON, Number, String, Boolean, Error, Array, encodeURIComponent,
  });

  el("#insert-outline-btn").click();
  assert.ok(el("#answer-text").value.includes("1. Phân tích vấn đề & giả định:"));
  assert.ok(el("#answer-text").value.includes("2. Phương án xử lý & đánh đổi:"));
  assert.ok(el("#answer-text").value.includes("3. Cách xác minh / kiểm thử:"));
  assert.ok(storage.has("draft:sess-outline:q-outline"));

  // S11: First Ctrl+Enter opens inline confirm without submitting prematurely
  el("#answer-text").dispatch("keydown", { ctrlKey: true, key: "Enter", isComposing: false, keyCode: 13 });
  assert.equal(el("#ctrl-enter-confirm").hidden, false);
  assert.equal(submittedBody, null);

  // Confirming submits canonical single-sheet text
  el("#ctrl-enter-submit").click();
  await flush();

  assert.ok(submittedBody && submittedBody.text.includes("1. Phân tích vấn đề & giả định:"));
});

test("Workspace: restores legacy plain-text draft verbatim without modifying content", () => {
  const elements = new Map();
  const el = (selector) => {
    if (!elements.has(selector)) {
      const node = new DomNode();
      elements.set(selector, node);
    }
    return elements.get(selector);
  };
  el("[data-workspace]").dataset = {
    sessionId: "sess-legacy",
    questionId: "q-legacy",
    questionVersion: "2",
    answerId: "",
    answerRevision: "",
    evaluationTiming: "after_session",
  };
  const storage = new Map([["draft:sess-legacy:q-legacy", "Nháp văn bản thuần cũ nguyên bản"]]);

  const window = {
    InterviewApi: {},
    crypto: { randomUUID: () => "sub-1" },
    sessionStorage: {
      getItem: (k) => storage.get(k) ?? null,
      setItem: (k, v) => storage.set(k, v),
      removeItem: (k) => storage.delete(k),
    },
    setInterval: () => 1,
    clearInterval: () => {},
    location: { origin: "http://localhost", assign() {} },
  };
  const document = {
    querySelector: el,
    querySelectorAll: () => [],
    createElement: (tag) => new DomNode(tag),
    addEventListener() {},
  };

  vm.runInNewContext(workspaceScript, {
    window, document, URL, Date, Math, JSON, Number, String, Boolean, Error, Array, encodeURIComponent,
  });

  assert.equal(el("#answer-text").value, "Nháp văn bản thuần cũ nguyên bản");
});

test("Evidence: handles Unicode emoji offsets, overlapping quotes, XSS literal text, tab switch without evaluate, and copy", async () => {
  const answerText = "Bài 🚀 <script>alert(1)</script> phân tích và kết luận.";
  const points = Array.from(answerText);
  const q1 = "🚀 <script>alert(1)</script> phân tích";
  const q2 = "phân tích và kết luận.";
  const q1Start = points.indexOf("🚀");
  const q1End = q1Start + Array.from(q1).length;
  const q2Start = points.indexOf("p"); // wait: find exact start of "phân tích và kết luận."
  const q2Idx = answerText.indexOf(q2);
  const q2CpStart = Array.from(answerText.slice(0, q2Idx)).length;
  const q2CpEnd = q2CpStart + Array.from(q2).length;

  let evalCalls = 0;
  let copiedText = null;
  const elements = new Map();
  const root = new DomNode("section");
  root.dataset = {
    sessionId: "sess-rev",
    answerId: "ans-rev",
    answerRevision: "1",
    currentIndex: "0",
    currentAnswerId: "ans-rev",
    currentAnswerRevision: "1",
  };
  elements.set("[data-answer-review]", root);

  const el = (selector) => {
    if (!elements.has(selector)) {
      const node = new DomNode();
      if (selector === "#score-donut-arc") {
        // Simulate real browser SVGElement where .className is read-only SVGAnimatedString.
        Object.defineProperty(node, "className", {
          get() { return {}; },
          set() { throw new TypeError("Cannot set property className of #<SVGElement> which has only a getter"); },
        });
      }
      elements.set(selector, node);
    }
    return elements.get(selector);
  };

  const payload = {
    result: {
      status: "completed",
      answer_text: answerText,
      total_score: 2,
      maximum_score: 4,
      criterion_checks: [
        {
          criterion_id: "c1",
          criterion_label: "Tiêu chí 1",
          status: "met",
          score: 2,
          max_score: 2,
          explanation: "Đạt tiêu chí 1.",
          evidence: [
            { quote: q1, start_offset: q1Start, end_offset: q1End },
            { quote: q1, start_offset: q1Start, end_offset: q1End },
          ],
        },
        {
          criterion_id: "c2",
          criterion_label: "Tiêu chí 2",
          status: "unmet",
          score: 0,
          max_score: 2,
          explanation: "Thiếu tiêu chí 2.",
          evidence: [
            { quote: q2, start_offset: q2CpStart, end_offset: q2CpEnd },
            { quote: "không khớp trong bài", start_offset: 0, end_offset: 5 },
          ],
        },
      ],
    },
    feedback_items: [{ criterion_id: "c2", message: "Cần bổ sung chi tiết", suggestion: "Viết thêm ví dụ" }],
  };

  const window = {
    InterviewApi: {
      getEvaluation: async () => payload,
      evaluateAnswer: async () => { evalCalls += 1; return payload; },
    },
    location: { origin: "http://localhost", hash: "#overview", assign() {} },
    history: { replaceState() {} },
    setTimeout: () => 1,
  };
  const navigator = {
    clipboard: {
      writeText: async (text) => { copiedText = text; },
    },
  };
  const document = {
    querySelector: el,
    createElement: (tag) => new DomNode(tag),
    createTextNode: (t) => ({ textContent: String(t) }),
  };

  vm.runInNewContext(evidenceScript, {
    window, document, navigator, URL, Number, String, Boolean, Array, Set, Error, encodeURIComponent,
  });
  await flush();

  // Exact text preserved without losing characters or executing HTML
  assert.equal(textFromTree(el("#answer-source")), answerText);

  // Overlapping region "phân tích" gets neutral mixed class, not met green!
  const marks = el("#answer-source").querySelectorAll("mark");
  assert.equal(marks.length, 3); // [🚀 <script>..., "phân tích", " và kết luận."]
  assert.ok(marks[0].classList.contains("snippet-mark--met"));
  assert.ok(marks[1].classList.contains("snippet-mark--mixed"));
  assert.ok(marks[2].classList.contains("snippet-mark--unmet"));

  // Switch tab via keyboard without calling evaluateAnswer
  el("#review-tab-overview").dispatch("keydown", { key: "ArrowRight" });
  assert.equal(el("#tab-panel-overview").hidden, true);
  assert.equal(el("#tab-panel-detail").hidden, false);
  assert.equal(evalCalls, 0);

  // Keyboard activation must keep the original mark node and its focus. Choosing
  // a second criterion on the overlap must not jump back to the first on reactivation.
  marks[1].focus();
  marks[1].dispatch("keydown", { key: "Enter" });
  assert.equal(el("#answer-source").querySelectorAll("mark")[1], marks[1]);
  assert.equal(marks[1].focused, true);
  const overlapButtons = el("#detail-panel-body").querySelectorAll("button");
  assert.equal(overlapButtons.length, 2, "Duplicate evidence must not duplicate criterion options");
  overlapButtons[1].click();
  marks[1].click();
  assert.match(el("#detail-panel-subtitle").textContent, /Tiêu chí 2/);
  assert.equal(el("#answer-source").querySelectorAll("mark")[1], marks[1]);
  assert.match(textFromTree(el("#evidence-detail")), /Đoạn trích chưa khớp bài gốc/);
  assert.equal(textFromTree(el("#answer-source")), answerText);

  // Copy button copies exact server answer_text
  el("#copy-answer-btn").click();
  await flush();
  assert.equal(copiedText, answerText);

  // "Xem lỗi chính" selects unmet criterion c2
  el("#jump-primary-unmet-btn").click();
  assert.match(el("#detail-panel-subtitle").textContent, /Tiêu chí 2/);
});

test("user_menu.js allows modifier-clicks to navigate natively and opens on Space key", () => {
  const userMenuScript = fs.readFileSync(
    path.join(__dirname, "../../source/view/static/js/user_menu.js"),
    "utf8"
  );
  const menu = new DomNode("div");
  menu.id = "user-menu";
  menu.hidden = true;
  menu.offsetWidth = 200;
  menu.offsetHeight = 120;
  const firstLink = new DomNode("a");
  menu.append(firstLink);
  menu.contains = (node) => node === menu || node === firstLink;
  menu.querySelector = (sel) => (sel === "a, button" ? firstLink : null);

  const trigger = new DomNode("a");
  trigger.getBoundingClientRect = () => ({ left: 10, right: 120, bottom: 200 });
  trigger.contains = (node) => node === trigger;
  trigger.click = () => {
    trigger.dispatch("click", {
      metaKey: false,
      ctrlKey: false,
      shiftKey: false,
      altKey: false,
      button: 0,
      preventDefault() {},
    });
  };

  const docListeners = new Map();
  const window = {
    innerWidth: 1280,
    innerHeight: 800,
    addEventListener() {},
  };
  const document = {
    getElementById: (id) => (id === "user-menu" ? menu : null),
    querySelectorAll: (sel) => (sel === "[data-user-menu-toggle]" ? [trigger] : []),
    addEventListener(name, cb) { docListeners.set(name, cb); },
    dispatchEvent() {},
  };

  vm.runInNewContext(userMenuScript, { window, document, Event: function Event(name) { this.type = name; } });

  // Ctrl/Cmd/middle click must NOT call preventDefault and must leave menu hidden.
  let modPrevented = false;
  trigger.dispatch("click", {
    metaKey: false,
    ctrlKey: true,
    shiftKey: false,
    altKey: false,
    button: 0,
    preventDefault() { modPrevented = true; },
  });
  assert.equal(modPrevented, false);
  assert.equal(menu.hidden, true);

  let middlePrevented = false;
  trigger.dispatch("click", {
    metaKey: false,
    ctrlKey: false,
    shiftKey: false,
    altKey: false,
    button: 1,
    preventDefault() { middlePrevented = true; },
  });
  assert.equal(middlePrevented, false);
  assert.equal(menu.hidden, true);

  // Space key prevents page scroll and opens menu + focuses first link.
  let spacePrevented = false;
  trigger.dispatch("keydown", {
    key: " ",
    metaKey: false,
    ctrlKey: false,
    shiftKey: false,
    altKey: false,
    preventDefault() { spacePrevented = true; },
  });
  assert.equal(spacePrevented, true);
  assert.equal(menu.hidden, false);
  assert.equal(trigger.getAttribute("aria-expanded"), "true");
  assert.equal(firstLink.focused, true);

  // Escape closes menu and restores focus to trigger.
  let escPrevented = false;
  docListeners.get("keydown")({ key: "Escape", preventDefault() { escPrevented = true; } });
  assert.equal(escPrevented, true);
  assert.equal(menu.hidden, true);
  assert.equal(trigger.focused, true);
});
