(() => {
  "use strict";
  const ui = (key, fallback) => window.__I18N__?.t(key) ?? fallback;

  const mockTrack = document.querySelector("#mock-slides-track");
  const mockPrev = document.querySelector("#mock-slides-prev");
  const mockNext = document.querySelector("#mock-slides-next");
  if (mockTrack && (mockPrev || mockNext)) {
    const reduced = typeof window.matchMedia === "function"
      && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const stepSize = () => {
      const firstCard = mockTrack.querySelector(".mock-slide-card");
      return firstCard ? firstCard.getBoundingClientRect().width + 16 : 320;
    };
    const scrollTrack = (direction) => {
      if (typeof mockTrack.scrollBy === "function") {
        mockTrack.scrollBy({ left: direction * stepSize(), behavior: reduced ? "auto" : "smooth" });
      }
    };
    mockPrev?.addEventListener("click", () => scrollTrack(-1));
    mockNext?.addEventListener("click", () => scrollTrack(1));
  }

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

  const modeHint = document.querySelector("#selected-mode-hint");
  const submitBtn = document.querySelector("#start-session-btn");
  const apiErrorBox = document.querySelector("#setup-api-error");
  const summaryTrack = document.querySelector("#summary-track-text");
  const summaryLevel = document.querySelector("#summary-level-text");
  const summaryMode = document.querySelector("#summary-mode-text");
  const summaryLang = document.querySelector("#summary-lang-text");
  const summaryModeEl = document.querySelector("#summary-mode-value");
  const summaryLangEl = document.querySelector("#summary-lang-value");

  const modeDescriptions = {
    after_session: () => ui("phrase.c348f6d26591", "Đang chọn: Mô phỏng thực tế (chấm sau khi kết thúc phiên)"),
    per_question: () => ui("phrase.5e66995cb108", "Đang chọn: Luyện có hướng dẫn (nhận phản hồi ngay sau từng câu)"),
  };
  const trackNames = {
    java_backend: "Java Backend",
    python_backend: "Python Backend",
  };
  const levelNames = {
    intern: "Intern",
    fresher: "Fresher",
    intern_fresher: "Fresher (Intern / Fresher)",
  };
  const modeSummaryLabels = {
    after_session: () => window.__I18N__?.tr?.("Mô phỏng thực tế") ?? "Mô phỏng thực tế",
    per_question: () => window.__I18N__?.tr?.("Luyện có hướng dẫn") ?? "Luyện có hướng dẫn",
  };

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

  function setSelectedTrack(track) {
    const normalized = track === "java_backend" ? "java_backend" : "python_backend";
    if (trackSelect) trackSelect.value = normalized;
    for (const card of trackCards) {
      const selected = card.getAttribute("data-track-card") === normalized;
      card.setAttribute("aria-checked", selected ? "true" : "false");
      updateRadioVisual(card, selected);
    }
    if (summaryTrack) summaryTrack.textContent = trackNames[normalized];
  }

  function setSelectedLevel(level) {
    const normalized = ["intern", "fresher", "intern_fresher"].includes(level) ? level : "intern_fresher";
    if (levelSelect) levelSelect.value = normalized;
    for (const card of levelCards) {
      const cardVal = card.getAttribute("data-level-card");
      const selected = cardVal === normalized || (normalized === "intern_fresher" && cardVal !== "intern");
      card.setAttribute("aria-checked", selected ? "true" : "false");
      updateRadioVisual(card, selected);
    }
    if (summaryLevel) summaryLevel.textContent = levelNames[normalized] || "Intern / Fresher";
  }

  function syncSummaryLang() {
    if (!languageSelect) return;
    const isEnChoice = languageSelect.value === "en";
    if (summaryLang) {
      summaryLang.textContent = isEnChoice ? "English" : "Tiếng Việt";
    }
    if (summaryLangEl) {
      summaryLangEl.textContent = isEnChoice
        ? ui("setup.summary_lang_en", "Tiếng Anh (tự luận)")
        : ui("setup.summary_lang_vi", "Tiếng Việt (tự luận)");
    }
  }

  function setSelectedMode(timing) {
    const normalized = timing === "per_question" ? "per_question" : "after_session";
    if (timingInput) timingInput.value = normalized;
    for (const card of modeCards) {
      const isSelected = card.getAttribute("data-mode-card") === normalized;
      card.setAttribute("aria-pressed", isSelected ? "true" : "false");
      updateRadioVisual(card, isSelected);
    }
    if (modeHint) {
      modeHint.textContent = modeDescriptions[normalized]();
    }
    if (summaryMode) {
      summaryMode.textContent = modeSummaryLabels[normalized]();
    }
    if (summaryModeEl) {
      summaryModeEl.textContent = modeSummaryLabels[normalized]();
    }
  }

  for (const card of trackCards) {
    card.addEventListener("click", () => setSelectedTrack(card.getAttribute("data-track-card")));
  }
  for (const card of levelCards) {
    card.addEventListener("click", () => {
      const nextVal = card.getAttribute("data-level-card") === "intern" ? "intern" : "fresher";
      setSelectedLevel(nextVal);
    });
  }
  for (const card of modeCards) {
    card.addEventListener("click", () => setSelectedMode(card.getAttribute("data-mode-card")));
  }
  if (languageSelect && summaryLang) {
    languageSelect.addEventListener("change", () => {
      summaryLang.textContent = languageSelect.value === "en" ? "English" : "Tiếng Việt";
    });
  }
  languageSelect?.addEventListener?.("change", syncSummaryLang);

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
    setSelectedLevel(levelSelect && levelSelect.value ? levelSelect.value : "intern_fresher");
  }
  setSelectedMode(timingInput ? timingInput.value : "after_session");
  syncSummaryLang();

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
  document.addEventListener?.('ui:locale-changed', () => {
    setSelectedMode(timingInput ? timingInput.value : 'after_session');
    syncSummaryLang();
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
    if (sessionKindInput && sessionKindInput.value && sessionKindInput.value !== "standard") {
      fullPayload.session_kind = sessionKindInput.value;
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
        if (firstErr && firstErr.status === 422) {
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
        setSubmitLabel(ui("setup.start_btn", "Xác nhận bắt đầu"));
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
