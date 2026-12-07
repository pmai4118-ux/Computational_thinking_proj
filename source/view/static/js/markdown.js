/* Safe DOM-only Markdown formatter for prompts, constraints, hints, feedback, and exercises.
 * Never uses innerHTML; student-authored answers and evidence quotes must never pass through here.
 */
((globalScope) => {
  "use strict";

  const INLINE_TOKEN_RE = /(`[^`\n]+`|\*\*[^*\n]+?\*\*|(?<![\w*])\*[^\s*](?:[^*\n]*?[^\s*])?\*(?![\w*]))/g;
  const BULLET_LINE_RE = /^\s*[-*]\s+(.*)$/;
  const ORDERED_LINE_RE = /^\s*\d+\.\s+(.*)$/;

  function createEl(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined && text !== null) el.textContent = String(text);
    return el;
  }

  function appendTextWithBreaks(parent, text) {
    const lines = String(text).split("\n");
    lines.forEach((line, idx) => {
      if (idx > 0) parent.append(document.createElement("br"));
      if (line) parent.append(document.createTextNode(line));
    });
  }

  function formatInline(node, value) {
    if (!node) return node;
    const text = String(value ?? "");
    const doc = node.ownerDocument || document;
    const frag = doc.createDocumentFragment();
    let cursor = 0;

    for (const match of text.matchAll(INLINE_TOKEN_RE)) {
      const idx = match.index ?? 0;
      if (idx > cursor) {
        appendTextWithBreaks(frag, text.slice(cursor, idx));
      }
      const token = match[0];
      if (token.startsWith("`") && token.endsWith("`")) {
        frag.append(createEl("code", "md-inline-code", token.slice(1, -1)));
      } else if (token.startsWith("**") && token.endsWith("**")) {
        const strong = createEl("strong");
        formatInlinePlain(strong, token.slice(2, -2));
        frag.append(strong);
      } else if (token.startsWith("*") && token.endsWith("*")) {
        const em = createEl("em");
        formatInlinePlain(em, token.slice(1, -1));
        frag.append(em);
      } else {
        frag.append(doc.createTextNode(token));
      }
      cursor = idx + token.length;
    }

    if (cursor < text.length) {
      appendTextWithBreaks(frag, text.slice(cursor));
    }

    node.replaceChildren(frag);
    return node;
  }

  function formatInlinePlain(node, text) {
    const str = String(text ?? "");
    const codeRe = /(`[^`\n]+`)/g;
    let cursor = 0;
    for (const m of str.matchAll(codeRe)) {
      const idx = m.index ?? 0;
      if (idx > cursor) node.append(document.createTextNode(str.slice(cursor, idx)));
      node.append(createEl("code", "md-inline-code", m[0].slice(1, -1)));
      cursor = idx + m[0].length;
    }
    if (cursor < str.length) node.append(document.createTextNode(str.slice(cursor)));
  }

  function splitFences(rawText) {
    const normalized = String(rawText ?? "").replace(/\r\n?/g, "\n");
    const segments = [];
    const fenceRe = /```([a-zA-Z0-9_+-]*)\n([\s\S]*?)```/g;
    let cursor = 0;
    for (const match of normalized.matchAll(fenceRe)) {
      const idx = match.index ?? 0;
      if (idx > cursor) {
        segments.push({ type: "text", content: normalized.slice(cursor, idx) });
      }
      segments.push({
        type: "code",
        lang: match[1] || "",
        content: match[2].replace(/\n$/, ""),
      });
      cursor = idx + match[0].length;
    }
    if (cursor < normalized.length) {
      segments.push({ type: "text", content: normalized.slice(cursor) });
    }
    return segments;
  }

  function renderTextBlocks(text, targetTag) {
    const blocks = text
      .split(/\n{2,}/)
      .map((b) => b.trim())
      .filter(Boolean);
    const nodes = [];

    for (const block of blocks) {
      const lines = block.split("\n");
      const allBullets = lines.length > 0 && lines.every((l) => BULLET_LINE_RE.test(l));
      const allOrdered = lines.length > 0 && lines.every((l) => ORDERED_LINE_RE.test(l));

      if (allBullets) {
        const ul = createEl("ul", "md-list");
        for (const line of lines) {
          const li = createEl("li");
          formatInline(li, line.replace(BULLET_LINE_RE, "$1"));
          ul.append(li);
        }
        nodes.push(ul);
      } else if (allOrdered) {
        const ol = createEl("ol", "md-list md-list--ordered");
        for (const line of lines) {
          const li = createEl("li");
          formatInline(li, line.replace(ORDERED_LINE_RE, "$1"));
          ol.append(li);
        }
        nodes.push(ol);
      } else {
        const para = createEl(targetTag === "P" ? "span" : "p", targetTag === "P" ? "md-block" : "md-paragraph");
        formatInline(para, block);
        nodes.push(para);
      }
    }
    return nodes;
  }

  function formatRichText(node, value) {
    if (!node) return node;
    const raw = String(value ?? "");
    const trimmed = raw.trim();
    if (!trimmed) {
      node.replaceChildren();
      return node;
    }

    const segments = splitFences(trimmed);
    const isSinglePlainParagraph =
      segments.length === 1 &&
      segments[0].type === "text" &&
      !trimmed.includes("\n\n") &&
      !trimmed.split("\n").every((l) => BULLET_LINE_RE.test(l) || ORDERED_LINE_RE.test(l));

    if (isSinglePlainParagraph) {
      return formatInline(node, trimmed);
    }

    const doc = node.ownerDocument || document;
    const frag = doc.createDocumentFragment();
    for (const seg of segments) {
      if (seg.type === "code") {
        const pre = createEl("pre", "md-code-block");
        const code = createEl("code", seg.lang ? `language-${seg.lang}` : "", seg.content);
        pre.append(code);
        frag.append(pre);
      } else {
        for (const blockNode of renderTextBlocks(seg.content, node.tagName)) {
          frag.append(blockNode);
        }
      }
    }
    node.replaceChildren(frag);
    return node;
  }

  function hydrateElement(el) {
    if (!el) return;
    const raw = el.getAttribute("data-raw-markdown") ?? el.textContent ?? "";
    if (!el.hasAttribute("data-raw-markdown")) {
      el.setAttribute("data-raw-markdown", raw);
    }
    const mode = el.getAttribute("data-md-mode") || "rich";
    if (mode === "inline") {
      formatInline(el, raw);
    } else {
      formatRichText(el, raw);
    }
  }

  function hydrateAll(rootNode = typeof document !== "undefined" ? document : null) {
    if (!rootNode || typeof rootNode.querySelectorAll !== "function") return;
    for (const el of rootNode.querySelectorAll("[data-markdown], [data-md-inline]")) {
      if (el.hasAttribute("data-md-inline")) {
        el.setAttribute("data-md-mode", "inline");
      }
      hydrateElement(el);
    }
  }

  const api = {
    formatInline,
    formatRichText,
    hydrateElement,
    hydrateAll,
  };

  if (typeof window !== "undefined") {
    window.InterviewMarkdown = api;
    document.addEventListener("DOMContentLoaded", () => hydrateAll(document), { once: true });
    document.addEventListener("ui:locale-changed", () => hydrateAll(document));
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof window !== "undefined" ? window : globalThis);
