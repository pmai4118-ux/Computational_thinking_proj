"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const script = fs.readFileSync(
  path.join(__dirname, "../../source/view/static/js/summary.js"), "utf8"
);
const flush = () => new Promise((resolve) => setImmediate(resolve));

class Node {
  constructor(tag = "div") {
    this.tag = tag;
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.dataset = {};
    this.hidden = true;
    this.open = false;
    this.textContent = "";
    this.listeners = new Map();
    this.style = { setProperty() {} };
    this.classList = { add() {}, toggle() {} };
  }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  addEventListener(name, callback) { this.listeners.set(name, callback); }
  setAttribute() {}
  querySelector() { return null; }
  querySelectorAll() { return []; }
  focus() {}
  get childElementCount() { return this.children.length; }
}

function findDetails(root) {
  const result = [];
  for (const child of (root && root.children) || []) {
    if (child.tag === "details" && child.className === "outcome-saved-answer") result.push(child);
    result.push(...findDetails(child));
  }
  return result;
}

function assertPendingRow(list, status) {
  const [row] = list.children;
  assert.equal(row.dataset.evaluationState, status);
  assert.equal(row.children[0].className, "outcome-card__main");
  const actions = row.children[0].children.find((child) => child.className === "outcome-card__right");
  assert.deepEqual(actions.children.map((child) => child.className), ["v2-status-assessing"]);
  assert.equal(actions.children[0].textContent, "Đang đánh giá…");
  const [savedAnswer] = findDetails(row);
  assert.equal(savedAnswer.children[1].textContent, "Nguyên văn câu trả lời đã lưu.");
}

