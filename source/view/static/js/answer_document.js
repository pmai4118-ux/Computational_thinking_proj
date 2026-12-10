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

  window.InterviewAnswerDocument = { render };
  document.addEventListener("DOMContentLoaded", () => {
    for (const host of document.querySelectorAll("[data-answer-document]")) {
      render(host, host.textContent);
    }
  });
})();
