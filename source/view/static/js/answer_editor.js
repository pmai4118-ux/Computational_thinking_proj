/* Visible rich text with Markdown in the existing answer form and API. */
(() => {
  "use strict";

  function renderDraft(editor, text) {
    let inCode = false;
    const lines = text.split("\n");
    lines.forEach((line, index) => {
      if (index) editor.append("\n");
      if (/^\s*```/.test(line)) {
        inCode = !inCode;
        editor.append(line);
        return;
      }
      if (inCode) { editor.append(line); return; }
      const pattern = /`[^`]*`|\*\*(?=\S)(.+?)(?<=\S)\*\*/gu;
      let offset = 0;
      for (const match of line.matchAll(pattern)) {
        editor.append(line.slice(offset, match.index));
        if (match[1]) {
          const strong = document.createElement("strong");
          strong.textContent = match[1];
          editor.append(strong);
        } else editor.append(match[0]);
        offset = match.index + match[0].length;
      }
      editor.append(line.slice(offset));
    });
  }

  function serialize(editor) {
    let output = "", bold = "";
    function flush() {
      output += bold.replace(/\S(?:[^\n]*\S)?/gu, text => "**" + text + "**");
      bold = "";
    }
    function visit(node, isBold) {
      if (node.nodeType === Node.TEXT_NODE) {
        const text = node.data.replaceAll("\u00a0", " ");
        if (isBold) bold += text;
        else { flush(); output += text; }
        return;
      }
      if (node.tagName === "BR") {
        flush();
        if (node.nextSibling) output += "\n";
        return;
      }
      if ((node.tagName === "DIV" || node.tagName === "P") && node.previousSibling) {
        flush();
        output += "\n";
      }
      const weight = node.style.fontWeight;
      const nextBold = weight ? weight === "bold" || Number(weight) >= 600
        : isBold || node.tagName === "B" || node.tagName === "STRONG";
      for (const child of node.childNodes) visit(child, nextBold);
    }
    for (const child of editor.childNodes) visit(child, false);
    flush();
    return output;
  }

  window.mountAnswerEditor = (field, button, onLimit) => {
    const editor = document.createElement("div");
    editor.id = "answer-prose";
    editor.className = "form-textarea v2-answer-textarea answer-prose";
    editor.setAttribute("role", "textbox");
    editor.setAttribute("aria-multiline", "true");
    editor.setAttribute("aria-describedby", field.getAttribute("aria-describedby"));
    editor.dataset.placeholder = field.placeholder;
    const label = field.labels[0];
    label.id = "answer-prose-label";
    editor.setAttribute("aria-labelledby", label.id);
    label.addEventListener("click", event => { event.preventDefault(); editor.focus(); });
    const skip = document.querySelector('a[href="#answer-text"]');
    if (skip) skip.href = "#answer-prose";
    button?.setAttribute("aria-controls", editor.id);
    field.after(editor);
    field.hidden = true;
    renderDraft(editor, field.value);
    function lock(locked) {
      editor.contentEditable = String(!locked);
      editor.setAttribute("aria-readonly", String(locked));
      editor.tabIndex = 0;
    }
    lock(field.readOnly);
    let savedRange;
    function capture() {
      const selection = window.getSelection();
      if (!selection.rangeCount || !editor.contains(selection.anchorNode) || !editor.contains(selection.focusNode)) return;
      savedRange = selection.getRangeAt(0).cloneRange();
      button?.setAttribute("aria-pressed", String(document.queryCommandState("bold")));
    }
    document.addEventListener("selectionchange", capture);
    function restore() {
      if (document.activeElement === editor) return;
      editor.focus();
      if (savedRange && editor.contains(savedRange.commonAncestorContainer)) {
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(savedRange);
      }
    }
    function insert(text) {
      if (field.readOnly) return;
      restore();
      document.execCommand("insertText", false, text);
    }
    editor.addEventListener("paste", event => {
      event.preventDefault();
      insert(event.clipboardData.getData("text/plain"));
    });
    editor.addEventListener("drop", event => event.preventDefault());
    editor.addEventListener("input", () => {
      const text = serialize(editor);
      if (text.length > field.maxLength && text.length > field.value.length) {
        editor.replaceChildren();
        renderDraft(editor, field.value);
        const range = document.createRange();
        range.selectNodeContents(editor);
        range.collapse(false);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        capture();
        onLimit();
        return;
      }
      field.value = text;
      field.dispatchEvent(new Event("input", { bubbles: true }));
      capture();
    });
    button?.addEventListener("mousedown", event => event.preventDefault());
    return { editor, lock, insert, toggleBold() {
      if (field.readOnly) return;
      restore();
      document.execCommand("bold");
      capture();
    } };
  };
})();
