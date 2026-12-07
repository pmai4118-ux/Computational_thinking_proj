/* Read-only answer typography. All user text stays in text nodes; no HTML is parsed.
 * Markdown punctuation stays hidden in the DOM so original code-point offsets and
 * textContent remain intact for evidence verification and copying the saved answer.
 */
(() => {
  "use strict";

  function render(host, text, { appendRange } = {}) {
    const points = Array.from(text);
    host.replaceChildren();
    host.classList.add("answer-document");
    const node = tag => document.createElement(tag);
    const append = (parent, start, end, hidden = false) => {
      if (end <= start) return;
      if (hidden) {
        const syntax = node("span");
        syntax.hidden = true;
        syntax.setAttribute("aria-hidden", "true");
        syntax.textContent = points.slice(start, end).join("");
        parent.append(syntax);
      } else if (appendRange) appendRange(parent, start, end);
      else parent.append(document.createTextNode(points.slice(start, end).join("")));
    };
    const inline = (parent, start, end, depth = 0) => {
      const source = points.slice(start, end).join("");
      if (depth > 3) { append(parent, start, end); return; }
      const pattern = /(`+)([^`\n]+?)\1|(?<!\*)\*\*(?=\S)(.+?)(?<=\S)\*\*(?!\*)|(?<![\p{L}\p{N}_.])__(?![a-z][a-z0-9_]*__(?![\p{L}\p{N}_]))(?=[^\s_])(.+?)(?<=[^\s_])__(?![\p{L}\p{N}_(])|(?<![\p{L}\p{N}*])\*([^\s*](?:[^*\n]*?[^\s*])?)\*(?![\p{L}\p{N}*])|(?<![\p{L}\p{N}_])_([^\s_](?:[^_\n]*?[^\s_])?)_(?![\p{L}\p{N}_])/gu;
      let cursor = start;
      for (const match of source.matchAll(pattern)) {
        const from = start + Array.from(source.slice(0, match.index)).length;
        const delimiter = match[1] ? match[1].length : match[3] || match[4] ? 2 : 1;
        const to = from + Array.from(match[0]).length;
        append(parent, cursor, from);
        const formatted = node(match[1] ? "code" : match[3] || match[4] ? "strong" : "em");
        append(formatted, from, from + delimiter, true);
        if (match[1]) append(formatted, from + delimiter, to - delimiter);
        else inline(formatted, from + delimiter, to - delimiter, depth + 1);
        append(formatted, to - delimiter, to, true);
        parent.append(formatted);
        cursor = to;
      }
      append(parent, cursor, end);
    };

    const lines = [];
    for (let start = 0; start < points.length;) {
      let end = start;
      while (end < points.length && points[end] !== "\n") end++;
      const next = end < points.length ? end + 1 : end;
      lines.push({ start, end, next, text: points.slice(start, end).join("") });
      start = next;
    }
    const fence = line => /^\s*(`{3,}|~{3,})([\w+-]*)\s*$/.exec(line.text);
    const heading = line => /^(#{1,6}\s+)(?=\S)|^(?=(?:Phân tích vấn đề|Phương án và đánh đổi|Cách xác minh|Giả định|Kết luận):\s*$)/i.exec(line.text);
    const item = line => /^(\s*(?:[-+*]|\d+[.)])\s+)/.exec(line.text);
    let index = 0;
    while (index < lines.length) {
      const line = lines[index];
      if (!line.text.trim()) { append(host, line.start, line.next); index++; continue; }
      const opening = fence(line);
      if (opening) {
        let close = index + 1;
        while (close < lines.length && !lines[close].text.trim().startsWith(opening[1])) close++;
        const pre = node("pre"), code = node("code");
        pre.className = "answer-document__code";
        if (opening[2]) pre.dataset.language = opening[2];
        append(pre, line.start, line.next, true);
        append(code, line.next, close < lines.length ? lines[close].start : points.length);
        pre.append(code);
        if (close < lines.length) append(pre, lines[close].start, lines[close].next, true);
        host.append(pre);
        index = close < lines.length ? close + 1 : close;
        continue;
      }
      const title = heading(line);
      if (title) {
        const h = node("h3");
        const prefix = Array.from(title[1] || "").length;
        append(h, line.start, line.start + prefix, true);
        inline(h, line.start + prefix, line.end);
        append(h, line.end, line.next);
        host.append(h);
        index++;
        continue;
      }
      const firstItem = item(line);
      if (firstItem) {
        const ordered = /^\s*\d/.test(firstItem[1]);
        const list = node(ordered ? "ol" : "ul");
        if (ordered) list.start = parseInt(firstItem[1], 10);
        while (index < lines.length) {
          const current = lines[index], prefix = item(current);
          if (!prefix || /^\s*\d/.test(prefix[1]) !== ordered) break;
          const li = node("li"), contentStart = current.start + Array.from(prefix[1]).length;
          append(li, current.start, contentStart, true);
          inline(li, contentStart, current.end);
          append(li, current.end, current.next);
          list.append(li);
          index++;
        }
        host.append(list);
        continue;
      }
      const paragraph = node("p");
      const start = line.start;
      index++;
      while (index < lines.length && lines[index].text.trim() && !fence(lines[index]) && !heading(lines[index]) && !item(lines[index])) index++;
      inline(paragraph, start, lines[index - 1].next);
      host.append(paragraph);
    }
  }

  window.InterviewAnswerDocument = { render };
  document.addEventListener("DOMContentLoaded", () => {
    for (const host of document.querySelectorAll("[data-answer-document]")) render(host, host.textContent);
  }, { once: true });
})();
