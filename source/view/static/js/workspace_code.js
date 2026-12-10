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

  for (const code of document.querySelectorAll("[data-reference-code]")) {
    const source = code.textContent;
    const language = languages.get(code.dataset.language.trim().toLowerCase());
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
      const parts = text.split("\n");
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

    startLine();
    if (language) {
      const pattern = new RegExp([
        "(?<comment>" + language.comment.source + ")",
        "(?<string>" + language.string.source + ")",
        "(?<number>" + number.source + ")",
        "(?<word>" + word.source + ")",
      ].join("|"), "gu");
      let offset = 0;
      for (const token of source.matchAll(pattern)) {
        append(source.slice(offset, token.index));
        const foundWord = token.groups.word;
        const lookup = language.caseInsensitive ? foundWord?.toUpperCase() : foundWord;
        const kind = foundWord
          ? (language.keywords.has(lookup) ? "keyword" : "")
          : Object.keys(token.groups).find(name => token.groups[name] !== undefined);
        append(token[0], kind);
        offset = token.index + token[0].length;
      }
      append(source.slice(offset));
    } else {
      append(source);
    }
    code.replaceChildren(fragment);
  }
})();
