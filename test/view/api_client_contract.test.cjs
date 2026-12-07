"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const apiClientScript = fs.readFileSync(
  path.join(__dirname, "../../source/view/static/js/api_client.js"),
  "utf8"
);

function loadApiClient(fetchImpl, locationObj = null) {
  const window = locationObj ? { location: locationObj } : {};
  vm.runInNewContext(apiClientScript, {
    window,
    fetch: fetchImpl || (async () => ({ status: 200, ok: true, json: async () => ({}) })),
    Error,
    encodeURIComponent,
    decodeURIComponent,
    JSON,
    String,
    Array,
  });
  return window.InterviewApi;
}

test("api_client exposes draft, submit, follow-up, and replay methods", async () => {
  const calls = [];
  const api = loadApiClient(async (url, options) => {
    calls.push({ url, options });
    return { status: 200, ok: true, json: async () => ({ ok: true }) };
  });

  for (const method of [
    "createSession",
    "getSession",
    "submitAnswer",
    "saveDraft",
    "evaluateAnswer",
    "getEvaluation",
    "nextQuestion",
    "endSession",
    "getSessionSummary",
    "getExerciseRecommendations",
    "getExercise",
    "getFollowUpPlan",
    "submitFollowUp",
    "getAnswerReplay",
    "getReplayHub",
    "getReplayRun",
    "selectReplayNode",
    "chooseReplayOption",
    "rewindReplayNode",
    "addCustomReplayBranch",
  ]) {
    assert.equal(typeof api[method], "function", `missing InterviewApi.${method}`);
  }

  await api.saveDraft("session-1", { question_id: "q-1", question_version: 1, text: "hello" });
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "/api/sessions/session-1/draft");
  assert.equal(calls[0].options.method, "PUT");
  assert.equal(calls[0].options.credentials, "same-origin");
  assert.deepEqual(JSON.parse(calls[0].options.body), {
    question_id: "q-1",
    question_version: 1,
    text: "hello",
  });
});

test("api_client 401 runs auth recovery hook and redirects next= to current UI page instead of /api/*", async () => {
  const events = [];
  const locationObj = {
    pathname: "/sessions/session.abc123",
    search: "?lang=vi",
    assign(url) {
      events.push(`assign:${url}`);
    },
  };
  const api = loadApiClient(
    async () => ({
      status: 401,
      ok: false,
      json: async () => ({
        detail: "Đăng nhập để tiếp tục.",
        login_url: "/auth/login?next=%2Fapi%2Fsessions%2Fsession.abc123%2Fdraft",
      }),
    }),
    locationObj
  );

  api.onAuthRequired(({ path, method, loginUrl }) => {
    events.push(`hook:${method}:${path}->${loginUrl}`);
  });

  await assert.rejects(
    api.saveDraft("session.abc123", { question_id: "q-1", question_version: 1, text: "draft" }),
    (err) => err.status === 401
  );

  const expectedLoginUrl = "/auth/login?next=%2Fsessions%2Fsession.abc123%3Flang%3Dvi";
  assert.deepEqual(events, [
    `hook:PUT:/sessions/session.abc123/draft->${expectedLoginUrl}`,
    `assign:${expectedLoginUrl}`,
  ]);
});

test("api_client sanitizes fallback server login_url when next points to /api/* or /auth/logout", async () => {
  let redirectedTo = null;
  const api = loadApiClient(
    async () => ({
      status: 401,
      ok: false,
      json: async () => ({
        login_url: "/auth/login?next=%2Fapi%2Fdashboard",
      }),
    }),
    {
      pathname: "/auth/login",
      search: "",
      assign(url) {
        redirectedTo = url;
      },
    }
  );

  await assert.rejects(api.getDashboard(), (err) => err.status === 401);
  assert.equal(redirectedTo, "/auth/login?next=%2Fdashboard");
  assert.equal(api.sanitizeNextPath("/auth/account"), "/auth/account");
  assert.equal(api.sanitizeNextPath("/auth/account/profile"), "/auth/account");
  assert.equal(api.sanitizeNextPath("/auth/login"), null);
  assert.equal(api.sanitizeNextPath("/auth/register"), null);
  assert.equal(api.sanitizeNextPath("/auth/logout"), null);
  assert.equal(api.normalizeUiNextPath("/api/sessions/s1/draft"), "/sessions/s1");
  assert.equal(
    api.normalizeUiNextPath("/sessions/s1/answers/a1/evaluate"),
    "/sessions/s1/review?answer_id=a1"
  );
  assert.equal(api.normalizeUiNextPath("/replays/runs/r1/choose"), "/replays/runs/r1");
});

