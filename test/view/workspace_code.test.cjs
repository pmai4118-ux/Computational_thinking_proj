const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const script = fs.readFileSync(path.join(__dirname, "../../source/view/static/js/workspace_code.js"), "utf8");

function renderEditor(codingLang, value) {
  const layer = { hidden: true, replaceChildren(fragment) { this.tokens = fragment?.children ?? []; } };
  const field = { value, scrollTop: 120, scrollLeft: 54 };
  const nodes = {
    "#answer-code": field,
    "#answer-code-highlight": layer,
    "[data-coding-panel]": { dataset: { codingLang } },
  };
  const document = {
    querySelectorAll: () => [],
    querySelector: selector => nodes[selector],
    createDocumentFragment: () => ({ children: [], append(child) { this.children.push(child); } }),
    createElement: () => ({}),
  };
  const window = {};
  vm.runInNewContext(script, { document, window });
  window.WorkspaceCode.refresh();
  return { field, layer, editor: window.WorkspaceCode };
}

for (const [language, sample] of [
  ["python", 'def f():\n    # ghi chú\n    return "<b>" * 2\n'],
  ["java", 'String s = "xe"; /* dòng 1\ndòng 2 */ return 2;'],
  ["sql", "select 'Nội dung', 2 -- ghi chú\n"],
]) {
  test(`live ${language} colours preserve the full text, scroll offsets and clearing`, () => {
    const { field, layer, editor } = renderEditor(language, sample);
    assert.equal(layer.hidden, false);
    assert.equal(layer.tokens.map(token => token.textContent ?? token).join(""), sample);
    assert.equal(field.value, sample);
    for (const kind of ["keyword", "string", "number", "comment"]) {
      assert.ok(layer.tokens.some(token => token.className === "workspace-code-token--" + kind));
    }
    assert.equal(layer.scrollTop, field.scrollTop);
    assert.equal(layer.scrollLeft, field.scrollLeft);
    field.value = "";
    editor.refresh();
    assert.equal(layer.hidden, true);
    assert.equal(layer.tokens.length, 0);
  });
}

test("the native text stays visible for unrecognised languages and oversized drafts", () => {
  assert.equal(renderEditor("text", "untouched").layer.hidden, true);
  assert.equal(renderEditor("python", "x".repeat(20001)).layer.hidden, true);
});
