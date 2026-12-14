/* ==========================================================================
 * interviewUS — JD Analysis Interactive Controller (D11c, D11b, S10)
 * - Accessible role="tablist" (ArrowLeft/ArrowRight/Home/End)
 * - Single-open JD/SkillRow accordion (<button aria-expanded>)
 * - Synchronized active yellow underline marks + "Xem N vị trí trong JD" scroll
 * - Collapsible Original JD panel (< 1024px collapsed by default)
 * - 30.000-character live counter, sample JD fill, edit prefill, and AI retry
 * ========================================================================== */
(() => {
  "use strict";

  const PREFILL_KEY = "interviewus.jd_edit_prefill";
  const DRAFT_KEY = "interviewus.jd_form_draft";
  const MAX_JD_CHARS = 30000;
  const isEn = () =>
    (window.__I18N__?.getLocale?.() || document.documentElement.lang) === "en";
  const prefersReducedMotion = () =>
    Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches);

  const SIGNAL_RULES = [
    { label: "Python", expr: "python(?:\\s*3(?:\\.\\d+)?)?|cpython" },
    { label: "Java", expr: "java(?:\\s*(?:8|11|17|21))?" },
    { label: "FastAPI", expr: "fastapi" },
    { label: "Django / Flask", expr: "django|flask" },
    { label: "Spring Boot", expr: "spring(?:\\s+boot|\\s+security|\\s+mvc)?" },
    { label: "OOP", expr: "oop|object[- ]oriented|hướng\\s+đối\\s+tượng" },
    { label: "Type Hints / Pydantic", expr: "type\\s+hints?|pydantic|dataclass(?:es)?" },
    { label: "PostgreSQL", expr: "postgresql|postgres" },
    { label: "MySQL", expr: "mysql|mariadb" },
    { label: "SQL", expr: "sql|sqlalchemy|jdbc|jpa|hibernate" },
    { label: "B-Tree / Indexing", expr: "b-tree|index(?:ing|es)?|explain(?:\\s+analyze)?" },
    { label: "ACID / Transaction", expr: "acid|transactions?|giao\\s+dịch" },
    { label: "Concurrency / Locking", expr: "race\\s+conditions?|deadlocks?|isolation|concurrency|đa\\s+luồng" },
    { label: "Async", expr: "asyncio|async(?:\\s*/\\s*await|\\s+await)?|event\\s+loop|bất\\s+đồng\\s+bộ" },
    { label: "REST API", expr: "rest(?:ful)?(?:\\s+apis?)?|http(?:s)?\\s+api|openapi|swagger" },
    { label: "Big-O / Algorithms", expr: "big-o|thuật\\s+toán|algorithms?|độ\\s+phức\\s+tạp" },
    { label: "Data Structures", expr: "binary\\s+search|hash\\s*map|cấu\\s+trúc\\s+dữ\\s+liệu|trees?|graphs?" },
    { label: "Pytest / Unit Test", expr: "pytest|junit|unit\\s+tests?|kiểm\\s+thử" },
    { label: "Code Review", expr: "code\\s+reviews?|clean\\s+code" },
    { label: "Redis", expr: "redis|caching|cache|rate\\s+limit(?:ing)?" },
    { label: "Docker", expr: "docker|containers?|dockerfile" },
    { label: "CI/CD", expr: "ci\\s*/\\s*cd|github\\s+actions|gitlab\\s+ci|jenkins" },
    { label: "Git", expr: "git|github|gitlab" },
    { label: "JWT / Auth", expr: "jwt|oauth2?|authentication|session" },
    { label: "Kafka / Queue", expr: "kafka|rabbitmq|message\\s+queues?|celery" },
    { label: "Kubernetes", expr: "kubernetes|k8s|helm" },
    { label: "Cloud (AWS/GCP)", expr: "aws|gcp|azure|cloud" },
    { label: "Microservices", expr: "microservices?|grpc|graphql" },
  ].map((item) => ({
    label: item.label,
    regex: new RegExp(
      `(^|[^A-Za-z0-9_#+])(${item.expr})(?![A-Za-z0-9_#+])`,
      "gi"
    ),
  }));

  const PREP_TIPS = [
    {
      vi: "Kỹ năng chưa từng làm bài trong hệ thống sẽ được giữ ở trạng thái “Chưa kiểm tra” — không bao giờ bị tính là 0 điểm.",
      en: "Skills you have not practiced yet stay marked “Untested” — they are never counted as a zero score.",
    },
    {
      vi: "Khi trả lời câu hỏi tình huống Backend, hãy nêu rõ điều kiện biên và đánh đổi (độ trễ, tính nhất quán, chi phí index) thay vì chỉ kể tên công cụ.",
      en: "In backend case questions, state boundary conditions and trade-offs (latency, consistency, index cost) rather than just naming tools.",
    },
    {
      vi: "Mọi nhóm kỹ năng trích xuất đều gắn với cụm từ nguyên văn trên JD để bạn kiểm chứng ngay yêu cầu nào là trọng tâm.",
      en: "Every extracted skill group links back to verbatim JD phrases so you can verify which requirements are truly core.",
    },
    {
      vi: "Các công nghệ nằm ngoài kho câu hỏi hiện hành sẽ được tách riêng ở mục “Ngoài phạm vi”, không gán ép sang nhóm khác.",
      en: "Technologies outside the current reviewed question bank are listed transparently under “Out of scope”, never force-mapped.",
    },
    {
      vi: "Sau khi có kết quả, hãy ưu tiên luyện 2–3 “Yêu cầu chính” trước khi dành thời gian cho nhóm “Điểm cộng”.",
      en: "Once your report is ready, prioritize 2–3 “Core requirements” before spending time on “Nice-to-have” topics.",
    },
  ];

  function formatElapsedSeconds(totalSec) {
    const safe = Math.max(0, Math.floor(totalSec));
    const mins = String(Math.floor(safe / 60)).padStart(2, "0");
    const secs = String(safe % 60).padStart(2, "0");
    return `${mins}:${secs}s`;
  }

  function inferHeadingFromJd(rawText) {
    const lines = String(rawText || "")
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);
    if (!lines.length) return "";
    const first = lines[0]
      .replace(/^(?:vị\s*trí|position|role|job\s*title|chức\s*danh)\s*[:\-–]\s*/i, "")
      .trim();
    return first.length > 88 ? `${first.slice(0, 85)}…` : first;
  }

  function extractClientSignals(rawText) {
    const source = String(rawText || "");
    const found = [];
    for (const rule of SIGNAL_RULES) {
      rule.regex.lastIndex = 0;
      const m = rule.regex.exec(source);
      if (m) {
        const prefixLen = m[1] ? m[1].length : 0;
        found.push({
          label: rule.label,
          firstOffset: m.index + prefixLen,
        });
      }
    }
    found.sort((a, b) => a.firstOffset - b.firstOffset);
    return found.slice(0, 14).map((it) => it.label);
  }

  function renderScannerPreviewSafe(container, rawText) {
    if (!container) return;
    container.textContent = "";
    const normalized = String(rawText || "").replace(/\r\n/g, "\n").trim();
    const snippet =
      normalized.length > 520 ? `${normalized.slice(0, 520)}…` : normalized;
    if (!snippet) return;

    const rawSpans = [];
    for (const rule of SIGNAL_RULES) {
      rule.regex.lastIndex = 0;
      let match;
      while ((match = rule.regex.exec(snippet)) !== null) {
        const prefixLen = match[1] ? match[1].length : 0;
        const start = match.index + prefixLen;
        const matchedWord = match[2] || "";
        const end = start + matchedWord.length;
        if (end > start) {
          rawSpans.push({ start, end });
        }
        if (match.index === rule.regex.lastIndex) {
          rule.regex.lastIndex += 1;
        }
      }
    }

    rawSpans.sort((a, b) => a.start - b.start || b.end - a.end);
    const merged = [];
    let cursorEnd = 0;
    for (const sp of rawSpans) {
      if (sp.start < cursorEnd) continue;
      merged.push(sp);
      cursorEnd = sp.end;
      if (merged.length >= 16) break;
    }

    let pos = 0;
    const frag = document.createDocumentFragment();
    for (const sp of merged) {
      if (sp.start > pos) {
        frag.appendChild(document.createTextNode(snippet.slice(pos, sp.start)));
      }
      const mark = document.createElement("mark");
      mark.className = "v2-jd-scan-mark";
      mark.textContent = snippet.slice(sp.start, sp.end);
      frag.appendChild(mark);
      pos = sp.end;
    }
    if (pos < snippet.length) {
      frag.appendChild(document.createTextNode(snippet.slice(pos)));
    }
    container.appendChild(frag);
  }

  /* 1. Sync inline bilingual spans & reload localized detail on dynamic locale switch */
  function syncBilingualSpans(event) {
    const en = isEn();
    for (const node of document.querySelectorAll("[data-jd-bi-vi][data-jd-bi-en]")) {
      node.textContent = en
        ? node.getAttribute("data-jd-bi-en") || ""
        : node.getAttribute("data-jd-bi-vi") || "";
    }
    for (const node of document.querySelectorAll("[data-jd-bi-aria-vi][data-jd-bi-aria-en]")) {
      node.setAttribute(
        "aria-label",
        en
          ? node.getAttribute("data-jd-bi-aria-en") || ""
          : node.getAttribute("data-jd-bi-aria-vi") || ""
      );
    }
    const detailRoot = document.querySelector(".v2-jd-page[data-jd-detail-id]");
    if (detailRoot && event?.type === "ui:locale-changed") {
      const nextLocale = event.detail?.locale || (en ? "en" : "vi");
      const renderedLocale = detailRoot.getAttribute("data-rendered-locale") || "vi";
      if (renderedLocale !== nextLocale) {
        const target = new URL(window.location.href);
        target.searchParams.set("lang", nextLocale);
        window.location.assign(target.toString());
      }
    }
  }

  /* 2. D11b / S10 Composer: 30,000-char counter, auth-safe draft persistence, prefill, & sample JD */
  function initComposer() {
    const form = document.querySelector("#jd-form");
    const field = document.querySelector("#jd-raw-text");
    const counter = document.querySelector("#jd-char-counter");
    const sampleBtn = document.querySelector("#fill-sample-jd");
    const titleField = document.querySelector("#jd-title");
    const companyField = document.querySelector("#jd-company");
    const urlField = document.querySelector("#jd-url");
    const publishedField = document.querySelector("#jd-published");
    const sourceDisclosure = document.querySelector(".v2-jd-source-disclosure");

    /* Clear saved submit draft once the user lands on a completed /jd/{id} detail page */
    if (document.querySelector(".v2-jd-page[data-jd-detail-id]")) {
      try {
        sessionStorage.removeItem(DRAFT_KEY);
      } catch (_err) {
        /* Ignore storage errors */
      }
    }

    const applySavedFields = (parsed) => {
      if (!parsed || typeof parsed !== "object") return;
      const savedText =
        typeof parsed.raw_text === "string"
          ? parsed.raw_text
          : typeof parsed.jd_text === "string"
            ? parsed.jd_text
            : "";
      if (field && savedText && !field.value) field.value = savedText;
      if (titleField && parsed.title && !titleField.value) {
        titleField.value = parsed.title;
      }
      if (companyField && parsed.company && !companyField.value) {
        companyField.value = parsed.company;
      }
      if (urlField && parsed.source_url && !urlField.value) {
        urlField.value = parsed.source_url;
      }
      if (publishedField && parsed.published_at && !publishedField.value) {
        publishedField.value = parsed.published_at;
      }
      if (
        sourceDisclosure &&
        (parsed.company || parsed.source_url || parsed.published_at)
      ) {
        sourceDisclosure.open = true;
      }
    };

    const defaultTitlePlaceholder = titleField
      ? titleField.getAttribute("placeholder") || ""
      : "";

    const updateCount = () => {
      if (!field || !counter) return;
      const len = field.value.length;
      counter.textContent = isEn()
        ? `${len.toLocaleString("en-US")} / 30,000 chars`
        : `${len.toLocaleString("vi-VN")} / 30.000 ký tự`;
      if (titleField && !titleField.value.trim()) {
        const autoHeading = inferHeadingFromJd(field.value);
        if (autoHeading) {
          titleField.setAttribute(
            "placeholder",
            isEn() ? `Auto-titled from JD: ${autoHeading}` : `Tự động lấy từ JD: ${autoHeading}`
          );
        } else if (defaultTitlePlaceholder) {
          titleField.setAttribute("placeholder", defaultTitlePlaceholder);
        }
      }
    };

    if (field) {
      /* Restore "Sửa & phân tích lại" (?edit=1) OR auth-redirected submit draft */
      try {
        const params = new URLSearchParams(window.location.search);
        if (params.get("edit") === "1" && !field.value) {
          const rawSaved = sessionStorage.getItem(PREFILL_KEY);
          if (rawSaved) {
            sessionStorage.removeItem(PREFILL_KEY);
            applySavedFields(JSON.parse(rawSaved));
          }
        } else if (!field.value) {
          const rawDraft = sessionStorage.getItem(DRAFT_KEY);
          if (rawDraft) {
            sessionStorage.removeItem(DRAFT_KEY);
            applySavedFields(JSON.parse(rawDraft));
          }
        }
      } catch (_err) {
        /* Ignore storage errors in restricted browsing contexts. */
      }

      field.addEventListener("input", updateCount);
      document.addEventListener("ui:locale-changed", updateCount);
      updateCount();
    }

    if (form && field) {
      const composerCard = document.querySelector("#jd-composer-card");
      const analyzerPanel = document.querySelector("#jd-live-analyzer");
      const clientErrBox = document.querySelector("#jd-client-error");
      const clientErrMsg = document.querySelector("#jd-client-error-msg");
      const clientErrRec = document.querySelector("#jd-client-error-recovery");
      const analyzerHeading = document.querySelector("#jd-analyzer-heading");
      const analyzerMeta = document.querySelector("#jd-live-meta");
      const liveTimerEl = document.querySelector("#jd-live-timer");
      const progressFill = document.querySelector("#jd-live-progress-fill");
      const previewTextEl = document.querySelector("#jd-scanner-preview-text");
      const signalCounterEl = document.querySelector("#jd-signal-counter");
      const chipsWrap = document.querySelector("#jd-detected-chips");
      const stepEls = analyzerPanel
        ? Array.from(analyzerPanel.querySelectorAll("[data-jd-step]"))
        : [];
      const step4SubEl = document.querySelector("#jd-step4-sub");
      const tipIndexEl = document.querySelector("#jd-tip-index");
      const tipTextEl = document.querySelector("#jd-tip-text");
      const tipPauseBtn = document.querySelector("#jd-tip-pause-btn");
      const tipNextBtn = document.querySelector("#jd-tip-next-btn");
      const cancelBtn = document.querySelector("#jd-cancel-analyze-btn");

      let activeAbortController = null;
      let elapsedTimerId = null;
      let tipIntervalId = null;
      let stepTimeouts = [];
      let chipTimeouts = [];
      let elapsedSec = 0;
      let activeTipIdx = 0;
      let isMotionPaused = false;
      let latestMetaSnapshot = { company: "", charCount: 0, lineCount: 0, signalCount: 0 };

      const saveDraftSnapshot = () => {
        try {
          const rawVal = field.value || "";
          sessionStorage.setItem(
            DRAFT_KEY,
            JSON.stringify({
              raw_text: rawVal,
              jd_text: rawVal,
              title: titleField?.value || "",
              company: companyField?.value || "",
              source_url: urlField?.value || "",
              published_at: publishedField?.value || "",
            })
          );
        } catch (_err) {
          /* Form submission proceeds even if sessionStorage is unavailable. */
        }
      };

      const showClientError = (message, recovery = "") => {
        if (!clientErrBox || !clientErrMsg) return;
        clientErrMsg.textContent = message;
        if (clientErrRec) {
          clientErrRec.textContent = recovery ? ` ${recovery}` : "";
        }
        clientErrBox.hidden = false;
        window.InterviewSoundFX?.playSoftError();
      };

      const hideClientError = () => {
        if (clientErrBox) clientErrBox.hidden = true;
      };

      const clearAllAnalyzerTimers = () => {
        if (elapsedTimerId) {
          window.clearInterval(elapsedTimerId);
          elapsedTimerId = null;
        }
        if (tipIntervalId) {
          window.clearInterval(tipIntervalId);
          tipIntervalId = null;
        }
        for (const id of stepTimeouts) window.clearTimeout(id);
        for (const id of chipTimeouts) window.clearTimeout(id);
        stepTimeouts = [];
        chipTimeouts = [];
      };

      const syncAnalyzerMetaLocale = () => {
        const en = isEn();
        if (analyzerMeta) {
          const parts = [];
          if (latestMetaSnapshot.company) parts.push(latestMetaSnapshot.company);
          parts.push(
            en
              ? `${latestMetaSnapshot.charCount.toLocaleString("en-US")} chars`
              : `${latestMetaSnapshot.charCount.toLocaleString("vi-VN")} ký tự`
          );
          parts.push(
            en
              ? `${latestMetaSnapshot.lineCount.toLocaleString("en-US")} lines`
              : `${latestMetaSnapshot.lineCount.toLocaleString("vi-VN")} dòng`
          );
          analyzerMeta.textContent = parts.join(" · ");
        }
        if (signalCounterEl) {
          const n = latestMetaSnapshot.signalCount;
          const viTxt = `${n} tín hiệu kỹ thuật phát hiện`;
          const enTxt = n === 1 ? "1 technical signal spotted" : `${n} technical signals spotted`;
          signalCounterEl.textContent = en ? enTxt : viTxt;
        }
      };

      const renderTipAt = (idx, animate = true) => {
        const total = PREP_TIPS.length;
        activeTipIdx = ((idx % total) + total) % total;
        if (tipIndexEl) {
          tipIndexEl.textContent = `${activeTipIdx + 1} / ${total}`;
        }
        if (!tipTextEl) return;
        const entry = PREP_TIPS[activeTipIdx];
        const applyCopy = () => {
          tipTextEl.textContent = isEn() ? entry.en : entry.vi;
          tipTextEl.setAttribute("data-jd-bi-vi", entry.vi);
          tipTextEl.setAttribute("data-jd-bi-en", entry.en);
        };
        if (animate && !prefersReducedMotion() && !isMotionPaused) {
          tipTextEl.classList.add("is-fading");
          window.setTimeout(() => {
            applyCopy();
            tipTextEl.classList.remove("is-fading");
          }, 140);
        } else {
          applyCopy();
          tipTextEl.classList.remove("is-fading");
        }
      };

      const syncPauseUi = () => {
        if (analyzerPanel) {
          analyzerPanel.classList.toggle("is-motion-paused", isMotionPaused);
        }
        if (tipPauseBtn) {
          tipPauseBtn.setAttribute("aria-pressed", String(isMotionPaused));
          const viLbl = isMotionPaused ? "Tiếp tục" : "Tạm dừng";
          const enLbl = isMotionPaused ? "Resume" : "Pause";
          const span = tipPauseBtn.querySelector("[data-jd-bi-vi]") || tipPauseBtn;
          span.setAttribute("data-jd-bi-vi", viLbl);
          span.setAttribute("data-jd-bi-en", enLbl);
          span.textContent = isEn() ? enLbl : viLbl;
        }
      };

      const setPipelineStep = (activeIdx, markAllDone = false) => {
        stepEls.forEach((el, idx) => {
          const isDone = markAllDone || idx < activeIdx;
          const isActive = !markAllDone && idx === activeIdx;
          el.classList.toggle("is-done", isDone);
          el.classList.toggle("is-active", isActive);
        });
        if (progressFill) {
          const scaleMap = [0.2, 0.44, 0.68, 0.86];
          const ratio = markAllDone ? 1 : scaleMap[Math.min(activeIdx, 3)] || 0.2;
          progressFill.style.transform = `scaleX(${ratio})`;
        }
        if (step4SubEl) {
          if (!markAllDone && activeIdx === 3) {
            step4SubEl.hidden = false;
            updateStep4SubNote(elapsedSec);
          } else {
            step4SubEl.hidden = true;
          }
        }
      };

      const updateStep4SubNote = (sec) => {
        if (!step4SubEl || step4SubEl.hidden) return;
        let viNote =
          "Đang sinh nhận xét vai trò kỹ năng và câu hỏi phỏng vấn bám sát JD…";
        let enNote =
          "Generating role-specific skill usage and tailored interview angles…";
        if (sec >= 18) {
          viNote =
            "Đang kiểm tra chéo căn cứ nguyên văn trước khi hoàn tất bản phân tích…";
          enNote =
            "Cross-validating verbatim JD evidence before finalizing your report…";
        } else if (sec >= 7) {
          viNote =
            "Mô hình AI đang tổng hợp chi tiết từng nhóm kỹ năng (thường mất 10–30 giây)…";
          enNote =
            "AI model is synthesizing per-skill prep notes (typically 10–30 seconds)…";
        }
        step4SubEl.setAttribute("data-jd-bi-vi", viNote);
        step4SubEl.setAttribute("data-jd-bi-en", enNote);
        step4SubEl.textContent = isEn() ? enNote : viNote;
      };

      const restoreComposer = ({ focusTarget = field } = {}) => {
        clearAllAnalyzerTimers();
        activeAbortController = null;
        if (analyzerPanel) analyzerPanel.hidden = true;
        if (composerCard) composerCard.hidden = false;
        if (focusTarget && typeof focusTarget.focus === "function") {
          focusTarget.focus();
        }
      };

      if (tipPauseBtn) {
        tipPauseBtn.addEventListener("click", () => {
          isMotionPaused = !isMotionPaused;
          syncPauseUi();
        });
      }

      if (tipNextBtn) {
        tipNextBtn.addEventListener("click", () => {
          renderTipAt(activeTipIdx + 1, true);
        });
      }

      if (cancelBtn) {
        cancelBtn.addEventListener("click", () => {
          if (activeAbortController) {
            activeAbortController.abort();
          }
          restoreComposer({ focusTarget: field });
        });
      }

      document.addEventListener("ui:locale-changed", () => {
        if (analyzerPanel && !analyzerPanel.hidden) {
          syncAnalyzerMetaLocale();
          syncPauseUi();
        }
      });

      form.addEventListener("submit", async (event) => {
        saveDraftSnapshot();

        /* Preserve native POST fallback if fetch or AbortController is unavailable */
        if (
          typeof window.fetch !== "function" ||
          typeof window.AbortController !== "function" ||
          !analyzerPanel ||
          !composerCard
        ) {
          return;
        }

        event.preventDefault();
        if (activeAbortController) return;

        const rawVal = field.value || "";
        const titleVal = (titleField?.value || "").trim();
        const companyVal = (companyField?.value || "").trim();
        const urlVal = (urlField?.value || "").trim();
        const publishedVal = (publishedField?.value || "").trim();

        if (!rawVal.trim()) {
          showClientError(
            isEn()
              ? "Please paste a job description before analyzing."
              : "Vui lòng nhập nội dung mô tả công việc hợp lệ trước khi phân tích.",
            isEn()
              ? "Paste the job requirements into the text area above and try again."
              : "Hãy dán nội dung JD vào khung bên trên rồi gửi lại."
          );
          field.focus();
          return;
        }

        if (rawVal.length > MAX_JD_CHARS) {
          showClientError(
            isEn()
              ? "The pasted JD exceeds the 30,000-character limit."
              : "Nội dung JD vượt quá giới hạn 30.000 ký tự.",
            isEn()
              ? "Trim general company boilerplate below 30,000 characters and submit again."
              : "Hãy rút gọn văn bản JD xuống dưới 30.000 ký tự và thử lại."
          );
          field.focus();
          return;
        }

        if (urlVal && !/^https?:\/\/\S+$/i.test(urlVal)) {
          if (sourceDisclosure) sourceDisclosure.open = true;
          showClientError(
            isEn()
              ? "Source URL must start with http:// or https://."
              : "Liên kết nguồn phải bắt đầu bằng http:// hoặc https://.",
            isEn()
              ? "Clear the optional URL field or enter a valid http(s) address."
              : "Hãy để trống trường tùy chọn này hoặc nhập địa chỉ http(s) hợp lệ."
          );
          if (urlField) urlField.focus();
          return;
        }

        hideClientError();
        window.InterviewSoundFX?.playSend();
        for (const serverAlert of document.querySelectorAll(".v2-jd-page > .alert--error")) {
          serverAlert.hidden = true;
        }

        /* Populate Live Editorial JD Analysis Stage */
        const displayTitle =
          titleVal ||
          inferHeadingFromJd(rawVal) ||
          (isEn() ? "Submitted Job Description" : "Tin tuyển dụng vừa gửi");
        if (analyzerHeading) {
          analyzerHeading.textContent = displayTitle;
        }

        const lineCount = rawVal.split(/\r?\n/).filter((l) => l.trim().length > 0).length || 1;
        const detectedSignals = extractClientSignals(rawVal);
        latestMetaSnapshot = {
          company: companyVal,
          charCount: rawVal.length,
          lineCount,
          signalCount: detectedSignals.length,
        };
        syncAnalyzerMetaLocale();
        renderScannerPreviewSafe(previewTextEl, rawVal);

        if (chipsWrap) {
          chipsWrap.textContent = "";
          if (detectedSignals.length > 0) {
            detectedSignals.forEach((sig, idx) => {
              const chip = document.createElement("span");
              chip.className = "v2-jd-signal-chip";
              chip.textContent = sig;
              if (isMotionPaused) {
                chip.classList.add("is-lit");
              } else {
                const tid = window.setTimeout(() => {
                  chip.classList.add("is-lit");
                }, 140 + idx * 220);
                chipTimeouts.push(tid);
              }
              chipsWrap.appendChild(chip);
            });
          } else {
            const note = document.createElement("p");
            note.className = "v2-jd-signal-empty";
            const viEmpty = "Đang phân tích cấu trúc câu và ngữ cảnh công việc từ văn bản gốc…";
            const enEmpty = "Analyzing sentence structure and role context from raw text…";
            note.setAttribute("data-jd-bi-vi", viEmpty);
            note.setAttribute("data-jd-bi-en", enEmpty);
            note.textContent = isEn() ? enEmpty : viEmpty;
            chipsWrap.appendChild(note);
          }
        }

        elapsedSec = 0;
        if (liveTimerEl) liveTimerEl.textContent = formatElapsedSeconds(0);
        isMotionPaused = false;
        syncPauseUi();
        renderTipAt(0, false);
        setPipelineStep(0, false);

        composerCard.hidden = true;
        analyzerPanel.hidden = false;
        const scanViewport = analyzerPanel.querySelector(".v2-jd-scanner-viewport");
        if (scanViewport) {
          const syncScanTravel = () => {
            const travel = Math.max(44, Math.round(scanViewport.clientHeight - 28));
            scanViewport.style.setProperty("--jd-scan-travel", `${travel}px`);
          };
          syncScanTravel();
          if (typeof window.requestAnimationFrame === "function") {
            window.requestAnimationFrame(syncScanTravel);
          }
        }
        if (cancelBtn) {
          cancelBtn.focus({ preventScroll: true });
        }

        stepTimeouts.push(window.setTimeout(() => setPipelineStep(1, false), 1050));
        stepTimeouts.push(window.setTimeout(() => setPipelineStep(2, false), 2350));
        stepTimeouts.push(window.setTimeout(() => setPipelineStep(3, false), 3850));

        elapsedTimerId = window.setInterval(() => {
          elapsedSec += 1;
          if (liveTimerEl) {
            liveTimerEl.textContent = formatElapsedSeconds(elapsedSec);
          }
          if (stepEls[3]?.classList.contains("is-active")) {
            updateStep4SubNote(elapsedSec);
            if (progressFill) {
              const crept = Math.min(0.95, 0.86 + Math.min(elapsedSec - 4, 26) * 0.0034);
              progressFill.style.transform = `scaleX(${crept.toFixed(3)})`;
            }
          }
        }, 1000);

        tipIntervalId = window.setInterval(() => {
          if (!isMotionPaused) {
            renderTipAt(activeTipIdx + 1, true);
          }
        }, 4500);

        const controller = new AbortController();
        activeAbortController = controller;
        const locale = isEn() ? "en" : "vi";

        try {
          const response = await window.fetch("/api/jd-analyses", {
            method: "POST",
            credentials: "same-origin",
            headers: {
              "Content-Type": "application/json",
              Accept: "application/json",
              "X-Display-Locale": locale,
            },
            body: JSON.stringify({
              raw_text: rawVal,
              title: titleVal || null,
              company: companyVal || null,
              source_url: urlVal || null,
              published_at: publishedVal || null,
              preferred_language: locale,
            }),
            signal: controller.signal,
          });

          const payload = await response.json().catch(() => null);

          if (response.status === 401) {
            clearAllAnalyzerTimers();
            activeAbortController = null;
            const loginTarget =
              payload && typeof payload.login_url === "string"
                ? payload.login_url
                : "/auth/login?next=%2Fjd";
            window.location.assign(loginTarget);
            return;
          }

          if (!response.ok || !payload || !payload.analysis_id) {
            let errMsg =
              payload && typeof payload.message === "string"
                ? payload.message
                : isEn()
                  ? "Could not analyze this job description. Please review your input and try again."
                  : "Chưa thể phân tích nội dung JD này. Vui lòng kiểm tra lại và gửi lại.";
            if (payload && Array.isArray(payload.detail) && payload.detail.length > 0) {
              errMsg =
                payload.detail[0]?.msg ||
                (isEn()
                  ? "Invalid job description input (maximum 30,000 characters)."
                  : "Nội dung JD không hợp lệ (tối đa 30.000 ký tự).");
            }
            const errRec =
              payload && typeof payload.recovery_action === "string"
                ? payload.recovery_action
                : isEn()
                  ? "All text you entered has been preserved below."
                  : "Toàn bộ nội dung bạn đã nhập vẫn được giữ nguyên bên dưới.";
            restoreComposer({ focusTarget: field });
            showClientError(errMsg, errRec);
            return;
          }

          setPipelineStep(3, true);
          window.InterviewSoundFX?.playNotify();
          clearAllAnalyzerTimers();
          activeAbortController = null;
          try {
            sessionStorage.removeItem(DRAFT_KEY);
          } catch (_err) {
            /* Ignore storage errors */
          }
          window.location.assign(`/jd/${encodeURIComponent(payload.analysis_id)}`);
        } catch (err) {
          if (err && err.name === "AbortError") {
            return;
          }
          restoreComposer({ focusTarget: field });
          showClientError(
            isEn()
              ? "Unable to reach the server while analyzing your JD."
              : "Không thể kết nối tới máy chủ trong lúc phân tích JD.",
            isEn()
              ? "Check your connection and submit again — your pasted JD is intact."
              : "Hãy kiểm tra kết nối và nhấn Phân tích JD lại — nội dung bạn nhập vẫn còn nguyên."
          );
        }
      });
    }

    if (sampleBtn && field) {
      sampleBtn.addEventListener("click", () => {
        field.value = isEn()
          ? [
              "Role: Backend Developer Intern (Python / PostgreSQL)",
              "- Solid Python fundamentals, OOP, REST API design, and explicit error handling.",
              "- Understand PostgreSQL relational databases, ACID transactions, race conditions, and deadlock prevention under concurrent load.",
              "- Analyze algorithm complexity (Big-O) and core data structures (hash map, binary search).",
              "- Write unit tests with pytest, review code carefully, and verify boundary cases.",
              "- Bonus: familiarity with Docker, Redis, or CI/CD.",
            ].join("\n")
          : [
              "Vị trí: Backend Developer Intern (Python / PostgreSQL)",
              "- Nắm vững ngôn ngữ lập trình Python, OOP, REST API và xử lý ngoại lệ rõ ràng.",
              "- Hiểu cơ sở dữ liệu quan hệ PostgreSQL, ACID transaction, xử lý race condition và deadlock khi có nhiều yêu cầu đồng thời.",
              "- Biết phân tích độ phức tạp thuật toán (Big-O), cấu trúc dữ liệu cơ bản (hash map, binary search).",
              "- Viết unit test bằng pytest, thực hiện code review và kiểm thử các trường hợp biên.",
              "- Điểm cộng: đã từng làm việc với Docker, Redis hoặc CI/CD.",
            ].join("\n");
        if (titleField && !titleField.value) {
          titleField.value = isEn()
            ? "Backend Developer Intern (Sample JD)"
            : "Backend Developer Intern (Mẫu tổng hợp)";
        }
        updateCount();
        field.focus();
      });
    }
  }

  /* 3. AI Prep Retry Button & "Sửa & phân tích lại" Link */
  function initResultHeaderAndFooterActions() {
    const retryAiBtn = document.querySelector("#jd-retry-ai-btn");
    if (retryAiBtn) {
      const retryLiveBox = document.querySelector("#jd-retry-ai-live");
      const retryStepEl = document.querySelector("#jd-retry-ai-step");
      const retryTimerEl = document.querySelector("#jd-retry-ai-timer");
      const retryErrorEl = document.querySelector("#jd-retry-ai-error");
      let retryIntervalId = null;

      const updateRetryStepCopy = (sec) => {
        if (!retryStepEl) return;
        let viStep = "Bước 1/3 · Đọc lại các cụm kỹ năng nguyên văn từ JD…";
        let enStep = "Step 1/3 · Reading verbatim skill spans from JD…";
        if (sec >= 6) {
          viStep = "Bước 3/3 · Đối chiếu tính hợp lệ với khung kỹ năng chuẩn…";
          enStep = "Step 3/3 · Verifying AI notes against canonical rubric taxonomy…";
        } else if (sec >= 2) {
          viStep = "Bước 2/3 · Sinh vai trò kỹ năng & góc hỏi phỏng vấn từ AI…";
          enStep = "Step 2/3 · Generating role usage & interview angles with AI…";
        }
        retryStepEl.setAttribute("data-jd-bi-vi", viStep);
        retryStepEl.setAttribute("data-jd-bi-en", enStep);
        retryStepEl.textContent = isEn() ? enStep : viStep;
      };

      retryAiBtn.addEventListener("click", async () => {
        const analysisId = retryAiBtn.dataset.analysisId;
        if (!analysisId) return;

        let retrySec = 0;
        retryAiBtn.disabled = true;
        if (retryErrorEl) retryErrorEl.hidden = true;
        if (retryLiveBox) retryLiveBox.hidden = false;
        if (retryTimerEl) retryTimerEl.textContent = formatElapsedSeconds(0);
        updateRetryStepCopy(0);
        retryAiBtn.textContent = isEn()
          ? `Retrying… ${formatElapsedSeconds(0)}`
          : `Đang thử lại… ${formatElapsedSeconds(0)}`;

        retryIntervalId = window.setInterval(() => {
          retrySec += 1;
          const stamp = formatElapsedSeconds(retrySec);
          if (retryTimerEl) retryTimerEl.textContent = stamp;
          updateRetryStepCopy(retrySec);
          retryAiBtn.textContent = isEn()
            ? `Retrying… ${stamp}`
            : `Đang thử lại… ${stamp}`;
        }, 1000);

        try {
          if (
            window.InterviewApi &&
            typeof window.InterviewApi.retryJdAiPrep === "function"
          ) {
            await window.InterviewApi.retryJdAiPrep(analysisId);
          } else {
            const res = await window.fetch(
              `/api/jd-analyses/${encodeURIComponent(analysisId)}/retry-ai-prep`,
              {
                method: "POST",
                credentials: "same-origin",
                headers: {
                  Accept: "application/json",
                  "X-Display-Locale": isEn() ? "en" : "vi",
                },
              }
            );
            if (!res.ok) {
              const errBody = await res.json().catch(() => null);
              throw new Error(
                errBody?.message ||
                  (isEn()
                    ? "AI enrichment retry did not complete yet."
                    : "Chưa thể hoàn tất tạo lại gợi ý AI lúc này.")
              );
            }
          }
          if (retryIntervalId) window.clearInterval(retryIntervalId);
          window.location.reload();
        } catch (err) {
          if (retryIntervalId) {
            window.clearInterval(retryIntervalId);
            retryIntervalId = null;
          }
          if (retryLiveBox) retryLiveBox.hidden = true;
          retryAiBtn.disabled = false;
          retryAiBtn.textContent = isEn() ? "Retry AI notes" : "Thử tạo lại gợi ý";
          if (retryErrorEl) {
            retryErrorEl.textContent =
              (err && typeof err.message === "string" && err.message) ||
              (isEn()
                ? "AI provider timed out or is busy. Your deterministic JD report below remains intact."
                : "Mô hình AI đang bận hoặc quá thời gian chờ. Kết quả trích xuất chuẩn bên dưới vẫn được giữ nguyên.");
            retryErrorEl.hidden = false;
            window.InterviewSoundFX?.playSoftError();
          }
        }
      });
    }

    const editLink = document.querySelector("#jd-edit-reanalyze-link");
    const prefillNode = document.querySelector("#jd-prefill-data");
    if (editLink && prefillNode) {
      editLink.addEventListener("click", () => {
        try {
          sessionStorage.setItem(PREFILL_KEY, prefillNode.textContent || "{}");
        } catch (_err) {
          /* Navigation still proceeds cleanly to /jd. */
        }
      });
    }

    for (const histBtn of document.querySelectorAll("[data-scroll-jd-history]")) {
      histBtn.addEventListener("click", (event) => {
        const targetId = histBtn.getAttribute("data-scroll-jd-history");
        const target = targetId ? document.getElementById(targetId) : null;
        if (!target) return;
        event.preventDefault();
        target.scrollIntoView({
          behavior: prefersReducedMotion() ? "auto" : "smooth",
          block: "start",
        });
        const heading = target.querySelector("h2") || target;
        if (heading) {
          if (!heading.hasAttribute("tabindex")) heading.setAttribute("tabindex", "-1");
          heading.focus({ preventScroll: true });
        }
      });
    }
  }

  /* 4. D11c Result View: Tabs, Single-Open Accordion, & JD Highlight Sync */
  function initResultWorkspace() {
    const tablist = document.querySelector("[data-jd-tablist]");
    const tabpanel = document.querySelector("#jd-skills-tabpanel");
    if (!tablist || !tabpanel) return;

    const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
    const allCards = Array.from(tabpanel.querySelectorAll("[data-jd-skill-card]"));
    const rawViewer = document.querySelector("#jd-raw-viewer");
    const allMarks = rawViewer
      ? Array.from(rawViewer.querySelectorAll("mark.jd-mark"))
      : [];
    const activeIndicator = document.querySelector("#jd-active-skill-indicator");
    const sourceCard = document.querySelector("#jd-source-card");
    const sourceCollapseBtn = document.querySelector("#jd-raw-collapse-btn");

    const sectionStrengths = tabpanel.querySelector('[data-jd-section="strengths"]');
    const sectionTrain = tabpanel.querySelector('[data-jd-section="train"]');
    const sectionOut = tabpanel.querySelector('[data-jd-section="out"]');
    const emptyStrengths = tabpanel.querySelector("[data-jd-empty-strengths]");
    const emptyTrain = tabpanel.querySelector("[data-jd-empty-train]");
    const emptyUntested = tabpanel.querySelector("[data-jd-empty-untested]");
    const oosCallout = tabpanel.querySelector("[data-jd-oos-callout]");
    const coreGroup = tabpanel.querySelector('[data-jd-tier-group="core"]');
    const niceGroup = tabpanel.querySelector('[data-jd-tier-group="nice"]');
    const coreCountEl = tabpanel.querySelector("[data-jd-core-count]");
    const niceCountEl = tabpanel.querySelector("[data-jd-nice-count]");
    const strengthsDivider = tabpanel.querySelector("[data-jd-strengths-divider]");
    const outDivider = tabpanel.querySelector("[data-jd-out-divider]");

    let activeTabKey =
      tabs.find((t) => t.getAttribute("aria-selected") === "true")?.dataset.jdTab ||
      "train";
    let markCycleIndex = 0;
    let pulseTimer = null;

    /* Collapsible Original JD Panel (< 1024px collapsed by default) */
    const setMobileSourceExpanded = (expanded) => {
      if (!sourceCard || !sourceCollapseBtn) return;
      sourceCard.classList.toggle("is-collapsed-mobile", !expanded);
      sourceCollapseBtn.setAttribute("aria-expanded", String(expanded));
      const labelEl = sourceCollapseBtn.querySelector("[data-jd-toggle-text]");
      if (labelEl) {
        labelEl.textContent = expanded
          ? isEn()
            ? "Hide JD"
            : "Thu gọn"
          : isEn()
            ? "Show JD"
            : "Mở xem JD";
      }
    };

    if (sourceCard && sourceCollapseBtn) {
      const mql = window.matchMedia?.("(max-width: 1023px)");
      const syncViewportCollapse = () => {
        if (mql && mql.matches) {
          setMobileSourceExpanded(false);
        } else {
          setMobileSourceExpanded(true);
        }
      };
      syncViewportCollapse();
      mql?.addEventListener?.("change", syncViewportCollapse);
      sourceCollapseBtn.addEventListener("click", () => {
        const currentlyExpanded =
          sourceCollapseBtn.getAttribute("aria-expanded") === "true";
        setMobileSourceExpanded(!currentlyExpanded);
      });
    }

    /* Resolve matching <mark> elements in Original JD for a given SkillRow */
    const getMatchingMarksForCard = (card) => {
      if (!card || !allMarks.length) return [];
      const skillLabel = (card.dataset.skillLabel || "").trim();
      let quotes = [];
      try {
        quotes = JSON.parse(card.dataset.skillQuotes || "[]")
          .map((q) => String(q).trim().toLowerCase())
          .filter(Boolean);
      } catch (_err) {
        quotes = [];
      }

      const byLabel = skillLabel
        ? allMarks.filter(
            (m) =>
              m.classList.contains("jd-mark--in-scope") &&
              (m.dataset.markLabel || "").trim() === skillLabel
          )
        : [];
      if (byLabel.length) return byLabel;

      if (quotes.length) {
        return allMarks.filter((m) => {
          const txt = (m.textContent || "").trim().toLowerCase();
          return (
            txt &&
            quotes.some((q) => txt === q || txt.includes(q) || q.includes(txt))
          );
        });
      }
      return [];
    };

    /* Sync "Xem N vị trí trong JD" button counts with actual rendered marks */
    const syncScrollMarkButtonCounts = () => {
      for (const card of allCards) {
        const btn = card.querySelector("[data-scroll-jd-marks]");
        if (!btn) continue;
        const matches = getMatchingMarksForCard(card);
        if (!matches.length) {
          btn.hidden = true;
          continue;
        }
        btn.hidden = false;
        const count = matches.length;
        const viText = `Xem ${count} vị trí trong JD`;
        const enText =
          count === 1 ? "View 1 match in JD" : `View ${count} matches in JD`;
        const span = btn.querySelector("[data-jd-bi-vi]") || btn;
        span.setAttribute("data-jd-bi-vi", viText);
        span.setAttribute("data-jd-bi-en", enText);
        span.textContent = isEn() ? enText : viText;
      }
    };

    /* Highlight matching <mark> spans for the currently expanded SkillRow */
    const syncActiveHighlights = () => {
      const expandedCard = allCards.find(
        (c) =>
          !c.hidden &&
          !c.closest("[hidden]") &&
          c.classList.contains("is-expanded")
      );
      for (const mark of allMarks) {
        mark.classList.remove("is-active", "is-pulsing");
      }
      markCycleIndex = 0;

      if (!expandedCard) {
        if (activeIndicator) {
          const viIdle = "Chọn một kỹ năng để làm nổi bật cụm tương ứng";
          const enIdle = "Expand a skill to highlight its phrases";
          activeIndicator.setAttribute("data-jd-bi-vi", viIdle);
          activeIndicator.setAttribute("data-jd-bi-en", enIdle);
          activeIndicator.textContent = isEn() ? enIdle : viIdle;
        }
        return;
      }

      const matches = getMatchingMarksForCard(expandedCard);
      for (const mark of matches) {
        mark.classList.add("is-active");
      }

      if (activeIndicator) {
        const titleText =
          expandedCard.querySelector(".v2-jd-skill-title")?.textContent?.trim() ||
          expandedCard.dataset.skillLabel ||
          "";
        const viActive = `Đang mở: ${titleText}`;
        const enActive = `Active: ${titleText}`;
        activeIndicator.setAttribute("data-jd-bi-vi", viActive);
        activeIndicator.setAttribute("data-jd-bi-en", enActive);
        activeIndicator.textContent = isEn() ? enActive : viActive;
      }
    };

    /* Expand at most ONE SkillRow at a time */
    const setExpandedCard = (targetCard, shouldExpand) => {
      for (const card of allCards) {
        const expandThis = Boolean(shouldExpand && card === targetCard);
        const btn = card.querySelector(".v2-jd-skill-trigger");
        const body = card.querySelector(".v2-jd-skill-body");
        card.classList.toggle("is-expanded", expandThis);
        if (btn) btn.setAttribute("aria-expanded", String(expandThis));
        if (body) body.hidden = !expandThis;
      }
      syncActiveHighlights();
    };

    /* Wire SkillRow accordion triggers */
    for (const card of allCards) {
      const trigger = card.querySelector(".v2-jd-skill-trigger");
      if (trigger) {
        trigger.addEventListener("click", () => {
          const isOpen = trigger.getAttribute("aria-expanded") === "true";
          setExpandedCard(card, !isOpen);
        });
      }

      /* Wire "Xem N vị trí trong JD" button */
      const scrollBtn = card.querySelector("[data-scroll-jd-marks]");
      if (scrollBtn) {
        scrollBtn.addEventListener("click", () => {
          if (!card.classList.contains("is-expanded")) {
            setExpandedCard(card, true);
          }
          if (
            sourceCard &&
            sourceCard.classList.contains("is-collapsed-mobile")
          ) {
            setMobileSourceExpanded(true);
          }
          const matches = getMatchingMarksForCard(card);
          if (!matches.length) return;
          const targetMark = matches[markCycleIndex % matches.length];
          markCycleIndex = (markCycleIndex + 1) % matches.length;

          for (const m of matches) m.classList.remove("is-pulsing");
          targetMark.classList.add("is-pulsing");
          if (pulseTimer) window.clearTimeout(pulseTimer);
          pulseTimer = window.setTimeout(() => {
            targetMark.classList.remove("is-pulsing");
          }, 1800);

          const behavior = prefersReducedMotion() ? "auto" : "smooth";
          targetMark.scrollIntoView({ behavior, block: "center" });
        });
      }

      /* Wire "Luyện riêng kỹ năng này" button */
      const practiceBtn = card.querySelector("[data-practice-question-id]");
      if (practiceBtn) {
        practiceBtn.addEventListener("click", async (event) => {
          if (
            event.defaultPrevented ||
            event.button !== 0 ||
            event.metaKey ||
            event.ctrlKey ||
            event.shiftKey ||
            event.altKey
          ) {
            return;
          }
          const rawQid = (practiceBtn.dataset.practiceQuestionId || "").trim();
          if (
            !rawQid ||
            !window.InterviewApi ||
            typeof window.InterviewApi.practiceQuestion !== "function"
          ) {
            return;
          }
          event.preventDefault();
          const labelEl = practiceBtn.querySelector("[data-jd-bi-vi]") || practiceBtn;
          const prevText = labelEl.textContent;
          practiceBtn.setAttribute("aria-busy", "true");
          labelEl.textContent = isEn() ? "Opening…" : "Đang mở…";
          try {
            let qid = rawQid;
            if (isEn() && !qid.includes(".en.") && /\.v\d+$/.test(qid)) {
              qid = qid.replace(/(\.v\d+)$/, ".en$1");
            }
            let res;
            try {
              res = await window.InterviewApi.practiceQuestion(qid);
            } catch (_firstErr) {
              if (qid !== rawQid) {
                res = await window.InterviewApi.practiceQuestion(rawQid);
              } else {
                throw _firstErr;
              }
            }
            if (res && res.redirect_url) {
              window.location.assign(res.redirect_url);
              return;
            }
          } catch (_err) {
            /* Fall back cleanly to Question Bank search link */
          }
          practiceBtn.removeAttribute("aria-busy");
          labelEl.textContent = prevText;
          if (practiceBtn.href) {
            window.location.assign(practiceBtn.href);
          }
        });
      }
    }

    /* Clicking an in-scope <mark> in Original JD activates & expands its SkillRow */
    for (const mark of allMarks) {
      if (!mark.classList.contains("jd-mark--in-scope")) continue;
      mark.addEventListener("click", () => {
        const lbl = (mark.dataset.markLabel || "").trim();
        const matchCard = allCards.find(
          (c) => (c.dataset.skillLabel || "").trim() === lbl
        );
        if (!matchCard) return;
        const neededCat =
          matchCard.dataset.jdCat === "strengths"
            ? "strengths"
            : matchCard.dataset.jdUntested === "true"
              ? "untested"
              : "train";
        if (activeTabKey !== "all" && activeTabKey !== neededCat) {
          activateTab(neededCat, { focusTab: false });
        }
        setExpandedCard(matchCard, true);
        matchCard.scrollIntoView({
          behavior: prefersReducedMotion() ? "auto" : "smooth",
          block: "nearest",
        });
      });
    }

    /* Apply active tab filter across sections and rows */
    function activateTab(tabKey, { focusTab = false } = {}) {
      const targetTab = tabs.find((t) => t.dataset.jdTab === tabKey) || tabs[0];
      if (!targetTab) return;
      activeTabKey = targetTab.dataset.jdTab || "train";

      for (const tab of tabs) {
        const selected = tab === targetTab;
        tab.setAttribute("aria-selected", String(selected));
        tab.tabIndex = selected ? 0 : -1;
      }
      if (targetTab.id) {
        tabpanel.setAttribute("aria-labelledby", targetTab.id);
      }
      if (focusTab) {
        targetTab.focus();
      }

      const showStrengths =
        activeTabKey === "strengths" || activeTabKey === "all";
      const showTrain =
        activeTabKey === "train" ||
        activeTabKey === "untested" ||
        activeTabKey === "all";
      const showOut = activeTabKey === "out" || activeTabKey === "all";

      if (sectionStrengths) {
        const strengthCards = Array.from(
          sectionStrengths.querySelectorAll("[data-jd-skill-card]")
        );
        for (const c of strengthCards) c.hidden = false;
        const hasStrengths = strengthCards.length > 0;
        sectionStrengths.hidden =
          !showStrengths || (activeTabKey === "all" && !hasStrengths);
        if (emptyStrengths) {
          emptyStrengths.hidden = !(
            activeTabKey === "strengths" && !hasStrengths
          );
        }
        if (strengthsDivider) {
          strengthsDivider.hidden = !(activeTabKey === "all" && hasStrengths);
        }
      }

      if (sectionTrain) {
        const trainCards = Array.from(
          sectionTrain.querySelectorAll("[data-jd-skill-card]")
        );
        let visCore = 0;
        let visNice = 0;
        for (const c of trainCards) {
          const isUntested = c.dataset.jdUntested === "true";
          const visible =
            activeTabKey === "all"
              ? true
              : activeTabKey === "untested"
                ? isUntested
                : !isUntested;
          c.hidden = !visible;
          if (visible) {
            if (c.dataset.jdTier === "core") visCore += 1;
            else visNice += 1;
          }
        }
        const totalVisTrain = visCore + visNice;
        if (coreGroup) coreGroup.hidden = visCore === 0;
        if (niceGroup) niceGroup.hidden = visNice === 0;
        if (coreCountEl) coreCountEl.textContent = String(visCore);
        if (niceCountEl) niceCountEl.textContent = String(visNice);

        sectionTrain.hidden =
          !showTrain || (activeTabKey === "all" && totalVisTrain === 0);
        if (emptyTrain) {
          emptyTrain.hidden = !(
            activeTabKey === "train" && totalVisTrain === 0
          );
        }
        if (emptyUntested) {
          emptyUntested.hidden = !(
            activeTabKey === "untested" && totalVisTrain === 0
          );
        }
        if (oosCallout) {
          oosCallout.hidden = !(
            activeTabKey === "train" || activeTabKey === "untested"
          );
        }
      }

      if (sectionOut) {
        const hasOutItems =
          sectionOut.querySelectorAll(".v2-jd-oos-item").length > 0;
        sectionOut.hidden =
          !showOut || (activeTabKey === "all" && !hasOutItems);
        if (outDivider) {
          outDivider.hidden = !(activeTabKey === "all" && hasOutItems);
        }
      }

      /* Ensure at most 1 visible SkillRow is expanded */
      const visibleCards = allCards.filter(
        (c) => !c.hidden && !c.closest("[hidden]")
      );
      const currentlyExpandedVisible = visibleCards.find((c) =>
        c.classList.contains("is-expanded")
      );
      if (currentlyExpandedVisible) {
        setExpandedCard(currentlyExpandedVisible, true);
      } else if (visibleCards.length > 0) {
        setExpandedCard(visibleCards[0], true);
      } else {
        setExpandedCard(null, false);
      }
    }

    /* Wire Tab clicks + ArrowLeft / ArrowRight / Home / End keyboard navigation */
    tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => {
        activateTab(tab.dataset.jdTab || "train", { focusTab: false });
      });
      tab.addEventListener("keydown", (event) => {
        let nextIndex = null;
        if (event.key === "ArrowRight") {
          nextIndex = (index + 1) % tabs.length;
        } else if (event.key === "ArrowLeft") {
          nextIndex = (index - 1 + tabs.length) % tabs.length;
        } else if (event.key === "Home") {
          nextIndex = 0;
        } else if (event.key === "End") {
          nextIndex = tabs.length - 1;
        }
        if (nextIndex === null) return;
        event.preventDefault();
        const nextTab = tabs[nextIndex];
        activateTab(nextTab.dataset.jdTab || "train", { focusTab: true });
      });
    });

    /* Wire "Xem chi tiết" button in OutOfScopeNote callout */
    for (const jumpBtn of tabpanel.querySelectorAll("[data-switch-jd-tab]")) {
      jumpBtn.addEventListener("click", () => {
        const targetKey = jumpBtn.getAttribute("data-switch-jd-tab") || "out";
        activateTab(targetKey, { focusTab: true });
      });
    }

    syncScrollMarkButtonCounts();
    activateTab(activeTabKey, { focusTab: false });
    document.addEventListener("ui:locale-changed", () => {
      syncScrollMarkButtonCounts();
      syncActiveHighlights();
    });
  }

  function initHistorySearchAndRename() {
    const normalizeText = (value) =>
      String(value || "")
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/[đĐ]/g, "d")
        .toLowerCase()
        .trim();

    const cards = Array.from(document.querySelectorAll("[data-jd-recent-card]"));
    if (!cards.length) return;

    for (const card of cards) {
      const searchInput = card.querySelector("[data-jd-history-search]");
      const clearBtn = card.querySelector("[data-jd-history-search-clear]");
      const resetBtn = card.querySelector("[data-jd-history-search-reset]");
      const emptyBox = card.querySelector("[data-jd-history-empty]");
      const countBadge = card.querySelector("[data-jd-history-count]");
      const rows = Array.from(card.querySelectorAll("[data-jd-history-row]"));
      if (!rows.length) continue;

      const syncSearchPlaceholder = () => {
        if (!searchInput) return;
        const ph = isEn()
          ? searchInput.dataset.biPlaceholderEn || "Search JD analyses..."
          : searchInput.dataset.biPlaceholderVi || "Tìm tên bản phân tích JD...";
        searchInput.setAttribute("placeholder", ph);
      };

      const applySearch = () => {
        const raw = searchInput ? searchInput.value || "" : "";
        const q = normalizeText(raw);
        if (clearBtn) clearBtn.hidden = !raw.trim();
        let visible = 0;
        for (const row of rows) {
          const hay = normalizeText(
            `${row.dataset.jdTitle || ""} ${row.dataset.jdCompany || ""}`
          );
          const match = !q || hay.includes(q);
          row.hidden = !match;
          if (match) visible += 1;
        }
        if (emptyBox) emptyBox.hidden = visible > 0;
        if (countBadge) {
          countBadge.textContent = q ? `${visible}/${rows.length}` : String(rows.length);
        }
      };

      searchInput?.addEventListener("input", applySearch);
      clearBtn?.addEventListener("click", () => {
        if (searchInput) {
          searchInput.value = "";
          searchInput.focus();
        }
        applySearch();
      });
      resetBtn?.addEventListener("click", () => {
        if (searchInput) searchInput.value = "";
        applySearch();
      });
      syncSearchPlaceholder();
      document.addEventListener("ui:locale-changed", syncSearchPlaceholder);

      const closeRowRename = (row, { restoreFocus = false } = {}) => {
        const viewEl = row.querySelector("[data-jd-row-view]");
        const formEl = row.querySelector("[data-jd-rename-form]");
        const errEl = row.querySelector("[data-jd-rename-error]");
        const editBtn = row.querySelector("[data-jd-rename-btn]");
        if (formEl) formEl.hidden = true;
        if (viewEl) viewEl.hidden = false;
        if (errEl) {
          errEl.hidden = true;
          errEl.textContent = "";
        }
        if (restoreFocus) editBtn?.focus();
      };

      for (const row of rows) {
        const analysisId = row.dataset.analysisId;
        const viewEl = row.querySelector("[data-jd-row-view]");
        const titleEl = row.querySelector("[data-jd-item-title]");
        const editBtn = row.querySelector("[data-jd-rename-btn]");
        const formEl = row.querySelector("[data-jd-rename-form]");
        const inputEl = row.querySelector("[data-jd-rename-input]");
        const saveBtn = row.querySelector("[data-jd-rename-save]");
        const cancelBtn = row.querySelector("[data-jd-rename-cancel]");
        const errEl = row.querySelector("[data-jd-rename-error]");
        if (!analysisId || !editBtn || !formEl || !inputEl) continue;

        editBtn.addEventListener("click", () => {
          for (const other of rows) {
            if (other !== row) closeRowRename(other);
          }
          if (viewEl) viewEl.hidden = true;
          formEl.hidden = false;
          if (errEl) {
            errEl.hidden = true;
            errEl.textContent = "";
          }
          inputEl.value = row.dataset.jdCustomTitle || row.dataset.jdTitle || "";
          inputEl.focus();
          inputEl.select();
        });

        cancelBtn?.addEventListener("click", () =>
          closeRowRename(row, { restoreFocus: true })
        );
        inputEl.addEventListener("keydown", (event) => {
          if (event.key === "Escape") {
            event.preventDefault();
            closeRowRename(row, { restoreFocus: true });
          }
        });

        formEl.addEventListener("submit", async (event) => {
          event.preventDefault();
          if (saveBtn) saveBtn.disabled = true;
          inputEl.disabled = true;
          if (errEl) {
            errEl.hidden = true;
            errEl.textContent = "";
          }
          try {
            const res = await fetch(
              `/api/jd-analyses/${encodeURIComponent(analysisId)}/title`,
              {
                method: "PATCH",
                credentials: "same-origin",
                headers: {
                  "Content-Type": "application/json",
                  Accept: "application/json",
                },
                body: JSON.stringify({ title: inputEl.value.trim() }),
              }
            );
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
              throw new Error(
                data?.message ||
                  (isEn()
                    ? "Could not save JD title. Please try again."
                    : "Không lưu được tên bản phân tích JD. Hãy thử lại.")
              );
            }
            const nextDisplay = data.display_title || inputEl.value.trim();
            const company = row.dataset.jdCompany || "";
            row.dataset.jdTitle = nextDisplay;
            row.dataset.jdCustomTitle = data.title || "";
            if (titleEl) {
              titleEl.textContent =
                company && !nextDisplay.includes(company)
                  ? `${nextDisplay} · ${company}`
                  : nextDisplay;
            }
            if (row.dataset.isCurrent === "true") {
              const heading = document.getElementById("jd-result-heading");
              if (heading) heading.textContent = nextDisplay;
            }
            closeRowRename(row, { restoreFocus: true });
            applySearch();
          } catch (err) {
            if (errEl) {
              errEl.textContent =
                err?.message ||
                (isEn()
                  ? "Could not save JD title. Please try again."
                  : "Không lưu được tên bản phân tích JD. Hãy thử lại.");
              errEl.hidden = false;
            }
            inputEl.focus();
          } finally {
            if (saveBtn) saveBtn.disabled = false;
            inputEl.disabled = false;
          }
        });
      }
    }
  }

  document.addEventListener("ui:locale-changed", syncBilingualSpans);
  initComposer();
  initResultHeaderAndFooterActions();
  initResultWorkspace();
  initHistorySearchAndRename();
})();
