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
    URL,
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

test('learning content renders headings, adjacent lists and safe documentation links', () => {
  const { api, doc } = makeDom();
  const div = doc.createElement('div');
  api.formatRichText(div, '### Learning target\nRead **API authentication**.\n- Send `X-API-Key`\n- Check the response\nThen verify.\n3. Review [Python docs](https://docs.python.org/3/)\n4. Return to [lessons](/learning-path)');
  assert.deepEqual(div.children.map(n => n.tagName), ['H3', 'P', 'UL', 'P', 'OL']);
  assert.equal(div.children[2].children[0].children.find(n => n.tagName === 'CODE').textContent, 'X-API-Key');
  const ordered = div.children[4];
  assert.equal(ordered.getAttribute('start'), '3');
  const external = ordered.children[0].children.find(n => n.tagName === 'A');
  assert.equal(external.getAttribute('href'), 'https://docs.python.org/3/');
  assert.equal(external.getAttribute('rel'), 'noopener noreferrer');
  assert.equal(external.getAttribute('target'), '_blank');
  const internal = ordered.children[1].children.find(n => n.tagName === 'A');
  assert.equal(internal.getAttribute('href'), '/learning-path');
  assert.equal(internal.getAttribute('target'), null);
});

test('Markdown rejects active URLs, protocol-relative paths and raw HTML', () => {
  const { api, doc } = makeDom();
  const div = doc.createElement('div');
  const raw = '[bad](javascript:alert(1)) [bad](data:text/html,test) [bad](//evil.test) [bad](/\\evil.test) <img src=x onerror=alert(1)>';
  api.formatRichText(div, raw);
  assert.equal(div.children.some(n => n.tagName === 'A' || n.tagName === 'IMG'), false);
  assert.equal(div.textContent, raw);
});

test('fenced technical content remains literal and repeated rendering is stable', () => {
  const { api, doc } = makeDom();
  const div = doc.createElement('div');
  const raw = '### Verify\n\n```python\nvalue = "**literal** [link](javascript:bad)"\n# keep snake_case\n```';
  api.formatRichText(div, raw);
  const first = div.textContent;
  assert.equal(div.children[1].children[0].textContent, 'value = "**literal** [link](javascript:bad)"\n# keep snake_case');
  api.formatRichText(div, raw);
  assert.equal(div.textContent, first);
  assert.equal(div.children.length, 2);
});

test('Python special methods remain complete code identifiers beside underscore bold', () => {
  const { api, doc } = makeDom();
  const div = doc.createElement('div');
  api.formatInline(div, 'Context manager (__enter__, __exit__) · __Important__ · snake_case · `__repr__`');
  assert.deepEqual(div.children.filter(n => n.tagName === 'CODE').map(n => n.textContent), ['__enter__', '__exit__', '__repr__']);
  assert.equal(div.children.find(n => n.tagName === 'STRONG').textContent, 'Important');
  assert.ok(div.textContent.includes('snake_case'));
});
