(() => {
  "use strict";
  const fmt = (key, params, fallback) => window.__I18N__?.t(key, params) ?? fallback;
  const localeText = text => window.__I18N__?.tr?.(text) ?? text;
  const ui = (key, fallback) => window.__I18N__?.t(key) ?? fallback;

  const page = document.querySelector("[data-answer-review]");
  if (!page) return;
  const sessionId = page.dataset.sessionId;
  const answerId = page.dataset.answerId;
  const answerRevision = Number(page.dataset.answerRevision);
  const api = window.InterviewApi;
  function appendOriginalFeedback(parent, item) {
    if (!item?.translation_originals) return;
    const disclosure = document.createElement("details");
    disclosure.className = "feedback-original";
    const title = document.createElement("summary");
    title.textContent = window.__I18N__?.t("content.original") || "Xem nguyên bản";
    disclosure.append(title);
    for (const text of Object.values(item.translation_originals)) {
      const paragraph = document.createElement("p");
      paragraph.textContent = text;
      disclosure.append(paragraph);
    }
    parent.append(disclosure);
  }

  const statusBox = document.querySelector("#review-status");
  const errorBox = document.querySelector("#review-error");
  const retryButton = document.querySelector("#retry-review-load");
  const retryEvalButton = document.querySelector("#retry-review-evaluation");
  const nextButton = document.querySelector("#next-question");
  const reviewExercisesLink = document.querySelector("#review-exercises-link");
  const content = document.querySelector("#review-content");
  const activity = window.InterviewActivity?.mount("review-activity", statusBox);
  const criteriaList = document.querySelector("#criteria-list");
  const activeCriterionPanel = document.querySelector("#active-criterion-panel");
  const total = document.querySelector("#evaluation-total");
  const decidableMeta = document.querySelector("#evaluation-decidable-meta");
  const evaluationState = document.querySelector("#evaluation-state");
  const answerSource = document.querySelector("#answer-source");
  const questionDisclosure = document.querySelector("#review-question-disclosure");
  const questionPrompt = document.querySelector("#review-question-prompt");
  const questionCode = document.querySelector("#review-question-code");
  const questionCodeFrame = document.querySelector("#review-question-code-frame");
  const questionCodeLanguage = document.querySelector("#review-question-code-language");
  const questionConstraintsWrap = document.querySelector("#review-question-constraints-wrap");
  const questionConstraintsList = document.querySelector("#review-question-constraints");
  const criteriaColumn = document.querySelector(".v2-lens-criteria-col");
  const gradingStateCard = document.querySelector("#review-grading-state");
  const lensGuide = document.querySelector(".v2-lens-guide");
  const lensBadges = document.querySelector(".v2-lens-badges");
  const mobilePeek = document.querySelector("#mobile-criterion-peek");
  const detail = document.querySelector("#evidence-detail");
  const explanation = document.querySelector("#selected-criterion-explanation");

  const tabOverviewBtn = document.querySelector("#review-tab-overview");
  const tabDetailBtn = document.querySelector("#review-tab-detail");
  const disclosureNode = document.querySelector("#saved-answer-disclosure");
  const answerDisclosure = disclosureNode?.tagName?.toLowerCase() === "details" ? disclosureNode : null;
  const tabPanelOverview = document.querySelector("#tab-panel-overview");
  const tabPanelDetail = document.querySelector("#tab-panel-detail");
  const tabCriteriaCount = document.querySelector("#tab-criteria-count");
  const tabQuotesCount = document.querySelector("#tab-quotes-count");

  const assessorSummaryText = document.querySelector("#assessor-summary-text");
  const criteriaCountPill = document.querySelector("#criteria-count-pill");
  const evidencePanelTitle = document.querySelector("#evidence-panel-title");
  const evidencePanelSubtitle = document.querySelector("#evidence-panel-subtitle");
  const evidencePanelIndexBadge = document.querySelector("#evidence-panel-index-badge");
  const evidencePanelScoreBadge = document.querySelector("#evidence-panel-score-badge");

  const detailMetBadge = document.querySelector("#detail-met-count-badge");
  const detailUnmetBadge = document.querySelector("#detail-unmet-count-badge");
  const detailUnresolvedBadge = document.querySelector("#detail-unresolved-count-badge");
  const detailPanelSubtitle = document.querySelector("#detail-panel-subtitle");
  const unifiedFeedback = page.dataset.unifiedFeedback === "true";
  const sideBySideLens = page.dataset.sideBySide === "true";
  const detailPanelBody = document.querySelector(unifiedFeedback ? "#criterion-selection-context" : "#detail-panel-body");
  const jumpPrimaryUnmetBtn = document.querySelector("#jump-primary-unmet-btn");
  const copyAnswerBtn = document.querySelector("#copy-answer-btn");
  const copyAnswerLabel = document.querySelector("#copy-answer-label");

  const peekPrevBtn = document.querySelector("#peek-prev-criterion");
  const peekNextBtn = document.querySelector("#peek-next-criterion");
  const peekLabel = document.querySelector("#peek-criterion-label");
  const peekStatus = document.querySelector("#peek-criterion-status");

  let evaluation = null;
  let feedbackItems = [];
  let findingButtons = [];
  let retryingEvaluation = false;
  let reviewRefreshTimer = null;
  let pollingStartedAt = 0;
  let loadingEvaluation = false;
  let selectedCriterionId = null;
  let activeTab = "overview";
  let parsedHighlights = { validRanges: [], invalidQuotes: [] };
  let highlightedAnswerText = null;
  let highlightSegments = [];
  let selectedSegmentKey = null;

  const statusLabelsBase = {
    met: "Đạt",
    partial: "Cần bổ sung",
    unmet: "Cần bổ sung",
    unresolved: "Chưa đủ bằng chứng",
    insufficient_evidence: "Chưa đủ bằng chứng",
  };
  const statusLabel = (key) => localeText(statusLabelsBase[key] || key);

  function resolveDisplayStatus(check) {
    if (!check) return "unresolved";
    if (check.display_status && statusLabelsBase[check.display_status]) {
      return check.display_status;
    }
    if (check.score === null || check.score === undefined || check.status === "insufficient_evidence") {
      return "unresolved";
    }
    if (Number(check.max_score) > 0 && Number(check.score) > 0 && Number(check.score) < Number(check.max_score)) {
      return "partial";
    }
    if (check.status === "met" || (Number(check.max_score) > 0 && Number(check.score) === Number(check.max_score))) {
      return "met";
    }
    return "unmet";
  }

  function setInlineMd(nodeEl, text) {
    if (!nodeEl) return;
    const str = String(text ?? "");
    if (window.InterviewMarkdown?.formatInline) {
      window.InterviewMarkdown.formatInline(nodeEl, str);
    } else {
      nodeEl.textContent = str;
    }
  }

  function criterionFeedbackMessage(feedback, check) {
    let message = String(feedback?.message || "").trim();
    if (check.score !== null && check.score !== undefined) {
      const scorePrefix = message.match(/^(\d+)\s*\/\s*(\d+)\s+(?:điểm|points?)(?:\.\s*|:\s*|$)/iu);
      if (scorePrefix && Number(scorePrefix[1]) === check.score && Number(scorePrefix[2]) === check.max_score) {
        message = message.slice(scorePrefix[0].length);
      }
    }
    const explanation = String(check.explanation || "").trim();
    if (explanation && message.endsWith(explanation)) {
      return message.slice(0, -explanation.length).trim();
    }
    return message;
  }

  function criterionSuggestion(feedback, check) {
    const suggestion = String(feedback?.suggestion || "").trim();
    const prefix = `Khi sửa phần ${check.criterion_label} trong câu này, hãy đối chiếu với yêu cầu sau: `;
    return suggestion.startsWith(prefix) ? suggestion.slice(prefix.length) : suggestion;
  }

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function badgeClassForStatus(status) {
    const norm = status === "insufficient_evidence" ? "unresolved" : status;
    if (norm === "met") return "badge--met";
    if (norm === "partial") return "badge--partial";
    if (norm === "unmet") return "badge--unmet";
    return "badge--unresolved";
  }

  function statusPrefixSymbol(displayStatus) {
    if (displayStatus === "met") return "✓ ";
    if (displayStatus === "partial") return "◐ ";
    if (displayStatus === "unmet") return "✕ ";
    return "? ";
  }

  function truncateAtWordBoundary(value, maxChars = 120) {
    const clean = String(value || "").replace(/\s+/g, " ").trim();
    if (clean.length <= maxChars) return clean;
    const limit = Math.max(1, maxChars - 1);
    let cut = clean.slice(0, limit);
    if (!/\s/.test(clean.charAt(limit))) {
      const ws = cut.lastIndexOf(" ");
      if (ws >= Math.max(16, Math.floor(limit / 2))) {
        cut = cut.slice(0, ws);
      }
    }
    return `${cut.replace(/[\s,;:-]+$/, "")}…`;
  }

  function collectValidEvidenceRanges(text, checks) {
    const points = Array.from(text || "");
    const validRanges = [];
    const invalidQuotes = [];
    const seenQuoteKeys = new Set();
    const seenRanges = new Set();

    for (const check of checks || []) {
      const dispStatus = resolveDisplayStatus(check);
      for (const item of check.evidence || []) {
        if (item.quote === null || item.quote === undefined) continue;
        const start = item.start_offset;
        const end = item.end_offset;
        const isInt = Number.isInteger(start) && Number.isInteger(end);
        const inBounds = isInt && start >= 0 && end <= points.length && end > start;
        const matches = inBounds && points.slice(start, end).join("") === item.quote;
        if (!matches) {
          invalidQuotes.push({ check, evidence: item });
          continue;
        }
        const rangeKey = `${check.criterion_id}:${start}:${end}`;
        if (seenRanges.has(rangeKey)) continue;
        seenRanges.add(rangeKey);
        validRanges.push({
          start,
          end,
          quote: item.quote,
          criterionId: check.criterion_id,
          status: check.status,
          displayStatus: dispStatus,
          check,
          evidence: item,
        });
        seenQuoteKeys.add(`${start}:${end}:${item.quote}`);
      }
    }

    return { validRanges, invalidQuotes, uniqueQuoteCount: seenQuoteKeys.size };
  }

  function splitIntoAtomicSegments(pointsLength, ranges) {
    if (!ranges.length) {
      return [{ start: 0, end: pointsLength, entries: [] }];
    }
    const boundaries = new Set([0, pointsLength]);
    for (const r of ranges) {
      boundaries.add(r.start);
      boundaries.add(r.end);
    }
    const sorted = Array.from(boundaries).sort((a, b) => a - b);
    const segments = [];
    for (let i = 0; i < sorted.length - 1; i += 1) {
      const segStart = sorted[i];
      const segEnd = sorted[i + 1];
      if (segEnd <= segStart) continue;
      const entries = Array.from(new Map(ranges
        .filter((r) => r.start <= segStart && r.end >= segEnd)
        .map((r) => [r.criterionId, r])).values());
      segments.push({ start: segStart, end: segEnd, entries });
    }
    return segments;
  }

  function segmentVisualStatus(entries) {
    if (!entries.length) return null;
    if (entries.length > 1) return "mixed";
    const statuses = new Set(entries.map((e) => e.status));
    if (statuses.size === 1) {
      if (statuses.has("met")) return "met";
      if (statuses.has("unmet")) return "unmet";
    }
    return "mixed";
  }

  function switchTab(tabName) {
    activeTab = tabName === "detail" ? "detail" : "overview";
    const isOverview = activeTab === "overview";
    if (answerDisclosure) {
      if (!isOverview) answerDisclosure.open = true;
      activeTab = answerDisclosure.open ? "detail" : "overview";
      if (tabPanelOverview) tabPanelOverview.hidden = false;
      if (tabPanelDetail) tabPanelDetail.hidden = false;
      if (window.history?.replaceState) window.history.replaceState(null, "", answerDisclosure.open ? "#detail" : "#overview");
      return;
    }
    if (tabOverviewBtn) {
      tabOverviewBtn.setAttribute("aria-selected", isOverview ? "true" : "false");
      if (tabOverviewBtn.classList) tabOverviewBtn.classList.toggle("is-active", isOverview);
      tabOverviewBtn.tabIndex = isOverview ? 0 : -1;
    }
    if (tabDetailBtn) {
      tabDetailBtn.setAttribute("aria-selected", isOverview ? "false" : "true");
      if (tabDetailBtn.classList) tabDetailBtn.classList.toggle("is-active", !isOverview);
      tabDetailBtn.tabIndex = isOverview ? -1 : 0;
    }
    if (tabPanelOverview) tabPanelOverview.hidden = !isOverview;
    if (tabPanelDetail) tabPanelDetail.hidden = isOverview;
    if (window.location && typeof window.history !== "undefined" && typeof window.history.replaceState === "function") {
      try {
        window.history.replaceState(null, "", isOverview ? "#overview" : "#detail");
      } catch (_error) { /* Ignore restricted history contexts. */ }
    }
  }

  function feedbackSection(title, text, className = "") {
    const section = element("section", `feedback-section ${className}`.trim());
    section.append(element("h4", "", title));
    const body = element("p", "");
    if (window.InterviewMarkdown) {
      window.InterviewMarkdown.formatRichText(body, text);
    } else {
      body.textContent = text;
    }
    section.append(body);
    return section;
  }

  function renderDetailFeedbackPanel(check, activeSegmentEntries) {
    const checkIdx = (evaluation.criterion_checks || []).findIndex((c) => c.criterion_id === check.criterion_id);
    if (detailPanelSubtitle) {
      setInlineMd(
        detailPanelSubtitle,
        fmt("display.criterion", {n:checkIdx+1,total:(evaluation.criterion_checks || []).length,text:check.criterion_label}, `Tiêu chí ${checkIdx + 1} / ${(evaluation.criterion_checks || []).length}: ${check.criterion_label}`)
      );
    }
    if (!detailPanelBody) return;
    detailPanelBody.replaceChildren();
    const feedback = feedbackItems.find((item) => item.criterion_id === check.criterion_id);

    if (Array.isArray(activeSegmentEntries) && activeSegmentEntries.length > 1) {
      const overlapWrap = element("div", "evidence-observation");
      overlapWrap.append(element("strong", "", localeText("Đoạn văn bản này liên quan tới nhiều tiêu chí (chồng lấn)")));
      const btnRow = element("div", "action-row");
      for (const entry of activeSegmentEntries) {
        const switchBtn = element("button", `btn btn--sm ${entry.criterionId === check.criterion_id ? "btn--primary" : "btn--secondary"}`, entry.check.criterion_label);
        switchBtn.type = "button";
        switchBtn.addEventListener("click", () => {
          selectCriterionById(entry.criterionId, { activeSegmentEntries, focusHighlight: true });
        });
        btnRow.append(switchBtn);
      }
      overlapWrap.append(btnRow);
      detailPanelBody.append(overlapWrap);
    }

    const selectedSegment = highlightSegments.find((segment) => segment.key === selectedSegmentKey);
    if (selectedSegment) {
      const excerpt = element("blockquote", "selected-excerpt");
      excerpt.append(element("strong", "", localeText("Đoạn đang đối chiếu")));
      excerpt.append(element("p", "", Array.from(evaluation.answer_text).slice(selectedSegment.start, selectedSegment.end).join("")));
      detailPanelBody.append(excerpt);
    }
    if (unifiedFeedback) return;
    detailPanelBody.append(element("p", "feedback-lead", check.explanation));
    appendOriginalFeedback(detailPanelBody, check);

    let unresolvedShownInFeedback = false;
    if (feedback?.message && feedback.message !== check.explanation) {
      const dedupedMsg = criterionFeedbackMessage(feedback, check);
      if (dedupedMsg) {
        detailPanelBody.append(feedbackSection(localeText("Nhận xét chi tiết"), dedupedMsg));
        const reasonText = String(check.unresolved_reason || "").trim();
        if (reasonText && dedupedMsg.includes(reasonText)) {
          unresolvedShownInFeedback = true;
        }
      }
    }
    const suggestion = criterionSuggestion(feedback, check);
    if (suggestion) {
      detailPanelBody.append(feedbackSection(localeText("Gợi ý cải thiện"), suggestion, "feedback-section--action"));
    }

    if (check.unresolved_reason && !unresolvedShownInFeedback) {
      detailPanelBody.append(element("p", "evidence-observation", fmt("display.unresolved", {text:check.unresolved_reason}, `Chưa đủ căn cứ: ${check.unresolved_reason}`)));
    }

    const observations = (check.evidence || []).filter((item) => item.observation);
    if (observations.length) {
      for (const obs of observations) {
        detailPanelBody.append(feedbackSection(localeText("Quan sát trên toàn bài trả lời"), obs.observation));
      }
    }

    const checkInvalidQuotes = parsedHighlights.invalidQuotes.filter((q) => q.check.criterion_id === check.criterion_id);
    if (checkInvalidQuotes.length) {
      const warn = element("p", "alert alert--error", localeText("Phát hiện đoạn trích có offset không khớp với bài gốc; không tô sáng tự động để tránh sai lệch."));
      detailPanelBody.append(warn);
    }
  }

  function renderEvidence(check, { scrollToHighlight = false, activeSegmentEntries = null, focusHighlight = false } = {}) {
    detail.replaceChildren();
    const dispStatus = resolveDisplayStatus(check);
    if (window.InterviewMarkdown) {
      window.InterviewMarkdown.formatRichText(explanation, check.explanation);
    } else {
      explanation.textContent = check.explanation;
    }
    const assessmentCard = document.querySelector(".evidence-explanation-card");
    if (assessmentCard) assessmentCard.setAttribute("data-status", dispStatus);
    const checks = evaluation.criterion_checks || [];
    const checkIndex = checks.findIndex((item) => item.criterion_id === check.criterion_id);

    if (evidencePanelTitle) {
      evidencePanelTitle.textContent = ui("phrase.0c869d63933f", "Nhận xét & căn cứ tiêu chí");
    }
    if (evidencePanelSubtitle) {
      setInlineMd(evidencePanelSubtitle, check.criterion_label);
    }
    if (evidencePanelIndexBadge) {
      evidencePanelIndexBadge.textContent = fmt("display.criterion_number", {n:checkIndex+1,total:checks.length}, `Tiêu chí ${checkIndex + 1} / ${checks.length}`);
    }
    if (evidencePanelScoreBadge) {
      evidencePanelScoreBadge.className = `badge ${badgeClassForStatus(dispStatus)}`;
      const scoreText = check.score === null || check.score === undefined
        ? localeText("Chưa xác định")
        : fmt("display.score", {score:check.score,max:check.max_score}, `${check.score}/${check.max_score}`);
      evidencePanelScoreBadge.textContent = `${statusPrefixSymbol(dispStatus)}${statusLabel(dispStatus)} · ${scoreText}`;
    }

    if (peekLabel) {
      const isEn = (window.__I18N__?.getLocale?.() ?? document.documentElement?.lang) === "en";
      setInlineMd(
        peekLabel,
        isEn
          ? `Criterion ${checkIndex + 1}/${checks.length}: ${check.criterion_label}`
          : `Tiêu chí ${checkIndex + 1}/${checks.length}: ${check.criterion_label}`
      );
    }
    if (peekStatus) peekStatus.textContent = `${statusLabel(dispStatus)} (${check.score === null || check.score === undefined ? localeText("Chưa xác định") : `${check.score}/${check.max_score}`})`;

    const quotes = [];
    for (const evidence of check.evidence || []) {
      if (evidence.quote !== null && evidence.quote !== undefined) {
        const validRange = parsedHighlights.validRanges.find((range) =>
          range.criterionId === check.criterion_id && range.start === evidence.start_offset
          && range.end === evidence.end_offset && range.quote === evidence.quote);
        const quote = element("blockquote", "evidence-quote");
        quote.append(element("strong", "", validRange ? localeText("Trích từ bài làm của bạn") : localeText("Đoạn trích chưa khớp bài gốc")));
        quote.append(element("p", "", `“${evidence.quote}”`));
        if (validRange) {
          const openQuote = element("button", "evidence-text-action", localeText("Xem đoạn này trong bài đã nộp"));
          openQuote.type = "button";
          openQuote.addEventListener("click", () => {
            const segment = highlightSegments.find((entry) => entry.start === validRange.start);
            selectedSegmentKey = segment ? segment.key : null;
            selectCriterionById(check.criterion_id, { scrollToHighlight: true, focusHighlight: true });
          });
          quote.append(openQuote);
        } else {
          quote.append(element("p", "form-hint", localeText("Vị trí trích dẫn không khớp nội dung đã lưu. Đoạn này không được tô sáng tự động.")));
        }
        detail.append(quote);
        quotes.push(evidence);
      } else if (evidence.observation) {
        const observation = element("p", "evidence-observation");
        observation.append(element("strong", "", localeText("Quan sát trên toàn bài trả lời: ")));
        observation.append(document.createTextNode(evidence.observation));
        detail.append(observation);
      }
    }
    if (!quotes.length && !(check.evidence || []).some((item) => item.observation) && dispStatus !== "unresolved") {
      detail.append(element("p", "text-secondary", localeText("Chưa có đoạn trích hoặc quan sát gắn với tiêu chí này.")));
    }

    appendOriginalFeedback(detail, check);

    let unresolvedShownInFeedback = false;
    const feedback = feedbackItems.find((item) => item.criterion_id === check.criterion_id);
    if (feedback) {
      if (feedback.message && feedback.message !== check.explanation) {
        const dedupedMsg = criterionFeedbackMessage(feedback, check);
        if (dedupedMsg) {
          detail.append(feedbackSection(localeText("Nhận xét chi tiết"), dedupedMsg));
          const reasonText = String(check.unresolved_reason || "").trim();
          if (reasonText && dedupedMsg.includes(reasonText)) {
            unresolvedShownInFeedback = true;
          }
        }
      }
      const suggestion = criterionSuggestion(feedback, check);
      if (suggestion) {
        detail.append(feedbackSection(localeText("Gợi ý cải thiện"), suggestion, "feedback-section--action"));
      }
    }
    if (check.unresolved_reason && !unresolvedShownInFeedback) {
      detail.append(element("p", "evidence-observation", fmt("display.unresolved", {text:check.unresolved_reason}, `Chưa đủ bằng chứng: ${check.unresolved_reason} (tiêu chí này không bị tính thành 0 điểm).`)));
    }

    if (dispStatus === "unmet" || dispStatus === "partial") {
      const exLink = element("a", "v2-criterion-gap-link", localeText("Ôn điểm thiếu này"));
      const skillParam = check.skill_id ? `?skill_id=${encodeURIComponent(check.skill_id)}` : "";
      exLink.href = `/sessions/${encodeURIComponent(sessionId)}/exercises${skillParam}`;
      detail.append(exLink);
    }

    renderAnswerWithHighlights(evaluation.answer_text, quotes, {
      scrollToHighlight,
      selectedCriterion: check.criterion_id,
      focusHighlight,
    });
    renderDetailFeedbackPanel(check, activeSegmentEntries);
  }

  function renderAnswerWithHighlights(text, _selectedQuotes, { scrollToHighlight = false, selectedCriterion = selectedCriterionId, focusHighlight = false } = {}) {
    if (highlightedAnswerText !== text) {
      answerSource.replaceChildren();
      highlightedAnswerText = text;
      highlightSegments = [];
      const points = Array.from(text);
      const segments = splitIntoAtomicSegments(points.length, parsedHighlights.validRanges);
      const appendRange = (parent, start, end) => {
        for (const seg of segments) {
          const from = Math.max(start, seg.start), to = Math.min(end, seg.end);
          if (to <= from) continue;
          const sliceText = points.slice(from, to).join("");
          if (!seg.entries.length) { parent.append(document.createTextNode(sliceText)); continue; }
          const visualStatus = segmentVisualStatus(seg.entries);
          const mark = element("mark", `snippet-mark--${visualStatus}`, sliceText);
          mark.setAttribute("data-source-start", String(from));
          mark.setAttribute("data-source-end", String(to));
          mark.setAttribute("tabindex", "0");
          mark.setAttribute("role", "button");
          mark.setAttribute(
            "aria-label",
            `${visualStatus === "mixed" ? localeText("Đoạn liên quan nhiều trạng thái. ") : ""}Đoạn trích cho ${seg.entries.map((e) => `${e.check.criterion_label}: ${statusLabel(e.displayStatus)}`).join(", ")}`
          );
          mark.setAttribute("aria-controls", unifiedFeedback ? "evidence-detail" : "detail-feedback-panel");
          const key = `${seg.start}:${seg.end}`;
          highlightSegments.push({ key, start: seg.start, end: seg.end, entries: seg.entries, mark });

          const activateSegment = () => {
            selectedSegmentKey = key;
            const preferred = seg.entries.find((e) => e.criterionId === selectedCriterionId) || seg.entries[0];
            if (activeTab !== "overview") switchTab("overview");
            selectCriterionById(preferred.criterionId, {
              scrollToHighlight: false,
              activeSegmentEntries: seg.entries,
            });
          };

          mark.addEventListener("click", activateSegment);
          mark.addEventListener("keydown", (event) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault();
              activateSegment();
            }
          });

          parent.append(mark);
        }
      };
      if (window.InterviewAnswerDocument) window.InterviewAnswerDocument.render(answerSource, text, { appendRange });
      else appendRange(answerSource, 0, points.length);
    }

    let target = null;
    for (const segment of highlightSegments) {
      const related = segment.entries.some((entry) => entry.criterionId === selectedCriterion);
      const active = related && (!selectedSegmentKey || segment.key === selectedSegmentKey);
      segment.mark.className = `snippet-mark--${segmentVisualStatus(segment.entries)}${active ? " evidence-mark--active" : ""}`;
      segment.mark.setAttribute("aria-pressed", String(active));
      if (active && !target) target = segment.mark;
    }

    const canScrollAnswer = activeTab === "detail" || (sideBySideLens && typeof window.matchMedia === "function");
    if (target && scrollToHighlight && canScrollAnswer && typeof target.scrollIntoView === "function") {
      const reduced = typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      target.scrollIntoView(typeof window.matchMedia === "function" ? { block: "nearest", behavior: reduced ? "auto" : "smooth" } : { block: "nearest" });
    }
    if (target && focusHighlight && typeof target.focus === "function") target.focus({ preventScroll: true });
  }

  function updateCriterionControls(criterionId) {
    let activeCardNode = null;
    for (const card of criteriaList.querySelectorAll(".criterion-card")) {
      const button = card.querySelectorAll(".criterion-button")[0];
      if (!button) continue;
      const isActive = button.getAttribute("data-criterion-id") === criterionId;
      button.setAttribute(sideBySideLens && activeCriterionPanel ? "aria-expanded" : "aria-pressed", String(isActive));
      card.classList?.toggle("criterion-card--selected", isActive);
      if (isActive) activeCardNode = card;
    }
    for (const button of findingButtons) {
      button.setAttribute("aria-pressed", String(button.getAttribute("data-criterion-id") === criterionId));
    }
    return activeCardNode;
  }

  function selectCriterionById(criterionId, { scrollToHighlight = false, activeSegmentEntries = null, focusHighlight = false } = {}) {
    const checks = evaluation ? (evaluation.criterion_checks || []) : [];
    const targetCheck = checks.find((c) => c.criterion_id === criterionId);
    if (!targetCheck) return;
    selectedCriterionId = criterionId;
    const selectedSegment = highlightSegments.find((segment) => segment.key === selectedSegmentKey);
    if (selectedSegment && selectedSegment.entries.some((entry) => entry.criterionId === criterionId)) {
      activeSegmentEntries = selectedSegment.entries;
    } else {
      selectedSegmentKey = null;
    }

    const activeCardNode = updateCriterionControls(criterionId);
    if (sideBySideLens && activeCardNode && activeCriterionPanel) {
      activeCardNode.append(activeCriterionPanel);
      activeCriterionPanel.hidden = false;
    }
    const retryHost = document.querySelector("#review-repractice");
    if (retryHost) {
      retryHost.replaceChildren();
      window.InterviewRepractice?.addAction(retryHost, sessionId, evaluation, targetCheck);
    }
    renderEvidence(targetCheck, { scrollToHighlight, activeSegmentEntries, focusHighlight });
  }

  function collapseCriterion() {
    selectedCriterionId = null;
    selectedSegmentKey = null;
    activeCriterionPanel.hidden = true;
    updateCriterionControls(null);
    renderAnswerWithHighlights(evaluation.answer_text, [], { selectedCriterion: null });
  }

  function stepSelectedCriterion(delta) {
    const checks = evaluation ? (evaluation.criterion_checks || []) : [];
    if (!checks.length) return;
    const currentIdx = Math.max(0, checks.findIndex((c) => c.criterion_id === selectedCriterionId));
    const nextIdx = (currentIdx + delta + checks.length) % checks.length;
    selectCriterionById(checks[nextIdx].criterion_id, { scrollToHighlight: true });
  }

  if (peekPrevBtn && typeof peekPrevBtn.addEventListener === "function") {
    peekPrevBtn.addEventListener("click", () => stepSelectedCriterion(-1));
  }
  if (peekNextBtn && typeof peekNextBtn.addEventListener === "function") {
    peekNextBtn.addEventListener("click", () => stepSelectedCriterion(1));
  }

  function stopReviewPolling() {
    if (reviewRefreshTimer !== null) window.clearTimeout(reviewRefreshTimer);
    reviewRefreshTimer = null;
    pollingStartedAt = 0;
  }

  function pollSavedResult() {
    if (typeof window.setTimeout !== "function" || reviewRefreshTimer !== null) return;
    if (!pollingStartedAt) pollingStartedAt = Date.now();
    if (Date.now() - pollingStartedAt >= 150000) {
      stopReviewPolling();
      activity?.stop();
      statusBox.textContent = localeText("Lượt đối chiếu mất nhiều thời gian hơn dự kiến. Bài gốc vẫn được lưu; bạn có thể tải lại kết quả.");
      statusBox.hidden = false;
      retryButton.hidden = false;
      return;
    }
    reviewRefreshTimer = window.setTimeout(() => {
      reviewRefreshTimer = null;
      loadEvaluation();
    }, 5000);
  }

  function failureMessageFor(data) {
    if (data.failure_code === "PROVIDER_TIMEOUT") {
      return localeText("AI phản hồi quá thời gian. Câu trả lời gốc vẫn được lưu nguyên vẹn và chưa bị chấm điểm; bạn có thể thử đánh giá lại.");
    }
    if (data.failure_code === "EVALUATION_INTERRUPTED") {
      return localeText("Lượt đánh giá trước bị gián đoạn. Câu trả lời gốc đã được lưu và bạn có thể thử đánh giá lại.");
    }
    if (data.retryable) {
      return localeText("Chưa thể hoàn tất đánh giá cho bài đã lưu. Câu trả lời gốc vẫn còn nguyên và chưa có điểm; bạn có thể thử đánh giá lại.");
    }
    return localeText("Dịch vụ AI hiện chưa thể đánh giá bài này. Câu trả lời gốc vẫn được giữ; hãy khắc phục lỗi dịch vụ rồi quay lại tổng kết.");
  }

  function renderScoreOverview(data) {
    const checks = data.criterion_checks || [];
    const decidableCount = checks.filter((c) => !(c.score === null || c.score === undefined || c.status === "insufficient_evidence")).length;
    const hasUnresolved = checks.some((check) => check.status === "insufficient_evidence" || check.score === null || check.score === undefined);
    const isEn = (window.__I18N__?.getLocale?.() ?? document.documentElement?.lang) === "en";

    if (data.total_score === null || data.total_score === undefined) {
      total.setAttribute("data-score-state", "unresolved");
      total.textContent = data.status === "completed" && hasUnresolved
        ? localeText("Chưa tính tổng điểm")
        : localeText("Chưa có điểm vì đánh giá chưa hoàn tất");
      if (decidableMeta) {
        decidableMeta.textContent = data.status === "completed" && hasUnresolved
          ? localeText("Còn tiêu chí chưa đủ bằng chứng (không tính 0 điểm)")
          : localeText("Chưa hoàn tất đánh giá");
      }
    } else {
      total.setAttribute("data-score-state", "scored");
      total.textContent = `${data.total_score} / ${data.maximum_score}`;
      if (decidableMeta) {
        decidableMeta.textContent = isEn
          ? `Scored ${checks.length}/${checks.length} criteria`
          : `Đã chấm ${checks.length}/${checks.length} tiêu chí`;
      }
    }

    if (data.status === "completed" && hasUnresolved) {
      evaluationState.textContent = checks.length
        ? (isEn ? `Scored ${decidableCount}/${checks.length} criteria` : `Đã chấm ${decidableCount}/${checks.length} tiêu chí`)
        : `? ${localeText("Chưa đủ bằng chứng")}`;
      evaluationState.className = "badge badge--unresolved";
    } else if (data.status === "completed") {
      evaluationState.textContent = `✓ ${localeText("Đã đánh giá")}`;
      evaluationState.className = "badge badge--met";
    } else {
      evaluationState.textContent = localeText("Chưa hoàn tất đánh giá");
      evaluationState.className = "badge badge--unresolved";
    }

    if (assessorSummaryText) {
      const metCount = checks.filter((c) => resolveDisplayStatus(c) === "met").length;
      const unmetCount = checks.filter((c) => ["unmet", "partial"].includes(resolveDisplayStatus(c))).length;
      const unresolvedCount = checks.filter((c) => resolveDisplayStatus(c) === "unresolved").length;
      assessorSummaryText.textContent = fmt("display.assessment", {met:metCount,total:checks.length,unmet:unmetCount,unresolved:unresolvedCount}, `Đạt ${metCount}/${checks.length} tiêu chí, chưa đạt ${unmetCount}, chưa đủ bằng chứng ${unresolvedCount}. Chọn từng tiêu chí để xem đúng trích đoạn nguyên văn trên bài làm.`);
    }
  }

  function renderDetailStats(data) {
    const checks = data.criterion_checks || [];
    parsedHighlights = collectValidEvidenceRanges(data.answer_text, checks);

    const uniqueByStatus = { met: new Set(), unmet: new Set(), other: new Set() };
    for (const r of parsedHighlights.validRanges) {
      const key = `${r.start}:${r.end}:${r.quote}`;
      if (r.displayStatus === "met") uniqueByStatus.met.add(key);
      else if (r.displayStatus === "unmet" || r.displayStatus === "partial") uniqueByStatus.unmet.add(key);
      else uniqueByStatus.other.add(key);
    }

    const isEn = (window.__I18N__?.getLocale?.() ?? document.documentElement?.lang) === "en";
    if (tabCriteriaCount) {
      tabCriteriaCount.textContent = isEn && checks.length === 1
        ? "1 criterion"
        : fmt("display.criteria", {n:checks.length}, `${checks.length} tiêu chí`);
    }
    if (criteriaCountPill) criteriaCountPill.textContent = `(${checks.length})`;
    if (tabQuotesCount) {
      tabQuotesCount.textContent = isEn && parsedHighlights.uniqueQuoteCount === 1
        ? "1 quote"
        : fmt("display.quotes", {n:parsedHighlights.uniqueQuoteCount}, `${parsedHighlights.uniqueQuoteCount} đoạn trích`);
    }
    if (detailMetBadge) {
      detailMetBadge.textContent = isEn && uniqueByStatus.met.size === 1
        ? "Met criteria: 1 quote"
        : fmt("display.met_quotes", {n:uniqueByStatus.met.size}, `Đạt: ${uniqueByStatus.met.size} trích dẫn`);
    }
    if (detailUnmetBadge) {
      detailUnmetBadge.textContent = isEn && uniqueByStatus.unmet.size === 1
        ? "Needs improvement: 1 quote"
        : fmt("display.unmet_quotes", {n:uniqueByStatus.unmet.size}, `Cần cải thiện: ${uniqueByStatus.unmet.size} trích dẫn`);
    }
    const mixedCount = splitIntoAtomicSegments(Array.from(data.answer_text || "").length, parsedHighlights.validRanges)
      .filter((segment) => segmentVisualStatus(segment.entries) === "mixed").length;
    if (detailUnresolvedBadge) {
      detailUnresolvedBadge.hidden = uniqueByStatus.other.size === 0 && mixedCount === 0;
      detailUnresolvedBadge.textContent = [
        uniqueByStatus.other.size
          ? (isEn && uniqueByStatus.other.size === 1
              ? "Insufficient evidence: 1 quote"
              : fmt("display.unresolved_quotes", {n:uniqueByStatus.other.size}, `Chưa đủ bằng chứng: ${uniqueByStatus.other.size}`))
          : "",
        mixedCount
          ? (isEn && mixedCount === 1
              ? "Overlap: 1 region"
              : fmt("display.overlap", {n:mixedCount}, `Đoạn chồng lấn: ${mixedCount}`))
          : "",
      ].filter(Boolean).join(" · ");
    }
    if (jumpPrimaryUnmetBtn) {
      const hasGap = checks.some((c) => ["unmet", "partial"].includes(resolveDisplayStatus(c)));
      jumpPrimaryUnmetBtn.hidden = !hasGap;
    }
  }

  function renderReviewFindings(checks) {
    findingButtons = [];
    const groups = [
      ["#review-strengths", (c) => resolveDisplayStatus(c) === "met", localeText("Chưa có điểm mạnh được xác nhận từ bài này.")],
      ["#review-improvements", (c) => ["unmet", "partial"].includes(resolveDisplayStatus(c)), localeText("Chưa có điểm cần cải thiện được xác nhận từ bài này.")],
      ["#review-unresolved", (c) => resolveDisplayStatus(c) === "unresolved", ""],
    ];
    for (const [selector, predicate, emptyText] of groups) {
      const host = document.querySelector(selector);
      if (!host) continue;
      host.replaceChildren();
      const findings = checks.filter(predicate);
      if (!findings.length && emptyText) host.append(element("li", "finding-empty", emptyText));
      for (const check of findings) {
        const row = element("li", "review-finding");
        const button = element("button", "evidence-text-action");
        setInlineMd(button, check.criterion_label);
        button.type = "button";
        button.setAttribute("data-criterion-id", check.criterion_id);
        button.setAttribute("aria-pressed", "false");
        button.setAttribute("aria-controls", "evidence-detail");
        findingButtons.push(button);
        button.addEventListener("click", () => {
          switchTab("overview");
          selectCriterionById(check.criterion_id, { scrollToHighlight: true });
        });
        row.append(button);
        const descP = element("p", "");
        setInlineMd(descP, check.unresolved_reason || check.explanation);
        row.append(descP);
        host.append(row);
      }
    }
    const unresolvedSection = document.querySelector("#review-unresolved-section");
    if (unresolvedSection) unresolvedSection.hidden = !checks.some((check) => resolveDisplayStatus(check) === "unresolved");
  }

  function renderEvaluation(response) {
    const data = response && response.result;
    if (!data) throw new Error(localeText("Máy chủ trả thiếu kết quả đánh giá theo DTO."));
    evaluation = data;
    if (questionPrompt) {
      if (window.InterviewMarkdown) {
        window.InterviewMarkdown.formatRichText(questionPrompt, data.question_prompt || "");
      } else {
        questionPrompt.textContent = data.question_prompt || "";
      }
    }
    if (questionCode) {
      const source = data.question_code || "";
      if (source && window.InterviewReferenceCode?.render) {
        const code = element("code", "");
        window.InterviewReferenceCode.render(code, source, data.question_code_language);
        questionCode.replaceChildren(code);
      } else questionCode.textContent = source;
      questionCode.hidden = !data.question_code;
    }
    if (questionCodeFrame) questionCodeFrame.hidden = !data.question_code;
    if (questionCodeLanguage) questionCodeLanguage.textContent = data.question_code_language || "";
    if (questionConstraintsWrap && questionConstraintsList) {
      questionConstraintsList.replaceChildren();
      const constraints = Array.isArray(data.question_constraints) ? data.question_constraints.filter(Boolean) : [];
      for (const c of constraints) {
        const li = element("li", "");
        setInlineMd(li, c);
        questionConstraintsList.append(li);
      }
      questionConstraintsWrap.hidden = constraints.length === 0;
    }
    feedbackItems = response.feedback_items || [];
    if (sideBySideLens && activeCriterionPanel && tabPanelOverview && typeof tabPanelOverview.append === "function") {
      tabPanelOverview.append(activeCriterionPanel);
      activeCriterionPanel.hidden = true;
    }
    criteriaList.replaceChildren();
    if (window.InterviewAnswerDocument) {
      window.InterviewAnswerDocument.render(answerSource, data.answer_text || "");
    } else {
      answerSource.textContent = data.answer_text || "";
    }
    highlightedAnswerText = null;
    highlightSegments = [];

    const renderGradingStateCard = (stateKind, bodyText, { retryable = false } = {}) => {
      if (!gradingStateCard) return;
      const isEn = (window.__I18N__?.getLocale?.() ?? document.documentElement?.lang) === "en";
      gradingStateCard.replaceChildren();
      gradingStateCard.hidden = false;
      const toneClass = stateKind === "failed"
        ? "v2-grading-state--error"
        : stateKind === "processing"
          ? "v2-grading-state--grading"
          : "";
      gradingStateCard.className = `v2-grading-state v2-lens-grading-card ${toneClass}`.trim();
      gradingStateCard.setAttribute("role", stateKind === "failed" ? "alert" : "status");

      const headingLabel = stateKind === "failed"
        ? (isEn ? "! Grading failed" : "! Chấm lỗi")
        : stateKind === "processing"
          ? (isEn ? "◌ Grading…" : "◌ Đang chấm…")
          : (isEn ? "◷ Queued for grading" : "◷ Chờ chấm");
      const head = element("div", "v2-grading-state__head");
      head.append(element("strong", "", headingLabel));
      gradingStateCard.append(head);

      gradingStateCard.append(element("p", "v2-grading-state__body", bodyText));
      gradingStateCard.append(element(
        "span",
        "v2-grading-state__safe-pill",
        isEn ? "Saved safely · Readable & copyable on the left" : "Bài đã lưu an toàn · Có thể sao chép bên trái"
      ));

      const actions = element("div", "v2-grading-state__actions");
      if (stateKind === "failed" && retryable) {
        const retryBtn = element("button", "btn btn--primary btn--sm", localeText("Thử đánh giá lại"));
        retryBtn.type = "button";
        retryBtn.addEventListener("click", retrySavedEvaluation);
        actions.append(retryBtn);
      } else if (stateKind !== "failed") {
        const reloadBtn = element("button", "btn btn--secondary btn--sm", isEn ? "Reload" : "Tải lại");
        reloadBtn.type = "button";
        reloadBtn.addEventListener("click", loadEvaluation);
        actions.append(reloadBtn);
      }
      const summaryLink = element("a", "btn btn--ghost btn--sm", localeText("Về tổng kết phiên"));
      summaryLink.href = `/sessions/${encodeURIComponent(sessionId)}/summary`;
      actions.append(summaryLink);
      gradingStateCard.append(actions);
    };

    const showAnswerOnlyMode = (isAnswerOnly) => {
      if (criteriaColumn) criteriaColumn.hidden = isAnswerOnly;
      if (lensGuide) lensGuide.hidden = isAnswerOnly;
      if (lensBadges) lensBadges.hidden = isAnswerOnly;
      if (mobilePeek) mobilePeek.hidden = isAnswerOnly;
      if (gradingStateCard && !isAnswerOnly) gradingStateCard.hidden = true;
      if (isAnswerOnly && questionDisclosure) questionDisclosure.open = true;
    };

    if (data.status === "failed") {
      stopReviewPolling();
      activity?.stop();
      showAnswerOnlyMode(true);
      const failureMsg = failureMessageFor(data);
      renderGradingStateCard("failed", failureMsg, { retryable: Boolean(data.retryable) });
      content.hidden = false;
      if (nextButton) nextButton.hidden = true;
      retryButton.hidden = true;
      errorBox.textContent = failureMsg;
      errorBox.hidden = false;
      statusBox.textContent = localeText("Câu trả lời gốc đã được lưu trên máy chủ; chưa có điểm đánh giá.");
      statusBox.hidden = false;
      if (retryEvalButton) {
        retryEvalButton.hidden = !data.retryable;
        retryEvalButton.disabled = false;
      }
      errorBox.focus();
      return;
    }

    if (data.status === "processing" || data.status === "pending") {
      activity?.start({ kind: "assessment", title: localeText("AI đang đối chiếu bài làm"), description: localeText("Câu trả lời gốc đã lưu. Kết quả sẽ tự cập nhật khi đối chiếu hoàn tất.") });
      showAnswerOnlyMode(true);
      const pendingMsg = localeText("Bài trả lời đã lưu và đang được AI đối chiếu rubric. Kết quả sẽ tự cập nhật; bạn cũng có thể tải lại.");
      renderGradingStateCard(data.status, pendingMsg);
      content.hidden = false;
      if (nextButton) nextButton.hidden = true;
      errorBox.hidden = true;
      if (retryEvalButton) retryEvalButton.hidden = true;
      statusBox.textContent = pendingMsg;
      statusBox.hidden = false;
      retryButton.hidden = false;
      pollSavedResult();
      return;
    }

    showAnswerOnlyMode(false);

    stopReviewPolling();
    activity?.stop();
    renderScoreOverview(data);
    renderDetailStats(data);
    renderReviewFindings(data.criterion_checks || []);

    const checks = data.criterion_checks || [];
    const hasConfirmedGap = checks.some((c) => ["unmet", "partial"].includes(resolveDisplayStatus(c)));
    if (reviewExercisesLink) {
      reviewExercisesLink.hidden = data.status === "completed" && !hasConfirmedGap;
    }
    const firstSelection = checks.find(check => check.criterion_id === selectedCriterionId)
      || checks.find(check => ["unmet", "partial"].includes(resolveDisplayStatus(check)))
      || checks[0];

    checks.forEach((check) => {
      const dispStatus = resolveDisplayStatus(check);
      const isUnresolved = dispStatus === "unresolved";
      const card = element("article", `criterion-card criterion-card--${dispStatus}`);
      const button = element("button", "criterion-button");
      button.type = "button";
      if (sideBySideLens && activeCriterionPanel) {
        button.setAttribute("aria-expanded", "false");
        button.setAttribute("aria-controls", "active-criterion-panel");
      } else {
        button.setAttribute("aria-pressed", "false");
      }
      button.setAttribute("data-criterion-id", check.criterion_id);

      const topRow = element("span", "criterion-button__top");
      const scoreCompact = check.score === null || check.score === undefined
        ? ""
        : ` · ${check.score}/${check.max_score}`;
      const statusBadge = element(
        "span",
        `badge ${badgeClassForStatus(dispStatus)}`,
        `${statusPrefixSymbol(dispStatus)}${statusLabel(dispStatus)}${scoreCompact}`
      );
      topRow.append(statusBadge);

      const chevron = element("span", "criterion-button__chevron", "›");
      chevron.setAttribute("aria-hidden", "true");
      topRow.append(chevron);

      const title = element("span", "criterion-button__title");
      if (window.InterviewMarkdown?.formatInline) {
        window.InterviewMarkdown.formatInline(title, check.criterion_label || "");
      } else {
        title.textContent = check.criterion_label || "";
      }
      button.append(topRow, title);
      card.append(button);

      if (isUnresolved && (check.unresolved_reason || check.explanation)) {
        const previewP = element("p", "criterion-card__unresolved-preview");
        setInlineMd(previewP, truncateAtWordBoundary(check.unresolved_reason || check.explanation, 160));
        card.append(previewP);
      } else {
        const firstQuote = (check.evidence || []).find((ev) => typeof ev.quote === "string" && ev.quote.trim());
        if (firstQuote) {
          card.append(element("p", "criterion-card__unresolved-preview", `“${truncateAtWordBoundary(firstQuote.quote, 110)}”`));
        }
      }

      button.addEventListener("click", () => {
        if (sideBySideLens && activeCriterionPanel && selectedCriterionId === check.criterion_id) {
          collapseCriterion();
          return;
        }
        selectCriterionById(check.criterion_id, { scrollToHighlight: true });
      });
      criteriaList.append(card);
    });

    content.hidden = false;
    window.InterviewActivity?.reveal(content);
    statusBox.hidden = true;
    errorBox.hidden = true;
    retryButton.hidden = true;
    if (retryEvalButton) retryEvalButton.hidden = true;
    if (nextButton && data.status === "completed" && answerId === page.dataset.currentAnswerId
        && answerRevision === Number(page.dataset.currentAnswerRevision)) {
      nextButton.hidden = false;
    }
    if (firstSelection) {
      // Never auto-scroll on initial load
      selectCriterionById(firstSelection.criterion_id, { scrollToHighlight: false });
    }
    if (data.status === "completed") {
      loadAdaptiveProbePlan();
      loadAnswerReplayAction();
    }
  }

  async function loadAnswerReplayAction() {
    const replaySection = document.querySelector("#answer-replay-section");
    const replaySummary = document.querySelector("#answer-replay-summary");
    const replayForm = document.querySelector("#answer-replay-form");
    const replayButton = document.querySelector("#answer-replay-submit");
    if (!replaySection || typeof api.getAnswerReplay !== "function") return;
    try {
      const info = await api.getAnswerReplay(sessionId, answerId, answerRevision);
      if (!info.available || !info.eligible_now) {
        replaySection.hidden = true;
        if (replayForm) replayForm.hidden = true;
        return;
      }
      replaySection.hidden = false;
      if (replaySummary) {
        const title = info.question_title || ui("phrase.7aa50fe269f1", "Tình huống kỹ thuật");
        replaySummary.textContent = fmt("display.replay_intro", {title}, `${title}: mở mô phỏng rẽ nhánh từ bài làm gốc để đối chiếu an toàn dữ liệu và vận hành (không thay đổi điểm phiên thi).`);
      }
      if (replayForm) {
        replayForm.action = `/sessions/${encodeURIComponent(sessionId)}/answers/${encodeURIComponent(answerId)}/replay/start?revision=${encodeURIComponent(String(answerRevision))}`;
        replayForm.hidden = false;
      }
      if (replayButton) {
        const nextText = info.existing_run_id
          ? localeText("Tiếp tục khám phá cây Decision Replay")
          : localeText("Mở Mô phỏng từ bài này");
        const labelSpan = typeof replayButton.querySelector === "function"
          ? replayButton.querySelector("[data-replay-btn-label]")
          : null;
        if (labelSpan) labelSpan.textContent = nextText;
        else replayButton.textContent = nextText;
      }
    } catch (_error) {
      replaySection.hidden = true;
      if (replayForm) replayForm.hidden = true;
    }
  }

  async function loadAdaptiveProbePlan() {
    const probeSection = document.querySelector("#adaptive-probe-section");
    if (!probeSection || typeof api.getFollowUpPlan !== "function") return;
    const probePolicy = document.querySelector("#probe-policy");
    const probeReason = document.querySelector("#probe-reason");
    const probePrompt = document.querySelector("#probe-prompt");
    const probeForm = document.querySelector("#probe-form");
    const probeResponse = document.querySelector("#probe-response");
    const probeSubmit = document.querySelector("#probe-submit");
    const probeError = document.querySelector("#probe-error");
    const probeResults = document.querySelector("#probe-results");
    const probeVariantNote = document.querySelector("#probe-variant-note");

    const renderPlan = (plan) => {
      probeSection.hidden = false;
      if (probePolicy) {
        probePolicy.textContent = fmt("display.probe_policy", {policy:plan.policy_summary, used:plan.answer_probes_used,limit:plan.answer_probe_limit,sessionUsed:plan.session_probes_used,sessionLimit:plan.session_probe_limit}, plan.policy_summary);
      }
      if (probeVariantNote) probeVariantNote.textContent = plan.alternate_variant_note || "";
      if (probeError) probeError.hidden = true;
      if (probeResults) {
        probeResults.replaceChildren();
        const probeStatusLabels = {
          met: localeText("Đạt"),
          partial: localeText("Cần bổ sung"),
          unmet: localeText("Chưa đạt"),
          insufficient_evidence: localeText("Chưa đủ bằng chứng"),
          evaluated: localeText("Đã đánh giá"),
          pending: localeText("Đang chờ"),
          processing: localeText("Đang đánh giá"),
          failed: localeText("Chưa hoàn tất"),
        };
        for (const item of plan.existing_probes || []) {
          const box = element("article", "probe-result-card");
          const head = element("div", "probe-result-card__head");
          const titleSpan = element("span", "probe-result-card__title");
          setInlineMd(titleSpan, fmt("display.probe_criterion", {text:item.criterion_label}, `Tiêu chí đào sâu: ${item.criterion_label}`));
          head.append(titleSpan);
          const rawStatus = item.outcome_status || item.status || "";
          const localizedStatus = probeStatusLabels[rawStatus] || statusLabel(rawStatus) || localeText("Đã ghi nhận");
          const statusTone = rawStatus === "met" || rawStatus === "evaluated"
            ? "badge--met"
            : rawStatus === "unmet" || rawStatus === "failed"
              ? "badge--unmet"
              : "badge--unresolved";
          head.append(element("span", `badge ${statusTone}`, localizedStatus));
          box.append(head);
          if (item.response_text) box.append(element("p", "text-secondary", fmt("display.clarification", {text:item.response_text}, `Phần làm rõ đã gửi: ${item.response_text}`)));
          if (item.outcome_score !== null && item.outcome_score !== undefined) {
            box.append(element("p", "probe-result-card__score", fmt("display.clarification_score", {score:item.outcome_score,max:item.outcome_max_score}, `Điểm sau làm rõ: ${item.outcome_score} / ${item.outcome_max_score}`)));
          }
          if (item.outcome_explanation) {
            const outP = element("p", "");
            setInlineMd(outP, item.outcome_explanation);
            box.append(outP);
          }
          probeResults.append(box);
        }
      }
      if (plan.can_probe && plan.probe_prompt) {
        if (probeReason) probeReason.textContent = plan.choice_reason || "";
        if (probePrompt) probePrompt.textContent = plan.probe_prompt;
        if (probeForm) {
          probeForm.hidden = false;
          probeForm.dataset.criterionId = plan.recommended_criterion_id || "";
        }
      } else {
        const stopLabels = {
          all_criteria_met: localeText("Tất cả tiêu chí của câu trả lời này đã đạt — dừng hỏi đào sâu."),
          answer_probe_limit_reached: localeText("Đã hoàn tất 1/1 lượt hỏi đào sâu cho câu trả lời này."),
          session_probe_limit_reached: localeText("Đã đạt giới hạn 2/2 lượt hỏi đào sâu trong phiên này."),
          session_expired: localeText("Phiên đã hết hạn nên không mở thêm lượt hỏi đào sâu."),
        };
        if (probeReason) probeReason.textContent = stopLabels[plan.stop_reason] || "";
        if (probePrompt) probePrompt.textContent = "";
        if (probeForm) probeForm.hidden = true;
      }
    };

    try {
      const plan = await api.getFollowUpPlan(sessionId, answerId, answerRevision);
      renderPlan(plan);
      if (probeForm && !probeForm.dataset.bound) {
        probeForm.dataset.bound = "1";
        probeForm.addEventListener("submit", async (event) => {
          event.preventDefault();
          const text = probeResponse ? probeResponse.value.trim() : "";
          if (!text) {
            if (probeError) {
              probeError.textContent = localeText("Vui lòng nhập nội dung làm rõ trước khi gửi.");
              probeError.hidden = false;
            }
            return;
          }
          if (probeSubmit) probeSubmit.disabled = true;
          if (probeError) probeError.hidden = true;
          try {
            await api.submitFollowUp(sessionId, answerId, {
              answer_revision: answerRevision,
              criterion_id: probeForm.dataset.criterionId || null,
              response_text: text,
            });
            if (probeResponse) probeResponse.value = "";
            const updatedPlan = await api.getFollowUpPlan(sessionId, answerId, answerRevision);
            renderPlan(updatedPlan);
          } catch (err) {
            if (probeError) {
              probeError.textContent = err.message || localeText("Chưa gửi được câu trả lời đào sâu.");
              probeError.hidden = false;
            }
          } finally {
            if (probeSubmit) probeSubmit.disabled = false;
          }
        });
      }
    } catch (_error) {
      probeSection.hidden = true;
    }
  }

  async function retrySavedEvaluation() {
    if (retryingEvaluation || !answerId || !Number.isInteger(answerRevision) || answerRevision < 1) return;
    retryingEvaluation = true;
    stopReviewPolling();
    activity?.start({ kind: "assessment", title: localeText("AI đang chấm lại bài đã lưu"), description: localeText("Đối chiếu lại cùng câu trả lời và phiên bản rubric; bài gốc được giữ nguyên.") });
    window.InterviewActivity?.buttonBusy(retryEvalButton, true);
    if (retryEvalButton) retryEvalButton.disabled = true;
    retryButton.hidden = true;
    errorBox.hidden = true;
    statusBox.textContent = localeText("Đang gửi yêu cầu đánh giá lại bài đã lưu…");
    statusBox.hidden = false;
    try {
      const response = await api.evaluateAnswer(sessionId, answerId, answerRevision);
      renderEvaluation(response);
    } catch (error) {
      if (error.code === "EVALUATION_IN_PROGRESS") {
        pollSavedResult();
        statusBox.textContent = localeText("Bài này đang được AI đánh giá. Kết quả sẽ tự cập nhật; bạn cũng có thể tải lại.");
        statusBox.hidden = false;
        if (retryEvalButton) retryEvalButton.hidden = true;
        retryButton.hidden = false;
      } else {
        activity?.stop();
        stopReviewPolling();
        const canRetry = error.code !== "SESSION_EXPIRED" && error.code !== "SESSION_FORBIDDEN" && error.status !== 410 && error.status !== 403 && error.retryable !== false;
        errorBox.textContent = `${error.message || localeText("Chưa thể đánh giá lại bài đã lưu.")} ${error.recoveryAction || localeText("Bài trả lời gốc vẫn được giữ trên máy chủ.")}`;
        errorBox.hidden = false;
        statusBox.textContent = localeText("Câu trả lời gốc đã được lưu trên máy chủ; chưa có điểm đánh giá.");
        statusBox.hidden = false;
        if (retryEvalButton) {
          retryEvalButton.hidden = !canRetry;
          retryEvalButton.disabled = !canRetry;
        }
        errorBox.focus();
      }
    } finally {
      window.InterviewActivity?.buttonBusy(retryEvalButton, false);
      retryingEvaluation = false;
    }
  }

  async function loadEvaluation() {
    if (loadingEvaluation || retryingEvaluation) return;
    if (!answerId || !Number.isInteger(answerRevision) || answerRevision < 1) {
      statusBox.textContent = localeText("Chưa có bài đã lưu để đối chiếu. Hãy quay lại trang câu hỏi và gửi câu trả lời trước.");
      return;
    }
    retryButton.hidden = true;
    if (retryEvalButton) retryEvalButton.hidden = true;
    errorBox.hidden = true;
    content.hidden = true;
    statusBox.hidden = false;
    statusBox.textContent = ui("phrase.05557e408f17", "Đang tải kết quả đã lưu…");
    loadingEvaluation = true;
    if (!pollingStartedAt) activity?.start({ kind: "loading", title: localeText("Đang mở kết quả của bạn"), description: localeText("Tải đúng bài trả lời đã lưu cùng các tiêu chí và đoạn trích liên quan.") });
    try {
      const response = await api.getEvaluation(sessionId, answerId, answerRevision);
      renderEvaluation(response);
    } catch (error) {
      activity?.stop();
      stopReviewPolling();
      if (error.status === 404 && page.dataset.evaluationTiming === "after_session" && nextButton
          && answerId === page.dataset.currentAnswerId
          && answerRevision === Number(page.dataset.currentAnswerRevision)) {
        statusBox.textContent = localeText("Câu trả lời đã lưu. Điểm, căn cứ và đề xuất sẽ được tạo sau khi kết thúc phiên. Bạn có thể chuyển sang câu tiếp theo.");
        statusBox.hidden = false;
        errorBox.hidden = true;
        nextButton.hidden = false;
        retryButton.hidden = true;
        return;
      }
      statusBox.hidden = true;
      const canRetry = error.code !== "SESSION_EXPIRED" && error.code !== "SESSION_FORBIDDEN" && error.status !== 410 && error.status !== 403 && error.retryable !== false;
      errorBox.textContent = `${error.message || localeText("Chưa tải được kết quả.")} ${error.recoveryAction || localeText("Bài trả lời gốc vẫn được giữ trên máy chủ.")}`;
      errorBox.hidden = false;
      retryButton.hidden = !canRetry;
      errorBox.focus();
    } finally {
      loadingEvaluation = false;
    }
  }

  if (typeof window.addEventListener === "function") window.addEventListener("pagehide", () => { stopReviewPolling(); activity?.stop(); });
  if (answerDisclosure) {
    switchTab(window.location?.hash === "#detail" ? "detail" : "overview");
    answerDisclosure.addEventListener("toggle", () => {
      activeTab = answerDisclosure.open ? "detail" : "overview";
      if (window.history?.replaceState) window.history.replaceState(null, "", answerDisclosure.open ? "#detail" : "#overview");
    });
  } else if (tabOverviewBtn && tabDetailBtn) {
    const initialHash = window.location && window.location.hash;
    switchTab(initialHash === "#detail" ? "detail" : "overview");

    tabOverviewBtn.addEventListener("click", () => switchTab("overview"));
    tabDetailBtn.addEventListener("click", () => switchTab("detail"));

    const handleTabKeydown = (event) => {
      if (event.key === "ArrowRight" || event.key === "ArrowLeft" || event.key === "Home" || event.key === "End") {
        event.preventDefault();
        const nextTab = event.key === "End" ? "detail"
          : event.key === "Home" ? "overview"
          : (activeTab === "overview" ? "detail" : "overview");
        switchTab(nextTab);
        const focusBtn = nextTab === "overview" ? tabOverviewBtn : tabDetailBtn;
        if (typeof focusBtn.focus === "function") focusBtn.focus();
      }
    };
    tabOverviewBtn.addEventListener("keydown", handleTabKeydown);
    tabDetailBtn.addEventListener("keydown", handleTabKeydown);
  }

  if (jumpPrimaryUnmetBtn) {
    jumpPrimaryUnmetBtn.addEventListener("click", () => {
      if (!evaluation) return;
      const firstGap = (evaluation.criterion_checks || []).find((c) => ["unmet", "partial"].includes(resolveDisplayStatus(c)));
      if (!firstGap) return;
      switchTab("overview");
      selectCriterionById(firstGap.criterion_id, { scrollToHighlight: true });
    });
  }

  if (copyAnswerBtn) {
    copyAnswerBtn.addEventListener("click", async () => {
      if (!evaluation || !evaluation.answer_text) return;
      try {
        if (typeof navigator !== "undefined" && navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
          await navigator.clipboard.writeText(evaluation.answer_text);
        }
        if (copyAnswerLabel) copyAnswerLabel.textContent = localeText("Đã sao chép bài gốc");
        window.setTimeout(() => {
          if (copyAnswerLabel) copyAnswerLabel.textContent = ui("phrase.715f463528fc", "Sao chép bài làm");
        }, 2000);
      } catch (_error) {
        if (copyAnswerLabel) copyAnswerLabel.textContent = localeText("Không thể truy cập clipboard");
      }
    });
  }

  retryButton.addEventListener("click", loadEvaluation);
  if (retryEvalButton) retryEvalButton.addEventListener("click", retrySavedEvaluation);
  if (nextButton) {
    nextButton.addEventListener("click", async () => {
      nextButton.disabled = true;
      window.InterviewActivity?.buttonBusy(nextButton, true);
      activity?.start({ kind: "loading", title: localeText("Đang chuyển bước"), description: localeText("Câu trả lời đã lưu. Chuẩn bị nội dung tiếp theo của phiên.") });
      errorBox.hidden = true;
      statusBox.textContent = localeText("Đang chuyển câu theo kết quả đã lưu…");
      statusBox.hidden = false;
      try {
        const session = await api.nextQuestion(sessionId, Number(page.dataset.currentIndex));
        const destination = session.state === "completed" || session.state === "ended_early"
          ? `/sessions/${encodeURIComponent(sessionId)}/summary`
          : `/sessions/${encodeURIComponent(sessionId)}`;
        window.location.assign(destination);
      } catch (error) {
        activity?.stop();
        window.InterviewActivity?.buttonBusy(nextButton, false);
        statusBox.hidden = true;
        errorBox.textContent = `${error.message || ui("phrase.9426f16a08c9", "Chưa thể chuyển câu.")} ${error.recoveryAction || localeText("Kết quả đã lưu vẫn được giữ nguyên.")}`;
        errorBox.hidden = false;
        errorBox.focus();
        const canRetryNext = error.code !== "SESSION_EXPIRED" && error.code !== "SESSION_FORBIDDEN" && error.status !== 410 && error.status !== 403;
        nextButton.disabled = !canRetryNext;
      }
    });
  }
  if (window.location?.search) {
    selectedCriterionId = new URLSearchParams(window.location.search).get("criterion");
  }
  document.addEventListener?.("ui:locale-changed", () => {
    loadEvaluation();
  });
  loadEvaluation();
})();
