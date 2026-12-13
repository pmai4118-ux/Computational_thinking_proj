/* Safe DOM-only Markdown formatter for prompts, constraints, hints, feedback, and exercises.
 * Never uses innerHTML; student-authored answers and evidence quotes must never pass through here.
 */
((globalScope) => {
  "use strict";

  const INLINE_TOKEN_RE = /(`[^`\n]+`|(?<!!)\[[^\]\n]+\]\((?:[^\s()]|\([^\s()]*\))*\)|(?<![\w_])__[^\n]+?__(?![\w_])|\*\*[^*\n]+?\*\*|(?<![\w*])\*[^\s*](?:[^*\n]*?[^\s*])?\*(?![\w*]))/g;
  const BULLET_LINE_RE = /^\s*[-*]\s+(.*)$/;
  const ORDERED_LINE_RE = /^\s*\d+\.\s+(.*)$/;
  const HEADING_LINE_RE = /^(#{1,6})\s+(.+?)(?:\s+#+)?$/;

  function safeLink(value) {
    // Only web URLs and same-site paths/fragments. Never interpret raw HTML.
    if (/[\s\u0000-\u001f\u007f\\]/.test(value)) return null;
    if (/^(?:\/(?!\/)|#)/.test(value)) return value;
    if (!/^https?:\/\//i.test(value)) return null;
    try { return new URL(value).href; } catch (_) { return null; }
  }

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
      } else if (token.startsWith("__")) {
        if (/^__(?:enter|exit|aenter|aexit|repr|str|eq|ne|hash|init|new|del|iter|next|len|getitem|setitem|call|getattr|getattribute|setattr|slots|dict|name|main|all|class|mro|await|aiter|anext|post_init|init_subclass|class_getitem|reduce_ex|getstate|setstate)__$/u.test(token)) {
          frag.append(createEl("code", "md-inline-code", token));
        } else {
          const strong = createEl("strong");
          formatInlinePlain(strong, token.slice(2, -2));
          frag.append(strong);
        }
      } else if (token.startsWith("[")) {
        const parts = /^\[([^\]]+)\]\((.*)\)$/.exec(token);
        const href = parts && safeLink(parts[2]);
        if (href) {
          const link = createEl("a", "md-link");
          link.setAttribute("href", href);
          if (/^https?:/i.test(href)) {
            link.setAttribute("target", "_blank");
            link.setAttribute("rel", "noopener noreferrer");
          }
          formatInlinePlain(link, parts[1]);
          frag.append(link);
        } else frag.append(doc.createTextNode(token));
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
    // Delimiters have already been removed, so nested formatting always shrinks.
    return formatInline(node, text);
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
    const nodes = [];
    let paragraph = [], list = null, listKind = null;
    const flush = () => {
      if (paragraph.length) {
        const p = createEl(targetTag === "P" ? "span" : "p", targetTag === "P" ? "md-block" : "md-paragraph");
        formatInline(p, paragraph.join("\n"));
        nodes.push(p);
        paragraph = [];
      }
      list = null;
      listKind = null;
    };
    for (const rawLine of text.split("\n")) {
      const line = rawLine.trim();
      if (!line) { flush(); continue; }
      const heading = HEADING_LINE_RE.exec(line);
      const bullet = BULLET_LINE_RE.exec(line);
      const ordered = ORDERED_LINE_RE.exec(line);
      if (heading) {
        flush();
        const el = createEl(targetTag === "P" ? "span" : `h${heading[1].length}`, "md-heading");
        if (targetTag === "P") {
          el.setAttribute("role", "heading");
          el.setAttribute("aria-level", String(heading[1].length));
        }
        formatInline(el, heading[2]);
        nodes.push(el);
      } else if (bullet || ordered) {
        const kind = bullet ? "ul" : "ol";
        if (paragraph.length || listKind !== kind) {
          flush();
          list = createEl(kind, kind === "ul" ? "md-list" : "md-list md-list--ordered");
          if (ordered) list.setAttribute("start", line.match(/^\d+/)[0]);
          nodes.push(list);
          listKind = kind;
        }
        const li = createEl("li");
        formatInline(li, (bullet || ordered)[1]);
        list.append(li);
      } else {
        list = null;
        listKind = null;
        paragraph.push(rawLine);
      }
    }
    flush();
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
      !trimmed.split("\n").some((l) => HEADING_LINE_RE.test(l) || BULLET_LINE_RE.test(l) || ORDERED_LINE_RE.test(l));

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
