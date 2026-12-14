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
  return { render: window.InterviewAnswerDocument.render, renderPreview: window.InterviewAnswerDocument.renderPreview, FakeElement, FakeTextNode };
}

test('history preview displays bold safely without formatting code, powers or HTML', () => {
  const { renderPreview, FakeElement } = loadRenderer();
  const host = new FakeElement('div');
  renderPreview(host, '**Important** <img src=x onerror=alert(1)>\n`**literal**` and 2**3 + 4**5\n```python\n**code**\n```');
  assert.equal(host.findAll('STRONG').length, 1);
  assert.equal(host.findAll('STRONG')[0].textContent, 'Important');
  assert.equal(host.findAll('IMG').length, 0);
  assert.match(host.textContent, /2\*\*3 \+ 4\*\*5/);
  assert.match(host.textContent, /\*\*code\*\*/);
});

test("answer_document renders exact original verbatim answer with zero reformatting", () => {
  const { render, FakeElement } = loadRenderer();
  const host = new FakeElement("div");
  const sample = [
    "# Phân tích của em:",
    "- Bước 1: khóa hai dòng theo thứ tự wallet_id nhỏ trước giữa from_id và to_id.",
    "- Bước 2: dùng `SELECT ... FOR UPDATE`, **ROLLBACK** và 2**3 + 4**5 khi số dư âm.",
    "```sql",
    "SELECT balance FROM wallets WHERE id = 1 FOR UPDATE;",
    "```",
  ].join("\n");

  render(host, sample);

  assert.equal(host.textContent, sample);
  assert.equal(host.visibleText(), sample);
  assert.equal(host.findAll("H3").length, 0);
  assert.equal(host.findAll("UL").length, 0);
  assert.equal(host.findAll("EM").length, 0);
  assert.equal(host.findAll("STRONG").length, 0);
  assert.equal(host.findAll("PRE").length, 0);
});

test("answer_document keeps exact Unicode code-point offsets for verbatim <mark> evidence highlighting", () => {
  const { render, FakeElement } = loadRenderer();
  const host = new FakeElement("div");
  const answer = "Khóa 🚀 _nguyên tử_ trên `wallet_id` và **SELECT FOR UPDATE**.\n### Kết luận gốc";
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
  assert.equal(host.visibleText(), answer);
  const marks = host.findAll("MARK");
  const markedConcat = marks.map((m) => m.textContent).join("");
  assert.equal(markedConcat, quote);
});
