// A warm-up is local to this document. Only the approved prompt and hint are fetched.
(() => {
  "use strict";
  const root = document.querySelector("[data-warmup]");
  if (!root || !window.InterviewApi) return;
  const t = window.__I18N__.t;
  const api = window.InterviewApi;
  const find = selector => root.querySelector(selector);
  const panel = find("#warmup-panel");
  const cards = Array.from(root.querySelectorAll("[data-question]"));
  const topics = Array.from(root.querySelectorAll("[data-topic]"));
  const collapse = find("[data-collapse]");
  const draft = find("#warmup-draft");
  const hint = find("#warmup-hint");
  const hintButton = find("[data-toggle-hint]");
  const heading = find("#warmup-heading");
  const copyLabel = find("[data-copy] span");
  const code = find(".warmup-code code");
  const samples = cards.map(card => ({ id: card.dataset.question, draft: "", showHint: false }));
  let current = 0;
  let request;
  let copyTimer;

  const help = document.querySelector("[data-hub-help]");
  help.hidden = false;
  help.addEventListener("click", () => document.querySelector("#practice-help").showModal());

  async function updateHint() {
    const sample = samples[current];
    hintButton.setAttribute("aria-expanded", String(sample.showHint));
    hintButton.querySelector("span").textContent = t(sample.showHint ? "hub.hide_hint" : "hub.hint");
    hint.hidden = !sample.showHint;
    if (!sample.showHint) return;
    hint.textContent = t("hub.loading_hint");
    try {
      const hints = sample.hints ?? await api.getHints(sample.id, 1, null, sample.question.version);
      sample.hints = hints;
      if (sample === samples[current]) hint.textContent = hints[0]?.content || t("hub.no_hint");
    } catch {
      if (sample === samples[current]) hint.textContent = t("hub.hint_error");
    }
  }

  function renderPrompt(question) {
    window.InterviewMarkdown.formatRichText(find("[data-prompt]"), question.prompt);
    find(".warmup-code").hidden = !question.code;
    find("[data-file]").textContent = question.code_language || "Code";
    code.textContent = question.code || "";
    const constraints = find("[data-constraints]");
    constraints.replaceChildren();
    for (const line of question.constraints || []) {
      const item = document.createElement("li");
      window.InterviewMarkdown.formatInline(item, line);
      constraints.append(item);
    }
    find("[data-credit]").textContent = question.source?.required_notice || "";
    find("[data-body]").hidden = false;
  }

  async function open(index, keepFocus = false) {
    request?.abort();
    const controller = new AbortController();
    request = controller;
    current = index;
    const sample = samples[index];
    const card = cards[index];
    panel.hidden = false;
    collapse.hidden = false;
    find(".hub-heading a").hidden = true;
    find(".hub-samples").hidden = true;
    cards.forEach((item, i) => item.setAttribute("aria-expanded", String(index === i)));
    topics.forEach((item, i) => item.setAttribute("aria-pressed", String(index === i)));
    heading.textContent = card.querySelector("strong").textContent;
    find("[data-bank]").href = card.href;
    find("[data-step]").textContent = t("hub.step", { n: index + 1, total: cards.length });
    find("[data-next] span").textContent = t(index === cards.length - 1 ? "hub.restart" : "hub.next");
    find("[data-load-status]").textContent = t("hub.loading");
    hint.hidden = true;
    hintButton.disabled = true;
    find("[data-body]").hidden = true;
    find("[data-retry]").hidden = true;
    hintButton.setAttribute("aria-expanded", "false");
    hintButton.querySelector("span").textContent = t("hub.hint");
    draft.value = sample.draft;
    clearTimeout(copyTimer);
    copyLabel.textContent = t("hub.copy");
    if (!keepFocus) {
      heading.focus({ preventScroll: true });
      root.scrollIntoView({ block: "start" });
    }

    try {
      const question = sample.question ?? await api.getQuestion(sample.id, {
        preview: true, signal: controller.signal,
      });
      if (controller.signal.aborted) return;
      sample.question = question;
      renderPrompt(question);
      find("[data-load-status]").textContent = "";
      hintButton.disabled = false;
      updateHint();
    } catch {
      if (controller.signal.aborted) return;
      find("[data-load-status]").textContent = t("hub.load_error");
      find("[data-retry]").hidden = false;
    }
  }

  cards.forEach((card, i) => {
    card.addEventListener("click", event => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      open(i);
    });
    topics[i].addEventListener("click", () => open(i, true));
  });
  draft.addEventListener("input", () => {
    samples[current].draft = draft.value;
    const hasDraft = Boolean(draft.value.trim());
    cards[current].querySelector("[data-try]").textContent = t(hasDraft ? "hub.resume_draft" : "hub.try");
    topics[current].querySelector("[data-marker]").hidden = !hasDraft;
  });
  hintButton.addEventListener("click", () => {
    samples[current].showHint = !samples[current].showHint;
    updateHint();
  });
  find("[data-retry]").addEventListener("click", () => open(current));
  find("[data-next]").addEventListener("click", () => open((current + 1) % cards.length));
  collapse.addEventListener("click", () => {
    request?.abort();
    panel.hidden = collapse.hidden = true;
    find(".hub-heading a").hidden = false;
    find(".hub-samples").hidden = false;
    cards[current].setAttribute("aria-expanded", "false");
    cards[current].focus();
  });
  root.addEventListener("keydown", event => {
    if (event.key === "Escape" && !event.isComposing && !panel.hidden) collapse.click();
  });
  find("[data-copy]").addEventListener("click", async () => {
    const at = current;
    try {
      await navigator.clipboard.writeText(code.textContent);
      if (at !== current) return;
      copyLabel.textContent = t("hub.copied");
    } catch {
      if (at !== current) return;
      window.getSelection()?.selectAllChildren(code);
      copyLabel.textContent = t("hub.select_copy");
    }
    clearTimeout(copyTimer);
    copyTimer = setTimeout(() => { copyLabel.textContent = t("hub.copy"); }, 2200);
  });
})();
