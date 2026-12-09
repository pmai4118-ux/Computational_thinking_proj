(() => {
  "use strict";
  const fmt = (key, params, fallback) => window.__I18N__?.t(key, params) ?? fallback;
  const localeText = text => window.__I18N__?.tr?.(text) ?? text;
  const ui = (key, fallback) => window.__I18N__?.t(key) ?? fallback;
  const page = document.querySelector("[data-workspace]");
  const form = document.querySelector("#answer-form");
  if (!page || !form) return;

  const api = window.InterviewApi;
  const sessionId = page.dataset.sessionId;
  const questionId = page.dataset.questionId;
  const questionVersion = Number(page.dataset.questionVersion);
  const index = Number(page.dataset.currentIndex || "0");
  const field = document.querySelector("#answer-text");
  const codingPanel = document.querySelector("[data-coding-panel]");
  const codingBody = document.querySelector("#coding-box-body");
  const codeField = document.querySelector("#answer-code");
  const toggleCodeBtn = document.querySelector("#toggle-coding-box");
  const boldButton = document.querySelector("#bold-answer-btn");
  const insertOutlineBtn = document.querySelector("#insert-outline-btn");
  const insertCodeFenceBtn = document.querySelector("#insert-code-fence-btn");
  const starterCodeBtn = document.querySelector("#insert-starter-code");
  const clearCodeBtn = document.querySelector("#clear-code");
  const codeLineCount = document.querySelector("#code-line-count");
  const fileInput = document.querySelector("#source-file");
  const fileStatus = document.querySelector("#source-file-status");
  const submit = document.querySelector("#submit-answer");
  const exit = document.querySelector("#save-exit");
  const back = document.querySelector("#workspace-back");
  const leaveDialog = document.querySelector("#workspace-leave-dialog");
  const endDialog = document.querySelector("#workspace-end-dialog");
  const openEndBtn = document.querySelector("#open-end-session-dialog");
  const moreMenu = document.querySelector("#workspace-more-menu");
  const ctrlConfirmBox = document.querySelector("#ctrl-enter-confirm");
  const ctrlConfirmSubmit = document.querySelector("#ctrl-enter-submit");
  const ctrlConfirmCancel = document.querySelector("#ctrl-enter-cancel");
  const errorActions = document.querySelector("#workspace-error-actions");
  const copyDraftBtn = document.querySelector("#copy-draft-btn");
  const copyDraftLabel = document.querySelector("#copy-draft-label");
  const next = document.querySelector("#continue-saved");
  const status = document.querySelector("#workspace-status");
  const error = document.querySelector("#workspace-error");
  const label = document.querySelector("#draft-label") || document.querySelector("[data-draft-label]");
  const saveToast = document.querySelector("#server-save-toast");
  const counter = document.querySelector("#answer-counter");
  const activity = window.InterviewActivity?.mount("workspace-activity", status);
  let toastTimer = null;

  function showServerSaveToast() {
    if (!saveToast || !saveToast.dataset || saveToast.dataset.toastReady !== "true") return;
    saveToast.hidden = false;
    if (typeof window.clearTimeout === "function") window.clearTimeout(toastTimer);
    if (typeof window.setTimeout === "function") {
      toastTimer = window.setTimeout(() => {
        saveToast.hidden = true;
      }, 4000);
    }
  }

  const key = `submission:${sessionId}:${questionId}`;
  const draftKey = `draft:${sessionId}:${questionId}`;
  const authRecoveryKey = `draft:auth_recovery:${sessionId}:${questionId}`;
  const structuredDraftKey = `draft:v2:${sessionId}:${questionId}:v${questionVersion}`;
  const codingLang = (codingPanel && codingPanel.dataset && codingPanel.dataset.codingLang) || "python";
  const starterCode = (codingPanel && codingPanel.dataset && codingPanel.dataset.starterCode) || "";
  const OUTLINE_TEMPLATE_VI = [
    "1. Phân tích vấn đề & giả định:",
    "- ",
    "",
    "2. Phương án xử lý & đánh đổi:",
    "- ",
    "",
    "3. Cách xác minh / kiểm thử:",
    "- ",
  ].join("\n");

  const OUTLINE_TEMPLATE_EN = [
    "1. Problem analysis & assumptions:",
    "- ",
    "",
    "2. Proposed approach & trade-offs:",
    "- ",
    "",
    "3. Verification / test plan:",
    "- ",
  ].join("\n");

  const storage = {
    get(storageKey) {
      try {
        const store = window.sessionStorage || (typeof sessionStorage !== "undefined" ? sessionStorage : null);
        return store ? store.getItem(storageKey) : null;
      } catch (_err) {
        return null;
      }
    },
    set(storageKey, value) {
      try {
        const store = window.sessionStorage || (typeof sessionStorage !== "undefined" ? sessionStorage : null);
        if (!store) return false;
        store.setItem(storageKey, value);
        return true;
      } catch (_err) {
        return false;
      }
    },
    remove(storageKey) {
      try {
        const store = window.sessionStorage || (typeof sessionStorage !== "undefined" ? sessionStorage : null);
        if (store) store.removeItem(storageKey);
      } catch (_err) {
        /* Ignore storage errors. */
      }
    },
  };

  let timer = null;
  let saveChain = Promise.resolve();
  let draftDirty = false;
  let submissionUncertain = false;
  let busy = false;
  let readingSource = false;
  let prose = null;
  let leaving = false;
  let codeTabReleased = false;
  let lastEditorFocus = field || ( codeField && typeof codeField.value === "string" ? codeField : null );

  function setDraftLabelText(text) {
    if (!label) return;
    label.textContent = text;
    const chip = typeof label.closest === "function" ? label.closest(".v2-save-chip") : null;
    if (chip && typeof chip.setAttribute === "function") {
      chip.setAttribute("title", text);
    }
  }

  function preserveDraftBeforeAuthRedirect() {
    if (!page.dataset.answerId) {
      const latest = composeAnswerText();
      if (latest || hadServerDraft || draftDirty) {
        storage.set(draftKey, latest);
        storage.set(authRecoveryKey, "1");
      }
    }
    leaving = true;
    if (typeof window.clearTimeout === "function") window.clearTimeout(timer);
    if (label) {
      setDraftLabelText(localeText("Đã giữ bản nháp trên trình duyệt · Đang chuyển tới trang đăng nhập…"));
    }
  }

  if (api && typeof api.onAuthRequired === "function") {
    api.onAuthRequired(() => {
      preserveDraftBeforeAuthRedirect();
    });
  }

  window.__I18N__?.registerGuard(async () => {
    if (busy || submissionUncertain || leaving) return false;
    setBusy(true);
    const editors = Array.from(new Set([field, codeField, ...(page.querySelectorAll?.('textarea') || [])].filter(Boolean)));
    const previous = editors.map(editor => editor.readOnly);
    editors.forEach(editor => { editor.readOnly = true; });
    const unlock = () => {
      editors.forEach((editor, index) => { editor.readOnly = previous[index]; });
      setBusy(false);
    };
    window.__I18N__.status(window.__I18N__.t('language.saving'));
    let timeout;
    try {
      await Promise.race([
        flushDraft(),
        new Promise((_, reject) => { timeout = window.setTimeout(() => reject(new Error(window.__I18N__.t('language.failed'))), 15000); }),
      ]);
      return { commit: () => { leaving = true; }, cancel: () => { leaving = false; unlock(); } };
    } catch (_) {
      unlock();
      throw new Error(window.__I18N__.t('language.failed'));
    } finally {
      window.clearTimeout(timeout);
    }
  });

  function hasCodeEditor() {
    return Boolean(codeField && typeof codeField.value === "string");
  }

  function composeAnswerText() {
    const prose = field ? (field.value || "") : "";
    const code = hasCodeEditor() ? codeField.value : "";
    if (!code.trim()) return prose;
    const cleanCode = code.replace(/\s+$/, "");
    const block = `\`\`\`${codingLang}\n${cleanCode}\n\`\`\``;
    return prose.trim() ? `${prose.replace(/\s+$/, "")}\n\n${block}` : block;
  }

  function setCodingPanelOpen(open) {
    if (!codingBody) return;
    codingBody.hidden = !open;
    if (toggleCodeBtn) {
      if (typeof toggleCodeBtn.setAttribute === "function") {
        toggleCodeBtn.setAttribute("aria-expanded", open ? "true" : "false");
      }
      toggleCodeBtn.textContent = open ? localeText("Ẩn khung viết mã") : ui("phrase.f69e43caf096", "Mở khung viết mã");
    }
  }

  function restoreSplitDraft() {
    if (!hasCodeEditor() || !field || !field.value) return;
    const raw = field.value;
    const match = raw.match(/(?:^|\r?\n\r?\n)```([A-Za-z0-9_+-]*)\r?\n([\s\S]*?)\r?\n```\s*$/);
    if (!match) return;
    const extractedCode = match[2];
    const prosePart = raw.slice(0, match.index).replace(/\s+$/, "");
    field.value = prosePart;
    codeField.value = extractedCode;
    setCodingPanelOpen(true);
  }

  function countWords(text) {
    const trimmed = String(text || "").trim();
    if (!trimmed) return 0;
    return trimmed.split(/\s+/).length;
  }

  function updateCodeMeta() {
    if (!codeLineCount || !hasCodeEditor()) return;
    const raw = codeField.value;
    const lines = raw ? raw.split(/\r?\n/).length : 0;
    codeLineCount.textContent = fmt("display.code_lines", {n:lines}, `${lines} dòng mã`);
  }

  function hideCtrlEnterConfirm() {
    if (ctrlConfirmBox) ctrlConfirmBox.hidden = true;
  }

  function restoreEditorFocus() {
    const target = (lastEditorFocus && !lastEditorFocus.readOnly && typeof lastEditorFocus.focus === "function")
      ? lastEditorFocus
      : (field && typeof field.focus === "function" ? field : null);
    if (target) target.focus();
  }

  function cancelCtrlEnterConfirm() {
    hideCtrlEnterConfirm();
    restoreEditorFocus();
  }

  hideCtrlEnterConfirm();

  function showError(message, { allowCopy = false } = {}) {
    if (!error) return;
    error.textContent = message;
    error.hidden = false;
    if (errorActions) errorActions.hidden = !allowCopy;
    error.focus();
    window.InterviewSoundFX?.playSoftError();
  }

  function updateCounter() {
    if (!counter) return;
    const combined = composeAnswerText();
    const words = countWords(combined);
    const isEnLocale = (window.__I18N__?.getLocale?.() ?? document.documentElement?.lang) === "en";
    if (isEnLocale) {
      const charText = window.__I18N__?.t?.('workspace.characters', { count: combined.length.toLocaleString('en-US') }) || `${combined.length.toLocaleString("en-US")} / 20,000 characters`;
      counter.textContent = `${words.toLocaleString("en-US")} words · target 80–180 words (${charText})`;
    } else {
      counter.textContent = `${words.toLocaleString("vi-VN")} từ · thường 80–180 từ (${combined.length.toLocaleString("vi-VN")} / 20.000 ký tự)`;
    }
    if (counter.classList) {
      counter.classList.toggle("workspace-counter--over", combined.length > 20000);
    }
    updateCodeMeta();
  }

  function setBusy(value) {
    busy = value;
    if (!value) {
      activity?.stop();
      for (const btn of [submit, exit, next]) {
        window.InterviewActivity?.buttonBusy(btn, false);
      }
    }
    if (submit) submit.disabled = value;
    if (back) back.disabled = value;
    if (exit) exit.disabled = value || submissionUncertain;
    if (next) next.disabled = value;
    const locked = value || submissionUncertain || Boolean(page.dataset.answerId);
    if (fileInput) fileInput.disabled = locked;
    if (field) field.readOnly = locked;
    prose?.lock(locked);
    if (boldButton) boldButton.disabled = locked;
    if (hasCodeEditor()) codeField.readOnly = locked;
  }

  function submissionId(text) {
    let pending;
    try { pending = JSON.parse(storage.get(key) || "null"); } catch (_) { pending = null; }
    if (pending && pending.text === text && pending.id) return pending.id;
    const id = window.crypto && window.crypto.randomUUID
      ? window.crypto.randomUUID()
      : `subm-${Date.now()}-${Math.random().toString(16).slice(2)}`;
    storage.set(key, JSON.stringify({ id, text }));
    return id;
  }

  const hasAuthRecovery = !page.dataset.answerId && storage.get(authRecoveryKey) === "1";
  const hadServerDraft = Boolean((field && field.value) || (hasCodeEditor() && codeField.value));
  let restoredAuthDraft = false;
  restoreSplitDraft();
  if (!page.dataset.answerId && (hasAuthRecovery || !hadServerDraft)) {
    const restoredPlain = storage.get(draftKey);
    if (restoredPlain !== null && field) {
      if (hasAuthRecovery && hasCodeEditor()) {
        codeField.value = "";
        setCodingPanelOpen(codingPanel?.dataset?.codingMode === "required");
      }
      field.value = restoredPlain;
      restoreSplitDraft();
      restoredAuthDraft = hasAuthRecovery;
    }
    if (hasAuthRecovery) {
      storage.remove(authRecoveryKey);
    }
  }
  let savedText = composeAnswerText();
  if (field) {
    prose = window.mountAnswerEditor?.(field, boldButton, () => {
      showError(localeText("Tổng độ dài giải thích và mã nguồn vượt quá 20.000 ký tự."));
    });
  }
  const answerInput = prose?.editor || field;
  if (prose) lastEditorFocus = answerInput;
  boldButton?.addEventListener("click", () => {
    if (!busy && !submissionUncertain) prose?.toggleBold();
  });

  function saveDraft(text, keepInHistory = false) {
    if (page.dataset.answerId) return Promise.resolve();
    saveChain = saveChain.catch(() => {}).then(async () => {
      if (leaving || leaveDialog?.open) return;
      if (!api || typeof api.saveDraft !== "function") {
        setDraftLabelText(localeText("Script trình duyệt chưa đồng bộ. Hãy tải lại trang (Ctrl+F5)."));
        throw new Error(localeText("Phiên bản script trình duyệt đã cũ; hãy nhấn Ctrl+F5 để tải lại trang."));
      }
      setDraftLabelText(localeText("Đang lưu bản nháp…"));
      try {
        await api.saveDraft(sessionId, { question_id: questionId, question_version: questionVersion, text, ...(keepInHistory ? { keep_in_history: true } : {}) });
      } catch (err) {
        if (err && err.status === 401) preserveDraftBeforeAuthRedirect();
        throw err;
      }
      savedText = text;
      if (composeAnswerText() === text) {
        draftDirty = false;
        showServerSaveToast();
      }
      setDraftLabelText(composeAnswerText() === text ? ui("phrase.511c02e0d083", "Đã lưu bản nháp") : localeText("Đang lưu bản nháp…"));
    });
    return saveChain;
  }

  async function flushDraft(keepInHistory = false) {
    if (typeof window.clearTimeout === "function") window.clearTimeout(timer);
    try { await saveChain; } catch (_) { /* Retry latest text below. */ }
    if (!page.dataset.answerId) await saveDraft(composeAnswerText(), keepInHistory);
  }

  async function advance() {
    const session = await api.nextQuestion(sessionId, index);
    leaving = true;
    const done = session.progress.answered_count >= session.progress.total_questions || session.state === "completed" || session.state === "ended_early";
    window.location.assign(`/sessions/${encodeURIComponent(sessionId)}${done ? "/summary" : ""}`);
  }

  function scheduleDraftSave() {
    updateCounter();
    hideCtrlEnterConfirm();
    if (error) error.hidden = true;
    if (errorActions) errorActions.hidden = true;
    draftDirty = true;
    setDraftLabelText(ui("phrase.ee3f691ef4a7", "Bản nháp chưa lưu xong"));
    if (typeof window.clearTimeout === "function") window.clearTimeout(timer);
    const text = composeAnswerText();
    if (!page.dataset.answerId) {
      storage.set(draftKey, text);
    }
    if (typeof window.setTimeout === "function") {
      timer = window.setTimeout(() => saveDraft(text).catch((err) => {
        if (err && err.status === 401) return;
        setDraftLabelText(ui("phrase.97498ac061c1", "Chưa lưu được trên máy chủ · Đã giữ tạm trên trình duyệt"));
      }), 600);
    }
  }

  function handleCodeKeydown(event) {
    if (!event || !hasCodeEditor() || codeField.readOnly) return;
    lastEditorFocus = codeField;
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      if (event.isComposing || event.keyCode === 229) return;
      event._wsShortcutHandled = true;
      codeTabReleased = false;
      if (typeof event.preventDefault === "function") event.preventDefault();
      triggerCtrlEnterConfirm(codeField);
      return;
    }
    if (event.key === "Escape") {
      if (ctrlConfirmBox && !ctrlConfirmBox.hidden) {
        event._wsShortcutHandled = true;
        if (typeof event.preventDefault === "function") event.preventDefault();
        cancelCtrlEnterConfirm();
        return;
      }
      codeTabReleased = true;
      if (typeof event.preventDefault === "function") event.preventDefault();
      return;
    }
    const start = typeof codeField.selectionStart === "number" ? codeField.selectionStart : codeField.value.length;
    const end = typeof codeField.selectionEnd === "number" ? codeField.selectionEnd : start;
    const value = codeField.value;

    if (event.key === "Tab") {
      if (codeTabReleased) {
        codeTabReleased = false;
        if (event.shiftKey && field && typeof field.focus === "function") {
          if (typeof event.preventDefault === "function") event.preventDefault();
          answerInput.focus();
        }
        return;
      }
      event.preventDefault();
      const lineStart = value.lastIndexOf("\n", start - 1) + 1;
      if (event.shiftKey) {
        const selected = value.slice(lineStart, end);
        const lines = selected.split("\n");
        let removedFirst = 0;
        let totalRemoved = 0;
        const updated = lines.map((line, idx) => {
          const match = line.match(/^( {1,4}|\t)/);
          if (!match) return line;
          const len = match[0].length;
          if (idx === 0) removedFirst = len;
          totalRemoved += len;
          return line.slice(len);
        }).join("\n");
        codeField.value = value.slice(0, lineStart) + updated + value.slice(end);
        codeField.selectionStart = Math.max(lineStart, start - removedFirst);
        codeField.selectionEnd = Math.max(codeField.selectionStart, end - totalRemoved);
      } else if (start !== end && value.slice(start, end).includes("\n")) {
        const selected = value.slice(lineStart, end);
        const lines = selected.split("\n");
        const updated = lines.map((line) => `    ${line}`).join("\n");
        codeField.value = value.slice(0, lineStart) + updated + value.slice(end);
        codeField.selectionStart = start + 4;
        codeField.selectionEnd = end + lines.length * 4;
      } else {
        codeField.value = `${value.slice(0, start)}    ${value.slice(end)}`;
        codeField.selectionStart = start + 4;
        codeField.selectionEnd = start + 4;
      }
      scheduleDraftSave();
      return;
    }

    if (event.key === "Enter") {
      event.preventDefault();
      const lineStart = value.lastIndexOf("\n", start - 1) + 1;
      const currentLine = value.slice(lineStart, start);
      const indentMatch = currentLine.match(/^([ \t]*)/);
      const baseIndent = indentMatch ? indentMatch[1] : "";
      const extraIndent = codingLang.toLowerCase() === "python" && currentLine.trimEnd().endsWith(":") ? "    " : "";
      const insertion = `\n${baseIndent}${extraIndent}`;
      codeField.value = value.slice(0, start) + insertion + value.slice(end);
      const caret = start + insertion.length;
      codeField.selectionStart = caret;
      codeField.selectionEnd = caret;
      scheduleDraftSave();
      return;
    }

    if (!["Shift", "Control", "Alt", "Meta", "CapsLock"].includes(event.key)) {
      codeTabReleased = false;
    }
  }

  function triggerCtrlEnterConfirm(sourceEditor) {
    if (sourceEditor) lastEditorFocus = sourceEditor;
    if (busy || !submit || submit.hidden || !ctrlConfirmBox) return;
    if (!composeAnswerText().trim()) {
      showError(localeText("Vui lòng nhập câu trả lời hoặc mã nguồn trước khi gửi."));
      restoreEditorFocus();
      return;
    }
    if (!ctrlConfirmBox.hidden) {
      hideCtrlEnterConfirm();
      void submitCurrentAnswer();
      return;
    }
    ctrlConfirmBox.hidden = false;
    if (ctrlConfirmSubmit && typeof ctrlConfirmSubmit.focus === "function") {
      ctrlConfirmSubmit.focus();
    }
  }

  function handleConfirmBoxKeydown(event) {
    if (!event || event._wsShortcutHandled) return;
    if (!ctrlConfirmBox || ctrlConfirmBox.hidden) return;
    if (event.isComposing || event.keyCode === 229) return;
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event._wsShortcutHandled = true;
      if (typeof event.preventDefault === "function") event.preventDefault();
      hideCtrlEnterConfirm();
      void submitCurrentAnswer();
    } else if (event.key === "Escape") {
      event._wsShortcutHandled = true;
      if (typeof event.preventDefault === "function") event.preventDefault();
      cancelCtrlEnterConfirm();
    }
  }

  if (field) {
    if (typeof field.addEventListener === "function") {
      answerInput.addEventListener("focus", () => { lastEditorFocus = answerInput; });
    }
    field.addEventListener("input", () => {
      lastEditorFocus = answerInput;
      if (!field.readOnly) {
        storage.set(draftKey, field.value);
      }
      scheduleDraftSave();
    });
    if (typeof field.addEventListener === "function") {
      answerInput.addEventListener("keydown", (event) => {
        if (!event) return;
        lastEditorFocus = answerInput;
        if (event.isComposing || event.keyCode === 229) return;
        if (prose && !field.readOnly && !event.altKey && !event.shiftKey &&
            (event.ctrlKey || event.metaKey) && event.key?.toLowerCase() === "b") {
          event.preventDefault();
          if (!event.repeat) prose.toggleBold();
          return;
        }
        if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
          event._wsShortcutHandled = true;
          if (typeof event.preventDefault === "function") event.preventDefault();
          triggerCtrlEnterConfirm(answerInput);
        } else if (event.key === "Escape" && ctrlConfirmBox && !ctrlConfirmBox.hidden) {
          event._wsShortcutHandled = true;
          if (typeof event.preventDefault === "function") event.preventDefault();
          cancelCtrlEnterConfirm();
        }
      });
    }
  }

  for (const confirmNode of [ctrlConfirmBox, ctrlConfirmSubmit, ctrlConfirmCancel]) {
    if (confirmNode && typeof confirmNode.addEventListener === "function") {
      confirmNode.addEventListener("keydown", handleConfirmBoxKeydown);
    }
  }
  if (typeof document !== "undefined" && document && typeof document.addEventListener === "function") {
    document.addEventListener("keydown", handleConfirmBoxKeydown);
  }

  if (ctrlConfirmCancel && typeof ctrlConfirmCancel.addEventListener === "function") {
    ctrlConfirmCancel.addEventListener("click", () => {
      cancelCtrlEnterConfirm();
    });
  }
  if (ctrlConfirmSubmit && typeof ctrlConfirmSubmit.addEventListener === "function") {
    ctrlConfirmSubmit.addEventListener("click", () => {
      hideCtrlEnterConfirm();
      void submitCurrentAnswer();
    });
  }

  if (insertOutlineBtn && typeof insertOutlineBtn.addEventListener === "function") {
    insertOutlineBtn.addEventListener("click", () => {
      if (!field || field.readOnly) return;
      const current = field.value || "";
      const start = typeof field.selectionStart === "number" ? field.selectionStart : current.length;
      const end = typeof field.selectionEnd === "number" ? field.selectionEnd : current.length;
      const prefix = start > 0 && !current.slice(0, start).endsWith("\n") ? "\n\n" : "";
      const isEnLocale = (window.__I18N__?.getLocale?.() ?? document.documentElement?.lang) === "en";
      if (prose) {
        prose.insert((current.trim() ? "\n\n" : "") + (isEnLocale ? OUTLINE_TEMPLATE_EN : OUTLINE_TEMPLATE_VI));
        return;
      }
      const insertion = `${prefix}${isEnLocale ? OUTLINE_TEMPLATE_EN : OUTLINE_TEMPLATE_VI}`;
      field.value = `${current.slice(0, start)}${insertion}${current.slice(end)}`;
      if (typeof field.focus === "function") field.focus();
      scheduleDraftSave();
    });
  }

  if (insertCodeFenceBtn && typeof insertCodeFenceBtn.addEventListener === "function") {
    insertCodeFenceBtn.addEventListener("click", () => {
      if (codingBody) {
        setCodingPanelOpen(true);
        if (hasCodeEditor() && typeof codeField.focus === "function") codeField.focus();
      } else if (field && !field.readOnly) {
        const current = field.value || "";
        const snippet = `${current.trim() ? "\n\n" : ""}\`\`\`${codingLang}\n\n\`\`\``;
        if (prose) {
          prose.insert(snippet);
          return;
        }
        field.value = `${current}${snippet}`;
        if (typeof field.focus === "function") field.focus();
        scheduleDraftSave();
      }
    });
  }

  if (copyDraftBtn && typeof copyDraftBtn.addEventListener === "function") {
    copyDraftBtn.addEventListener("click", async () => {
      const fullDraft = composeAnswerText();
      try {
        if (typeof navigator !== "undefined" && navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
          await navigator.clipboard.writeText(fullDraft);
        }
        if (copyDraftLabel) copyDraftLabel.textContent = "Đã sao chép bản nháp";
        copyDraftBtn.classList.remove("ux-copy-pop");
        void copyDraftBtn.offsetWidth;
        copyDraftBtn.classList.add("ux-copy-pop");
        if (typeof window.setTimeout === "function") {
          window.setTimeout(() => copyDraftBtn.classList.remove("ux-copy-pop"), 350);
        }
      } catch (_err) {
        if (copyDraftLabel) copyDraftLabel.textContent = "Hãy bôi đen ô trả lời để sao chép";
      }
    });
  }

  if (hasCodeEditor()) {
    codeField.addEventListener("input", () => {
      lastEditorFocus = codeField;
      scheduleDraftSave();
    });
    codeField.addEventListener("keydown", handleCodeKeydown);
    codeField.addEventListener("focus", () => {
      lastEditorFocus = codeField;
      codeTabReleased = false;
    });
    codeField.addEventListener("blur", () => { codeTabReleased = false; });
  }
  if (fileInput && fileStatus && hasCodeEditor()) {
    const sourceImportWrap = document.querySelector("#source-import");
    if (sourceImportWrap) sourceImportWrap.hidden = false;
    let selection = 0;
    fileInput.addEventListener("change", async () => {
      const file = fileInput.files[0];
      fileInput.value = "";
      if (!file || codeField.readOnly) return;
      const current = ++selection;
      readingSource = true;
      fileStatus.hidden = false;
      fileStatus.textContent = "Đang đọc tệp…";
      try {
        if (!/\.(py|java|js|ts|go|rs|c|cpp|cs|kt|rb|php|swift|sql|sh|txt)$/i.test(file.name)) {
          throw new Error("Hãy chọn tệp mã nguồn hoặc .txt được hỗ trợ.");
        }
        if (file.size > 80_000) throw new Error("Tệp vượt giới hạn 80 KB.");
        const imported = new TextDecoder("utf-8", { fatal: true })
          .decode(await file.arrayBuffer()).replace(/\r\n?/g, "\n");
        if (selection !== current || codeField.readOnly) return;
        if (!imported.trim() || /[\x00-\x08\x0B\x0C\x0E-\x1F]/.test(imported)) {
          throw new Error("Tệp rỗng hoặc chứa dữ liệu không phải văn bản.");
        }
        const previous = codeField.value;
        codeField.value = previous.trim() ? `${previous}\n\n${imported}` : imported;
        if (composeAnswerText().length > 20_000) {
          codeField.value = previous;
          throw new Error("Tổng độ dài bài trả lời và mã vượt 20.000 ký tự.");
        }
        scheduleDraftSave();
        fileStatus.textContent = `Đã thêm mã từ ${file.name}.`;
        codeField.focus();
      } catch (err) {
        if (selection !== current || codeField.readOnly) return;
        fileStatus.textContent = err instanceof TypeError
          ? "Không đọc được tệp. Hãy lưu tệp dưới dạng UTF-8 và thử lại."
          : (err.message || "Không đọc được tệp.");
      } finally {
        if (selection === current) readingSource = false;
      }
    });
  }
  if (toggleCodeBtn && codingBody) {
    toggleCodeBtn.addEventListener("click", () => {
      const opening = Boolean(codingBody.hidden);
      setCodingPanelOpen(opening);
      if (opening && hasCodeEditor() && typeof codeField.focus === "function") {
        codeField.focus();
      }
    });
  }
  if (starterCodeBtn && starterCode && hasCodeEditor()) {
    starterCodeBtn.addEventListener("click", () => {
      if (codeField.readOnly) return;
      setCodingPanelOpen(true);
      const current = codeField.value;
      codeField.value = current.trim() ? `${current.replace(/\s+$/, "")}\n\n${starterCode}` : starterCode;
      if (typeof codeField.focus === "function") codeField.focus();
      scheduleDraftSave();
    });
  }
  if (clearCodeBtn && hasCodeEditor()) {
    clearCodeBtn.addEventListener("click", () => {
      if (codeField.readOnly) return;
      codeField.value = "";
      scheduleDraftSave();
    });
  }

  if (typeof window.addEventListener === "function") {
    window.addEventListener("beforeunload", (event) => {
      if (!leaving && !page.dataset.answerId && (busy || draftDirty || composeAnswerText() !== savedText)) {
        event.preventDefault(); event.returnValue = "";
      }
    });
  }

  if (back && leaveDialog && typeof leaveDialog.showModal === "function") {
    back.addEventListener("click", () => {
      if (busy || leaveDialog.open) return;
      if (typeof window.clearTimeout === "function") window.clearTimeout(timer);
      leaveDialog.showModal();
    });
    const stay = () => leaveDialog.close();
    document.querySelector("#workspace-leave-stay")?.addEventListener("click", stay);
    document.querySelector("#workspace-leave-close")?.addEventListener("click", stay);
    leaveDialog.addEventListener("close", () => {
      if (leaving) return;
      if (!page.dataset.answerId && (draftDirty || composeAnswerText() !== savedText)) scheduleDraftSave();
      back.focus({ preventScroll: true });
    });
    document.querySelector("#workspace-leave-confirm")?.addEventListener("click", () => {
      if (busy || leaving) return;
      leaving = true;
      if (typeof window.clearTimeout === "function") window.clearTimeout(timer);
      if (!page.dataset.answerId) {
        storage.remove(draftKey);
        storage.remove(structuredDraftKey);
      }
      leaveDialog.close();
      window.location.assign("/interview");
    });
  }

  // S6: Early End Session Dialog
  if (openEndBtn && endDialog && typeof endDialog.showModal === "function") {
    const endErr = document.querySelector("#workspace-end-error");
    const endConfirmBtn = document.querySelector("#workspace-end-confirm");
    openEndBtn.addEventListener("click", () => {
      if (moreMenu) moreMenu.open = false;
      if (busy || endDialog.open) return;
      if (endErr) endErr.hidden = true;
      endDialog.showModal();
    });
    const closeEnd = () => endDialog.close();
    document.querySelector("#workspace-end-cancel")?.addEventListener("click", closeEnd);
    document.querySelector("#workspace-end-close")?.addEventListener("click", closeEnd);
    endConfirmBtn?.addEventListener("click", async () => {
      if (busy || !api || typeof api.endSession !== "function") return;
      setBusy(true);
      if (endConfirmBtn) endConfirmBtn.disabled = true;
      if (endErr) endErr.hidden = true;
      try {
        await api.endSession(sessionId, "student_requested");
        leaving = true;
        endDialog.close();
        window.location.assign(`/sessions/${encodeURIComponent(sessionId)}/summary`);
      } catch (err) {
        if (endErr) {
          endErr.textContent = err.message || "Chưa thể kết thúc sớm phiên. Hãy thử lại.";
          endErr.hidden = false;
        }
        if (endConfirmBtn) endConfirmBtn.disabled = false;
      } finally {
        setBusy(false);
      }
    });
  }

  if (exit) {
    exit.addEventListener("click", async (event) => {
      event.preventDefault();
      if (busy) return;
      if (readingSource) {
        showError("Hãy đợi đọc xong tệp trước khi lưu.");
        return;
      }
      setBusy(true);
      if (error) error.hidden = true;
      window.InterviewActivity?.buttonBusy(exit, true);
      activity?.start({ kind: "saving", title: localeText("Đang lưu bản nháp"), description: localeText("Lưu nội dung hiện tại lên máy chủ để bạn có thể tiếp tục sau.") });
      try { await flushDraft(true); leaving = true; window.location.assign("/"); }
      catch (err) {
        if (err && err.status === 401) {
          preserveDraftBeforeAuthRedirect();
          return;
        }
        showError(`${err.message || ui("phrase.35cb9048f41f", "Chưa lưu được bản nháp.")} ${localeText("Nội dung vẫn ở ô trả lời; hãy thử lại.")}`, { allowCopy: true });
      }
      finally { setBusy(false); }
    });
  }

  if (next) {
    next.addEventListener("click", async (event) => {
      event.preventDefault();
      if (busy) return;
      setBusy(true);
      if (error) error.hidden = true;
      window.InterviewActivity?.buttonBusy(next, true);
      activity?.start({ kind: "loading", title: ui("phrase.b42ba406b575", "Đang chuyển câu hỏi"), description: ui("phrase.5ca988899b9d", "Chuẩn bị câu hỏi tiếp theo trong phiên.") });
      try { await advance(); }
      catch (err) { showError(`${err.message || ui("phrase.9426f16a08c9", "Chưa thể chuyển câu.")} Bài đã gửi vẫn được giữ.`); }
      finally { setBusy(false); }
    });
  }

  async function submitCurrentAnswer() {
    if (busy || !submit) return;
    if (readingSource) {
      showError("Hãy đợi đọc xong tệp trước khi nộp.");
      return;
    }
    hideCtrlEnterConfirm();
    const text = composeAnswerText();
    if (!text.trim()) {
      showError(localeText("Vui lòng nhập câu trả lời hoặc mã nguồn trước khi gửi."));
      answerInput?.focus();
      return;
    }
    if (text.length > 20000) {
      showError(localeText("Tổng độ dài giải thích và mã nguồn vượt quá 20.000 ký tự."));
      answerInput?.focus();
      return;
    }
    setBusy(true);
    window.InterviewSoundFX?.playSend();
    if (error) error.hidden = true;
    if (errorActions) errorActions.hidden = true;
    window.InterviewActivity?.buttonBusy(submit, true);
    if (status) {
      status.hidden = false;
      status.textContent = ui("phrase.5c41061c84b2", "Đang lưu câu trả lời…");
    }
    activity?.start({ kind: "saving", title: ui("phrase.e8c90b7cf39c", "Đang lưu câu trả lời của bạn"), description: ui("phrase.40377550ee47", "Bản nháp đã lưu. Chờ máy chủ xác nhận trước khi chuyển sang bước tiếp theo.") });
    let submissionSent = false;
    try {
      await flushDraft();
      submissionSent = true;
      await api.submitAnswer(sessionId, { question_id: questionId, question_version: questionVersion, client_submission_id: submissionId(text), text });
      page.dataset.answerId = "saved";
      storage.remove(draftKey);
      storage.remove(structuredDraftKey);
      storage.remove(key);
      if (field) field.readOnly = true;
      if (hasCodeEditor()) codeField.readOnly = true;
      submit.hidden = true;
      await advance();
    } catch (err) {
      if (err && err.status === 401) {
        preserveDraftBeforeAuthRedirect();
        return;
      }
      showError(`${err.message || ui("phrase.6e7de9e0b2bc", "Chưa thể lưu hoặc chuyển câu.")} ${localeText("Nội dung vẫn được giữ; hãy thử lại hoặc sao chép bản nháp.")}`, { allowCopy: true });
      if (submissionSent) {
        submissionUncertain = true;
        submit.hidden = true;
        if (status) {
          status.textContent = ui("phrase.bc4653e72114", "Tải lại trang để kiểm tra bài đã gửi và tiếp tục. Bản nháp đã được lưu trước khi gửi.");
          const reload = document.createElement("button");
          reload.type = "button";
          reload.className = "btn btn--secondary";
          reload.textContent = ui("phrase.0fb0f1f1bb1e", "Tải lại phiên");
          reload.addEventListener("click", () => { leaving = true; window.location.reload(); });
          status.insertAdjacentElement("afterend", reload);
        }
      } else if (status) {
        status.textContent = ui("phrase.d16b8cdd9a98", "Chưa gửi được câu trả lời. Hãy thử lại.");
      }
    } finally { setBusy(false); }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    await submitCurrentAnswer();
  });

  updateCounter();
  if (restoredAuthDraft) {
    scheduleDraftSave();
  }
})();