test("api_client 401 on /auth/account preserves next=/auth/account instead of blocking it", async () => {
  let redirectedTo = null;
  const api = loadApiClient(
    async () => ({
      status: 401,
      ok: false,
      json: async () => ({
        login_url: "/auth/login?next=%2Fdashboard",
      }),
    }),
    {
      pathname: "/auth/account",
      search: "",
      assign(url) {
        redirectedTo = url;
      },
    }
  );

  await assert.rejects(api.getProfile(), (err) => err.status === 401);
  assert.equal(redirectedTo, "/auth/login?next=%2Fauth%2Faccount");
});

test("auth.js inline validation, server error clearing, and profile draft persistence", () => {
  const authScript = fs.readFileSync(
    path.join(__dirname, "../../source/view/static/js/auth.js"),
    "utf8"
  );
  const storage = new Map();
  const sessionStorage = {
    getItem: (k) => storage.get(k) ?? null,
    setItem: (k, v) => storage.set(k, String(v)),
    removeItem: (k) => storage.delete(k),
  };

  const makeInput = (value = "") => {
    const listeners = new Map();
    const attrs = new Map();
    return {
      value,
      hidden: false,
      disabled: false,
      dataset: {},
      textContent: "",
      setAttribute: (k, v) => attrs.set(k, String(v)),
      getAttribute: (k) => attrs.get(k) ?? null,
      removeAttribute: (k) => attrs.delete(k),
      setCustomValidity() {},
      querySelector: () => null,
      focus() { this.focused = true; },
      addEventListener(name, cb) {
        const list = listeners.get(name) || [];
        list.push(cb);
        listeners.set(name, list);
      },
      dispatch(name, ev = {}) {
        for (const cb of listeners.get(name) || []) cb(ev);
      },
    };
  };

  // 1. Login inline validation + clearing server error banner on edit
  const serverAlert = makeInput();
  const emailInput = makeInput("");
  const emailError = makeInput();
  emailError.hidden = true;
  const passwordInput = makeInput("secret123");
  const passwordError = makeInput();
  passwordError.hidden = true;
  const submitBtn = makeInput();
  const form = makeInput();
  form.dataset = { authMode: "login" };
  form.querySelector = (sel) => (sel === '[type="submit"]' ? submitBtn : null);

  const byId = {
    "auth-error": serverAlert,
    "auth-email": emailInput,
    "auth-email-error": emailError,
    "auth-password": passwordInput,
    "auth-password-error": passwordError,
  };

  vm.runInNewContext(authScript, {
    window: { location: { search: "" }, sessionStorage, addEventListener() {} },
    document: {
      documentElement: { lang: "vi" },
      getElementById: (id) => byId[id] || null,
      querySelector: (sel) => (sel === ".auth-form" ? form : null),
      querySelectorAll: () => [],
      addEventListener() {},
    },
    URLSearchParams,
    Date,
    JSON,
    Number,
    String,
    Boolean,
    Object,
  });

  let prevented = false;
  form.dispatch("submit", { preventDefault() { prevented = true; } });
  assert.equal(prevented, true);
  assert.equal(emailError.hidden, false);
  assert.match(emailError.textContent, /email/i);
  assert.equal(serverAlert.hidden, true);

  emailInput.value = "not-an-email";
  emailInput.dispatch("input");
  assert.equal(emailError.hidden, true);

  prevented = false;
  form.dispatch("submit", { preventDefault() { prevented = true; } });
  assert.equal(prevented, true);
  assert.equal(emailError.hidden, false);

  // 2. Profile form saves draft on submit and restores after login redirect
  const dispInput = makeInput("Minh Anh");
  const targetPosInput = makeInput("Java Backend Intern");
  const stageIntern = {
    value: "intern",
    checked: true,
    closest: () => ({ classList: { toggle() {} } }),
  };
  const profileForm = makeInput();
  profileForm.elements = {
    namedItem: (name) =>
      name === "display_name" ? dispInput : name === "target_position" ? targetPosInput : null,
  };
  profileForm.querySelector = (sel) =>
    sel === 'input[name="career_stage"]:checked' ? stageIntern : null;
  profileForm.querySelectorAll = (sel) =>
    sel === 'input[name="career_stage"]' ? [stageIntern] : [];
  profileForm.prepend = () => {};

  vm.runInNewContext(authScript, {
    window: { location: { search: "" }, sessionStorage, addEventListener() {} },
    document: {
      documentElement: { lang: "vi" },
      getElementById: (id) => (id === "candidate-profile" ? profileForm : null),
      querySelector: () => null,
      querySelectorAll: () => [],
      createElement: () => makeInput(),
      addEventListener() {},
    },
    URLSearchParams,
    Date,
    JSON,
    Number,
    String,
    Boolean,
    Object,
  });

  profileForm.dispatch("submit");
  assert.ok(storage.has("interviewus.account_profile_draft.v1"));

  // Simulate returning to /auth/account after re-authenticating (DB still has old values)
  const restoredDisp = makeInput("Old Name");
  const restoredTarget = makeInput("");
  const restoredStage = {
    value: "intern",
    checked: false,
    closest: () => ({ classList: { toggle() {} } }),
  };
  let prependedBanner = null;
  const restoredForm = makeInput();
  restoredForm.elements = {
    namedItem: (name) =>
      name === "display_name" ? restoredDisp : name === "target_position" ? restoredTarget : null,
  };
  restoredForm.querySelector = () => null;
  restoredForm.querySelectorAll = (sel) =>
    sel === 'input[name="career_stage"]' ? [restoredStage] : [];
  restoredForm.prepend = (node) => { prependedBanner = node; };

  vm.runInNewContext(authScript, {
    window: { location: { search: "" }, sessionStorage, addEventListener() {} },
    document: {
      documentElement: { lang: "en" },
      getElementById: (id) => (id === "candidate-profile" ? restoredForm : null),
      querySelector: () => null,
      querySelectorAll: () => [],
      createElement: () => makeInput(),
      addEventListener() {},
    },
    URLSearchParams,
    Date,
    JSON,
    Number,
    String,
    Boolean,
    Object,
  });

  assert.equal(restoredDisp.value, "Minh Anh");
  assert.equal(restoredTarget.value, "Java Backend Intern");
  assert.equal(restoredStage.checked, true);
  assert.ok(prependedBanner);
  assert.match(prependedBanner.textContent, /Restored your unsaved profile edits/);
});

