"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

test("interview timer starts from saved cumulative seconds, pauses while away, and syncs elapsed time", () => {
  let now = Date.parse("2026-12-09T10:00:00Z");
  const display = {};
  const hiddenInput = { value: "" };
  const winCallbacks = new Map();
  const docCallbacks = new Map();
  const intervals = new Map();
  const beacons = [];
  const fetches = [];
  let id = 0;

  const doc = {
    visibilityState: "visible",
    querySelector(selector) {
      if (selector === "#workspace-elapsed") return display;
      if (selector === "#answer-elapsed-seconds") return hiddenInput;
      return { dataset: { sessionId: "session.timer", elapsedSeconds: "3723" } };
    },
    addEventListener(name, callback) {
      docCallbacks.set(name, callback);
    },
  };

  const win = {
    setInterval(callback) { intervals.set(++id, callback); return id; },
    clearInterval(key) { intervals.delete(key); },
    addEventListener(name, callback) { winCallbacks.set(name, callback); },
    fetch(url, options) {
      fetches.push({ url, body: JSON.parse(options.body) });
      return Promise.resolve({ ok: true });
    },
  };

  vm.runInNewContext(
    fs.readFileSync(path.join(__dirname, "../../source/view/static/js/workspace_timer.js"), "utf8"),
    {
      document: doc,
      Date: { parse: Date.parse, now: () => now },
      navigator: {
        sendBeacon(url, blob) {
          beacons.push({ url, blob });
          return true;
        },
      },
      Blob: class FakeBlob {
        constructor(parts, opts) {
          this.text = parts.join("");
          this.type = opts?.type;
        }
      },
      encodeURIComponent,
      JSON,
      Math,
      Number,
      String,
      Boolean,
      Object,
      Promise,
      window: win,
    }
  );

  assert.equal(display.textContent, "01:02:03");
  assert.equal(display.dateTime, "PT3723S");
  assert.equal(hiddenInput.value, "3723");

  // Active work for 120 seconds triggers heartbeat sync.
  now += 120000;
  [...intervals.values()][0]();
  assert.equal(display.textContent, "01:04:03");
  assert.equal(hiddenInput.value, "3843");
  assert.equal(fetches.length, 1);
  assert.equal(fetches[0].url, "/api/sessions/session.timer/elapsed");
  assert.equal(fetches[0].body.elapsed_seconds, 3843);

  // Active 5 more seconds, then leave page (pagehide) -> flushes via beacon and pauses timer.
  now += 5000;
  winCallbacks.get("pagehide")();
  assert.equal(intervals.size, 0);
  assert.equal(display.textContent, "01:04:08");
  assert.equal(beacons.length, 1);
  assert.equal(JSON.parse(beacons[0].blob.text).elapsed_seconds, 3848);

  // Time spent away (600s) MUST NOT be added when returning via pageshow.
  now += 600000;
  winCallbacks.get("pageshow")();
  assert.equal(display.textContent, "01:04:08");
  assert.equal(intervals.size, 1);

  // Another 10s of active work accumulates on top of 3848 -> 3858.
  now += 10000;
  [...intervals.values()][0]();
  assert.equal(display.textContent, "01:04:18");
  assert.equal(win.InterviewWorkspaceTimer.getElapsedSeconds(), 3858);

  winCallbacks.get("pageshow")();
  assert.equal(intervals.size, 1);

  // Explicit discard/save-and-exit already handled persistence. Do not send a
  // late beacon for a closed (or deleted empty) session on navigation.
  win.InterviewWorkspaceTimer.stop();
  now += 5000;
  winCallbacks.get("pagehide")();
  assert.equal(beacons.length, 1);
  assert.equal(intervals.size, 0);
});
