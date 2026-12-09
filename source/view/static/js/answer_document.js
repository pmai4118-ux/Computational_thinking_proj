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
    // Hidden syntax keeps original code-point offsets intact for evidence.
    const pattern = /```[\s\S]*?(?:```|$)|`[^`\n]+`|\*\*(?=\S)([^\n]+?)(?<=\S)\*\*/gu;
    let cursor = 0;
    for (const match of text.matchAll(pattern)) {
      if (!match[1]) continue;
      const from = Array.from(text.slice(0, match.index)).length;
      const to = from + Array.from(match[0]).length;
      appendRange(verbatim, cursor, from);
      const strong = document.createElement("strong");
      for (const part of ["opening", "content", "closing"]) {
        if (part === "content") {
          appendRange(strong, from + 2, to - 2);
        } else {
          const syntax = document.createElement("span");
          syntax.hidden = true;
          syntax.setAttribute("aria-hidden", "true");
          appendRange(syntax, part === "opening" ? from : to - 2, part === "opening" ? from + 2 : to);
          strong.append(syntax);
        }
      }
      verbatim.append(strong);
      cursor = to;
    }
    appendRange(verbatim, cursor, points.length);
    host.append(verbatim);
  }

  window.InterviewAnswerDocument = { render };
  document.addEventListener("DOMContentLoaded", () => {
    for (const host of document.querySelectorAll("[data-answer-document]")) {
      render(host, host.textContent);
    }
  });
})();
