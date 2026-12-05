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
  const isEn = () =>
    (window.__I18N__?.getLocale?.() || document.documentElement.lang) === "en";
  const prefersReducedMotion = () =>
    Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches);

  /* 1. Sync inline bilingual spans on dynamic locale switch */
  function syncBilingualSpans() {
    const en = isEn();
    for (const node of document.querySelectorAll("[data-jd-bi-vi][data-jd-bi-en]")) {
      node.textContent = en
        ? node.getAttribute("data-jd-bi-en") || ""
        : node.getAttribute("data-jd-bi-vi") || "";
    }
  }

  /* 2. D11b / S10 Composer: 30,000-char counter, prefill, & sample JD */
  function initComposer() {
    const field = document.querySelector("#jd-raw-text");
    const counter = document.querySelector("#jd-char-counter");
    const sampleBtn = document.querySelector("#fill-sample-jd");
    const titleField = document.querySelector("#jd-title");
    const companyField = document.querySelector("#jd-company");
    const urlField = document.querySelector("#jd-url");
    const publishedField = document.querySelector("#jd-published");
    const sourceDisclosure = document.querySelector(".v2-jd-source-disclosure");

    const updateCount = () => {
      if (!field || !counter) return;
      const len = field.value.length;
      counter.textContent = isEn()
        ? `${len.toLocaleString("en-US")} / 30,000 chars`
        : `${len.toLocaleString("vi-VN")} / 30.000 ký tự`;
    };

    if (field) {
      /* Restore "Sửa & phân tích lại" payload when arriving with ?edit=1 */
      try {
        const params = new URLSearchParams(window.location.search);
        if (params.get("edit") === "1" && !field.value) {
          const rawSaved = sessionStorage.getItem(PREFILL_KEY);
          if (rawSaved) {
            sessionStorage.removeItem(PREFILL_KEY);
            const parsed = JSON.parse(rawSaved);
            if (parsed && typeof parsed.raw_text === "string") {
              field.value = parsed.raw_text;
            }
            if (titleField && parsed?.title) titleField.value = parsed.title;
            if (companyField && parsed?.company) companyField.value = parsed.company;
            if (urlField && parsed?.source_url) urlField.value = parsed.source_url;
            if (publishedField && parsed?.published_at) {
              publishedField.value = parsed.published_at;
            }
            if (
              sourceDisclosure &&
              (parsed?.company || parsed?.source_url || parsed?.published_at)
            ) {
              sourceDisclosure.open = true;
            }
          }
        }
      } catch (_err) {
        /* Ignore storage errors in restricted browsing contexts. */
      }

      field.addEventListener("input", updateCount);
      document.addEventListener("ui:locale-changed", updateCount);
      updateCount();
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
    if (
      retryAiBtn &&
      window.InterviewApi &&
      typeof window.InterviewApi.retryJdAiPrep === "function"
    ) {
      retryAiBtn.addEventListener("click", async () => {
        const analysisId = retryAiBtn.dataset.analysisId;
        if (!analysisId) return;
        retryAiBtn.disabled = true;
        retryAiBtn.textContent = isEn() ? "Retrying…" : "Đang thử lại…";
        try {
          await window.InterviewApi.retryJdAiPrep(analysisId);
          window.location.reload();
        } catch (_err) {
          retryAiBtn.disabled = false;
          retryAiBtn.textContent = isEn() ? "Retry AI notes" : "Thử tạo lại gợi ý";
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
        const neededCat = matchCard.dataset.jdCat || "train";
        if (
          activeTabKey !== "all" &&
          activeTabKey !== neededCat &&
          !(activeTabKey === "untested" && matchCard.dataset.jdUntested === "true")
        ) {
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
          const visible =
            activeTabKey === "untested"
              ? c.dataset.jdUntested === "true"
              : true;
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
            activeTabKey === "train" && trainCards.length === 0
          );
        }
        if (emptyUntested) {
          emptyUntested.hidden = !(
            activeTabKey === "untested" && totalVisTrain === 0
          );
        }
        if (oosCallout) {
          oosCallout.hidden = activeTabKey !== "train";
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

  document.addEventListener("ui:locale-changed", syncBilingualSpans);
  initComposer();
  initResultHeaderAndFooterActions();
  initResultWorkspace();
})();
