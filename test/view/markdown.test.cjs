'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function makeDom() {
  class FakeNode {
    constructor(nodeType, tagName = '', text = '') {
      this.nodeType = nodeType;
      this.tagName = tagName;
      this.className = '';
      this.attrs = {};
      this.children = [];
      this._text = text;
      this.ownerDocument = doc;
    }
    get textContent() {
      if (this.nodeType === 3) return this._text;
      return this.children.map((c) => c.textContent).join('');
    }
    set textContent(val) {
      const str = String(val ?? '');
      if (this.nodeType === 3) {
        this._text = str;
      } else {
        this.children = str ? [new FakeNode(3, '', str)] : [];
      }
    }
    append(...nodes) {
      for (const n of nodes) {
        if (n.nodeType === 11) {
          this.children.push(...n.children);
        } else {
          this.children.push(n);
        }
      }
    }
    replaceChildren(...nodes) {
      this.children = [];
      this.append(...nodes);
    }
    setAttribute(name, value) {
      this.attrs[name] = String(value);
    }
    getAttribute(name) {
      return Object.hasOwn(this.attrs, name) ? this.attrs[name] : null;
    }
    hasAttribute(name) {
      return Object.hasOwn(this.attrs, name);
    }
  }

  const allHydratable = [];
  const doc = {
    createElement(tag) {
      return new FakeNode(1, String(tag).toUpperCase());
    },
    createTextNode(text) {
      return new FakeNode(3, '', String(text));
    },
    createDocumentFragment() {
      return new FakeNode(11, '#fragment');
    },
    querySelectorAll(selector) {
      if (selector.includes('data-markdown')) return allHydratable;
      return [];
    },
    addEventListener() {},
  };

  const sandbox = {
    document: doc,
    window: {
      document: doc,
    },
    module: { exports: {} },
  };
  sandbox.globalThis = sandbox;
  const src = fs.readFileSync(
    path.join(__dirname, '../../source/view/static/js/markdown.js'),
    'utf8',
  );
  vm.runInNewContext(src, sandbox);
  return {
    api: sandbox.window.InterviewMarkdown,
    doc,
    FakeNode,
    registerHydratable(el) {
      allHydratable.push(el);
    },
  };
}

test('formatInline converts backtick code to md-inline-code pills and preserves snake_case', () => {
  const { api, doc } = makeDom();
  const p = doc.createElement('p');
  const prompt = 'Với `a.peer = b; b.peer = a` rồi `del a, b`, giữ `binary_search` và sorted_collection với **Reference Counting** và *late binding*.';
  api.formatInline(p, prompt);

  const codes = p.children.filter((c) => c.tagName === 'CODE');
  assert.deepEqual(codes.map((c) => c.className), ['md-inline-code', 'md-inline-code', 'md-inline-code']);
  assert.deepEqual(codes.map((c) => c.textContent), ['a.peer = b; b.peer = a', 'del a, b', 'binary_search']);

  const strongs = p.children.filter((c) => c.tagName === 'STRONG');
  assert.deepEqual(strongs.map((s) => s.textContent), ['Reference Counting']);

  const ems = p.children.filter((c) => c.tagName === 'EM');
  assert.deepEqual(ems.map((e) => e.textContent), ['late binding']);

  assert.ok(p.textContent.includes('sorted_collection'));
});

test('formatRichText renders bullet lists, fenced code blocks, and escapes XSS as plain text', () => {
  const { api, doc } = makeDom();
  const div = doc.createElement('div');
  const raw = 'Intro with <script>alert(1)</script> and `inline_fn()`\n\n- Item `one`\n- Item **two**\n\n```python\nx = 1\n```';
  api.formatRichText(div, raw);

  assert.equal(div.children[0].tagName, 'P');
  assert.equal(div.children[0].children.some((c) => c.tagName === 'SCRIPT'), false);
  assert.ok(div.children[0].textContent.includes('<script>alert(1)</script>'));
  assert.equal(div.children[1].tagName, 'UL');
  assert.equal(div.children[1].className, 'md-list');
  assert.equal(div.children[1].children.length, 2);
  assert.equal(div.children[2].tagName, 'PRE');
  assert.equal(div.children[2].className, 'md-code-block');
  assert.equal(div.children[2].children[0].textContent, 'x = 1');
});

test('hydrateAll stores raw markdown and stays idempotent across locale re-hydrations', () => {
  const { api, doc, registerHydratable } = makeDom();
  const promptEl = doc.createElement('p');
  promptEl.setAttribute('data-markdown', '');
  promptEl.textContent = 'Check `O(log n)` complexity.';
  registerHydratable(promptEl);

  api.hydrateAll(doc);
  assert.equal(promptEl.getAttribute('data-raw-markdown'), 'Check `O(log n)` complexity.');
  assert.equal(promptEl.children.filter((c) => c.tagName === 'CODE').length, 1);

  api.hydrateAll(doc);
  assert.equal(promptEl.children.filter((c) => c.tagName === 'CODE').length, 1);
  assert.equal(promptEl.textContent, 'Check O(log n) complexity.');
});