test("notifications.js preserves currentAccountName across ui:locale-changed", async () => {
  const notifScript = fs.readFileSync(
    path.join(__dirname, "../../source/view/static/js/notifications.js"),
    "utf8"
  );
  const titleNode = { textContent: "Tài khoản" };
  const avatarNode = { textContent: "", classList: { add() {} } };
  const pillAttrs = {};
  const pillNode = {
    setAttribute: (k, v) => { pillAttrs[k] = v; },
    querySelector: (sel) =>
      sel === "[data-session-owner-title]"
        ? titleNode
        : sel === "[data-session-owner-avatar]"
          ? avatarNode
          : null,
  };
  const docListeners = new Map();
  const documentElement = { lang: "vi" };

  vm.runInNewContext(notifScript, {
    document: {
      documentElement,
      querySelector: (sel) =>
        sel === "[data-session-owner-title]"
          ? titleNode
          : sel === "[data-session-owner-avatar]"
            ? avatarNode
            : null,
      querySelectorAll: (sel) => {
        if (sel === "[data-session-owner-pill]") return [pillNode];
        if (sel === "[data-session-owner-title]") return [titleNode];
        return [];
      },
      addEventListener: (name, cb) => { docListeners.set(name, cb); },
    },
    fetch: async () => ({
      ok: true,
      json: async () => ({ authenticated: true, display_name: "Minh Anh", initial: "M" }),
    }),
  });

  await new Promise((r) => setImmediate(r));
  assert.equal(titleNode.textContent, "Minh Anh");
  assert.equal(pillAttrs["aria-label"], "Tài khoản: Minh Anh");

  // Simulate locale switch to EN (even if something reset textContent beforehand)
  titleNode.textContent = "Account";
  documentElement.lang = "en";
  docListeners.get("ui:locale-changed")();
  assert.equal(titleNode.textContent, "Minh Anh");
  assert.equal(pillAttrs["aria-label"], "Account: Minh Anh");
});
