"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const script = fs.readFileSync(
  path.join(__dirname, "../../source/view/static/js/answer_document.js"),
  "utf8"
);

class FakeTextNode {
  constructor(data) {
    this.nodeType = 3;
    this.data = String(data);
  }
  get textContent() {
    return this.data;
  }
}

class FakeElement {
  constructor(tagName) {
    this.nodeType = 1;
    this.tagName = tagName.toUpperCase();
    this.className = "";
    this.hidden = false;
    this.dataset = {};
    this.attributes = {};
    this.children = [];
    this.childNodes = [];
    this._directText = null;
    this.classList = {
      add: (...names) => {
        const set = new Set(this.className.split(/\s+/).filter(Boolean));
        for (const n of names) set.add(n);
        this.className = [...set].join(" ");
      },
    };
  }
  setAttribute(k, v) {
    this.attributes[k] = String(v);
  }
  replaceChildren(...nodes) {
    this._directText = null;
    this.childNodes = [];
    this.children = [];
    this.append(...nodes);
  }
  append(...nodes) {
    this._directText = null;
    for (const item of nodes) {
      const child = typeof item === "string" ? new FakeTextNode(item) : item;
      this.childNodes.push(child);
      if (child.nodeType === 1) this.children.push(child);
    }
  }
  get textContent() {
    if (this._directText !== null) return this._directText;
    return this.childNodes.map((n) => n.textContent).join("");
  }
  set textContent(val) {
    this._directText = null;
    this.childNodes = [new FakeTextNode(val)];
    this.children = [];
  }
  visibleText() {
    if (this.hidden) return "";
    return this.childNodes
      .map((n) => (n.nodeType === 3 ? n.textContent : n.visibleText()))
      .join("");
  }
  findAll(tagUpper) {
    const out = [];
    for (const ch of this.children) {
      if (ch.tagName === tagUpper) out.push(ch);
      out.push(...ch.findAll(tagUpper));
    }
    return out;
  }
}

function loadRenderer() {
  const window = {};
  const document = {
    createElement: (tag) => new FakeElement(tag),
    createTextNode: (txt) => new FakeTextNode(txt),
    querySelectorAll: () => [],
    addEventListener() {},
  };
  vm.runInNewContext(script, { window, document, Array, parseInt });
  return { render: window.InterviewAnswerDocument.render, FakeElement, FakeTextNode };
}

test("answer_document preserves snake_case, Python dunders, and math operators without mangling underscores", () => {
  const { render, FakeElement } = loadRenderer();
  const host = new FakeElement("div");
  const sample = [
    "Em khóa hai dòng theo thứ tự wallet_id nhỏ trước giữa from_id và to_id.",
    "Hàm fetch_data(\"A\") gọi tiếp user_id và biến_đếm_1 + biến_đếm_2.",
    "Trong Python, def __init__(self): gán self.__dict__ khi __name__ == \"__main__\" với độ phức tạp O(N * M) * K.",
  ].join("\n\n");

  render(host, sample);

  assert.equal(host.textContent, sample);
  assert.equal(host.visibleText(), sample);
  assert.equal(host.findAll("EM").length, 0);
  assert.equal(host.findAll("STRONG").length, 0);
});

test("answer_document still formats genuine Markdown emphasis and keeps exact Unicode code-point offsets for <mark>", () => {
  const { render, FakeElement } = loadRenderer();
  const host = new FakeElement("div");
  const answer = "Khóa 🚀 _nguyên tử_ trên `wallet_id` và **SELECT FOR UPDATE** cho __Giao dịch chính__.\n###   \n### Kết luận hợp lệ";
  const points = Array.from(answer);
  const quote = "trên `wallet_id` và **SELECT FOR UPDATE**";
  const quoteCharIdx = answer.indexOf(quote);
  const quoteStart = Array.from(answer.slice(0, quoteCharIdx)).length;
  const quoteEnd = quoteStart + Array.from(quote).length;

  render(host, answer, {
    appendRange(parent, start, end) {
      const bounds = [start, quoteStart, quoteEnd, end]
        .filter((p) => p >= start && p <= end)
        .sort((a, b) => a - b);
      for (let i = 0; i < bounds.length - 1; i++) {
        const segStart = bounds[i];
        const segEnd = bounds[i + 1];
        if (segEnd <= segStart) continue;
        const txt = points.slice(segStart, segEnd).join("");
        if (segStart >= quoteStart && segEnd <= quoteEnd) {
          const mark = new FakeElement("mark");
          mark.textContent = txt;
          parent.append(mark);
        } else {
          parent.append(txt);
        }
      }
    },
  });

  assert.equal(host.textContent, answer);
  assert.equal(host.findAll("EM").length, 1);
  assert.equal(host.findAll("EM")[0].visibleText(), "nguyên tử");
  assert.equal(host.findAll("CODE").length, 1);
  assert.equal(host.findAll("CODE")[0].visibleText(), "wallet_id");
  assert.equal(host.findAll("STRONG").length, 2);

  const marks = host.findAll("MARK");
  const markedConcat = marks.map((m) => m.textContent).join("");
  assert.equal(markedConcat, "trên wallet_id và SELECT FOR UPDATE");

  // Empty "###   " line must not produce an empty <h3>
  const headings = host.findAll("H3");
  assert.equal(headings.length, 1);
  assert.equal(headings[0].visibleText().trim(), "Kết luận hợp lệ");
});
