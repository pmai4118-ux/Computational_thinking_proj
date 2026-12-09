"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

test("interview timer uses the session start and resumes after a cached-page return", () => {
  const started = Date.parse("2026-12-09T10:00:00Z");
  let now = started + 3723000;
  const display = {};
  const callbacks = new Map();
  const intervals = new Map();
  let id = 0;
  vm.runInNewContext(
    fs.readFileSync(path.join(__dirname, "../../source/view/static/js/workspace_timer.js"), "utf8"),
    {
      document: {
        querySelector: selector => selector === "#workspace-elapsed"
          ? display : { dataset: { sessionId: "session.timer", startedAt: "2026-12-09T10:00:00Z" } },
      },
      Date: { parse: Date.parse, now: () => now },
      sessionStorage: { setItem() {} },
      window: {
        setInterval(callback) { intervals.set(++id, callback); return id; },
        clearInterval(key) { intervals.delete(key); },
        addEventListener(name, callback) { callbacks.set(name, callback); },
      },
    }
  );
  assert.equal(display.textContent, "01:02:03");
  assert.equal(display.dateTime, "PT3723S");
  now += 120000;
  [...intervals.values()][0]();
  assert.equal(display.textContent, "01:04:03");
  callbacks.get("pagehide")();
  assert.equal(intervals.size, 0);
  now += 10000;
  callbacks.get("pageshow")();
  assert.equal(display.textContent, "01:04:13");
  callbacks.get("pageshow")();
  assert.equal(intervals.size, 1);
});
