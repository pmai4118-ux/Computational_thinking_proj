(() => {
  "use strict";

  const python = {
    comment: /#[^\n]*/,
    string: /"""(?:\\[\s\S]|(?!""")[\s\S])*(?:"""|$)|'''(?:\\[\s\S]|(?!''')[\s\S])*(?:'''|$)|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'/,
    keywords: new Set("and as assert async await break case class continue def del elif else except False finally for from global if import in is lambda match None nonlocal not or pass raise return True try while with yield".split(" ")),
  };
  const java = {
    comment: /\/\/[^\n]*|\/\*[\s\S]*?(?:\*\/|$)/,
    string: /"""[\s\S]*?(?:"""|$)|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'/,
    keywords: new Set("abstract assert boolean break byte case catch char class const continue default do double else enum extends final finally float for if implements import instanceof int interface long new null package private protected public record return short static super switch synchronized this throw throws transient try var void volatile while true false".split(" ")),
  };
  const sql = {
    comment: /--[^\n]*|\/\*[\s\S]*?(?:\*\/|$)/,
    string: /'(?:''|[^'])*'|"(?:""|[^"])*"/,
    keywords: new Set("ADD ALL ALTER AND AS ASC BEGIN BETWEEN BY CASE CHECK COMMIT CONSTRAINT CREATE CROSS DEFAULT DELETE DESC DISTINCT DROP ELSE END EXISTS FALSE FROM FULL GROUP HAVING IN INDEX INNER INSERT INTO IS JOIN LEFT LIKE LIMIT NOT NULL OFFSET ON OR ORDER OUTER PRIMARY REFERENCES RETURNING RIGHT ROLLBACK SELECT SET TABLE THEN TRUE UNION UNIQUE UPDATE USING VALUES WHEN WHERE WITH".split(" ")),
    caseInsensitive: true,
  };
  const languages = new Map([["python", python], ["py", python], ["java", java], ["sql", sql]]);
  const number = /\b(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|\d[\d_]*(?:\.[\d_]+)?(?:[eE][+-]?[\d_]+)?)\b/;
  const word = /[$\p{ID_Start}][$\p{ID_Continue}]*/u;

  function renderCode(code, source, language, numbered) {
    const fragment = document.createDocumentFragment();
    let line;

    function startLine() {
      if (line) fragment.append("\n");
      line = document.createElement("span");
      line.className = "workspace-code-line";
      const number = document.createElement("span");
      number.className = "workspace-code-line__number";
      number.setAttribute("aria-hidden", "true");
      line.append(number);
      fragment.append(line);
    }

    function append(text, kind) {
      const parts = numbered ? text.split("\n") : [text];
      parts.forEach((part, index) => {
        if (index > 0) startLine();
        if (!part) return;
        if (!kind) {
          line.append(part);
          return;
        }
        const token = document.createElement("span");
        token.className = "workspace-code-token--" + kind;
        token.textContent = part;
        line.append(token);
      });
    }

    if (numbered) startLine();
    else line = fragment;
    if (language) {
      const pattern = new RegExp([
        "(?<comment>" + language.comment.source + ")",
        "(?<string>" + language.string.source + ")",
        "(?<number>" + number.source + ")",
        "(?<word>" + word.source + ")",
      ].join("|"), "gu");
      let offset = 0;
      for (const token of source.matchAll(pattern)) {
        const foundWord = token.groups.word;
        const lookup = language.caseInsensitive ? foundWord?.toUpperCase() : foundWord;
        const kind = foundWord
          ? (language.keywords.has(lookup) ? "keyword" : "")
          : Object.keys(token.groups).find(name => token.groups[name] !== undefined);
        if (!kind) continue;
        append(source.slice(offset, token.index));
        append(token[0], kind);
        offset = token.index + token[0].length;
      }
      append(source.slice(offset));
    } else {
      append(source);
    }
    code.replaceChildren(fragment);
  }

  window.InterviewReferenceCode = Object.freeze({
    render(code, source, language) {
      renderCode(code, source, languages.get(String(language || '').trim().toLowerCase()), true);
    },
  });
  for (const code of document.querySelectorAll("[data-reference-code]")) {
    window.InterviewReferenceCode.render(code, code.textContent, code.dataset.language);
  }

  // Only paint the non-interactive copy. Selection, undo and submission stay native.
  const layer = document.querySelector("#answer-code-highlight");
  const field = document.querySelector("#answer-code");
  if (!layer || !field) return;
  const panel = document.querySelector("[data-coding-panel]");
  const language = languages.get(panel?.dataset.codingLang?.trim().toLowerCase());
  let painted;
  window.WorkspaceCode = {
    refresh() {
      const source = field.value;
      if (!language || painted === source) return;
      painted = source;
      if (!source || source.length > 20000) {
        layer.hidden = true;
        layer.replaceChildren();
        return;
      }
      renderCode(layer, source, language, false);
      layer.hidden = false;
      this.syncScroll();
    },
    syncScroll() {
      layer.scrollTop = field.scrollTop;
      layer.scrollLeft = field.scrollLeft;
    },
  };

  const size = document.querySelector(".coding-box__size");
  if (!size) return;
  const shorter = document.querySelector("#code-shorter");
  const taller = document.querySelector("#code-taller");
  function updateLimits() {
    if (!field.offsetHeight) return;
    const style = getComputedStyle(field);
    shorter.disabled = field.offsetHeight <= Math.round(parseFloat(style.minHeight));
    taller.disabled = field.offsetHeight >= Math.round(parseFloat(style.maxHeight));
  }
  function resize(lines) {
    const lineHeight = parseFloat(getComputedStyle(field).lineHeight);
    field.style.height = (field.offsetHeight + lines * lineHeight) + "px";
    updateLimits();
  }
  shorter.addEventListener("click", () => resize(-4));
  taller.addEventListener("click", () => resize(4));
  size.hidden = false;
  if (window.ResizeObserver) new ResizeObserver(updateLimits).observe(field);
})();
