"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

test("plan progress counts only the two completed lessons in a five-lesson selection", () => {
  const source = fs.readFileSync(path.join(__dirname, "../../source/view/static/js/learning_path.js"), "utf8");
  const start = source.indexOf("function lessonsInPlan(");
  const end = source.indexOf("function renderSourcesCard(", start);
  assert.ok(start >= 0 && end > start);
  const total = {}, fill = {style:{}};
  const lessons = Array.from({length:12}, (_,i) => ({id:"lesson"+i}));
  const view = {
    catalog:{lessons}, lastPlan:{ordered_lessons:lessons.slice(0,5).map(l=>({lesson_id:l.id}))},
    completed:new Set(["lesson0","lesson2","lesson11"]), isEn:false,
    $:id=>({"self-progress-total":total,"self-progress-fill":fill})[id],
  };
  vm.runInNewContext(source.slice(start,end)+"\nrenderProgressCard();",view);
  assert.equal(total.textContent,"2 / 5 bài");
  assert.equal(fill.style.width,"40%");
  view.lastPlan = null;
  view.renderProgressCard();
  assert.equal(total.textContent,"3 / 12 bài");
});
