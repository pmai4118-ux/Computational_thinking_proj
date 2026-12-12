(() => {
  "use strict";
  const ui = (key, fallback) => window.__I18N__?.t(key) ?? fallback;

  const form = document.querySelector("#setup-form");
  if (!form) return;
  const activity = window.InterviewActivity?.mount("setup-activity");

  const timingInput = document.querySelector("#evaluation-timing-input");
  const modeCards = document.querySelectorAll("[data-mode-card]");
  const trackSelect = document.querySelector("#track-select");
  const trackCards = document.querySelectorAll("[data-track-card]");
  const levelSelect = document.querySelector("#level-select");
  const levelCards = document.querySelectorAll("[data-level-card]");
  const roleSelect = document.querySelector("#role-select");
  const languageSelect = document.querySelector("#language-select");
  const sessionKindInput = document.querySelector("#session-kind-input");
  const jdAnalysisInput = document.querySelector("#jd-analysis-id-input");

  const submitBtn = document.querySelector("#start-session-btn");
  const apiErrorBox = document.querySelector("#setup-api-error");
  const summaryTrack = document.querySelector("#summary-track-text");
  const summaryLevel = document.querySelector("#summary-level-text");
  const summaryMode = document.querySelector("#summary-mode-text");
  const summaryCount = document.querySelector("#summary-count-text");
  const summaryDuration = document.querySelector("#summary-duration-text");
  const mobileSummaryMeta = document.querySelector("#setup-mobile-summary-meta");
  const seventhSlot = document.querySelector("#slot-preview-7");

  function bindQuestionHints(list) {
    let active = null;

    function hideHint() {
      if (active) active.hidden = true;
      active = null;
    }

    function showHint(hint) {
      hideHint();
      active = hint;
      hint.hidden = false;
      const bounds = list.getBoundingClientRect();
      const slot = hint.parentElement.getBoundingClientRect();
      const centered = slot.left + (slot.width - hint.offsetWidth) / 2;
      const left = Math.max(bounds.left, Math.min(centered, bounds.right - hint.offsetWidth));
      hint.style.left = (left - slot.left) + "px";
      hint.classList.toggle("is-below", slot.top < hint.offsetHeight + 16);
    }

    for (const slot of list.children) {
      const button = slot.querySelector("button");
      const hint = slot.querySelector('[role="tooltip"]');
      slot.addEventListener("pointerenter", (event) => {
        if (event.pointerType !== "touch") showHint(hint);
      });
      slot.addEventListener("pointerleave", (event) => {
        if (event.pointerType !== "touch" && active === hint && !button.matches(":focus-visible")) hideHint();
      });
      button.addEventListener("focus", () => {
        if (button.matches(":focus-visible")) showHint(hint);
      });
      button.addEventListener("blur", () => {
        if (active === hint) hideHint();
      });
      button.addEventListener("click", (event) => {
        if (event.pointerType === "touch" && active === hint) hideHint();
        else showHint(hint);
      });
    }
    document.addEventListener("pointerdown", (event) => {
      if (active && !active.parentElement.contains(event.target)) hideHint();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") hideHint();
    });
    list.closest("details").addEventListener("toggle", hideHint);
    window.addEventListener("resize", hideHint);
    document.addEventListener("ui:locale-changed", hideHint);
  }

  const slots = document.querySelector(".v2-structure-slots");
  if (slots?.children.length) bindQuestionHints(slots);

  function isEnglishLocale() {
    return (window.__I18N__?.getLocale?.() ?? document.documentElement?.lang) === "en";
  }

  function hasAttachedJd() {
    return Boolean(jdAnalysisInput && jdAnalysisInput.value && jdAnalysisInput.value.trim());
  }

  function updateRadioVisual(card, isSelected) {
    if (card.classList) {
      card.classList.toggle("is-selected", isSelected);
      const isModeCard = typeof card.hasAttribute === "function"
        ? card.hasAttribute("data-mode-card")
        : (typeof card.getAttribute === "function" && card.getAttribute("data-mode-card") !== null);
      if (isModeCard) {
        card.classList.toggle("hub-mode-card--active", isSelected);
      }
    }
    const indicator = typeof card.querySelector === "function"
      ? card.querySelector(".v2-radio-indicator")
      : null;
    if (indicator) indicator.textContent = isSelected ? "◉" : "○";
  }

  function syncSetupBilingualNodes() {
    if (typeof document.querySelectorAll !== "function") return;
    const isEn = isEnglishLocale();
    for (const node of document.querySelectorAll("[data-setup-bi-vi]")) {
      const nextText = isEn
        ? node.getAttribute("data-setup-bi-en")
        : node.getAttribute("data-setup-bi-vi");
      if (nextText) node.textContent = nextText;
    }
  }

  function syncQuestionCountAndStructure(levelValue) {
    const hasJd = hasAttachedJd();
    const isIntern = levelValue === "intern";
    const qCount = sessionKindInput?.value === "diagnostic" || (!hasJd && isIntern) ? 6 : 7;
    const isEn = isEnglishLocale();

    if (summaryCount) summaryCount.textContent = String(qCount);
    if (summaryDuration) {
      summaryDuration.textContent = qCount === 7
        ? (isEn ? "30–35 min (estimated)" : "30–35 phút (ước tính)")
        : ui("setup.summary_duration_val", isEn ? "25–35 min (estimated)" : "25–35 phút (ước tính)");
    }
    if (seventhSlot) seventhSlot.hidden = qCount < 7;
    const trackText = trackSelect?.value === "java_backend" ? "Java Backend" : "Python Backend";
    const levelText = isIntern ? "Intern" : "Fresher";
    const guided = timingInput?.value === "per_question";
    const modeText = guided
      ? (isEn ? "Guided practice" : "Luyện có hướng dẫn")
      : (isEn ? "Realistic simulation" : "Mô phỏng thực tế");
    if (summaryTrack) summaryTrack.textContent = trackText;
    if (summaryLevel) summaryLevel.textContent = levelText;
    if (summaryMode) summaryMode.textContent = modeText;
    if (mobileSummaryMeta) {
      mobileSummaryMeta.textContent = isEn
        ? `${trackText} · ${levelText} · ${qCount} questions`
        : `${trackText} · ${levelText} · ${qCount} câu`;
    }
    const summary = document.querySelector("#setup-selection-summary");
    const note = document.querySelector("#setup-mode-note");
    if (summary) summary.textContent = `${trackText} · ${levelText} · ${modeText}`;
    if (note) note.textContent = guided
      ? ui("setup.mode_note_guided", isEn ? "Hints are available during the session; overall feedback appears afterwards." : "Bạn có thể xem gợi ý khi làm bài; nhận xét tổng hợp xuất hiện sau phiên.")
      : ui("setup.mode_note_realistic", isEn ? "See feedback in the summary after completing the session." : "Xem nhận xét ở trang tổng kết sau khi làm xong.");
  }

  function setSelectedTrack(track) {
    const normalized = track === "java_backend" ? "java_backend" : "python_backend";
    if (trackSelect) trackSelect.value = normalized;
    for (const card of trackCards) {
      const selected = card.getAttribute("data-track-card") === normalized;
      card.setAttribute("aria-checked", selected ? "true" : "false");
      card.tabIndex = selected ? 0 : -1;
      updateRadioVisual(card, selected);
    }
    syncQuestionCountAndStructure(levelSelect?.value || "fresher");
  }

  function setSelectedLevel(level) {
    const normalized = level === "intern" ? "intern" : "fresher";
    if (levelSelect) levelSelect.value = normalized;
    for (const card of levelCards) {
      const cardVal = card.getAttribute("data-level-card");
      const selected = cardVal === normalized;
      card.setAttribute("aria-checked", selected ? "true" : "false");
      card.tabIndex = selected ? 0 : -1;
      updateRadioVisual(card, selected);
    }
    syncQuestionCountAndStructure(normalized);
  }

  function setSelectedMode(timing) {
    const normalized = timing === "per_question" ? "per_question" : "after_session";
    if (timingInput) timingInput.value = normalized;
    for (const card of modeCards) {
      const isSelected = card.getAttribute("data-mode-card") === normalized;
      card.setAttribute("aria-pressed", isSelected ? "true" : "false");
      updateRadioVisual(card, isSelected);
    }
    syncQuestionCountAndStructure(levelSelect?.value || "fresher");
  }

  function bindRadioCards(cards, attribute, select) {
    cards.forEach((card, index) => {
      card.addEventListener("click", () => select(card.getAttribute(attribute)));
      card.addEventListener("keydown", (event) => {
        let nextIndex;
        if (event.key === "ArrowRight" || event.key === "ArrowDown") {
          nextIndex = (index + 1) % cards.length;
        } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
          nextIndex = (index + cards.length - 1) % cards.length;
        } else {
          return;
        }
        event.preventDefault();
        const next = cards[nextIndex];
        select(next.getAttribute(attribute));
        next.focus();
      });
    });
  }
  bindRadioCards(trackCards, "data-track-card", setSelectedTrack);
  bindRadioCards(levelCards, "data-level-card", setSelectedLevel);
  for (const card of modeCards) {
    card.addEventListener("click", () => setSelectedMode(card.getAttribute("data-mode-card")));
  }

  if (timingInput) timingInput.hidden = true;
  const timingLabel = document.querySelector("#native-timing-label");
  if (timingLabel) timingLabel.hidden = true;
  for (const fallback of document.querySelectorAll(".v2-native-fallback")) {
    fallback.hidden = true;
  }

  if (trackCards.length) {
    setSelectedTrack(trackSelect && trackSelect.value ? trackSelect.value : "python_backend");
  }
  if (levelCards.length) {
    const rawInitialLevel = levelSelect && levelSelect.value ? levelSelect.value : "fresher";
    setSelectedLevel(rawInitialLevel === "intern" ? "intern" : "fresher");
  }
  setSelectedMode(timingInput ? timingInput.value : "after_session");
  syncSetupBilingualNodes();

  function setSubmitLabel(text) {
    if (!submitBtn) return;
    const labelNode = typeof submitBtn.querySelector === "function"
      ? submitBtn.querySelector("[data-cta-label]")
      : null;
    if (labelNode) {
      labelNode.textContent = text;
    } else {
      submitBtn.textContent = text;
    }
  }

  let submitting = false;
  window.__I18N__?.registerGuard(() => !submitting);
  document.addEventListener?.("ui:locale-changed", () => {
    if (levelCards.length) {
      syncQuestionCountAndStructure(levelSelect ? levelSelect.value : "fresher");
    }
    syncSetupBilingualNodes();
  });
  form.addEventListener("submit", async (event) => {
    if (submitting) {
      event.preventDefault();
      return;
    }

    const api = window.InterviewApi;
    if (!api || typeof api.createSession !== "function") {
      if (submitBtn) {
        submitBtn.disabled = true;
        setSubmitLabel(ui("phrase.928aab59bea2", "Đang khởi tạo phiên…"));
      }
      return;
    }

    event.preventDefault();
    submitting = true;
    activity?.start({
      kind: "loading",
      title: ui("phrase.6fd6308e8d0a", "Đang chuẩn bị phòng phỏng vấn"),
      description: ui("phrase.9762a6a46cc4", "Mở phiên và chọn bộ câu hỏi phù hợp với cấu hình bạn đã xác nhận."),
    });
    window.InterviewActivity?.buttonBusy(submitBtn, true);
    if (apiErrorBox) {
      apiErrorBox.textContent = "";
      apiErrorBox.hidden = true;
    }
    if (submitBtn) {
      submitBtn.disabled = true;
      setSubmitLabel(ui("phrase.928aab59bea2", "Đang khởi tạo phiên…"));
    }

    const basePayload = {
      role: roleSelect ? roleSelect.value : "backend_developer",
      level: levelSelect ? levelSelect.value : "intern_fresher",
      language: languageSelect ? languageSelect.value : "vi",
      evaluation_timing: timingInput ? timingInput.value : "after_session",
    };
    const fullPayload = { ...basePayload };
    if (trackCards.length && trackSelect && trackSelect.value) fullPayload.track = trackSelect.value;
    if (sessionKindInput?.value) {
      fullPayload.session_kind = sessionKindInput.value;
      if (sessionKindInput.value === "diagnostic") fullPayload.target_question_count = 6;
    }
    if (jdAnalysisInput && jdAnalysisInput.value) {
      fullPayload.jd_analysis_id = jdAnalysisInput.value;
    }

    try {
      let created;
      try {
        created = await api.createSession(fullPayload);
      } catch (firstErr) {
        // Graceful fallback if backend schema has not yet enabled extra v2 fields/split levels
        if (firstErr && firstErr.status === 422 && !sessionKindInput?.value) {
          const fallbackPayload = {
            ...basePayload,
            level: ["intern", "fresher"].includes(basePayload.level) ? "intern_fresher" : basePayload.level,
          };
          created = await api.createSession(fallbackPayload);
        } else {
          throw firstErr;
        }
      }
      window.location.assign(`/sessions/${encodeURIComponent(created.session_id)}`);
    } catch (error) {
      activity?.stop();
      window.InterviewActivity?.buttonBusy(submitBtn, false);
      submitting = false;
      if (submitBtn) {
        submitBtn.disabled = false;
        setSubmitLabel(ui("setup.cta_start", "Xác nhận bắt đầu"));
      }
      if (apiErrorBox) {
        const msg = [
          error && error.message ? error.message : ui("phrase.3b16d1e2b4e0", "Chưa thể khởi tạo phiên luyện tập."),
          error && error.recoveryAction ? error.recoveryAction : ui("phrase.55df36fc7505", "Vui lòng kiểm tra lại lựa chọn và thử lại."),
        ].filter(Boolean).join(" ");
        apiErrorBox.textContent = msg;
        apiErrorBox.hidden = false;
        apiErrorBox.focus();
      }
    }
  });
})();
