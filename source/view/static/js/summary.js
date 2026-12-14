(() => {
  "use strict";
  const fmt = (key, params, fallback) => window.__I18N__?.t(key, params) ?? fallback;
  const localeText = text => window.__I18N__?.tr?.(text) ?? text;
  const ui = (key, fallback) => window.__I18N__?.t(key) ?? fallback;

  const page = document.querySelector("[data-session-summary]");
  if (!page) return;
  const api = window.InterviewApi;
  const sessionId = page.dataset.sessionId;
  const exerciseListUrl = `/sessions/${encodeURIComponent(sessionId)}/exercises`;
  const statusBox = document.querySelector("#summary-status");
  const errorBox = document.querySelector("#summary-error");
  const content = document.querySelector("#summary-content");
  const activity = window.InterviewActivity?.mount("summary-activity", statusBox);
  const stateBadge = document.querySelector("#summary-state");
  const coverageCount = document.querySelector("#coverage-count");
  const unanswered = document.querySelector("#unanswered-categories");
  const unresolved = document.querySelector("#unresolved-categories");
  const unansweredCountEl = document.querySelector("#unanswered-count");
  const unresolvedCountEl = document.querySelector("#unresolved-count");
  const toggleOutcomesBtn = document.querySelector("#toggle-outcomes-btn");
  const outcomesList = document.querySelector("#outcomes-list");
  const outcomesEmpty = document.querySelector("#outcomes-empty");
  const gapsList = document.querySelector("#gaps-list");
  const gapsEmpty = document.querySelector("#gaps-empty");
  const gapsPriorityReason = document.querySelector("#gaps-priority-reason");
  let pollTimer = null;
  let lastSummaryPending = false;
  let loadingSummary = false;
  let refreshRequested = false;
  let previousCompletedCount = -1;
  let allDetailsExpanded = false;

  const categoryNamesBase = {
    programming_knowledge: "Kiến thức lập trình",
    technical_case: "Tình huống kỹ thuật",
    algorithm_explanation: "Giải thích thuật toán",
    ai_code_review: "Phản biện code AI",
  };
  const categoryName = (k) => localeText(categoryNamesBase[k] || k);
  const skillNames = {
    "skill.programming.code_semantics": "Ngữ nghĩa mã nguồn & ngôn ngữ lập trình",
    "skill.backend.data_consistency": "Nhất quán dữ liệu & giao dịch Backend",
    "skill.algorithms.correctness_and_complexity": "Tính đúng đắn & độ phức tạp thuật toán",
    "skill.engineering.code_review_and_verification": "Phản biện mã nguồn & thiết kế kiểm thử",
  };
  const stateNamesBase = {
    completed: "Đã hoàn thành",
    ended_early: "Kết thúc sớm",
    in_progress: "Đang thực hiện",
    expired: "Đã hết hạn",
  };
  const stateName = (k) => localeText(stateNamesBase[k] || k);

  function humanizeId(raw) {
    if (!raw) return "";
    if (skillNames[raw]) return localeText(skillNames[raw]);
    if (categoryNamesBase[raw]) return categoryName(raw);
    if (String(raw).startsWith("skill.") || String(raw).includes(".")) {
      return localeText("Tiêu chí kỹ thuật liên quan");
    }
    return String(raw);
  }

  function node(tag, className, text) {
    const item = document.createElement(tag);
    if (className) item.className = className;
    if (text !== undefined) item.textContent = text;
    return item;
  }

  function inlineMdNode(tag, className, text) {
    const item = document.createElement(tag);
    if (className) item.className = className;
    const str = String(text ?? "");
    if (window.InterviewMarkdown?.formatInline) {
      window.InterviewMarkdown.formatInline(item, str);
    } else {
      item.textContent = str;
    }
    return item;
  }

  function appendValues(list, values) {
    if (!list) return;
    list.replaceChildren();
    list.hidden = !values?.length;
    for (const value of values || []) {
      list.append(node("li", "", categoryNamesBase[value] ? categoryName(value) : humanizeId(value)));
    }
  }

  function buildCriterionLabelMap(observedGaps, reportDetails) {
    const labels = new Map();
    for (const gap of observedGaps || []) {
      if (gap.criterion_id && gap.criterion_label) {
        labels.set(gap.criterion_id, gap.criterion_label);
      }
    }
    for (const det of reportDetails || []) {
      for (const finding of det.findings || []) {
        if (finding.criterion_id && finding.criterion_label) {
          labels.set(finding.criterion_id, finding.criterion_label);
        }
      }
    }
    return labels;
  }

  function updateToggleAllButton(hasDetails) {
    if (!toggleOutcomesBtn) return;
    toggleOutcomesBtn.hidden = !hasDetails;
    if (!hasDetails) return;
    toggleOutcomesBtn.replaceChildren(node("span", "", allDetailsExpanded ? localeText("Thu gọn tất cả") : ui("phrase.69bddcb49735", "Mở rộng tất cả")));
    toggleOutcomesBtn.setAttribute("aria-pressed", String(allDetailsExpanded));
  }

  function setCardDetailsExpanded(drawer, triggerBtn, expanded) {
    drawer.hidden = !expanded;
    triggerBtn.setAttribute("aria-expanded", String(expanded));
    const textEl = triggerBtn.querySelector("[data-toggle-label]");
    if (textEl) textEl.textContent = expanded ? localeText("Thu gọn nhận xét") : localeText("Xem nhận xét");
  }

  function setDocumentExpanded(button, panel, expanded) {
    panel.hidden = !expanded;
    button.setAttribute("aria-expanded", String(expanded));
  }

  if (toggleOutcomesBtn && typeof toggleOutcomesBtn.addEventListener === "function") {
    toggleOutcomesBtn.addEventListener("click", () => {
      allDetailsExpanded = !allDetailsExpanded;
      if (outcomesList && typeof outcomesList.querySelectorAll === "function") {
        for (const card of outcomesList.querySelectorAll(".outcome-card")) {
          const drawer = card.querySelector(".outcome-details");
          const trigger = card.querySelector(".outcome-expand-btn");
          if (drawer && trigger) setCardDetailsExpanded(drawer, trigger, allDetailsExpanded);
          for (const button of card.querySelectorAll(".outcome-document-toggle")) {
            const panel = document.getElementById(button.getAttribute("aria-controls"));
            setDocumentExpanded(button, panel, allDetailsExpanded);
          }
          for (const reference of card.querySelectorAll(".outcome-reference")) {
            reference.open = allDetailsExpanded;
          }
        }
      }
      updateToggleAllButton(true);
    });
  }

  function resolveOutcomeStatus(outcome) {
    const isEn = (window.__I18N__?.getLocale?.() ?? document.documentElement?.lang) === "en";
    const isUnanswered = (!outcome.answer_ref || !outcome.answer_ref.id) && (outcome.answer_text === null || outcome.answer_text === undefined);
    if (isUnanswered || outcome.evaluation_status === "unanswered") {
      return {
        cls: "badge badge--unresolved",
        text: isEn ? "Unanswered" : "Chưa trả lời",
        scoreText: isEn ? "Not counted as 0" : "Không tính 0 điểm",
        scoreMuted: true,
      };
    }
    if (outcome.evaluation_status === "pending" || outcome.evaluation_status === "processing") {
      return {
        cls: "v2-status-assessing",
        text: isEn ? "Evaluating…" : "Đang đánh giá…",
      };
    }
    if (outcome.evaluation_status === "failed") {
      return {
        cls: "badge badge--error",
        text: isEn ? "Evaluation failed" : "Lỗi đối chiếu",
      };
    }
    if (outcome.total_score === null || outcome.total_score === undefined) {
      return {
        cls: "badge badge--unresolved",
        text: isEn ? "Insufficient evidence" : "Chưa đủ bằng chứng",
        scoreText: isEn ? "Not totalled" : "Chưa tính tổng",
        scoreMuted: true,
      };
    }
    if (outcome.maximum_score && outcome.total_score === outcome.maximum_score) {
      return {
        cls: "badge badge--met",
        text: isEn ? "Met" : "Đạt",
        scoreText: `${outcome.total_score} / ${outcome.maximum_score}`,
        scoreMuted: false,
      };
    }
    if (outcome.total_score > 0) {
      return {
        cls: "badge badge--partial",
        text: isEn ? "Needs detail" : "Cần bổ sung",
        scoreText: `${outcome.total_score} / ${outcome.maximum_score}`,
        scoreMuted: false,
      };
    }
    return {
      cls: "badge badge--unmet",
      text: isEn ? "Needs detail" : "Cần bổ sung",
      scoreText: `0 / ${outcome.maximum_score}`,
      scoreMuted: false,
    };
  }

  // Keep both controls above the documents, even when one contains a long answer.
  function outcomeDocuments(outcome, index, indexLabel, openKeys) {
    const reader = node("div", "outcome-reader");
    const toolbar = node("div", "outcome-card__aux");
    const controls = node("div", "outcome-document-switch");
    controls.setAttribute("role", "group");
    controls.setAttribute("aria-label", indexLabel);
    const panels = node("div", "outcome-documents");
    const choices = [];
    const questionKey = outcome.question_ref
      ? `${outcome.question_ref.id}:${outcome.question_ref.version}`
      : String(index);

    function addDocument(kind, label, key) {
      const button = node("button", "outcome-document-toggle", label);
      button.type = "button";
      const panel = node("section", `outcome-${kind}`);
      panel.id = `outcome-${kind}-${index}`;
      panel.dataset.answerKey = key;
      button.id = `${panel.id}-toggle`;
      panel.setAttribute("aria-labelledby", button.id);
      panel.append(node("h4", "outcome-document-heading", label));
      button.setAttribute("aria-controls", panel.id);
      setDocumentExpanded(button, panel, openKeys.has(key));
      choices.push({ button, panel });
      button.addEventListener("click", () => {
        // A pinned toolbar can be far below the start of a long answer. Return
        // to that start before a shorter document changes the page height.
        if (toolbar.getBoundingClientRect().top > reader.getBoundingClientRect().top) {
          reader.scrollIntoView({ block: "start", behavior: "instant" });
        }
        // A single choice replaces the current document. Expand all can show both.
        const opening = panel.hidden;
        if (opening) {
          for (const other of choices) {
            if (other.panel !== panel) setDocumentExpanded(other.button, other.panel, false);
          }
        }
        setDocumentExpanded(button, panel, opening);
      });
      controls.append(button);
      panels.append(panel);
      return panel;
    }

    if (outcome.question_prompt || outcome.question_code || outcome.question_constraints?.length) {
      const prompt = addDocument("prompt", localeText("Đề bài"), `prompt:${questionKey}`);
      if (outcome.question_prompt) {
        const body = node("p", "", outcome.question_prompt);
        window.InterviewMarkdown?.formatRichText(body, outcome.question_prompt);
        prompt.append(body);
      }
      if (outcome.question_constraints?.length) {
        const box = node("div", "workspace-constraints-box v2-constraints-callout");
        const list = node("ul", "constraint-list");
        for (const constraint of outcome.question_constraints) {
          list.append(inlineMdNode("li", "", constraint));
        }
        box.append(node("h5", "", localeText("Ràng buộc cần lưu ý")), list);
        prompt.append(box);
      }
      if (outcome.question_code) {
        const code = node("pre", "code-block", outcome.question_code);
        code.tabIndex = 0;
        if (outcome.question_prompt) {
          const reference = node("details", "outcome-reference");
          reference.dataset.answerKey = `reference:${questionKey}`;
          reference.open = openKeys.has(reference.dataset.answerKey);
          reference.append(node("summary", "", localeText("Mã tham chiếu")), code);
          prompt.append(reference);
        } else {
          prompt.append(code);
        }
      }
    }

    if (outcome.answer_text !== null && outcome.answer_text !== undefined) {
      const ref = outcome.answer_ref;
      const key = ref ? `answer:${ref.id}:${ref.revision}` : `answer:${questionKey}`;
      const answer = addDocument("saved-answer", ui("phrase.fee50c4328b7", "Bài đã nộp"), key);
      const body = node("div", "answer-source answer-document", outcome.answer_text);
      window.InterviewAnswerDocument?.render(body, outcome.answer_text);
      answer.append(body);
    }
    if (controls.childElementCount) toolbar.append(controls);
    reader.append(toolbar);
    if (panels.childElementCount) reader.append(panels);
    return { reader, toolbar };
  }

  function renderOutcome(outcome, criterionLabels, detail, index, openAnswerIds) {
    const item = node("li", "outcome-card v2-outcome-row");
    item.dataset.evaluationState = outcome.evaluation_status || "unanswered";
    item.dataset.category = outcome.category || "";

    const mainRow = node("div", "outcome-card__main");
    const summaryCol = node("div", "outcome-card__summary");

    const indexLabel = Number.isInteger(index)
      ? fmt("display.question_short", { n: index + 1 }, `Câu ${index + 1}`)
      : localeText("Câu");
    summaryCol.append(node("span", "v2-outcome-index", indexLabel));
    if (outcome.category && categoryNamesBase[outcome.category]) {
      const catChip = node("span", "v2-type-chip", categoryName(outcome.category));
      catChip.setAttribute("data-category", outcome.category);
      summaryCol.append(catChip);
    }

    const titleWrap = node("div", "v2-outcome-title-wrap");
    const category = categoryName(outcome.category);
    const hasCategoryChip = Boolean(outcome.category && categoryNamesBase[outcome.category]);
    let promptTitle = "";
    if (typeof outcome.question_prompt === "string" && outcome.question_prompt.trim()) {
      const firstLine = outcome.question_prompt
        .trim()
        .split(/\r?\n/)[0]
        .replace(/^#+\s*/, "")
        .replace(/^[-*]\s+/, "")
        .trim();
      if (firstLine.length > 104) {
        const cut = firstLine.slice(0, 104);
        const lastSpace = cut.lastIndexOf(" ");
        promptTitle = `${(lastSpace > 48 ? cut.slice(0, lastSpace) : cut).trim()}…`;
      } else {
        promptTitle = firstLine;
      }
    }
    const questionTitle =
      outcome.question_title?.trim() ||
      promptTitle ||
      (hasCategoryChip ? localeText("Câu trả lời kỹ thuật") : category) ||
      localeText("Câu trả lời kỹ thuật");
    titleWrap.append(inlineMdNode("h3", "v2-outcome-title", questionTitle));

    if (outcome.unresolved_criteria_count > 0) {
      titleWrap.append(node("p", "outcome-note-line", fmt("display.unresolved_count", {n:outcome.unresolved_criteria_count}, `${outcome.unresolved_criteria_count} tiêu chí chưa đủ bằng chứng (không tính 0 điểm).`)));
    }
    if (outcome.confirmed_gap_criterion_ids && outcome.confirmed_gap_criterion_ids.length) {
      const gapNames = outcome.confirmed_gap_criterion_ids
        .map((criterionId) => criterionLabels.get(criterionId) || humanizeId(criterionId))
        .filter(Boolean);
      titleWrap.append(inlineMdNode("p", "outcome-note-line", fmt("display.gaps", {names:gapNames.join(", ")}, `Điểm cần củng cố: ${gapNames.join(", ")}`)));
    }
    if (outcome.evaluation_status === "failed") {
      titleWrap.append(node("p", "outcome-note-line", outcome.failure_message || localeText("Chưa thể hoàn tất đánh giá. Câu trả lời vẫn được lưu.")));
    }
    summaryCol.append(titleWrap);
    mainRow.append(summaryCol);

    const rightCol = node("div", "outcome-card__right");
    const statusInfo = resolveOutcomeStatus(outcome);
    rightCol.append(node("span", statusInfo.cls, statusInfo.text));
    if (statusInfo.scoreText) {
      rightCol.append(node(
        "span",
        statusInfo.scoreMuted ? "v2-outcome-score v2-outcome-score--muted" : "v2-outcome-score",
        statusInfo.scoreText
      ));
    }

    if (outcome.evaluation_status === "failed" && outcome.retryable && outcome.answer_ref) {
      const retry = node("button", "btn btn--secondary", ui("phrase.5fe4dbf4b4ce", "Thử đánh giá lại"));
      retry.type = "button";
      retry.addEventListener("click", async () => {
        retry.disabled = true;
        window.InterviewActivity?.buttonBusy(retry, true);
        activity?.start({ kind: "assessment", title: localeText("AI đang chấm lại bài đã lưu"), description: localeText("Giữ nguyên câu trả lời gốc và đối chiếu lại theo rubric của câu hỏi.") });
        statusBox.hidden = false;
        statusBox.textContent = localeText("Đang thử chấm lại từ câu trả lời đã lưu…");
        try {
          await api.evaluateAnswer(sessionId, outcome.answer_ref.id, outcome.answer_ref.revision);
          await loadSummary(true);
        } catch (error) {
          errorBox.textContent = `${error.message || localeText("Chưa thể đánh giá lại.")} Bài trả lời vẫn được lưu.`;
          errorBox.hidden = false;
          retry.disabled = false;
        } finally {
          window.InterviewActivity?.buttonBusy(retry, false);
        }
      });
      rightCol.append(retry);
    }

    const hasAnswerText = outcome.answer_text !== null && outcome.answer_text !== undefined;
    const hasFindings = Boolean(detail?.findings?.length);
    const hasEvaluation = outcome.evaluation_status === "completed";
    if (outcome.answer_ref?.id && (hasEvaluation || !hasAnswerText)) {
      const reviewLabel = hasEvaluation ? localeText("Xem căn cứ") : ui("phrase.fee50c4328b7", "Xem bài đã nộp");
      const review = node("a", "v2-outcome-link", reviewLabel);
      const reviewUrl = new URL(`/sessions/${encodeURIComponent(sessionId)}/review`, window.location.origin);
      reviewUrl.searchParams.set("answer_id", outcome.answer_ref.id);
      reviewUrl.searchParams.set("revision", String(outcome.answer_ref.revision));
      review.href = reviewUrl.toString();
      rightCol.append(review);
    }
    mainRow.append(rightCol);
    item.append(mainRow);

    const { reader, toolbar } = outcomeDocuments(outcome, index, indexLabel, openAnswerIds);

    let drawer = null;
    const subActions = node("div", "outcome-card__subrow action-row");
    if (hasFindings) {
      const expandBtn = node("button", "btn btn--ghost btn--sm outcome-expand-btn");
      expandBtn.type = "button";
      const labelSpan = node("span", "", allDetailsExpanded ? localeText("Thu gọn nhận xét") : localeText("Xem nhận xét"));
      labelSpan.dataset.toggleLabel = "";
      expandBtn.append(labelSpan);
      expandBtn.setAttribute("aria-expanded", String(allDetailsExpanded));

      drawer = node("div", "outcome-details");
      drawer.id = `outcome-details-${index}`;
      expandBtn.setAttribute("aria-controls", drawer.id);
      drawer.hidden = !allDetailsExpanded;
      const metCount = detail.findings.filter((f) => f.status === "met").length;
      const head = node("div", "outcome-details__head");
      head.append(
        node("strong", "", fmt("display.met_count", {n:metCount,total:detail.findings.length}, `Căn cứ rubric (${metCount}/${detail.findings.length} tiêu chí đạt)`))
      );
      drawer.append(head);

      const findingsList = node("ul", "outcome-findings-list");
      for (const finding of detail.findings) {
        const li = node("li", "outcome-finding-item");
        li.dataset.status = finding.status || "unresolved";
        const statusText = finding.status === "met" ? localeText("Đạt") : finding.status === "unmet" ? localeText("Cần cải thiện") : ui("phrase.c0dfaa1034f3", "Chưa đủ căn cứ");
        const bodyWrap = node("div", "");
        bodyWrap.append(inlineMdNode("strong", "", `${finding.criterion_label} (${statusText}): `));
        if (window.InterviewMarkdown) {
          const expSpan = node("span", "");
          window.InterviewMarkdown.formatInline(expSpan, finding.explanation || "");
          bodyWrap.append(expSpan);
        } else {
          bodyWrap.append(document.createTextNode(finding.explanation || ""));
        }
        if (finding.translation_originals) {
          const original = node("details", "feedback-original");
          original.append(node("summary", "", window.__I18N__?.t("content.original") || "Xem nguyên bản"));
          for (const text of Object.values(finding.translation_originals)) original.append(node("p", "", text));
          bodyWrap.append(original);
        }
        const shortenQuote = (raw) => {
          const clean = String(raw || "").replace(/\s+/g, " ").trim();
          if (clean.length <= 140) return clean;
          const cut = clean.slice(0, 139);
          const ws = !/\s/.test(clean.charAt(139)) ? cut.lastIndexOf(" ") : -1;
          const wordSafe = ws >= 64 ? cut.slice(0, ws) : cut;
          return `${wordSafe.replace(/[\s,;:-]+$/, "")}…`;
        };
        const evidence = (finding.evidence || []).map((ev) => shortenQuote(ev.quote || ev.observation)).filter(Boolean);
        if (evidence.length) {
          bodyWrap.append(node("p", "form-hint", fmt("display.evidence", {text:evidence.join("; ")}, `Căn cứ: ${evidence.join("; ")}`)));
        }
        window.InterviewRepractice?.addAction(bodyWrap, sessionId, finding, finding);
        li.append(bodyWrap);
        findingsList.append(li);
      }
      drawer.append(findingsList);

      expandBtn.addEventListener("click", () => {
        const nextState = Boolean(drawer.hidden);
        setCardDetailsExpanded(drawer, expandBtn, nextState);
      });

      subActions.append(expandBtn);
    }

    if (outcome.category === "technical_case" && outcome.evaluation_status === "completed" && outcome.answer_ref && outcome.answer_ref.id) {
      const replayForm = node("form", "");
      replayForm.method = "post";
      replayForm.action = `/sessions/${encodeURIComponent(sessionId)}/answers/${encodeURIComponent(outcome.answer_ref.id)}/replay/start?revision=${encodeURIComponent(String(outcome.answer_ref.revision))}`;
      const replayBtn = node("button", "btn btn--ghost btn--sm", localeText("Mở Mô phỏng"));
      replayBtn.type = "submit";
      replayForm.append(replayBtn);
      subActions.append(replayForm);
    }
    if (outcome.confirmed_gap_criterion_ids && outcome.confirmed_gap_criterion_ids.length) {
      const exercise = node("a", "btn btn--ghost btn--sm", localeText("Bài luyện liên quan"));
      exercise.href = `/sessions/${encodeURIComponent(sessionId)}/exercises?skill_id=${encodeURIComponent(outcome.skill_id || "")}`;
      subActions.append(exercise);
    }
    if (subActions.childElementCount) toolbar.append(subActions);
    if (toolbar.childElementCount) item.append(reader);
    if (drawer) item.append(drawer);
    return item;
  }

  function renderGapDisclosure(finding, openGaps, paragraphs) {
    const disclosure = node("details", "v2-gap-disclosure");
    const answer = finding.answer_ref;
    const key = JSON.stringify([answer?.id, answer?.revision, finding.criterion_id]);
    disclosure.dataset.gapKey = key;
    disclosure.open = openGaps.has(key);
    disclosure.append(node("summary", "", localeText("Xem chi tiết và căn cứ")));
    const body = node("div", "v2-gap-disclosure__body");
    body.append(...paragraphs);
    disclosure.append(body);
    return disclosure;
  }

  function renderGap(gap, openGaps) {
    const item = node("li", "gap-card v2-gap-row");
    const skill = gap.skill_label || humanizeId(gap.skill_id);
    const title = gap.criterion_label || skill || localeText("Điểm cần luyện");
    item.append(inlineMdNode("h3", "", title));
    const paragraphs = [];
    if (skill && skill !== title) {
      paragraphs.push(node("p", "text-muted", fmt("display.skill", {text: skill}, `Nhóm kỹ năng: ${skill}`)));
    }
    paragraphs.push(inlineMdNode("p", "", gap.reason || localeText("Chưa có mô tả chi tiết cho điểm thiếu này.")));
    const link = node("a", "btn btn--secondary btn--sm", localeText("Tìm bài tập cho kỹ năng này"));
    link.href = `/sessions/${encodeURIComponent(sessionId)}/exercises?skill_id=${encodeURIComponent(gap.skill_id || "")}`;
    item.append(link, renderGapDisclosure(gap, openGaps, paragraphs));
    return item;
  }

  function proposalExercises(proposal) {
    const exercises = [];
    for (const [index, id] of (proposal.exercise_ids || []).entries()) {
      const title = proposal.exercise_titles?.[index];
      if (typeof id !== "string" || !id.trim() || typeof title !== "string" || !title.trim()) continue;
      exercises.push({ title, href: `${exerciseListUrl}?exercise_id=${encodeURIComponent(id)}` });
    }
    return exercises;
  }

  function renderRecommendedExercise(report) {
    const recommendation = document.querySelector("#summary-recommended-exercise");
    if (!recommendation) return false;
    const exercise = report?.status === "complete"
      ? (report.proposals || []).flatMap(proposalExercises)[0]
      : null;
    recommendation.hidden = !exercise;
    if (!exercise) return false;
    document.querySelector("#summary-recommended-title").textContent = exercise.title;
    document.querySelector("#summary-recommended-cta").href = exercise.href;
    return true;
  }

  function renderPriorityGaps(data) {
    const openGaps = new Set(Array.from(
      gapsList.querySelectorAll("details[open][data-gap-key]"),
      (detail) => detail.dataset.gapKey,
    ));
    const proposals = data.report?.proposals || [];
    const firstReason = proposals[0]?.priority_reason;
    const sharedReason = firstReason && proposals.every((proposal) => proposal.priority_reason === firstReason)
      ? firstReason : "";
    if (gapsPriorityReason) {
      gapsPriorityReason.textContent = sharedReason;
      gapsPriorityReason.hidden = !sharedReason;
    }

    gapsList.replaceChildren();
    for (const proposal of proposals) {
      const { finding, priority, priority_reason: reason, goal } = proposal;
      const item = node("li", "gap-card v2-gap-row");
      const criterion = finding.criterion_label;
      const title = fmt("display.priority", {n: priority, text: criterion}, `Ưu tiên ${priority}: ${criterion}`);
      item.append(inlineMdNode("h3", "", title));

      const titles = (proposal.exercise_titles || []).join(" · ");
      const minutes = proposal.estimated_minutes;
      const duration = minutes ? fmt("display.estimated_duration", {minutes}, ` (ước tính ${minutes} phút)`) : "";
      const exercises = proposalExercises(proposal);
      if (exercises.length) {
        const links = node("ol", "v2-gap-exercises");
        for (const exercise of exercises) {
          const row = node("li", "");
          const link = inlineMdNode("a", "", exercise.title);
          link.href = exercise.href;
          row.append(link);
          links.append(row);
        }
        item.append(links);
        if (duration) item.append(node("p", "text-secondary", duration.trim()));
      } else {
        const nextStep = titles
          ? fmt("display.exercise_order", {titles, duration}, `Bài luyện theo thứ tự: ${titles}${duration}.`)
          : proposal.note;
        item.append(node("p", "text-secondary", nextStep));
      }

      const explanation = finding.explanation;
      const evidence = fmt("display.evidence", {text: explanation}, `Căn cứ: ${explanation}`);
      const paragraphs = [inlineMdNode("p", "", evidence)];
      if (reason && reason !== sharedReason) paragraphs.push(node("p", "text-secondary", reason));
      paragraphs.push(inlineMdNode("p", "", fmt("display.goal", {text: goal}, `Mục tiêu: ${goal}`)));
      item.append(renderGapDisclosure(finding, openGaps, paragraphs));
      window.InterviewRepractice?.addAction(item, sessionId, finding, finding);
      gapsList.append(item);
    }
    if (!proposals.length) {
      for (const gap of data.observed_gaps || []) gapsList.append(renderGap(gap, openGaps));
    }
    gapsEmpty.hidden = gapsList.childElementCount > 0;
  }

  function hasZeroConfirmedGaps(data) {
    const report = data && data.report;
    const isPending =
      Boolean(report && report.status === "assessing") ||
      (data.outcomes || []).some((o) => ["pending", "processing"].includes(o.evaluation_status));
    if (isPending || Number(data.completed_question_count || 0) <= 0) return false;
    const hasObservedGap = Array.isArray(data.observed_gaps) && data.observed_gaps.length > 0;
    const hasProposals = Boolean(report && Array.isArray(report.proposals) && report.proposals.length > 0);
    const hasReportGaps = Boolean(
      report && report.overview && Array.isArray(report.overview.gaps) && report.overview.gaps.length > 0
    );
    const hasOutcomeGaps = (data.outcomes || []).some(
      (o) => Array.isArray(o.confirmed_gap_criterion_ids) && o.confirmed_gap_criterion_ids.length > 0
    );
    return !hasObservedGap && !hasProposals && !hasReportGaps && !hasOutcomeGaps;
  }

  function syncNextStepCards(data, readyReplayCount, hasRecommendedExercise) {
    const isEn = (window.__I18N__?.getLocale?.() ?? document.documentElement?.lang) === "en";
    const zeroGaps = hasZeroConfirmedGaps(data);
    const exCard = document.querySelector("#summary-exercises-card");
    const exHeading = document.querySelector("#summary-exercises-heading");
    const exText = document.querySelector("#summary-exercises-text");
    const exWhyText = document.querySelector("#summary-exercises-why-text");
    const exCta = document.querySelector("#summary-exercises-cta");
    const exCtaLabel = document.querySelector("#summary-exercises-cta-label");
    const replayBanner = document.querySelector("#summary-replay-banner");
    const replayActions = document.querySelector("#summary-replay-actions");

    const toggleClass = (elNode, cls, on) => {
      if (!elNode) return;
      if (elNode.classList) elNode.classList.toggle(cls, on);
      else {
        const parts = (elNode.className || "").split(/\s+/).filter(Boolean).filter((c) => c !== cls);
        if (on) parts.push(cls);
        elNode.className = parts.join(" ");
      }
    };

    if (zeroGaps) {
      const promoteReplay = readyReplayCount > 0 && Boolean(replayBanner);
      toggleClass(exCard, "v2-next-card--featured", !promoteReplay);
      if (exHeading) {
        exHeading.removeAttribute?.("data-i18n-phrase");
        exHeading.textContent = isEn
          ? "No skill gaps detected in this session"
          : "Không phát hiện điểm thiếu trong phiên này";
      }
      if (exText) {
        exText.removeAttribute?.("data-i18n-phrase");
        exText.textContent = isEn
          ? "All evaluated criteria in this session met expectations with zero confirmed gaps. Challenge yourself with harder questions from the bank."
          : "Các câu đã chấm trong phiên này không ghi nhận điểm thiếu hay tiêu chí chưa đạt. Bạn có thể thử sức với các câu hỏi nâng cao hơn.";
      }
      if (exWhyText) {
        exWhyText.removeAttribute?.("data-i18n-phrase");
        exWhyText.textContent = isEn
          ? "Targeted remediation exercises are recommended only when rubric evidence identifies unmet or partial criteria."
          : "Hệ thống chỉ đề xuất bài ôn tập bổ trợ khi có bằng chứng tiêu chí chưa đạt hoặc cần bổ sung trong phiên.";
      }
      if (exCta) {
        exCta.className = promoteReplay ? "btn btn--secondary" : "btn btn--primary";
        exCta.href = "/question-bank";
      }
      if (exCtaLabel) {
        exCtaLabel.removeAttribute?.("data-i18n-phrase");
        exCtaLabel.textContent = isEn ? "Try more advanced questions" : "Thử câu hỏi nâng cao hơn";
      }

      toggleClass(replayBanner, "v2-next-card--featured", promoteReplay);
      if (replayActions && typeof replayActions.querySelectorAll === "function") {
        const btns = replayActions.querySelectorAll(".btn");
        btns.forEach((b, idx) => {
          b.className = promoteReplay && idx === 0 ? "btn btn--primary" : "btn btn--secondary";
        });
      }
    } else {
      toggleClass(exCard, "v2-next-card--featured", !hasRecommendedExercise);
      if (exHeading) {
        exHeading.textContent = localeText("Bài ôn tập theo điểm thiếu");
      }
      if (exText) {
        exText.textContent = localeText(
          "Ôn đúng các tiêu chí chưa đạt hoặc cần bổ sung trong phiên này bằng học liệu có nguồn đã duyệt."
        );
      }
      if (exWhyText) {
        exWhyText.textContent = localeText(
          "Chỉ gợi ý bài tập gắn trực tiếp với tiêu chí có bằng chứng chưa đạt trong phiên; không tự sinh bài tập ngoài danh mục kiểm duyệt."
        );
      }
      if (exCta) {
        exCta.className = hasRecommendedExercise ? "btn btn--secondary" : "btn btn--primary";
        exCta.href = exerciseListUrl;
      }
      if (exCtaLabel) {
        exCtaLabel.textContent = ui("summary.exercises_all", "Xem tất cả bài luyện");
      }
      toggleClass(replayBanner, "v2-next-card--featured", false);
      if (replayActions && typeof replayActions.querySelectorAll === "function") {
        for (const b of replayActions.querySelectorAll(".btn")) {
          b.className = "btn btn--secondary";
        }
      }
    }
  }

  function renderReplayBanner(data, hasRecommendedExercise) {
    const banner = document.querySelector("#summary-replay-banner");
    const textEl = document.querySelector("#summary-replay-text");
    const actionsEl = document.querySelector("#summary-replay-actions");
    if (!banner || !textEl || !actionsEl) return;

    banner.hidden = false;
    actionsEl.replaceChildren();

    const isEn = (window.__I18N__?.getLocale?.() ?? document.documentElement?.lang) === "en";
    const caseOutcomes = (data.outcomes || []).filter((item) => item.category === "technical_case");
    if (!caseOutcomes.length) {
      textEl.textContent = localeText("Thử rẽ nhánh quyết định từ tình huống kỹ thuật để so sánh đánh đổi kiến trúc khi tải tăng đột biến.");
      const fallbackLink = node("a", "btn btn--secondary", localeText("Mở Mô phỏng"));
      fallbackLink.href = "/replays";
      actionsEl.append(fallbackLink);
      syncNextStepCards(data, 0, hasRecommendedExercise);
      return;
    }

    const readyCases = caseOutcomes.filter(
      (c) => c.answer_ref && c.answer_ref.id && c.evaluation_status === "completed"
    );
    const pendingCases = caseOutcomes.filter(
      (c) => c.answer_ref && c.answer_ref.id && ["pending", "processing"].includes(c.evaluation_status)
    );

    if (readyCases.length) {
      textEl.textContent = isEn
        ? (readyCases.length === 1
            ? "1 technical case answer evaluated and ready for branching simulation:"
            : `${readyCases.length} technical case answers evaluated and ready for branching simulation:`)
        : `Có ${readyCases.length} bài Tình huống kỹ thuật đã đối chiếu xong để bạn mở cây quyết định rẽ nhánh:`;
      readyCases.forEach((caseItem, idx) => {
        const form = node("form", "");
        form.method = "post";
        form.action = `/sessions/${encodeURIComponent(sessionId)}/answers/${encodeURIComponent(caseItem.answer_ref.id)}/replay/start?revision=${encodeURIComponent(String(caseItem.answer_ref.revision))}`;
        const label = readyCases.length > 1
          ? (isEn ? `Open Simulation #${idx + 1}` : `Mở Mô phỏng #${idx + 1}`)
          : localeText("Mở Mô phỏng");
        const btn = node("button", "btn btn--secondary", label);
        btn.type = "submit";
        form.append(btn);
        actionsEl.append(form);
      });
      syncNextStepCards(data, readyCases.length, hasRecommendedExercise);
      return;
    }

    if (pendingCases.length) {
      textEl.textContent = localeText("Câu Tình huống kỹ thuật đang được AI đối chiếu rubric. Nút mở Mô phỏng từ bài làm sẽ kích hoạt ngay sau khi chấm xong.");
      const replayHubLink = node("a", "btn btn--secondary", localeText("Mở Mô phỏng"));
      replayHubLink.href = "/replays";
      actionsEl.append(replayHubLink);
      syncNextStepCards(data, 0, hasRecommendedExercise);
      return;
    }

    textEl.textContent = localeText("Chưa có bài trả lời đã lưu cho câu Tình huống kỹ thuật trong phiên này. Bạn có thể mở danh sách tình huống mẫu.");
    const replayHubLink = node("a", "btn btn--secondary", localeText("Mở Mô phỏng"));
    replayHubLink.href = "/replays";
    actionsEl.append(replayHubLink);
    syncNextStepCards(data, 0, hasRecommendedExercise);
  }

  function renderSessionFindings(data) {
    const section = document.querySelector("#summary-findings");
    if (!section) return;
    const report = data.report;
    section.hidden = !report;
    if (!report) return;
    const findings = (report.details || []).flatMap((item) => item.findings || []);
    const groups = [
      ["#summary-strengths", report.overview?.strengths || [], localeText("Chưa có điểm mạnh được xác nhận trong kết quả hiện có.")],
      ["#summary-improvements", report.overview?.gaps || [], localeText("Chưa có điểm cần cải thiện được xác nhận trong kết quả hiện có.")],
      ["#summary-unresolved", findings.filter((item) => item.status === "insufficient_evidence"), ""],
    ];
    for (const [selector, items, emptyText] of groups) {
      const host = document.querySelector(selector);
      if (!host) continue;
      const count = document.querySelector(`${selector}-count`);
      const isEn = (window.__I18N__?.getLocale?.() ?? document.documentElement?.lang) === "en";
      if (count) {
        count.textContent = isEn
          ? (items.length === 1 ? "1 note" : `${items.length} notes`)
          : `${items.length} nhận xét`;
      }
      const openFindings = new Set(Array.from(host.querySelectorAll("details[data-finding-key][open]"), item => item.dataset.findingKey));
      host.replaceChildren();
      if (!items.length && emptyText) host.append(node("p", "finding-empty text-secondary", emptyText));
      const list = node("ul", "finding-list v2-hairline-list");
      items.forEach((finding, index) => {
        const row = node("li", "session-finding");
        const questionIndex = finding.answer_ref?.id
          ? (data.outcomes || []).findIndex((item) =>
              item.answer_ref?.id === finding.answer_ref.id && item.answer_ref?.revision === finding.answer_ref.revision)
          : -1;
        const evidenceCount = Array.isArray(finding.evidence) ? finding.evidence.length : 0;
        const metaParts = [];
        if (evidenceCount > 0) {
          metaParts.push(
            isEn
              ? (evidenceCount === 1 ? "1 citation" : `${evidenceCount} citations`)
              : `${evidenceCount} căn cứ trích dẫn`
          );
        } else if (finding.status === "insufficient_evidence") {
          metaParts.push(isEn ? "Insufficient evidence" : "Chưa đủ bằng chứng");
        }
        if (questionIndex >= 0) {
          metaParts.push(isEn ? `Question ${questionIndex + 1}` : `Câu ${questionIndex + 1}`);
        }

        const disclosure = node("details", "session-finding-disclosure");
        disclosure.dataset.findingKey = `${finding.answer_ref?.id || ""}:${finding.answer_ref?.revision || ""}:${finding.criterion_id || index}`;
        disclosure.open = openFindings.has(disclosure.dataset.findingKey);
        const title = node("summary", "");
        const h3 = node("h3", "");
        if (window.InterviewMarkdown?.formatInline) {
          window.InterviewMarkdown.formatInline(h3, finding.criterion_label || "");
        } else {
          h3.textContent = finding.criterion_label || "";
        }
        title.append(h3);
        if (metaParts.length) {
          title.append(node("p", "session-finding-meta", metaParts.join(" · ")));
        }
        const body = node("div", "session-finding-body");
        body.append(inlineMdNode("p", "", finding.unresolved_reason || finding.explanation));
        if (finding.answer_ref?.id) {
          const link = node("a", "finding-source", questionIndex >= 0 ? fmt("display.view_question", {n:questionIndex+1}, `Xem căn cứ ở câu ${questionIndex + 1}`) : localeText("Xem căn cứ trong bài đã nộp"));
          const url = new URL(`/sessions/${encodeURIComponent(sessionId)}/review`, window.location.origin);
          url.searchParams.set("answer_id", finding.answer_ref.id);
          url.searchParams.set("revision", String(finding.answer_ref.revision));
          url.searchParams.set("criterion", finding.criterion_id);
          link.href = url.toString();
          body.append(link);
          window.InterviewRepractice?.addAction(body, sessionId, finding, finding);
        }
        disclosure.append(title, body);
        row.append(disclosure);
        list.append(row);
      });
      if (items.length) host.append(list);
    }
    const unresolvedSection = document.querySelector("#summary-unresolved-section");
    if (unresolvedSection) unresolvedSection.hidden = !findings.some((item) => item.status === "insufficient_evidence");
  }

  function renderSummary(data) {
    window.InterviewRepractice?.showComparison(data);
    const report = data.report;
    stateBadge.textContent = stateName(data.state);
    stateBadge.className = data.state === "completed"
      ? "badge badge--met"
      : data.state === "expired"
        ? "badge badge--error"
        : "badge badge--unresolved";

    coverageCount.textContent = fmt("display.results_count", {n:data.completed_question_count,total:data.total_question_count}, `Có kết quả ${data.completed_question_count} / ${data.total_question_count} câu`);
    if (unansweredCountEl) {
      unansweredCountEl.textContent = fmt("display.questions", {n:(data.unanswered_categories || []).length}, `${(data.unanswered_categories || []).length} câu`);
    }
    if (unresolvedCountEl) {
      unresolvedCountEl.textContent = fmt("display.questions", {n:(data.unresolved_categories || []).length}, `${(data.unresolved_categories || []).length} câu`);
    }
    appendValues(unanswered, data.unanswered_categories);
    appendValues(unresolved, data.unresolved_categories);

    const overviewHost = document.querySelector(".coverage-card");
    if (overviewHost) {
      const previous = overviewHost.querySelector("[data-report-overview]");
      if (previous) previous.remove();
      if (report && report.overview) {
        const section = node("div", "v2-axes-wrap");
        section.dataset.reportOverview = "";
        const isEn = (window.__I18N__?.getLocale?.() ?? document.documentElement?.lang) === "en";
        section.append(node("p", "overview-scope-note text-secondary", report.overview.scope_note));
        const axes = node("ul", "overview-axes-grid");
        for (const axis of report.overview.axes || []) {
          const axisCard = node("li", "overview-axis-card");
          axisCard.dataset.axis = axis.id || "";
          const axisHead = node("div", "overview-axis-card__head");
          axisHead.append(node("strong", "", axis.label));
          const summaryMeta = axis.observed_count
            ? (isEn
                ? `${axis.met_count} met · ${axis.gap_count} gaps · ${axis.unresolved_count} unresolved`
                : `${axis.met_count} đạt · ${axis.gap_count} cần cải thiện · ${axis.unresolved_count} chưa đủ bằng chứng`)
            : (isEn ? "Not observed yet" : "Chưa được quan sát");
          axisCard.append(axisHead, node("span", "overview-axis-card__meta text-muted", summaryMeta));
          axes.append(axisCard);
        }
        section.append(axes);
        overviewHost.append(section);
      }
    }

    renderSessionFindings(data);

    const focusedToggle = document.activeElement?.closest(".outcome-document-toggle");
    const openAnswerIds = new Set();
    const walkOpenDetails = (root) => {
      for (const child of (root && root.children) || []) {
        if (child.dataset?.answerKey && (child.tagName === "DETAILS" ? child.open : !child.hidden)) {
          openAnswerIds.add(child.dataset.answerKey);
        }
        walkOpenDetails(child);
      }
    };
    walkOpenDetails(outcomesList);

    const criterionLabels = buildCriterionLabelMap(data.observed_gaps, report && report.details);
    const hasRecommendedExercise = renderRecommendedExercise(report);
    renderReplayBanner(data, hasRecommendedExercise);
    outcomesList.replaceChildren();
    let hasAnyDetails = false;
    const rawOutcomes = [...(data.outcomes || [])];

    // If session ended early and backend only returned answered outcomes, append unanswered slots cleanly
    const totalExpected = Number(data.total_question_count || rawOutcomes.length);
    if (rawOutcomes.length < totalExpected && Array.isArray(data.unanswered_categories)) {
      const missingCount = totalExpected - rawOutcomes.length;
      for (let m = 0; m < missingCount; m += 1) {
        const cat = data.unanswered_categories[m] || "programming_knowledge";
        rawOutcomes.push({
          question_ref: { id: `unanswered-${m}`, version: 1 },
          category: cat,
          evaluation_status: "unanswered",
          answer_text: null,
          answer_ref: null,
          total_score: null,
          maximum_score: null,
          unresolved_criteria_count: 0,
          confirmed_gap_criterion_ids: [],
        });
      }
    }

    rawOutcomes.forEach((outcome, index) => {
      const detail = (report && report.details || []).find((item) =>
        outcome.question_ref && item.question_ref.id === outcome.question_ref.id && item.question_ref.version === outcome.question_ref.version);
      if (detail && detail.findings && detail.findings.length) hasAnyDetails = true;
      const card = renderOutcome(outcome, criterionLabels, detail, index, openAnswerIds);
      if (card && !window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches) {
        card.style.setProperty("--stagger-index", String(Math.min(index, 10)));
        card.classList.add("ux-stagger-item");
      }
      outcomesList.append(card);
    });
    updateToggleAllButton(hasAnyDetails);
    outcomesEmpty.hidden = Boolean(rawOutcomes.length);
    if (focusedToggle) document.getElementById(focusedToggle.id)?.focus({ preventScroll: true });

    renderPriorityGaps(data);

    content.hidden = false;
    const pending = report && report.status === "assessing";
    statusBox.hidden = !pending;
    if (pending) {
      statusBox.textContent = fmt("display.assessing_session", {completed:report.overview.evaluated_count,total:report.overview.answered_count}, `Tạm tính từ ${report.overview.evaluated_count}/${report.overview.answered_count} câu đã chấm. Bạn có thể đọc trước các câu đã nộp bên dưới; kết quả sẽ tự cập nhật.`);
      activity?.start({
        kind: "assessment", completed: report.overview.evaluated_count, total: report.overview.answered_count,
        title: ui("activity.grading_title", "Đang hoàn thiện kết quả của bạn"),
        description: ui("activity.grading_description", "Bài làm đã được lưu. Bạn có thể đọc các câu đã chấm bên dưới; kết quả mới sẽ tự cập nhật."),
        skeleton: false,
      });
    }
    if (!pending) {
      activity?.stop();
      if (previousCompletedCount !== data.completed_question_count) {
        window.InterviewActivity?.reveal(content);
        if (previousCompletedCount !== -1 && data.completed_question_count > previousCompletedCount) {
          window.InterviewSoundFX?.playNotify();
        }
      }
    }
    previousCompletedCount = data.completed_question_count;
    if (report && report.status === "partial_failure") {
      errorBox.textContent = report.message || localeText("Một số câu chưa chấm được. Hãy thử lại từ bài đã lưu.");
      errorBox.hidden = false;
    }
  }

  async function loadSummary(background = false) {
    if (loadingSummary) { refreshRequested = true; return; }
    loadingSummary = true;
    window.clearTimeout(pollTimer);
    pollTimer = null;
    if (!background && content.hidden) {
      statusBox.hidden = false;
      statusBox.textContent = ui("phrase.1077a48e7ca4", "Đang tải kết quả và độ phủ phiên…");
      activity?.start({ kind: "loading", title: localeText("Đang mở tổng kết của bạn"), description: localeText("Đọc các câu trả lời đã lưu và kết quả hiện có của phiên.") });
    }
    errorBox.hidden = true;
    try {
      const payload = await api.getSessionSummary(sessionId);
      const hadPending = lastSummaryPending;
      renderSummary(payload);
      lastSummaryPending = (payload.outcomes || []).some(
        (item) => item.evaluation_status === "pending" || item.evaluation_status === "processing"
      );
      if (hadPending && !lastSummaryPending && payload.completed_question_count > 0) {
        document.dispatchEvent(new CustomEvent("ui:check-celebrations"));
      }
      if (payload.state !== "expired" && lastSummaryPending) {
        pollTimer = window.setTimeout(() => loadSummary(true), 5000);
      }
    } catch (error) {
      activity?.stop();
      statusBox.hidden = true;
      const missingSummaryRoute = error.status === 404 && error.code === "HTTP_ERROR";
      const message = missingSummaryRoute
        ? localeText("Máy chủ hiện chưa cung cấp giao diện tổng kết phiên. Phiên vẫn được giữ nguyên. Bạn có thể mở bài tập hoặc thử tải lại sau.")
        : `${error.message || localeText("Chưa tải được tổng kết.")} ${error.recoveryAction || localeText("Phiên vẫn được giữ nguyên.")}`;
      errorBox.textContent = message;
      errorBox.hidden = false;
      const canRetry = error.status !== 403 && error.code !== "SESSION_FORBIDDEN";
      if (canRetry) {
        const retry = node("button", "btn btn--secondary", localeText("Tải lại tổng kết"));
        retry.type = "button";
        retry.addEventListener("click", () => loadSummary(false));
        errorBox.replaceChildren(document.createTextNode(`${message} `), retry);
      }
      if (background) pollTimer = window.setTimeout(() => loadSummary(true), 10000);
      else errorBox.focus();
    } finally {
      loadingSummary = false;
      if (refreshRequested) { refreshRequested = false; loadSummary(true); }
    }
  }

  if (typeof window.addEventListener === "function") window.addEventListener("pagehide", () => {
    window.clearTimeout(pollTimer);
    activity?.stop();
  });
  document.addEventListener?.("ui:locale-changed", () => {
    loadSummary(true);
  });
  loadSummary(false);
})();