test("background summary polling shows progress, avoids auto-evaluate, and preserves open answers", async () => {
  const elements = new Map();
  const timers = [];
  const element = (selector) => {
    if (!elements.has(selector)) elements.set(selector, new Node());
    return elements.get(selector);
  };
  element("[data-session-summary]").dataset.sessionId = "session-1";
  const pending = {
    state: "completed", completed_question_count: 0, total_question_count: 1,
    unanswered_categories: [], unresolved_categories: [], outcomes: [{
      question_ref: { id: "question-1", version: 1 }, question_prompt: "Question",
      category: "programming_knowledge", evaluation_status: "pending",
      answer_text: "Nguyên văn câu trả lời đã lưu.",
      answer_ref: { id: "answer-1", revision: 1 }, confirmed_gap_criterion_ids: [],
    }], observed_gaps: [], report: {
      status: "assessing", overview: {
        scope_note: "Observed only", answered_count: 1, evaluated_count: 0,
        axes: [], strengths: [], gaps: [],
      }, details: [{
        question_ref: { id: "question-1", version: 1 },
        answer_ref: { id: "answer-1", revision: 1 },
        evaluation_status: "pending", findings: [],
      }], proposals: [],
    },
  };
  const processing = structuredClone(pending);
  processing.outcomes[0].evaluation_status = "processing";
  processing.report.details[0].evaluation_status = "processing";
  const finished = structuredClone(processing);
  finished.completed_question_count = 1;
  finished.outcomes[0].evaluation_status = "completed";
  finished.outcomes[0].total_score = 4;
  finished.outcomes[0].maximum_score = 6;
  finished.report.status = "complete";
  finished.report.overview.evaluated_count = 1;
  finished.report.details[0].evaluation_status = "completed";
  finished.report.details[0].findings = [{
    criterion_id: "criterion-1",
    criterion_label: "Chứng minh hành vi của mã",
    status: "met",
    explanation: "Đã chỉ ra hành vi.",
    evidence: [{ quote: "Nguyên văn câu trả lời" }],
  }];
  const firstExercise = "exercise.programming.mutable_defaults_and_binding";
  const secondExercise = "exercise.algorithms.loop_invariant_and_complexity";
  const thirdExercise = "exercise.engineering.security_and_boundary_review";
  finished.report.proposals = [
    {
      priority: 1,
      finding: { criterion_id: "criterion-1", criterion_label: "Chứng minh hành vi của mã" },
      exercise_ids: [],
      exercise_titles: [],
      note: "Chưa có bài tập đã duyệt khớp tiêu chí này.",
    },
    {
      priority: 2,
      finding: { criterion_id: "criterion-2", criterion_label: "Kiểm chứng điều kiện biên" },
      exercise_ids: [firstExercise, secondExercise],
      exercise_titles: ["Tách trạng thái mặc định", "Chứng minh bất biến vòng lặp"],
    },
    {
      priority: 3,
      finding: { criterion_id: "criterion-3", criterion_label: "Giải thích hợp đồng" },
      exercise_ids: [thirdExercise],
      exercise_titles: ["Phản biện thiết kế tham số"],
    },
  ];

  let phase = 0;
  let evaluateCalls = 0;
  const window = {
    InterviewApi: {
      getSessionSummary: async () => [pending, processing, finished][phase++],
      evaluateAnswer: async () => { evaluateCalls += 1; return { result: { status: "completed" } }; },
    },
    location: { origin: "http://localhost" },
    setTimeout(callback, delay) {
      timers.push({ callback, delay });
      return timers.length;
    },
    clearTimeout() {},
  };
  const document = {
    querySelector: element,
    createElement: (tag) => new Node(tag),
    createTextNode: (value) => ({ textContent: value }),
  };

  vm.runInNewContext(script, { window, document, URL, encodeURIComponent });
  await flush();
  await flush();

  assert.equal(evaluateCalls, 0);
  assert.equal(element("#summary-status").hidden, false);
  assert.equal(timers.length, 1);
  assert.equal(timers[0].delay, 5000);
  assertPendingRow(element("#outcomes-list"), "pending");
  assert.equal(element("#summary-recommended-exercise").hidden, true);

  const initialDetails = findDetails(element("#outcomes-list"));
  assert.equal(initialDetails.length, 1);
  initialDetails[0].open = true;

  await timers[0].callback();
  await flush();
  assertPendingRow(element("#outcomes-list"), "processing");
  assert.equal(element("#summary-recommended-exercise").hidden, true);
  assert.equal(findDetails(element("#outcomes-list"))[0].open, true);

  await timers[1].callback();
  await flush();

  assert.equal(evaluateCalls, 0);
  assert.equal(element("#coverage-count").textContent, "Có kết quả 1 / 1 câu");
  assert.equal(element("#summary-status").hidden, true);
  const finishedRow = element("#outcomes-list").children[0];
  const finishedActions = finishedRow.children[0].children.find((child) => child.className === "outcome-card__right");
  assert.equal(finishedActions.children[1].textContent, "4 / 6");
  const evidenceLinks = finishedActions.children.filter((child) => child.className === "v2-outcome-link");
  assert.equal(evidenceLinks.length, 1);
  const [evidenceLink] = evidenceLinks;
  assert.equal(evidenceLink.tag, "a");
  assert.equal(evidenceLink.textContent, "Xem căn cứ");
  assert.equal(evidenceLink.href, "http://localhost/sessions/session-1/review?answer_id=answer-1&revision=1");
  const comments = finishedRow.children.find((child) => child.className === "outcome-details");
  assert.equal(comments.hidden, true);
  assert.equal(comments.children.some((child) => child.className === "v2-outcome-link"), false);
  const auxiliary = finishedRow.children.find((child) => child.className === "outcome-card__aux");
  const commentActions = auxiliary.children.find((child) => child.className === "outcome-card__subrow action-row");
  const commentToggle = commentActions.children.find((child) => child.className.includes("outcome-expand-btn"));
  commentToggle.listeners.get("click")();
  assert.equal(comments.hidden, false);
  commentToggle.listeners.get("click")();
  assert.equal(comments.hidden, true);
  const refreshedDetails = findDetails(element("#outcomes-list"));
  assert.equal(refreshedDetails.length, 1);
  assert.equal(refreshedDetails[0].open, true);

  const exerciseUrl = "/sessions/session-1/exercises";
  const filteredUrl = (id) => `${exerciseUrl}?exercise_id=${id}`;
  assert.equal(element("#summary-recommended-exercise").hidden, false);
  assert.equal(element("#summary-recommended-title").textContent, "Tách trạng thái mặc định");
  assert.equal(element("#summary-recommended-cta").href, filteredUrl(firstExercise));
  assert.equal(element("#summary-exercises-cta").href, exerciseUrl);
  assert.equal(element("#summary-exercises-cta").className, "btn btn--secondary");
  assert.equal(element("#summary-exercises-cta-label").textContent, "Xem tất cả bài luyện");

  const [noMatch, firstPriority, nextPriority] = element("#gaps-list").children;
  const exerciseLinks = (row) => row.children.find((child) => child.tag === "ol")?.children.flatMap(
    (item) => item.children.map((link) => link.href),
  );
  assert.equal(exerciseLinks(noMatch), undefined);
  assert.deepEqual(exerciseLinks(firstPriority), [filteredUrl(firstExercise), filteredUrl(secondExercise)]);
  assert.deepEqual(exerciseLinks(nextPriority), [filteredUrl(thirdExercise)]);
  assert.equal(firstPriority.children.at(-1).tag, "details");
});

test("a session ended before the first submission shows unanswered questions without scores", async () => {
  const elements = new Map();
  const element = (selector) => {
    if (!elements.has(selector)) elements.set(selector, new Node());
    return elements.get(selector);
  };
  element("[data-session-summary]").dataset.sessionId = "session-ended";
  const payload = {
    state: "ended_early",
    completed_question_count: 0,
    total_question_count: 2,
    unanswered_categories: ["programming_knowledge", "technical_case"],
    unresolved_categories: [],
    outcomes: [],
    observed_gaps: [],
  };
  const window = {
    InterviewApi: { getSessionSummary: async () => payload },
    location: { origin: "http://localhost" },
    clearTimeout() {},
  };
  const document = {
    querySelector: element,
    createElement: (tag) => new Node(tag),
    createTextNode: (value) => ({ textContent: value }),
  };
  vm.runInNewContext(script, { window, document, URL, encodeURIComponent });
  await flush();

  assert.equal(element("#summary-state").textContent, "Kết thúc sớm");
  assert.equal(element("#summary-status").hidden, true);
  const rows = element("#outcomes-list").children;
  assert.equal(rows.length, 2);
  for (const row of rows) {
    assert.equal(row.dataset.evaluationState, "unanswered");
    const actions = row.children[0].children.find((child) => child.className === "outcome-card__right");
    assert.deepEqual(actions.children.map((child) => child.textContent), ["Chưa trả lời", "Không tính 0 điểm"]);
  }
});
