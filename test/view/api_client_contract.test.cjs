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

test("api_client sanitizes fallback server login_url when next points to /api/*", async () => {
  let redirectedTo = null;
  const api = loadApiClient(
    async () => ({
      status: 401,
      ok: false,
      json: async () => ({
        login_url: "/auth/login?next=%2Fapi%2Fsessions%2Fs1%2Fdraft",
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
});
