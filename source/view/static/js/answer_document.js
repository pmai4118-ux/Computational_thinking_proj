/* Verbatim read-only renderer for submitted student answers; preserves exact original characters and Unicode code-point offsets for <mark> evidence highlighting. */
(() => {
  "use strict";

  function render(host, rawText, options = {}) {
    if (!host) return;
    const text = String(rawText ?? "");
    const points = Array.from(text);
    const appendRange =
      options.appendRange ||
      ((parent, s, e) => {
        if (e > s) {
          parent.append(document.createTextNode(points.slice(s, e).join("")));
        }
      });

    host.replaceChildren();
    host.classList.add("answer-document");
    const verbatim = document.createElement("div");
    verbatim.className = "answer-document__verbatim";
    if (points.length > 0) {
      appendRange(verbatim, 0, points.length);
    }
    host.append(verbatim);
  }

  // A history preview has no evidence offsets. Keep the verbatim renderer above
  // unchanged for grading/evidence and format only explicit bold outside code.
  function renderPreview(host, rawText) {
    if (!host) return;
    host.replaceChildren();
    host.classList.add('answer-document');
    let inCode = false;
    String(rawText ?? '').split('\n').forEach((line, index) => {
      if (index) host.append(document.createTextNode('\n'));
      if (/^\s*```/.test(line)) inCode = !inCode;
      if (inCode || /^\s*```/.test(line)) { host.append(document.createTextNode(line)); return; }
      let offset = 0;
      for (const match of line.matchAll(/`[^`]*`|(?<![\w*])\*\*(?=\S)(.+?)(?<=\S)\*\*(?!\*)/gu)) {
        host.append(document.createTextNode(line.slice(offset, match.index)));
        if (match[1]) {
          const strong = document.createElement('strong');
          strong.textContent = match[1];
          host.append(strong);
        } else host.append(document.createTextNode(match[0]));
        offset = match.index + match[0].length;
      }
      host.append(document.createTextNode(line.slice(offset)));
    });
  }

  window.InterviewAnswerDocument = { render, renderPreview };
  document.addEventListener("DOMContentLoaded", () => {
    for (const host of document.querySelectorAll("[data-answer-document]")) {
      render(host, host.textContent);
    }
  });
})();
