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
  const codeGutter = document.querySelector("#answer-code-gutter");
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
  const back = document.querySelector("#workspace-back");
  const leaveDialog = document.querySelector("#workspace-leave-dialog");
  const leaveConfirm = document.querySelector("#workspace-leave-confirm");
  const leaveDiscard = document.querySelector("#workspace-leave-discard");
  const leaveStay = document.querySelector("#workspace-leave-stay");
  const leaveClose = document.querySelector("#workspace-leave-close");
  const endDialog = document.querySelector("#workspace-end-dialog");
  const openEndBtn = document.querySelector("#open-end-session-dialog");
  const moreMenu = document.querySelector("#workspace-more-menu");
  const ctrlConfirmBox = document.querySelector("#ctrl-enter-confirm");
  const ctrlConfirmSubmit = document.querySelector("#ctrl-enter-submit");
  const ctrlConfirmCancel = document.querySelector("#ctrl-enter-cancel");
  const errorActions = document.querySelector("#workspace-error-actions");
  const retrySaveDraftBtn = document.querySelector("#retry-save-draft-btn");
  const copyDraftBtn = document.querySelector("#copy-draft-btn");
  const copyDraftLabel = document.querySelector("#copy-draft-label");
  const next = document.querySelector("#continue-saved");
  const reload = document.querySelector("#reload-session");
  const status = document.querySelector("#workspace-status");
  const error = document.querySelector("#workspace-error");
  const saveToast = document.querySelector("#server-save-toast");
  const saveToastText = document.querySelector("#server-save-toast-text");
  const draftLabel = document.querySelector("#draft-label");
  const counter = document.querySelector("#answer-counter");
  const activity = window.InterviewActivity?.mount("workspace-activity", status);
  let toastTimer = null;

  function setDraftLabel(message) {
    if (draftLabel && draftLabel.textContent !== message) draftLabel.textContent = message;
  }

  function setStatus(message = "") {
    if (!status) return;
    status.hidden = !message;
    status.textContent = message;
  }

  function hideSaveToast() {
    if (saveToast) saveToast.hidden = true;
    window.clearTimeout?.(toastTimer);
  }

  function showServerSaveToast() {
    if (!saveToast || !saveToastText) return;
    const message = ui("phrase.511c02e0d083", "Đã lưu bản nháp");
    saveToastText.textContent = message;
    saveToast.hidden = false;
    if (typeof window.clearTimeout === "function") window.clearTimeout(toastTimer);
    if (typeof window.setTimeout === "function") {
      toastTimer = window.setTimeout(hideSaveToast, 4000);
    }
  }

  const key = `submission:${sessionId}:${questionId}`;
  const draftKey = `draft:${sessionId}:${questionId}`;
  const authRecoveryKey = `draft:auth_recovery:${sessionId}:${questionId}`;
  const structuredDraftKey = `draft:v2:${sessionId}:${questionId}:v${questionVersion}`;
  const draftBaseKey = `draft:base:${sessionId}:${questionId}:v${questionVersion}`;
  const codingLang = codingPanel?.dataset?.codingLang || insertCodeFenceBtn?.dataset?.codingLang || "python";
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
  let draftRevision = 0;
  let draftDirty = false;
  let submissionUncertain = false;
  let busy = false;
  let readingSource = false;
  let prose = null;
  let leaving = false;
  let codeTabReleased = false;
  let lastEditorFocus = field || ( codeField && typeof codeField.value === "string" ? codeField : null );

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
    hideSaveToast();
    const message = ui("workspace.sign_in_again", "Đang chuyển tới trang đăng nhập…");
    if (!page.dataset.answerId) setDraftLabel(message);
    setStatus(message);
  }

  if (api && typeof api.onAuthRequired === "function") {
    api.onAuthRequired(() => {
      preserveDraftBeforeAuthRedirect();
    });
  }

  window.__I18N__?.registerGuard(async () => {
    if (busy || submissionUncertain || leaving || leaveDialog?.open) return false;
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
      const toggleText = document.querySelector("#coding-box-toggle-text") || toggleCodeBtn;
      const key = open ? "workspace.close_editor" : "workspace.open_editor";
      toggleText.textContent = ui(key, open ? "Thu gọn" : "Mở");
      if (toggleText.dataset) toggleText.dataset.i18n = key;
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

  let renderedCodeLineCount = 0;

  function syncCodeLineNumbers() {
    if (!codeGutter || !hasCodeEditor()) return;
    const raw = codeField.value || "";
    const count = Math.max(1, raw ? raw.split(/\r?\n/).length : 1);
    if (count !== renderedCodeLineCount) {
      renderedCodeLineCount = count;
      if (typeof document.createDocumentFragment === "function" && typeof codeGutter.replaceChildren === "function") {
        const frag = document.createDocumentFragment();
        for (let i = 1; i <= count; i += 1) {
          const lineEl = document.createElement("span");
          lineEl.textContent = String(i);
          frag.append(lineEl);
        }
        codeGutter.replaceChildren(frag);
      } else {
        codeGutter.textContent = Array.from({ length: count }, (_, idx) => String(idx + 1)).join("\n");
      }
    }
    if (typeof codeField.scrollTop === "number") {
      codeGutter.scrollTop = codeField.scrollTop;
    }
  }

  function updateCodeMeta() {
    if (!hasCodeEditor()) return;
    syncCodeLineNumbers();
    window.WorkspaceCode?.refresh();
    if (!codeLineCount) return;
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

  function clearFeedback() {
    if (error) error.hidden = true;
    if (errorActions) errorActions.hidden = true;
    if (copyDraftLabel) copyDraftLabel.textContent = ui("v2.phrase.910965888e51", "Sao chép bản nháp");
    setStatus();
    hideSaveToast();
  }

  function showError(message, { allowCopy = false, retryDraft = false, moveFocus = true } = {}) {
    if (!error) return;
    error.textContent = message;
    error.hidden = false;
    if (errorActions) errorActions.hidden = !(allowCopy || retryDraft);
    if (retrySaveDraftBtn) retrySaveDraftBtn.hidden = !retryDraft;
    if (moveFocus) {
      error.focus();
      error.parentElement?.scrollIntoView({ block: "nearest" });
      window.InterviewSoundFX?.playSoftError();
    }
  }

  function updateCounter() {
    updateCodeMeta();
    if (!counter) return;
    const combined = composeAnswerText();
    const words = countWords(combined);
    const isEnLocale = (window.__I18N__?.getLocale?.() ?? document.documentElement?.lang) === "en";
    const locale = isEnLocale ? "en-US" : "vi-VN";
    const wordCount = words.toLocaleString(locale);
    const wordUnit = isEnLocale ? (words === 1 ? "word" : "words") : "từ";
    const charCount = combined.length.toLocaleString(locale);
    const charLimit = (20000).toLocaleString(locale);
    const charUnit = isEnLocale ? "characters" : "ký tự";
    counter.textContent = combined.length >= 18000
      ? `${charCount} / ${charLimit} ${charUnit}`
      : `${wordCount} ${wordUnit}`;
    counter.hidden = !combined.length;
    if (counter.classList) {
      counter.classList.toggle("workspace-counter--over", combined.length > 20000);
    }
  }

  function setBusy(value) {
    busy = value;
    if (!value) {
      activity?.stop();
      for (const btn of [submit, leaveConfirm, leaveDiscard, next]) {
        window.InterviewActivity?.buttonBusy(btn, false);
      }
    }
    if (submit) submit.disabled = value || submissionUncertain || Boolean(page.dataset.answerId);
    if (back) back.disabled = value || submissionUncertain;
    if (leaveConfirm) leaveConfirm.disabled = value || submissionUncertain;
    if (leaveDiscard) leaveDiscard.disabled = value || submissionUncertain;
    if (leaveStay) leaveStay.disabled = value;
    if (leaveClose) leaveClose.disabled = value;
    if (next) next.disabled = value;
    const locked = value || submissionUncertain || Boolean(page.dataset.answerId);
    if (fileInput) fileInput.disabled = locked;
    if (field) field.readOnly = locked;
    prose?.lock(locked);
    for (const control of [boldButton, insertOutlineBtn, insertCodeFenceBtn, starterCodeBtn, clearCodeBtn]) {
      if (control) control.disabled = locked;
    }
    if (openEndBtn) openEndBtn.disabled = value || submissionUncertain;
    if (hasCodeEditor()) codeField.readOnly = locked;
  }

  let pendingSubmission;
  try { pendingSubmission = JSON.parse(storage.get(key) || "null"); } catch (_) { pendingSubmission = null; }

  function submissionId(text) {
    if (pendingSubmission?.text === text && pendingSubmission.id) return pendingSubmission.id;
    const id = window.crypto && window.crypto.randomUUID
      ? window.crypto.randomUUID()
      : `subm-${Date.now()}-${Math.random().toString(16).slice(2)}`;
    pendingSubmission = { id, text };
    storage.set(key, JSON.stringify(pendingSubmission));
    return id;
  }

  const hasAuthRecovery = !page.dataset.answerId && storage.get(authRecoveryKey) === "1";
  const hadServerDraft = Boolean((field && field.value) || (hasCodeEditor() && codeField.value));
  restoreSplitDraft();
  let savedText = composeAnswerText();
  let restoredLocalDraft = false;
  // Recover unacknowledged edits only over their own server baseline.
  const matchesBase = storage.get(draftBaseKey) === savedText;
  if (!page.dataset.answerId && (hasAuthRecovery || !hadServerDraft || matchesBase)) {
    const restoredPlain = storage.get(draftKey);
    if (restoredPlain !== null && field) {
      if (hasCodeEditor()) {
        codeField.value = "";
        setCodingPanelOpen(codingPanel?.dataset?.codingMode === "required");
      }
      field.value = restoredPlain;
      restoreSplitDraft();
      restoredLocalDraft = hasAuthRecovery || composeAnswerText() !== savedText;
    }
    if (hasAuthRecovery) {
      storage.remove(authRecoveryKey);
    }
  }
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

  function currentElapsedSeconds() {
    const val = window.InterviewWorkspaceTimer?.getElapsedSeconds?.();
    return Number.isFinite(val) && val >= 0 ? Math.floor(val) : null;
  }

  function saveDraft(text, keepInHistory = false, announce = false) {
    if (page.dataset.answerId || submissionUncertain || leaving) return Promise.resolve();
    const revision = draftRevision;
    const current = () => revision === draftRevision && !leaving && !page.dataset.answerId && !submissionUncertain;
    setDraftLabel(ui("phrase.a0302a4de709", "Đang lưu bản nháp…"));
    saveChain = saveChain.catch(() => {}).then(async () => {
      if (!current() || (leaveDialog?.open && !keepInHistory)) return;
      const elapsedSeconds = currentElapsedSeconds();
      try {
        if (typeof api?.saveDraft !== "function") {
          throw new Error(localeText("Phiên bản script trình duyệt đã cũ; hãy nhấn Ctrl+F5 để tải lại trang."));
        }
        await api.saveDraft(sessionId, {
          question_id: questionId,
          question_version: questionVersion,
          text,
          ...(keepInHistory ? { keep_in_history: true } : {}),
          ...(elapsedSeconds !== null ? { elapsed_seconds: elapsedSeconds } : {}),
        });
        if (elapsedSeconds !== null) window.InterviewWorkspaceTimer?.markSynced?.(elapsedSeconds);
      } catch (err) {
        if (err && err.status === 401) preserveDraftBeforeAuthRedirect();
        if (current() && composeAnswerText() === text) {
          setDraftLabel(ui("workspace.draft_failed", "Chưa lưu được bản nháp"));
          if (announce && !busy && !leaveDialog?.open) {
            showDraftFailure(err, false);
          }
        }
        throw err;
      }
      savedText = text;
      if (!current() || composeAnswerText() !== text) {
        if (draftDirty && !leaving) storage.set(draftBaseKey, savedText);
        return;
      }
      storage.remove(draftBaseKey);
      draftDirty = false;
      setDraftLabel(text.trim() ? ui("phrase.511c02e0d083", "Đã lưu bản nháp") : ui("workspace.draft_ready", "Tự lưu khi nhập"));
      if (announce && text.trim() && !busy && !leaveDialog?.open) showServerSaveToast();
    });
    return saveChain;
  }

  async function flushDraft(keepInHistory = false) {
    if (typeof window.clearTimeout === "function") window.clearTimeout(timer);
    // The queued flush owns feedback even if the previous save has identical text.
    draftRevision++;
    hideSaveToast();
    if (!page.dataset.answerId) await saveDraft(composeAnswerText(), keepInHistory);
  }

  function showDraftFailure(err, moveFocus = true) {
    const reason = err.message || ui("phrase.35cb9048f41f", "Chưa lưu được bản nháp.");
    const recovery = ui("workspace.autosave_failed", "Câu trả lời vẫn ở trong ô soạn thảo. Hãy thử lưu lại hoặc sao chép câu trả lời.");
    showError(`${reason} ${recovery}`, { retryDraft: true, moveFocus });
  }

  function autosave(text) {
    // saveDraft handles feedback for the current revision. Explicit flushes propagate failures.
    return saveDraft(text, false, true).catch(() => {});
  }

  async function advance() {
    const elapsedSeconds = currentElapsedSeconds();
    const session = await api.nextQuestion(sessionId, index, elapsedSeconds);
    if (elapsedSeconds !== null) window.InterviewWorkspaceTimer?.markSynced?.(elapsedSeconds);
    window.InterviewWorkspaceTimer?.stop?.();
    leaving = true;
    const done = session.progress.answered_count >= session.progress.total_questions || session.state === "completed" || session.state === "ended_early";
    window.location.assign(`/sessions/${encodeURIComponent(sessionId)}${done ? "/summary" : ""}`);
  }

  function scheduleDraftSave(restored = false) {
    if (busy || leaving || submissionUncertain || page.dataset.answerId) return;
    updateCounter();
    hideCtrlEnterConfirm();
    clearFeedback();
    draftRevision++;
    draftDirty = true;
    setDraftLabel(restored ? ui("workspace.draft_local", "Nháp trên trình duyệt") : ui("phrase.ee3f691ef4a7", "Bản nháp chưa lưu xong"));
    if (typeof window.clearTimeout === "function") window.clearTimeout(timer);
    const text = composeAnswerText();
    if (storage.set(draftKey, text) && storage.get(draftBaseKey) !== savedText) {
      storage.set(draftBaseKey, savedText);
    }
    if (typeof window.setTimeout === "function") {
      timer = window.setTimeout(() => autosave(text), 600);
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
    if (event.key === "Escape" && moreMenu?.open) {
      moreMenu.open = false;
      moreMenu.querySelector?.("summary")?.focus?.();
      return;
    }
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
      if (!field || field.readOnly) return;
      const current = field.value || "";
      const snippet = `${current.trim() ? "\n\n" : ""}\`\`\`${codingLang}\n\n\`\`\``;
      if (prose) {
        prose.insert(snippet);
        return;
      }
      field.value = `${current}${snippet}`;
      if (typeof field.focus === "function") field.focus();
      scheduleDraftSave();
    });
  }

  if (retrySaveDraftBtn && typeof retrySaveDraftBtn.addEventListener === "function") {
    retrySaveDraftBtn.addEventListener("click", async () => {
      if (busy || leaving || submissionUncertain || page.dataset.answerId || retrySaveDraftBtn.disabled || retrySaveDraftBtn.hidden) return;
      window.clearTimeout?.(timer);
      retrySaveDraftBtn.disabled = true;
      clearFeedback();
      restoreEditorFocus();
      try {
        await autosave(composeAnswerText());
      } finally {
        retrySaveDraftBtn.disabled = false;
      }
    });
  }

  if (moreMenu && typeof document !== "undefined" && typeof document.addEventListener === "function") {
    document.addEventListener("click", (event) => {
      if (moreMenu.open && typeof moreMenu.contains === "function" && !moreMenu.contains(event.target)) {
        moreMenu.open = false;
      }
    });
  }

  if (copyDraftBtn && typeof copyDraftBtn.addEventListener === "function") {
    copyDraftBtn.addEventListener("click", async () => {
      const fullDraft = composeAnswerText();
      try {
        await navigator.clipboard.writeText(fullDraft);
        if (copyDraftLabel) copyDraftLabel.textContent = ui("workspace.draft_copied", "Đã sao chép bản nháp");
        copyDraftBtn.classList?.remove("ux-copy-pop");
        void copyDraftBtn.offsetWidth;
        copyDraftBtn.classList?.add("ux-copy-pop");
        if (typeof window.setTimeout === "function") {
          window.setTimeout(() => copyDraftBtn.classList?.remove("ux-copy-pop"), 350);
        }
      } catch (_err) {
        if (copyDraftLabel) copyDraftLabel.textContent = ui("workspace.copy_failed", "Hãy chọn và sao chép câu trả lời theo cách thủ công");
      }
    });
  }

  if (hasCodeEditor()) {
    codeField.addEventListener("input", () => {
      lastEditorFocus = codeField;
      scheduleDraftSave();
    });
    codeField.addEventListener("scroll", () => {
      if (codeGutter) codeGutter.scrollTop = codeField.scrollTop;
      window.WorkspaceCode?.syncScroll();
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

  if (back) {
    back.addEventListener("click", (event) => {
      event.preventDefault();
      if (busy || leaving || submissionUncertain || leaveDialog?.open) return;
      if (typeof leaveDialog?.showModal !== "function") { void saveAndLeave(); return; }
      if (typeof window.clearTimeout === "function") window.clearTimeout(timer);
      leaveDialog.returnValue = "";
      leaveDialog.showModal();
    });
  }
  if (leaveDialog && typeof leaveDialog.showModal === "function") {
    back?.setAttribute?.("aria-haspopup", "dialog");
    back?.setAttribute?.("aria-controls", "workspace-leave-dialog");
    const stay = () => leaveDialog.close();
    leaveStay?.addEventListener("click", stay);
    leaveClose?.addEventListener("click", stay);
    leaveDialog.addEventListener("cancel", (event) => { if (busy) event.preventDefault(); });
    leaveDialog.addEventListener("close", () => {
      if (busy || leaving || leaveDialog.returnValue === "save-failed") return;
      if (!page.dataset.answerId && (draftDirty || composeAnswerText() !== savedText)) scheduleDraftSave();
      back?.focus({ preventScroll: true });
    });
    leaveConfirm?.addEventListener("click", saveAndLeave);
    leaveDiscard?.addEventListener("click", discardAndLeave);
  }

  // S6: Early End Session Dialog
  if (openEndBtn && endDialog && typeof endDialog.showModal === "function") {
    const endErr = document.querySelector("#workspace-end-error");
    const endConfirmBtn = document.querySelector("#workspace-end-confirm");
    openEndBtn.addEventListener("click", () => {
      if (moreMenu) moreMenu.open = false;
      if (busy || leaving || submissionUncertain || endDialog.open) return;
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
        const elapsedSeconds = currentElapsedSeconds();
        await api.endSession(sessionId, "student_requested", elapsedSeconds);
        if (elapsedSeconds !== null) window.InterviewWorkspaceTimer?.markSynced?.(elapsedSeconds);
        window.InterviewWorkspaceTimer?.stop?.();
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

  async function saveAndLeave() {
    if (busy || leaving || submissionUncertain) return;
    if (readingSource) {
      if (leaveDialog?.open) leaveDialog.close("save-failed");
      showError(ui("workspace.wait_file", "Hãy đợi đọc xong tệp trước khi tiếp tục."));
      return;
    }
    setBusy(true);
    clearFeedback();
    window.InterviewActivity?.buttonBusy(leaveConfirm, true);
    try {
      await flushDraft(true);
      await window.InterviewWorkspaceTimer?.flush?.(false);
      if (leaving) return;
      window.InterviewWorkspaceTimer?.stop?.();
      leaving = true;
      window.location.assign("/interview");
    } catch (err) {
      if (err?.status === 401) {
        if (leaveDialog?.open) leaveDialog.close();
        preserveDraftBeforeAuthRedirect();
        return;
      }
      if (leaveDialog?.open) leaveDialog.close("save-failed");
      showDraftFailure(err);
    } finally {
      setBusy(false);
    }
  }

  async function discardAndLeave() {
    if (busy || leaving || submissionUncertain) return;
    setBusy(true);
    clearFeedback();
    window.clearTimeout(timer);
    draftRevision++;
    window.InterviewActivity?.buttonBusy(leaveDiscard, true);
    try {
      // An in-flight autosave must finish before deletion; queued older saves
      // become stale through draftRevision and cannot recreate the draft.
      await saveChain.catch(() => {});
      if (!page.dataset.answerId) {
        await api.discardDraft(sessionId, { question_id: questionId, question_version: questionVersion });
      }
      window.InterviewWorkspaceTimer?.stop?.();
      leaving = true;
      for (const cacheKey of [draftKey, structuredDraftKey, draftBaseKey, authRecoveryKey, key]) storage.remove(cacheKey);
      window.location.assign("/interview");
    } catch (err) {
      if (leaveDialog?.open) leaveDialog.close("save-failed");
      // Keep the editor intact and do not silently turn a failed discard into a save.
      showError(err.message || ui("workspace.discard_failed", "Chưa thể bỏ bản nháp. Hãy thử lại."));
    } finally {
      setBusy(false);
    }
  }

  async function continueSaved() {
    clearFeedback();
    const title = ui("phrase.9c72d98467a7", "Đang chuyển bước");
    setStatus(title);
    activity?.start({ kind: "loading", title, description: ui("workspace.answer_submitted", "Đã nộp bài") });
    try {
      await advance();
    } catch (err) {
      if (err.status === 401) return preserveDraftBeforeAuthRedirect();
      setStatus();
      if (next) next.hidden = false;
      showError(ui("workspace.advance_failed", "Đã nộp bài nhưng chưa mở được bước tiếp theo. Hãy thử lại."));
    }
  }

  next?.addEventListener("click", async (event) => {
    event.preventDefault();
    if (busy || leaving || !page.dataset.answerId) return;
    setBusy(true);
    window.InterviewActivity?.buttonBusy(next, true);
    try { await continueSaved(); }
    finally { setBusy(false); }
  });

  function showSubmissionFailure(err) {
    // Validation and other explicit rejections are safe to correct and retry.
    // A timeout, conflict or lost response may already have locked the answer.
    if (err.status >= 400 && err.status < 500 && ![408, 409].includes(err.status)) {
      setDraftLabel(ui("workspace.submit_failed", "Chưa nộp được bài"));
      const retry = ui("phrase.d16b8cdd9a98", "Chưa gửi được câu trả lời. Hãy thử lại.");
      showError(err.message ? `${err.message} ${retry}` : retry, { allowCopy: true });
      return;
    }
    submissionUncertain = true;
    submit.hidden = true;
    if (reload) reload.hidden = false;
    setDraftLabel(ui("workspace.submit_uncertain", "Chưa xác nhận đã nộp"));
    showError(ui("phrase.bc4653e72114", "Bản nháp đã được lưu. Tải lại trang để kiểm tra xem bài đã nộp thành công chưa."), { allowCopy: true });
  }

  reload?.addEventListener("click", () => {
    if (!submissionUncertain || busy || leaving) return;
    leaving = true;
    window.location.reload();
  });

  async function submitCurrentAnswer() {
    if (busy || leaving || submissionUncertain || page.dataset.answerId || !submit || submit.hidden) return;
    if (readingSource) {
      showError(ui("workspace.wait_file", "Hãy đợi đọc xong tệp trước khi tiếp tục."));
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
    clearFeedback();
    window.InterviewActivity?.buttonBusy(submit, true);
    let submissionSent = false;
    try {
      await flushDraft();
      if (leaving) return;
      setDraftLabel(ui("phrase.5c41061c84b2", "Đang gửi câu trả lời…"));
      activity?.start({
        kind: "saving",
        title: ui("phrase.e8c90b7cf39c", "Đang gửi câu trả lời"),
        description: ui("phrase.40377550ee47", "Câu trả lời sẽ khóa khi máy chủ xác nhận đã nhận bài."),
      });
      submissionSent = true;
      const elapsedSeconds = currentElapsedSeconds();
      await api.submitAnswer(sessionId, {
        question_id: questionId,
        question_version: questionVersion,
        client_submission_id: submissionId(text),
        text,
        ...(elapsedSeconds !== null ? { elapsed_seconds: elapsedSeconds } : {}),
      });
      if (elapsedSeconds !== null) window.InterviewWorkspaceTimer?.markSynced?.(elapsedSeconds);
      page.dataset.answerId = "saved";
      setDraftLabel(ui("workspace.answer_submitted", "Đã nộp bài"));
      pendingSubmission = null;
      storage.remove(draftKey);
      storage.remove(structuredDraftKey);
      storage.remove(key);
      submit.hidden = true;
      await continueSaved();
    } catch (err) {
      if (err && err.status === 401) {
        preserveDraftBeforeAuthRedirect();
        return;
      }
      if (submissionSent) showSubmissionFailure(err);
      else showDraftFailure(err);
    } finally { setBusy(false); }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    await submitCurrentAnswer();
  });

  updateCounter();
  if (restoredLocalDraft) {
    scheduleDraftSave(true);
  }
})();
